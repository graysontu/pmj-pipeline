"""The scheduled-run gate (.github/scripts/schedule-gate.sh), run against a stand-in `gh`.

The gate decides whether a late scheduled "Run Pipeline" run steps aside because the
on-time run (started by the site through workflow_dispatch) already did the day's work.
"""
import os
import shutil
import stat
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / ".github" / "scripts" / "schedule-gate.sh"
BASH = shutil.which("bash")
pytestmark = pytest.mark.skipif(BASH is None, reason="bash is not installed")


def run_gate(tmp_path, gh_body, **env):
    """Runs the gate with a fake `gh` whose body is the given shell. Returns (skip, args gh was called with, output)."""
    fake = tmp_path / "gh"
    fake.write_text('#!/usr/bin/env bash\nprintf "%s\\n" "$@" > "$GH_ARGS_FILE"\n' + gh_body + "\n", newline="\n")
    fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
    out, args = tmp_path / "out", tmp_path / "args"
    result = subprocess.run(
        [BASH, str(SCRIPT)], capture_output=True, text=True, timeout=60,
        env={**os.environ, "PATH": f"{tmp_path}{os.pathsep}{os.environ['PATH']}", "GITHUB_OUTPUT": str(out),
             "GH_ARGS_FILE": str(args), "REPO": "graysontu/pmj-pipeline", **env},
    )
    assert result.returncode == 0, result.stderr  # the gate step itself must never fail
    lines = out.read_text().split()
    assert len(lines) == 1 and lines[0] in ("skip=true", "skip=false"), lines
    return lines[0] == "skip=true", (args.read_text().split("\n") if args.exists() else []), result.stdout


def test_steps_aside_when_an_on_time_run_already_succeeded(tmp_path):
    skip, _, said = run_gate(tmp_path, "echo 1")
    assert skip is True
    assert "steps aside" in said


def test_runs_when_no_on_time_run_succeeded(tmp_path):
    skip, _, said = run_gate(tmp_path, "echo 0")
    assert skip is False
    assert "does the work" in said


def test_asks_only_about_successful_dispatched_runs_in_the_last_23_hours(tmp_path):
    _, args, _ = run_gate(tmp_path, "echo 0")
    assert "repos/graysontu/pmj-pipeline/actions/workflows/run-pipeline.yml/runs" in args
    # A scheduled run that stepped aside also ends as a success, so scheduled runs must not count.
    assert "event=workflow_dispatch" in args
    assert "status=success" in args
    created = next(a for a in args if a.startswith("created=>="))
    asked = datetime.strptime(created[len("created=>="):], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    age = datetime.now(timezone.utc) - asked
    assert timedelta(hours=22, minutes=58) < age < timedelta(hours=23, minutes=2)


def test_window_stays_under_a_day():
    # At 24 hours or more, yesterday's on-time run could excuse today's backstop on a day the on-time start failed.
    text = SCRIPT.read_text()
    assert "WINDOW_HOURS=${WINDOW_HOURS:-23}" in text


@pytest.mark.parametrize("gh_body", ["exit 1", "echo 'HTTP 403: rate limited' >&2; exit 1", "echo not-a-number", "echo", "echo '{\"message\":\"x\"}'"])
def test_runs_when_github_cannot_be_asked(tmp_path, gh_body):
    skip, _, said = run_gate(tmp_path, gh_body)
    assert skip is False
    assert "to be safe" in said


def test_workflow_wires_the_gate_so_dispatched_runs_never_wait_on_it():
    import yaml
    workflow = yaml.safe_load((SCRIPT.parents[1] / "workflows" / "run-pipeline.yml").read_text())
    jobs = workflow["jobs"]
    assert jobs["gate"]["if"] == "github.event_name == 'schedule'"
    assert jobs["gate"]["continue-on-error"] is True  # a broken gate must not fail the workflow (Deploy Pages needs a success)
    assert jobs["run"]["needs"] == "gate"
    assert jobs["run"]["if"] == "${{ !cancelled() && needs.gate.outputs.skip != 'true' }}"
    assert workflow["permissions"] == {"contents": "write", "actions": "read"}
    assert workflow["concurrency"] == {"group": "run-pipeline", "cancel-in-progress": False}
