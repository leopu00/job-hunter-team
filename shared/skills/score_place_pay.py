#!/usr/bin/env python3
"""score_place_pay.py — the distance from the person's home and the pay the offer does not declare, applied by the CODE to a score.

An onsite job in a country far from where the person lives could reach the top of the ranking, and offers with no pay were
scored as if the pay did not matter to a person who had set a target. The Scorer measured them as usual; nothing in the
score said where the person lives or that the pay was missing. Like the exclusions the person accepted (profile_exclusions.py), the
penalty is the code's, from the structured columns of the position and two facts of the profile, so it is the same every time:

  DISTANCE   the work is onsite or hybrid, and the office is farther from `residence` than the radius, by the coordinates of
             both (great-circle km). Only a distance measured takes these points off.                         -DISTANCE_POINTS
  SALARY     the person declared a pay target (`preferences.salary_annual_eur`) and the offer declares no pay
             (`salary_declared_min` and `salary_declared_max` both empty: an estimate is not the offer's).    -SALARY_POINTS

  COUNTRY    the profile has a residence and a radius, no distance can be measured, and the office is in another country: more
             than an office at home, less than one measured beyond the radius (a town across a border can be minutes away).
             Not for a country the person named and would move to.                                                   -FOREIGN_POINTS
  PLACE      the same, with the office in the country of the residence, or a country that is not known. «PLACE not verified».
                                                                                                                    -UNVERIFIED_POINTS
  SIZE       the person works on site or hybrid «only in big cities» (`preferences.only_big_cities`), and the city of the office is
             not in the declared list of its country (shared/data/big-cities.json): «SIZE not verified». The list is of big
             cities, so a city missing from it is never called small. A list that cannot be read, a country the list does not
             cover, or an office with no city or no country: nothing is taken off, and the line says why. -SIZE_UNVERIFIED_POINTS

A fact the code does not know never takes points off as if it knew it (JHT-T351 F-02), and a line says «DISTANCE» only of a
distance that was measured: nothing writes the coordinates of the residence yet, so COUNTRY and PLACE are the usual ones. The country of the residence is the one
its place names: the countries the person searches in are not where they live. The radius comes from the person's own words
(`commute_said`) only when they are read with certainty: one number in digits with its unit, one way to travel, no negation
(KM_PER_MINUTE, a declared speed for each way). Words that are not certain give no radius, and the onboarding asks again. When
the words and `commute_max_km` disagree, neither counts: the person is asked. Words with no duration leave `commute_max_km`.

Nothing is invented: with no residence or no radius in the profile there is no distance penalty, and the score says so in one line
(«PLACE not checked: …»). A remote position is never penalized for distance or size of place.
The lines go at the top of the breakdown, fixed phrases and figures only, like the EXCLUSION line.
"""
from __future__ import annotations

import json
import math
import os
import re
import unicodedata
from pathlib import Path

DISTANCE_POINTS = 25   # the whole weight of remote_fit: an office the person cannot reach is no fit of place at all
SALARY_POINTS = 10
FOREIGN_POINTS = 20     # an office in another country, whose distance nobody measured: under DISTANCE_POINTS, over the one at home
UNVERIFIED_POINTS = 10  # under DISTANCE_POINTS: an office maybe within reach, whose distance nobody checked
SIZE_UNVERIFIED_POINTS = 5   # a city missing from a list of big cities is not proven small: less than a checked fact
# Declared speeds, km per minute of the way, door to door: by car about 48 km/h, public transport 30, bike 15, on foot 5.
KM_PER_MINUTE = {"car": 0.8, "transit": 0.5, "bike": 0.25, "foot": 0.08}
# Words and km of the radius agree when they differ by at most this share of the larger, or by AGREE_KM.
AGREE_SHARE, AGREE_KM = 0.25, 2.0
BIG_CITIES = Path(__file__).resolve().parent.parent / "data" / "big-cities.json"
_NUMBER_UNIT_RE = re.compile(r"(\d+(?:[.,]\d+)?)\s*(minuti|minuto|minutes?|minuten|minutos?|perc|mins?|min|ore|ora|hours?|hrs?|"
                             r"stunden?|std|horas?|heures?|óra|h|['′])(?![\w])")
_HOUR_UNITS = {"ore", "ora", "hour", "hours", "hr", "hrs", "stunde", "stunden", "std", "hora", "horas", "heure", "heures", "óra", "h"}
# An hour with its minutes behind it («1h30», «1h30min», «1 h 30»), or a time written with a colon («1:30 ore»): the single number
# with its unit that _NUMBER_UNIT_RE finds there is only a piece of the duration, so it is never read for sure.
_HOUR_AND_MINUTES_RE = re.compile(r"\d\s*:\s*\d|\d\s*(?:ore|ora|hours?|hrs?|stunden?|std|horas?|heures?|óra|h)\.?"
                                  r"(?:\d|\s+(?:(?:e|and|und|et|y|és)\s+)?\d{2}(?!\d))")
# Any word of time in the seven languages: a duration said in words («un'ora», «mezz'ora», «1 ora e mezza») is not read for sure.
_TIME_WORD_RE = re.compile(r"\b(minut\w*|min|mins|perc\w*|or[ae]|hours?|hrs?|stunden?|std|horas?|heures?|óra\w*|mezz\w*|half|halb\w*|"
                           r"media|demi\w*|meia|fél|quarter|quarto|viertel|cuarto|quart|quarto)\b")
_NEGATION_RE = re.compile(r"\b(non|not|no|nicht|kein\w*|ohne|ne|pas|sans|sin|sem|não|nao|nem|nincs|senza|without|never|mai)\b")
# How the person said they travel, in the seven languages, as whole words: «Belgrad» is no bike.
_WAYS = (
    ("car", re.compile(r"\b(auto|in auto|macchina|car|driv\w*|wagen|pkw|coche|carro|voiture|autó\w*)\b")),
    ("foot", re.compile(r"\b(a piedi|on foot|walk\w*|zu fu(ß|ss)|a pie|à pied|a pé|gyalog\w*)\b|à pied")),
    ("bike", re.compile(r"\b(bici\w*|bike|bicycle|cycl\w*|fahrrad|rad|bicicleta|vélo|velo|bicikli\w*)\b")),
    ("transit", re.compile(r"\b(treno|metro|bus|autobus|tram|mezzi|trasport\w* pubblic\w*|train|public transport|transit|bahn|"
                           r"öffentlich\w*|öpnv|transporte público|tren|transports? en commun|transportes? públicos?|comboio|"
                           r"tömegközlekedés\w*|vonat\w*|busz\w*|villamos\w*)\b")),
)
EARTH_KM = 6371.0
MAX_PROFILE_BYTES = 64 * 1024
# The seven languages of the product. Read in this order: hybrid first (some days at the place: the distance counts), then remote, then on site. «Home office»
# (German «Homeoffice») is remote, and «office» alone counts only as a whole word that no «home» comes before.
HYBRID_RE = re.compile(r"hybrid|ibrido|hibrid|híbrido")
REMOTE_RE = re.compile(r"remote|remoto|telelavoro|lavoro da casa|home[\s-]*office|smart[\s-]*working|telework|work from home|"
                       r"fernarbeit|mobiles? arbeiten|télétravail|teletravail|à distance|distanciel|teletrabajo|trabajo desde casa|"
                       r"teletrabalho|trabalho a partir de casa|távmunka|otthoni munka")
ONSITE_RE = re.compile(r"onsite|on-site|on site|in sede|presenza|\boffice\b")


def _number(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        return None
    return float(value)


def read_profile(path=None) -> dict:
    """The profile as a dict; {} when it cannot be read (no penalty is ever made from a guess)."""
    try:
        import yaml
        target = Path(path) if path else Path(os.environ.get("JHT_HOME") or "/jht_home") / "profile" / "candidate_profile.yml"
        if target.is_symlink() or not target.is_file() or target.stat().st_size > MAX_PROFILE_BYTES:
            return {}
        data = yaml.safe_load(target.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:  # noqa: BLE001
        return {}


UNCERTAIN = "uncertain"


def radius_from_words(said):
    """(km, way, minutes) when the person's words hold a duration read WITH CERTAINTY («20 min in auto» → (16.0, "car", 20.0));
    UNCERTAIN when they speak of time but not certainly (a negation, two ways or none, «un'ora», «1 ora e mezza», «1h30», «1:30 ore»,
    two durations); None when they say no time at all (a distance in km, or nothing)."""
    if not isinstance(said, str) or not said.strip():
        return None
    text = said.lower()
    found = _NUMBER_UNIT_RE.findall(text)
    rest = _NUMBER_UNIT_RE.sub(" ", text)
    if _HOUR_AND_MINUTES_RE.search(text):
        return UNCERTAIN
    if not found and not _TIME_WORD_RE.search(text):
        return None
    ways = [name for name, pattern in _WAYS if pattern.search(text)]
    if len(found) != 1 or _TIME_WORD_RE.search(rest) or _NEGATION_RE.search(text) or len(ways) != 1:
        return UNCERTAIN
    number, unit = found[0]
    minutes = float(number.replace(",", ".")) * (60 if unit in _HOUR_UNITS else 1)
    if minutes <= 0:
        return UNCERTAIN
    return round(minutes * KM_PER_MINUTE[ways[0]], 1), ways[0], minutes


def commute_radius(profile: dict):
    """(km or None, state): state is "words" (the person's words, read for sure, and no km that disagrees), "km"
    (`commute_max_km`, no duration in the words), "none" (nothing), "uncertain" (words not read for sure) or "conflict"
    (the words and the km disagree). Only "words" and "km" give a radius; the others are asked to the person again."""
    profile = profile if isinstance(profile, dict) else {}
    km = _number(profile.get("commute_max_km"))
    km = km if km is not None and km > 0 else None
    said = radius_from_words(profile.get("commute_said"))
    if said == UNCERTAIN:
        return None, "uncertain"
    if said:
        if km is not None and abs(said[0] - km) > max(AGREE_KM, AGREE_SHARE * max(said[0], km)):
            return None, "conflict"
        return said[0], "words"
    return (km, "km") if km is not None else (None, "none")


def residence_of(profile: dict):
    """(place, lat, lon, radius_km) from the profile; each None when it is not there (see `commute_radius` for the radius)."""
    residence = profile.get("residence")
    place = lat = lon = None
    if isinstance(residence, dict):
        place = residence.get("place") if isinstance(residence.get("place"), str) and residence.get("place").strip() else None
        lat, lon = _number(residence.get("lat")), _number(residence.get("lon"))
        if lat is None or lon is None or not (-90 <= lat <= 90 and -180 <= lon <= 180):
            lat = lon = None
    return place, lat, lon, commute_radius(profile)[0]


def _radius_said(profile: dict) -> str:
    """« (20 min by car, 0.8 km a minute)» when the radius came from the person's words, else ""."""
    said = radius_from_words(profile.get("commute_said"))
    if not said or said == UNCERTAIN or commute_radius(profile)[1] != "words":
        return ""
    way = {"car": "by car", "transit": "by public transport", "bike": "by bike", "foot": "on foot"}[said[1]]
    return f" ({said[2]:g} min {way}, {KM_PER_MINUTE[said[1]]:g} km a minute)"


def pay_matters(profile: dict) -> bool:
    prefs = profile.get("preferences")
    value = prefs.get("salary_annual_eur") if isinstance(prefs, dict) else None
    if isinstance(value, bool) or value is None:
        return False
    return bool(str(value).strip())


def km_between(lat1, lon1, lat2, lon2) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * EARTH_KM * math.asin(min(1.0, math.sqrt(a)))


def _onsite(row) -> bool:
    text = " ".join(str(row.get(k) or "") for k in ("work_mode", "remote_type")).lower()
    if not text.strip():
        return False
    if HYBRID_RE.search(text):
        return True
    if REMOTE_RE.search(text):
        return False
    return True  # on site, or a mode that says neither: the distance counts


def _country_of(place):
    try:
        import scout_area
        return scout_area.country_of(place)
    except Exception:  # noqa: BLE001
        return None


def home_country(profile: dict, place=None):
    """The country of the residence: the one its place names. The countries the person searches in are not where they live, so
    a place that names no country gives None (JHT-T351 F-02)."""
    return _country_of(place) if place else None


def _fold(text) -> str:
    text = unicodedata.normalize("NFKD", str(text or "")).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


_BIG = None


def big_cities():
    """{country code: {folded name}} from the declared list, or None when it cannot be read. A failed read is not kept: the
    next call reads the file again."""
    global _BIG
    if _BIG is None:
        try:
            raw = json.loads(BIG_CITIES.read_text(encoding="utf-8"))["cities"]
            table = {str(code).lower(): {_fold(name) for name in names} for code, names in raw.items()}
            if not table or not all(isinstance(names, set) and names for names in table.values()):
                return None
            _BIG = table
        except Exception:  # noqa: BLE001
            return None
    return _BIG


def big_city(city, country=None):
    """("big", "") when the city is in the list of its country; ("not_listed", "") when the country is in the list and the
    city is not; ("unchecked", why) when nothing can be said: no list, no city, no country, or a country the list does not
    cover (a name is never compared with the cities of other countries)."""
    table = big_cities()
    name, code = _fold(city), str(country or "").strip().lower()
    if table is None:
        return "unchecked", "the list of big cities cannot be read"
    if not name:
        return "unchecked", "the city of the office is not known"
    if not code:
        return "unchecked", "the country of the office is not known"
    if code not in table:
        return "unchecked", f"the list of big cities has no cities of {code.upper()}"
    return ("big", "") if name in table[code] else ("not_listed", "")


def only_big_cities(profile: dict) -> bool:
    prefs = profile.get("preferences")
    return isinstance(prefs, dict) and prefs.get("only_big_cities") is True


def _is_country(code) -> bool:
    """A code of the table of the countries: «eu», «ww», «remote» are no country to be abroad in."""
    try:
        import scout_area
        return code in scout_area.BORDERS
    except Exception:  # noqa: BLE001
        return False


def _would_move_to(profile: dict, country) -> bool:
    """The person would move, and one of their places names that country: an office there is not «abroad» for them."""
    prefs = profile.get("preferences")
    places = profile.get("location_preferences")
    try:
        import scout_area
        if not scout_area.relocation_allowed(prefs.get("relocation") if isinstance(prefs, dict) else None):
            return False
        return country in scout_area.confirmed_countries(
            [p for p in [profile.get("location")] + (places if isinstance(places, list) else []) if isinstance(p, str)])
    except Exception:  # noqa: BLE001
        return False


def _distance_lines(row: dict, profile: dict, mode: str):
    place, lat, lon, radius = residence_of(profile)
    if place is None or radius is None:
        state = commute_radius(profile)[1]
        if place is not None and state == "uncertain":
            return 0, [f"PLACE not checked: the words of the radius cannot be turned into km with certainty, so no penalty "
                       f"for the place of a {mode} job (the person is asked)"]
        if place is not None and state == "conflict":
            return 0, [f"PLACE not checked: the radius in words and the radius in km disagree, so no penalty for the place "
                       f"of a {mode} job (the person is asked)"]
        missing = " and ".join(n for n, v in (("residence", place), ("radius (commute_max_km)", radius)) if v is None)
        return 0, [f"PLACE not checked: the profile has no {missing}, so no penalty for the place of a {mode} job"]
    said = _radius_said(profile)
    office_lat, office_lon = _number(row.get("office_lat")), _number(row.get("office_lon"))
    if lat is not None and office_lat is not None and office_lon is not None:
        km = km_between(lat, lon, office_lat, office_lon)
        if km > radius:
            return DISTANCE_POINTS, [f"DISTANCE -{DISTANCE_POINTS}: {mode} job {km:.0f} km from the residence, beyond {radius:.0f} km{said}"]
        return 0, []
    home = home_country(profile, place)
    where = str(row.get("work_country_code") or row.get("loc_country_code") or "").strip().lower() or None
    abroad = bool(home) and _is_country(where) and where != home
    if abroad and not _would_move_to(profile, where):
        return FOREIGN_POINTS, [f"COUNTRY -{FOREIGN_POINTS}: {mode} job in {where.upper()}, and the person lives in {home.upper()} "
                                f"(how far it is was not measured)"]
    if not where:
        why = "the place of the office is not known"
    elif not home:
        why = "the country of the residence is not known (a place without its country)"
    elif abroad:
        why = f"an office in {where.upper()}, a country the person named and would move to"
    elif where == home:
        why = "an office in the country of the residence, and how far it is was not measured"
    else:
        why = f"«{where.upper()}» does not say the country of the office"
    return UNVERIFIED_POINTS, [f"PLACE not verified -{UNVERIFIED_POINTS}: {why}, so this {mode} job loses what an office "
                               f"checked within {radius:.0f} km does not"]


def assess(row: dict, profile: dict):
    """(points to take off, [lines for the breakdown]) for one position (a dict of its columns) and the profile."""
    points, lines = 0, []
    if _onsite(row):
        mode = str(row.get("work_mode") or row.get("remote_type") or "onsite").strip().lower()
        taken, said = _distance_lines(row, profile, mode)
        points, lines = points + taken, lines + said
        if only_big_cities(profile):
            country = str(row.get("work_country_code") or row.get("loc_country_code") or "").strip().lower() or None
            state, why = big_city(str(row.get("loc_city") or "").strip(), country)
            if state == "not_listed":
                points += SIZE_UNVERIFIED_POINTS
                lines.append(f"SIZE not verified -{SIZE_UNVERIFIED_POINTS}: {mode} job in a city that is not in the list of big "
                             f"cities of {country.upper()}, and the person works on site only in big cities")
            elif state == "unchecked":
                lines.append(f"SIZE not checked: {why}, so no penalty for a {mode} job")
    if pay_matters(profile) and row.get("salary_declared_min") is None and row.get("salary_declared_max") is None:
        points += SALARY_POINTS
        lines.append(f"SALARY -{SALARY_POINTS}: the offer declares no pay, and the person set a pay target")
    return points, lines


COLUMNS = ("work_mode", "remote_type", "office_lat", "office_lon", "work_country_code", "loc_country_code", "loc_city",
           "salary_declared_min", "salary_declared_max")


def for_position(conn, position_id, profile=None):
    """`assess` for a position of the database; (0, []) when it is not there."""
    names = [c for c in COLUMNS if c in {r[1] for r in conn.execute("PRAGMA table_info(positions)").fetchall()}]
    if not names:
        return 0, []
    found = conn.execute(f"SELECT {', '.join(names)} FROM positions WHERE id = ?", (position_id,)).fetchone()
    if found is None:
        return 0, []
    return assess(dict(zip(names, found)), read_profile() if profile is None else profile)
