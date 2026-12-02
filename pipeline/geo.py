import re
from dataclasses import dataclass

_US_STATES = {
    "AL", "AK", "AZ", "AR", "CA", "CO", "CT", "DE", "FL", "GA",
    "HI", "ID", "IL", "IN", "IA", "KS", "KY", "LA", "ME", "MD",
    "MA", "MI", "MN", "MS", "MO", "MT", "NE", "NV", "NH", "NJ",
    "NM", "NY", "NC", "ND", "OH", "OK", "OR", "PA", "RI", "SC",
    "SD", "TN", "TX", "UT", "VT", "VA", "WA", "WV", "WI", "WY",
    "DC", "GU", "PR", "VI",
}

_US_STATE_NAMES = {
    "Alabama": "AL", "Alaska": "AK", "Arizona": "AZ", "Arkansas": "AR",
    "California": "CA", "Colorado": "CO", "Connecticut": "CT", "Delaware": "DE",
    "Florida": "FL", "Georgia": "GA", "Hawaii": "HI", "Idaho": "ID",
    "Illinois": "IL", "Indiana": "IN", "Iowa": "IA", "Kansas": "KS",
    "Kentucky": "KY", "Louisiana": "LA", "Maine": "ME", "Maryland": "MD",
    "Massachusetts": "MA", "Michigan": "MI", "Minnesota": "MN", "Mississippi": "MS",
    "Missouri": "MO", "Montana": "MT", "Nebraska": "NE", "Nevada": "NV",
    "New Hampshire": "NH", "New Jersey": "NJ", "New Mexico": "NM", "New York": "NY",
    "North Carolina": "NC", "North Dakota": "ND", "Ohio": "OH", "Oklahoma": "OK",
    "Oregon": "OR", "Pennsylvania": "PA", "Rhode Island": "RI", "South Carolina": "SC",
    "South Dakota": "SD", "Tennessee": "TN", "Texas": "TX", "Utah": "UT",
    "Vermont": "VT", "Virginia": "VA", "Washington": "WA", "West Virginia": "WV",
    "Wisconsin": "WI", "Wyoming": "WY", "District Of Columbia": "DC",
    "District of Columbia": "DC", "Puerto Rico": "PR", "Guam": "GU",
}

_COUNTRY_TOKENS = {"UNITED STATES", "UNITED STATES OF AMERICA", "USA", "US"}

# JobBoardly matches city names against a gazetteer of canonical US place names and
# silently drops any city it cannot resolve, keeping only the state. Measured on
# 2026-09-18 against live job pages: "St. Petersburg" and "Saint Paul" are kept,
# while "St Augustine" (no period) and "Mt. Juliet" are dropped - the canonical
# forms are "St. Augustine" and "Mount Juliet". These rewrites are USPS/Census
# conventions, not guesses about which city was meant.
_ABBREVIATIONS = (
    (re.compile(r"^St\.?\s+(?=[A-Z])"), "St. "),
    (re.compile(r"^Mt\.?\s+(?=[A-Z])"), "Mount "),
    (re.compile(r"^Ft\.?\s+(?=[A-Z])"), "Fort "),
)

# Misspellings in employer postings, corrected only where the misspelling is not
# itself a real US place and the correct city exists in the state given. Each entry
# must be verified before being added - this is normalization of a known-bad value,
# never a guess at an unknown one.
#   "Pheonix, AZ" (Hillpointe): no such place; Phoenix, AZ is unambiguous, and
#   JobBoardly drops "Pheonix" entirely, so the page currently shows no city.
_CITY_CORRECTIONS = {
    ("PHEONIX", "AZ"): "Phoenix",
}


def _zip3_to_state(prefix: str) -> str:
    try:
        p = int(prefix)
    except ValueError:
        return ""

    if p == 5:                return "NY"
    if 6 <= p <= 9:           return "PR"
    if 10 <= p <= 27:         return "MA"
    if 28 <= p <= 29:         return "RI"
    if 30 <= p <= 38:         return "NH"
    if 39 <= p <= 49:         return "ME"
    if 50 <= p <= 59:         return "VT"
    if 60 <= p <= 69:         return "CT"
    if 70 <= p <= 89:         return "NJ"
    if 100 <= p <= 149:       return "NY"
    if 150 <= p <= 196:       return "PA"
    if 197 <= p <= 199:       return "DE"
    if 200 <= p <= 205:       return "DC"
    if 206 <= p <= 219:       return "MD"
    if 220 <= p <= 246:       return "VA"
    if 247 <= p <= 268:       return "WV"
    if 270 <= p <= 289:       return "NC"
    if 290 <= p <= 299:       return "SC"
    if 300 <= p <= 319:       return "GA"
    if 320 <= p <= 349:       return "FL"
    if 350 <= p <= 369:       return "AL"
    if 370 <= p <= 385:       return "TN"
    if 386 <= p <= 397:       return "MS"
    if 398 <= p <= 399:       return "GA"
    if 400 <= p <= 427:       return "KY"
    if 430 <= p <= 458:       return "OH"
    if 460 <= p <= 479:       return "IN"
    if 480 <= p <= 499:       return "MI"
    if 500 <= p <= 528:       return "IA"
    if 530 <= p <= 549:       return "WI"
    if 550 <= p <= 567:       return "MN"
    if 570 <= p <= 577:       return "SD"
    if 580 <= p <= 588:       return "ND"
    if 590 <= p <= 599:       return "MT"
    if 600 <= p <= 629:       return "IL"
    if 630 <= p <= 658:       return "MO"
    if 660 <= p <= 679:       return "KS"
    if 680 <= p <= 693:       return "NE"
    if 700 <= p <= 714:       return "LA"
    if 716 <= p <= 729:       return "AR"
    if p == 733:              return "TX"
    if 730 <= p <= 749:       return "OK"
    if 750 <= p <= 799:       return "TX"
    if p == 885:              return "TX"
    if 800 <= p <= 816:       return "CO"
    if 820 <= p <= 831:       return "WY"
    if 832 <= p <= 838:       return "ID"
    if 840 <= p <= 847:       return "UT"
    if 850 <= p <= 865:       return "AZ"
    if 870 <= p <= 884:       return "NM"
    if 889 <= p <= 898:       return "NV"
    if 900 <= p <= 961:       return "CA"
    if 967 <= p <= 968:       return "HI"
    if p == 969:              return "GU"
    if 970 <= p <= 979:       return "OR"
    if 980 <= p <= 994:       return "WA"
    if 995 <= p <= 999:       return "AK"
    return ""


def _extract_city_from_segment(seg: str) -> str:
    """If segment contains dash-separated parts, return the last meaningful one as city."""
    if " - " in seg:
        return seg.split(" - ")[-1].strip().title()
    return seg.strip().title()


def _normalize_city(city: str, state: str) -> str:
    """Canonicalise a city name so JobBoardly's gazetteer can resolve it."""
    city = city.strip().strip(".,;-").strip()
    if not city:
        return ""
    for pattern, replacement in _ABBREVIATIONS:
        city = pattern.sub(replacement, city)
    return _CITY_CORRECTIONS.get((city.upper(), state.upper()), city)


def _match_state(candidate: str) -> str:
    """Return state abbreviation if candidate is a recognizable state token, else ''."""
    upper = candidate.upper().strip()

    if upper in _US_STATES:
        return upper

    # "ST ZIP" or "ST - ZIP" (e.g. "NH 03766", "SC - 29414")
    m = re.match(r"^([A-Z]{2})\s*-?\s*\d{5}", upper)
    if m and m.group(1) in _US_STATES:
        return m.group(1)

    # Full state name
    abbr = _US_STATE_NAMES.get(candidate.strip().title())
    if abbr:
        return abbr

    return ""


@dataclass(frozen=True)
class Location:
    """A resolved job location. `needs_review` marks a posting whose location could
    not be established, so it can be reported rather than silently guessed at."""
    city: str
    state: str
    needs_review: bool = False
    reason: str = ""

    @property
    def resolved(self) -> bool:
        return bool(self.city and self.state)


# A note in parentheses at the end of a location: "Richmond, VA (Henrico/West End)",
# "Charlotte, NC (Hybrid)". The closing parenthesis is optional because some
# employers leave it off.
_TRAILING_NOTE = re.compile(r"\s*\([^()]*\)?\s*$")


def _parse_segment_ignoring_notes(segment: str) -> tuple[str, str]:
    """_parse_segment, retried without trailing parenthetical notes when it fails.

    Weinstein writes "Richmond, VA (Henrico/West End)" and "Concord, NC (Charlotte
    area)", where the note glues onto the state ("VA (Henrico/West End)") and hides
    it. The note is only dropped after the full string fails to parse, and only from
    the end, so a location whose one real place is inside the parentheses is not
    changed by this - it was unresolved before and stays unresolved.
    """
    city, state = _parse_segment(segment)
    stripped = segment
    while not (city and state):
        shorter = _TRAILING_NOTE.sub("", stripped)
        if not shorter or shorter == stripped:
            break
        stripped = shorter
        city, state = _parse_segment(stripped)
    if not (city and state):
        city, state = _parse_place_in_note(segment)
    return city, state


# "Era on Excelsior (Saint Louis Park, Minnesota)": a property name followed by
# its city and state in parentheses, closed.
_PLACE_IN_NOTE = re.compile(r"^(?P<outside>[^()]+?)\s*\((?P<inside>[^()]+)\)\s*$")


def _parse_place_in_note(segment: str) -> tuple[str, str]:
    """The city and state from a closing parenthetical, for a location that names
    a property outside the parentheses and its place inside them.

    Bigos writes every location this way, and Olympus wrote "Olympus Grand
    Crossing (Katy, TX)". Used only as a last resort, and only when the text
    outside the parentheses names no US state (so it is not itself a place with a
    note, as in "Concord, NC (Charlotte area)") and is not a remote role, and the
    text inside is a complete city and state.
    """
    match = _PLACE_IN_NOTE.match(segment.strip())
    if not match:
        return "", ""
    outside = match.group("outside")
    if mentions_us_state(outside) or "remote" in outside.lower():
        return "", ""
    return _parse_segment(match.group("inside"))


def _parse_segment(segment: str) -> tuple[str, str]:
    """Parse one location string into (city, state). Returns ('', '') when no US
    state can be identified - see resolve_location for why that matters."""
    parts = [p.strip() for p in segment.split(",")]

    while parts and parts[-1].upper() in _COUNTRY_TOKENS:
        parts.pop()
    if not parts:
        return "", ""

    if len(parts) >= 2:
        # Walk from the right looking for a state token; city is the part before it.
        for i in range(len(parts) - 1, 0, -1):
            state = _match_state(parts[i])
            if state:
                return _extract_city_from_segment(parts[i - 1]), state

        zip_match = re.match(r"^(\d{5})(?:-\d{4})?$", parts[-1])
        if zip_match:
            state = _zip3_to_state(zip_match.group(1)[:3])
            if state:
                return _extract_city_from_segment(parts[-2]), state
        return "", ""

    seg = parts[0].strip()

    # "City ST" or "City ST 12345"
    m = re.match(r"^(.+?)\s+([A-Z]{2})(?:\s+\d{5})?$", seg)
    if m and m.group(2) in _US_STATES:
        return m.group(1).strip().title(), m.group(2)

    # "State - City"
    if " - " in seg:
        dash_parts = [p.strip() for p in seg.split(" - ")]
        state = _match_state(dash_parts[0])
        if state and len(dash_parts) >= 2:
            return dash_parts[-1].title(), state

    return "", ""


def resolve_location(location: str) -> Location:
    """Resolve an ATS location string into a city and state.

    A location is only trusted when a US state can be identified. Employers
    routinely put a property name ("Trellis House"), a corporate office
    ("Corporate - CloudTen") or their own company name ("Redstone Residential") in
    this field, and an earlier version returned those as the city - which put
    property names into <city> and, because JobBoardly drops cities it cannot
    resolve, produced job pages with no location at all.

    Nothing is inferred from the job description. Descriptions routinely name the
    employer's headquarters ("Headquartered in Provo, Utah" on a Redstone posting
    for a property elsewhere), so mining them would attach the wrong city to real
    jobs. An unresolved location is reported, not guessed.
    """
    if not location or not location.strip():
        return Location("", "", True, "no location provided by the employer")

    raw = location.strip()
    if raw.upper() in _COUNTRY_TOKENS:
        return Location("", "", True, f"only a country was given ({raw!r})")

    # Some employers list several locations for one requisition, separated by
    # semicolons ("Reno, NV; Sparks, NV"). Splitting on commas alone turned that
    # into the city "Nv; Sparks". Take the first segment that resolves.
    segments = [seg.strip() for seg in raw.split(";") if seg.strip()]
    multi = len(segments) > 1

    for segment in segments:
        city, state = _parse_segment_ignoring_notes(segment)
        if city and state:
            city = _normalize_city(city, state)
            if not city:
                continue
            reason = (
                f"first of {len(segments)} locations listed for this requisition"
                if multi else ""
            )
            return Location(city, state, False, reason)

    return Location(
        "", "", True,
        f"no US state could be identified in {raw!r}; "
        "the value looks like a property or company name rather than a place",
    )


_STATE_NAME_RE = re.compile(
    r"\b(?:" + "|".join(sorted((re.escape(n) for n in _US_STATE_NAMES), key=len, reverse=True)) + r")\b",
    re.IGNORECASE,
)


def mentions_us_state(text: str) -> bool:
    """True when `text` names a US state, as a capitalised two-letter code or in full.

    This asks a looser question than resolve_location: whether the value names a
    state at all, not whether a city and state can be parsed from it. A value like
    "Concord, NC (Charlotte area)" names a real place that the parser does not
    handle; callers use this to tell that apart from a bare property name. It is
    deliberately cautious - a property called "Washington Square" counts as naming
    a state.
    """
    if not text:
        return False
    if any(token in _US_STATES for token in re.findall(r"\b[A-Z]{2}\b", text)):
        return True
    return bool(_STATE_NAME_RE.search(text))


# --- non-US guard ---------------------------------------------------------
# The board is US-only, and no non-US job may be published. Two checks enforce it:
# the fetchers drop listings whose ATS-supplied country is explicitly not the US
# (is_foreign_country), and main.py drops any job whose location text names a
# foreign country or Canadian province (names_foreign_country), which is the only
# signal Greenhouse provides. PeakMade's "Kingston, Ontario" was published once,
# before either check existed.

_US_COUNTRY_VALUES = {
    "US", "USA", "U.S.", "U.S.A.", "UNITED STATES", "UNITED STATES OF AMERICA", "AMERICA",
}

# Full names only: two-letter country codes collide with state codes ("CA" is
# California). Georgia is deliberately absent - it is a state here.
_FOREIGN_COUNTRIES = {
    "AFGHANISTAN", "ALBANIA", "ALGERIA", "ANDORRA", "ANGOLA", "ARGENTINA", "ARMENIA", "AUSTRALIA",
    "AUSTRIA", "AZERBAIJAN", "BAHAMAS", "THE BAHAMAS", "BAHRAIN", "BANGLADESH", "BARBADOS", "BELARUS",
    "BELGIUM", "BELIZE", "BENIN", "BERMUDA", "BHUTAN", "BOLIVIA", "BOSNIA AND HERZEGOVINA", "BOTSWANA",
    "BRAZIL", "BRASIL", "BRUNEI", "BULGARIA", "BURKINA FASO", "BURUNDI", "CAMBODIA", "CAMEROON",
    "CANADA", "CAPE VERDE", "CAYMAN ISLANDS", "CHAD", "CHILE", "CHINA", "COLOMBIA", "CONGO",
    "COSTA RICA", "CROATIA", "CUBA", "CYPRUS", "CZECH REPUBLIC", "CZECHIA", "DENMARK", "DJIBOUTI",
    "DOMINICA", "DOMINICAN REPUBLIC", "ECUADOR", "EGYPT", "EL SALVADOR", "ESTONIA", "ESWATINI",
    "ETHIOPIA", "FIJI", "FINLAND", "FRANCE", "GABON", "GAMBIA", "GERMANY", "DEUTSCHLAND", "GHANA",
    "GREECE", "GRENADA", "GUATEMALA", "GUINEA", "GUYANA", "HAITI", "HONDURAS", "HONG KONG", "HUNGARY",
    "ICELAND", "INDIA", "INDONESIA", "IRAN", "IRAQ", "IRELAND", "ISRAEL", "ITALY", "IVORY COAST",
    "JAMAICA", "JAPAN", "JORDAN", "KAZAKHSTAN", "KENYA", "KOREA", "SOUTH KOREA", "KOSOVO", "KUWAIT",
    "KYRGYZSTAN", "LAOS", "LATVIA", "LEBANON", "LESOTHO", "LIBERIA", "LIBYA", "LIECHTENSTEIN",
    "LITHUANIA", "LUXEMBOURG", "MACAU", "MADAGASCAR", "MALAWI", "MALAYSIA", "MALDIVES", "MALI",
    "MALTA", "MAURITANIA", "MAURITIUS", "MEXICO", "MÉXICO", "MOLDOVA", "MONACO", "MONGOLIA",
    "MONTENEGRO", "MOROCCO", "MOZAMBIQUE", "MYANMAR", "NAMIBIA", "NEPAL", "NETHERLANDS",
    "THE NETHERLANDS", "NEW ZEALAND", "NICARAGUA", "NIGER", "NIGERIA", "NORTH MACEDONIA", "NORWAY",
    "OMAN", "PAKISTAN", "PANAMA", "PAPUA NEW GUINEA", "PARAGUAY", "PERU", "PHILIPPINES", "POLAND",
    "PORTUGAL", "QATAR", "ROMANIA", "RUSSIA", "RWANDA", "SAUDI ARABIA", "SENEGAL", "SERBIA",
    "SIERRA LEONE", "SINGAPORE", "SLOVAKIA", "SLOVENIA", "SOMALIA", "SOUTH AFRICA", "SPAIN",
    "ESPAÑA", "SRI LANKA", "SUDAN", "SURINAME", "SWEDEN", "SWITZERLAND", "SYRIA", "TAIWAN",
    "TAJIKISTAN", "TANZANIA", "THAILAND", "TOGO", "TRINIDAD AND TOBAGO", "TUNISIA", "TURKEY",
    "TÜRKIYE", "TURKMENISTAN", "UGANDA", "UKRAINE", "UNITED ARAB EMIRATES", "UAE", "URUGUAY",
    "UZBEKISTAN", "VENEZUELA", "VIETNAM", "VIET NAM", "YEMEN", "ZAMBIA", "ZIMBABWE",
    "UNITED KINGDOM", "UK", "U.K", "GREAT BRITAIN", "BRITAIN", "ENGLAND", "SCOTLAND", "WALES",
    "NORTHERN IRELAND",
    # Canadian provinces and territories, which often stand in for the country.
    "ONTARIO", "QUEBEC", "QUÉBEC", "BRITISH COLUMBIA", "ALBERTA", "MANITOBA", "SASKATCHEWAN",
    "NOVA SCOTIA", "NEW BRUNSWICK", "NEWFOUNDLAND", "NEWFOUNDLAND AND LABRADOR",
    "PRINCE EDWARD ISLAND", "YUKON", "NUNAVUT", "NORTHWEST TERRITORIES",
}
# Province codes are only trusted in the last position ("Kingston, ON"); none of
# them is also a US state code.
_CANADIAN_PROVINCE_CODES = {"AB", "BC", "MB", "NB", "NL", "NS", "NT", "NU", "ON", "PE", "QC", "SK", "YT"}

_LOCATION_TOKEN_SPLIT = re.compile(r"\s*[,|/()\[\]]\s*|\s+[-–—]\s+")


def is_foreign_country(value: str | None) -> bool:
    """True when an ATS-supplied country value is present and is not the US.

    A missing or blank value is not foreign: it says nothing, and the location
    text check in names_foreign_country still applies afterwards."""
    if not value or not str(value).strip():
        return False
    return str(value).strip().upper() not in _US_COUNTRY_VALUES


def listed_outside_us(*countries: str | None) -> bool:
    """True when an ATS gives at least one country for a listing and none of them
    is the US. A listing with no country at all is left to names_foreign_country."""
    given = [c for c in countries if c and str(c).strip()]
    return bool(given) and all(is_foreign_country(c) for c in given)


def names_foreign_country(location: str) -> bool:
    """True when a location string places the job outside the US.

    A requisition listed in several places ("Toronto, ON; Seattle, WA") is kept
    when any of them is in the US, since it can be filled here. Within one place,
    the last part is the country position: "Perth, WA, Australia" is foreign even
    though "WA" reads as Washington, while "Lebanon, PA" and "Mexico, MO" are US
    towns. A place that does not resolve to a US state is foreign if any part of
    it names another country ("Canada - Toronto", "Remote (Canada)"); a bare
    "Lebanon" is treated as foreign too, since it cannot be shown to be in the US.
    """
    if not location or not location.strip():
        return False
    foreign = us = False
    for segment in (s.strip() for s in location.split(";")):
        tokens = [t.strip(" .") for t in _LOCATION_TOKEN_SPLIT.split(segment) if t.strip(" .")]
        if not tokens:
            continue
        upper = [t.upper() for t in tokens]
        if upper[-1] in _FOREIGN_COUNTRIES or tokens[-1] in _CANADIAN_PROVINCE_CODES:
            foreign = True
        elif resolve_location(segment).state:
            us = True
        elif any(t in _FOREIGN_COUNTRIES for t in upper):
            foreign = True
    return foreign and not us


def parse_location(location: str) -> tuple[str, str]:
    """Split a location string into (city, state_abbr), or ('', '') if unresolved.

    Handles 'City, ST', 'City, State', 'City, ST ZIP', 'City, State, Country',
    'Property Name, City, State, Country', 'State - City', 'City ST',
    'Property - Street - City, ST - ZIP', and semicolon-separated multi-location
    strings. Kept as a thin wrapper so callers that only need the pair are
    unaffected; use resolve_location when the review flag matters.
    """
    result = resolve_location(location)
    return result.city, result.state


_TITLE_SEPARATOR = re.compile(r"\s+[-\u2013\u2014|~@]\s+")


def location_from_title(title: str) -> tuple[str, str]:
    """City and state from a job title that ends with them, or ('', '').

    "Maintenance Technician - Dallas, TX" and "Leasing Consultant (Tempe, AZ)" both
    state where the job is. This is used only when the location field itself could
    not be resolved (a property name, a corporate office). It reads a place the
    employer wrote for this posting; it does not infer one. The description is
    still never mined - see resolve_location for why.
    """
    if not title or "," not in title:
        return "", ""
    text = title.strip()
    paren = re.search(r"\(([^()]*,[^()]*)\)\s*$", text)
    tail = paren.group(1) if paren else _TITLE_SEPARATOR.split(text)[-1]
    if tail == text or "," not in tail:
        return "", ""
    city, state = _parse_segment(tail.strip())
    if not city or not state:
        return "", ""
    city = _normalize_city(city, state)
    return (city, state) if city else ("", "")
