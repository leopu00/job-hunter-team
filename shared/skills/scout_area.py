#!/usr/bin/env python3
"""scout_area.py — is a position PROVABLY outside the area the profile accepts?

Measured on a real burst (11/11): 19 of the 30 positions the Scouts handed over and the Analistas excluded were onsite or
hybrid in another country («Stockholm, Sweden», «Zürich, CH», «United Kingdom») for a candidate based in Bologna who asked for
remote or hybrid and did not say she would relocate. Each of them cost a Scout search, an INSERT and an analysis.

A position is OUTSIDE when ALL of these hold; any doubt is «ok», because a city name proves nothing about distance:
  * its work is onsite or hybrid (`remote_type`), and its location does not say «remote»;
  * the location NAMES a country (a country name, in its own language or in the seven of the product, or a country code such as `CH`);
  * that country is not one of the profile's home countries: the country of the residence and the ones WRITTEN in the profile's
    own places («Bologna, Italy»; a lowercase code such as «it» only when another field confirms it);
  * the profile has no commute radius, or the country does not border a home country (BORDERS): with a radius, an office across
    a border may be minutes away and the Scorer marks it, so it is not refused here. Stockholm from Lisbon is (JHT-T351 F-02).
    The language never says where a person lives (Italian is spoken in Ticino, German in Austria and Switzerland): a profile
    whose places name no country has no border at all, in the plan or at the INSERT;
  * the profile does not say it is willing to relocate (`preferences.relocation`: true or a text that is not a no).
No place is geocoded and nothing goes out on the network. A profile that cannot be read, or says nothing about where the person
lives (no place naming a country), gives «ok».

    python3 scout_area.py check --location "Stockholm, Sweden" --remote-type onsite [--profile FILE]

Output: one JSON line: {"verdict": "ok"|"outside", "reason": ...}. Exit 0 ok, 4 outside, 2 usage.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import unicodedata
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

OUTSIDE_EXIT = 4
NOT_MOBILE = {"", "no", "none", "never", "false", "0", "n/a", "na", "non", "nessuno", "no relocation", "not willing", "unknown"}


# The countries of the table a person may cross into on the way to work: a land border, or the bridge between Denmark and Sweden.
BORDERS = {
    "it": "fr ch at si", "se": "no fi dk", "dk": "de se", "no": "se fi", "fi": "se no", "nl": "be de", "be": "nl de lu fr",
    "de": "dk nl be lu fr ch at cz pl", "at": "de cz sk hu si it ch", "ch": "de fr it at", "fr": "be lu de ch it es", "es": "pt fr",
    "pt": "es", "ie": "gb", "gb": "ie", "mt": "", "pl": "de cz sk ua lt", "cz": "de pl sk at", "hu": "at sk ua ro hr si",
    "ro": "hu bg ua", "gr": "bg tr", "lu": "be de fr", "us": "ca mx", "ca": "us", "mx": "us", "au": "", "in": "cn", "cn": "in",
    "sg": "", "ae": "", "br": "", "jp": "", "il": "", "tr": "gr bg", "ua": "pl sk hu ro", "bg": "ro gr tr", "hr": "si hu",
    "sk": "cz pl hu at ua", "si": "it at hu hr", "ee": "lv", "lv": "ee lt", "lt": "lv pl", "is": "",
}
# Names that are a country only with their accent: without it «Zona Franca» (Barcelona) would be in France and «Dania Beach»
# (Florida) in Denmark, and the names of the table are compared without accents.
ACCENTED_NAMES = {"frança": "fr", "dánia": "dk"}


def _table() -> dict:
    return json.loads((HERE / "scout_coverage_table.json").read_text(encoding="utf-8"))


def _plain(text: str) -> str:
    text = "".join(c for c in unicodedata.normalize("NFKD", str(text).casefold()) if not unicodedata.combining(c))
    return " ".join(re.findall(r"[a-z0-9.]+", text))


# The two letters an Italian place carries after its name («Bra (CN)», «Asti, AT»): a PROVINCE, not a country, even where the
# same two letters are a country code (AT Austria, CN China, CH Switzerland, FR France, PT Portugal, RO Romania…).
ITALIAN_PROVINCES = frozenset(
    "AG AL AN AO AP AQ AR AT AV BA BG BI BL BN BO BR BS BT BZ CA CB CE CH CL CN CO CR CS CT CZ EN FC FE FG FI FM FR GE GO GR "
    "IM IS KR LC LE LI LO LT LU MB MC ME MI MN MO MS MT NA NO NU OR PA PC PD PE PG PI PN PO PR PT PU PV PZ RA RC RE RG RI RM "
    "RN RO SA SI SO SP SR SS SU SV TA TE TN TO TP TR TS TV UD VA VB VC VE VI VR VT VV".split())
ITALIAN_REGIONS = frozenset(
    "piemonte piedmont valle d aosta aosta lombardia lombardy trentino alto adige veneto friuli venezia giulia liguria emilia "
    "romagna toscana tuscany umbria marche lazio abruzzo molise campania puglia apulia basilicata calabria sicilia sicily "
    "sardegna sardinia".split())


def _says_italy(parts, names) -> bool:
    """True when the location says it is in Italy: the country (a name or `IT`) or one of its regions."""
    for part in parts:
        raw = part.strip()
        plain = _plain(raw)
        if not plain:
            continue
        if plain in ITALIAN_REGIONS or any(word in ITALIAN_REGIONS for word in plain.split()):
            return True
        if names.get(plain) == "it" and (len(plain) > 2 or raw.isupper()):
            return True
    return False


def country_of(location, table: dict | None = None):
    """The country code a location string NAMES (a name or a code in one of its comma, slash or bracket parts), or None.

    The two letters of an Italian province after a place are not a country: between brackets («Bra (CN)», the way a place is
    written in Italy) a province code is always a province, and after a comma («Torino, TO, Italia») when the location says it
    is in Italy (the country or a region). «Zürich, CH» and «Wien, AT» stay countries."""
    if not isinstance(location, str) or not location.strip():
        return None
    table = table or _table()
    names = {}
    for code, listed in table["country_names"].items():
        names[code] = code
        for name in listed:
            names[_plain(name)] = code
    codes = set(table["country_names"])
    found = []
    # «Royaume-Uni», «Pays-Bas»: one name, where a hyphen otherwise parts two
    location = re.sub(r"\w+(?:-\w+)+", lambda m: m.group(0).replace("-", " ") if _plain(m.group(0)) in names else m.group(0), location)
    parts = re.split(r"[,;/|()\-–]+", location)
    italian = _says_italy(parts, names)
    bracketed = {code.upper() for code in re.findall(r"\(\s*([A-Za-z]{2})\s*\)", location)} & ITALIAN_PROVINCES
    for part in parts:
        raw = part.strip()
        if not raw:
            continue
        if len(raw) == 2 and raw.isupper() and raw in ITALIAN_PROVINCES and (italian or raw in bracketed):
            continue
        plain = _plain(raw)
        accented = ACCENTED_NAMES.get(unicodedata.normalize("NFC", raw).casefold())
        if accented:
            found.append(accented)
        elif plain in names and (plain not in codes or raw.isupper() or len(plain) > 2):
            found.append(names[plain])
        elif len(raw) == 2 and raw.isupper() and raw.lower() in codes:
            found.append(raw.lower())
        else:
            for word in plain.split():
                if word in names and len(word) > 3:
                    found.append(names[word])
    return found[-1] if found else None


def country_of_entry(entry, table: dict | None = None, confirmed=frozenset()):
    """The country an ENTRY of a list of places names (`location_preferences`, the card of the area): like `country_of`, and
    an entry that is only a code in lowercase («pt») names that country only when another field CONFIRMS it (`confirmed`: the
    countries the residence or another place names in full or in capitals). Two lowercase letters can be a region («ca» is
    California too): alone they prove nothing (JHT-T351 F-02)."""
    if isinstance(entry, str):
        raw = entry.strip()
        if len(raw) == 2 and raw.isalpha() and raw.islower():
            return raw if raw in set(confirmed or ()) else None
    return country_of(entry, table)


def confirmed_countries(places, residence_place=None, table: dict | None = None) -> frozenset:
    """The countries the profile names for sure: the residence's, and the ones its places name in full or in capitals."""
    table = table or _table()
    named = [country_of(place, table) for place in list(places or ()) + [residence_place]]
    return frozenset(c for c in named if c)


def _residence(path) -> tuple:
    """(place, has a commute radius) from the profile file; (None, False) when it cannot be read."""
    try:
        import yaml
        import score_place_pay
        raw = yaml.safe_load(Path(path).read_text(encoding="utf-8")) if Path(path).stat().st_size <= 64 * 1024 else None
        if not isinstance(raw, dict):
            return None, False
        residence = raw.get("residence")
        place = residence.get("place") if isinstance(residence, dict) and isinstance(residence.get("place"), str) else None
        return place, score_place_pay.residence_of(raw)[3] is not None
    except Exception:  # noqa: BLE001
        return None, False


def _names_table(table: dict | None = None):
    table = table or _table()
    names = {}
    for code, listed in table["country_names"].items():
        names[code] = code
        for name in listed:
            names[_plain(name)] = code
    return names, set(table["country_names"]), table


# Top-level domains whose country is not the two letters of the domain.
_TLD_COUNTRY = {"uk": "gb"}
_HOSTS_WITHOUT_COUNTRY = ("linkedin.", "indeed.", "glassdoor.", "greenhouse.", "lever.", "ashbyhq.", "workable.", "smartrecruiters.")


def _country_of_source(source, url, codes) -> str | None:
    """The country a portal speaks for: a country code at the end of its slug or of its host («talent-com-it», «randstad.it»,
    «it.talent.com», «jobs.ch»), or the top-level domain of the URL. None for a portal of the world («linkedin»)."""
    candidates = []
    slug = str(source or "").strip().lower()
    if slug:
        parts = [part for part in re.split(r"[^a-z0-9]+", slug) if part]
        if parts:
            candidates += [parts[-1], parts[0]] if len(parts) > 1 else []
    host = ""
    if isinstance(url, str):
        match = re.match(r"https?://([^/\s?#]+)", url.strip(), re.I)
        host = match.group(1).lower() if match else ""
    if host:
        labels = host.split(".")
        world = any(("." + label + ".") in ("." + host + ".") and (label + ".") in _HOSTS_WITHOUT_COUNTRY for label in labels)
        if len(labels) > 2:
            candidates.append(labels[0])           # «it.talent.com», «ch.indeed.com»: the country is the first label
        if not world:
            candidates.append(labels[-1])          # «randstad.it», «jobs.ch»: the top-level domain
    for cand in candidates:
        cand = _TLD_COUNTRY.get(cand, cand)
        if len(cand) == 2 and cand in codes:
            return cand
    return None


def derive_country(location, source=None, url=None, table: dict | None = None) -> str | None:
    """The country code of a position, from what the Scout wrote and nothing else: the country its location names; an Italian
    place written the Italian way («Bra (CN), Piemonte»); the country its portal speaks for. None when none of them says it
    (a place with no country on a portal of the world): the Analista's own reading fills it. Never raises."""
    try:
        names, codes, table = _names_table(table)
        found = country_of(location, table)
        if found:
            return found
        if isinstance(location, str) and location.strip():
            parts = re.split(r"[,;/|()\-–]+", location)
            if _says_italy(parts, names) or any(
                    len(part.strip()) == 2 and part.strip().isupper() and part.strip() in ITALIAN_PROVINCES
                    for part in re.findall(r"\(\s*([A-Za-z]{2})\s*\)", location)):
                return "it"
        return _country_of_source(source, url, codes)
    except Exception:  # noqa: BLE001
        return None


def country_name(code) -> str:
    """The English name a country code stands for in the table («it» -> «Italy»), or the code."""
    try:
        listed = _table()["country_names"].get(str(code).lower()) or []
        return str(listed[0]).title() if listed else str(code).upper()
    except Exception:  # noqa: BLE001
        return str(code).upper()


def relocation_allowed(value) -> bool:
    """`preferences.relocation`: True, or a text that is not a no. Unset (None) is NOT willing: it is never assumed."""
    if value is True:
        return True
    if isinstance(value, str):
        return _plain(value) not in NOT_MOBILE and not _plain(value).startswith("no ")
    return False


def _profile_path(profile=None) -> Path:
    return Path(profile) if profile else Path(os.environ.get("JHT_HOME") or "/jht_home") / "profile" / "candidate_profile.yml"


def read_area(profile=None, table: dict | None = None) -> dict | None:
    """{"home": [codes], "relocation": bool, "work_mode": str} from the profile, or None when it cannot be read or says nothing about
    where the person lives (then nothing can be proven)."""
    table = table or _table()
    try:
        import scout_search_scope as scope_mod
        path = _profile_path(profile)
        scope = scope_mod.read_scope(path)
    except Exception:  # noqa: BLE001 — no profile, no yaml, a broken file: no answer, never a guess
        return None
    # the residence is home too; an entry that is only a lowercase code counts when another field confirms it (JHT-T351 F-02)
    residence, radius = _residence(path)
    confirmed = confirmed_countries(scope.places, residence, table)
    home = sorted({c for c in (country_of_entry(place, table, confirmed) for place in scope.places) if c}
                  | ({country_of(residence, table)} - {None}))
    if not home:
        return None
    return {"home": home, "relocation": relocation_allowed(scope.relocation), "work_mode": scope.work_mode, "radius": radius}


# Cities that are NOT Italian, for the country codes that are also an Italian province: «Zürich, CH» is Switzerland, «Bra, CN» is
# Cuneo. For a profile that lives in Italy a bare code after a place is a province unless the place is one of these.
_FOREIGN_CITIES = {
    "at": "wien vienna graz salzburg linz innsbruck klagenfurt villach",
    "ch": "zurich zuerich basel bern berne geneva geneve genf lausanne lugano luzern lucerne winterthur zug st gallen sion fribourg "
          "neuchatel bellinzona locarno chiasso",
    "cn": "beijing peking shanghai shenzhen guangzhou hong kong chengdu hangzhou wuhan tianjin nanjing",
    "fr": "paris lyon marseille toulouse nice nantes strasbourg bordeaux lille montpellier rennes grenoble",
    "pt": "lisboa lisbon porto braga coimbra faro",
    "ro": "bucuresti bucharest cluj napoca timisoara iasi brasov",
    "br": "sao paulo rio de janeiro brasilia salvador curitiba",
    "ge": "tbilisi batumi",
    "li": "vaduz schaan",
    "mc": "monte carlo monaco",
    "no": "oslo bergen trondheim stavanger",
    "ca": "toronto vancouver montreal ottawa calgary edmonton",
    "lu": "luxembourg luxemburg",
    "lt": "vilnius kaunas",
    "cz": "praha prague brno ostrava",
    "to": "nuku alofa",
}


def _only_a_province_code(location, country, table) -> bool:
    """True when `country` comes ONLY from a bare two-letter code that is an Italian province («Bra, CN»), and no place in the
    location is a known city of that country."""
    code = str(country or "").upper()
    if code not in ITALIAN_PROVINCES or not isinstance(location, str):
        return False
    parts = [part.strip() for part in re.split(r"[,;/|()\-–]+", location) if part.strip()]
    if code not in parts:
        return False
    rest = [part for part in parts if part != code]
    if country_of(", ".join(rest), table) is not None:
        return False
    foreign = _plain(_FOREIGN_CITIES.get(country, ""))
    plain_rest = [_plain(part) for part in rest]
    return not any(city and f" {city} " in f" {foreign} " for city in plain_rest)


def _may_border(country, homes) -> bool:
    """True when the country borders one of the home countries; a home country BORDERS does not have is a doubt, so True."""
    return any(home not in BORDERS or country in BORDERS[home].split() for home in homes)


def verdict(location, remote_type, area: dict | None, table: dict | None = None) -> dict:
    if not area:
        return {"verdict": "ok", "reason": "no profile area to compare with"}
    if area["relocation"]:
        return {"verdict": "ok", "reason": "the profile is willing to relocate"}
    if remote_type not in ("onsite", "hybrid"):
        return {"verdict": "ok", "reason": "not an onsite or hybrid position"}
    if isinstance(location, str) and re.search(r"\bremot[eo]\b|\bfull[- ]remote\b|\bsmart ?working\b", location, re.I):
        return {"verdict": "ok", "reason": "the location says remote"}
    country = country_of(location, table)
    if country is None:
        return {"verdict": "ok", "reason": "the location names no country"}
    if country in area["home"]:
        return {"verdict": "ok", "reason": "the country is the profile's"}
    if area.get("radius") and _may_border(country, area["home"]):
        # A neighbour is not «beyond the radius»: a town across the border can be minutes away, and the location has no
        # coordinates here. The Scorer marks the office abroad; the position is not refused for this (JHT-T351 F-02).
        return {"verdict": "ok", "reason": "%s in %s: the profile has a commute radius and the distance is not known here" % (
            remote_type, country.upper())}
    if "it" in area["home"] and _only_a_province_code(location, country, table):
        # «Bra, CN» for a profile in Italy: two letters that are an Italian province, after a place that is not a known city of the
        # other country. «Zürich, CH» stays Switzerland. A doubt is «ok».
        return {"verdict": "ok", "reason": "%s is an Italian province: the place is not a known city of that country" % country.upper()}
    return {"verdict": "outside", "country": country, "home": area["home"],
            "reason": "%s in %s: the profile lives in %s, wants remote or hybrid and says nothing about relocating" % (
                remote_type, country.upper(), "/".join(h.upper() for h in area["home"]))}


def check_position(location, remote_type, profile=None) -> dict:
    """The verdict for one position against the profile. Never raises: a doubt is «ok»."""
    try:
        table = _table()
        return verdict(location, remote_type, read_area(profile, table), table)
    except Exception as exc:  # noqa: BLE001
        return {"verdict": "ok", "reason": "could not compare (%s)" % type(exc).__name__}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="scout_area", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("--location", required=True)
    c.add_argument("--remote-type", choices=["full_remote", "hybrid", "onsite"], default=None)
    c.add_argument("--profile", default=None)
    args = ap.parse_args(argv)
    result = check_position(args.location, args.remote_type, args.profile)
    print(json.dumps(result, sort_keys=True, ensure_ascii=False))
    return OUTSIDE_EXIT if result["verdict"] == "outside" else 0


if __name__ == "__main__":
    sys.exit(main())
