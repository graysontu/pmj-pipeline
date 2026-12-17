#!/usr/bin/env bash
# Decides whether a SCHEDULED "Run Pipeline" run does the work or steps aside.
# Writes skip=true|false to $GITHUB_OUTPUT. Run by the "gate" job in
# run-pipeline.yml, and kept in a script so it can be run locally:
#
#   GITHUB_OUTPUT=/tmp/out REPO=graysontu/pmj-pipeline bash .github/scripts/schedule-gate.sh
#
# Why: GitHub starts the 16:00 UTC schedule hours late (see CLAUDE.md, "GitHub
# Actions / Automation"). The site (pmj-site's Worker) therefore starts this
# workflow on time through workflow_dispatch, and the schedule stays only as a
# backstop for a day when that did not happen. A late scheduled run that found
# the day's work already done would otherwise publish a second batch of
# MAX_JOBS_PER_RUN jobs and add a second closure strike within hours.
#
# Only a run started by workflow_dispatch counts as "already done". A scheduled
# run that stepped aside also finishes as a success, so counting scheduled runs
# would let one skipped run excuse the next and the pipeline could stop for good.
#
# Anything unexpected (GitHub not answering, a strange reply) means run: one
# extra run is harmless, a missed day is not.
set -uo pipefail

WINDOW_HOURS=${WINDOW_HOURS:-23}  # under 24 so the backstop always runs on a day the on-time start failed

skip=false
since=$(date -u -d "-$WINDOW_HOURS hours" +%Y-%m-%dT%H:%M:%SZ) || since=""
if [ -n "$since" ] && count=$(gh api -X GET "repos/$REPO/actions/workflows/run-pipeline.yml/runs" \
    -f event=workflow_dispatch -f status=success -f created=">=$since" --jq '.total_count') \
    && [[ "$count" =~ ^[0-9]+$ ]]; then
  if [ "$count" -gt 0 ]; then
    skip=true
    echo "A run started on time (workflow_dispatch) already succeeded since $since. This late scheduled run steps aside."
  else
    echo "No on-time run has succeeded since $since. This scheduled run does the work."
  fi
else
  echo "Could not find out whether an on-time run succeeded. Running, to be safe."
fi

echo "skip=$skip" >> "$GITHUB_OUTPUT"
