"""JHT-T351 F-02: where the person lives, how far they travel and «only big cities», read so that a fact the code does not know
never takes points off as if it knew it.

A residence written as a city alone named no country, a radius said in minutes was written as a guessed number of km, «only big
cities» was not applied, and an office whose distance could not be checked ranked at the top. The fix reads what is certain and
asks the rest: the country of the residence is the residence's (not the one searched in), a lowercase code counts only when
another field confirms it, words of the radius count only when read for sure and when they agree with the km, an office across a
border with no coordinates is «not verified» (not «beyond the radius»), and a city missing from a list of big cities is «size not
verified», never «small». Every profile here is invented.
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "shared" / "skills"))
import profile_gaps  # noqa: E402
import scout_area  # noqa: E402
import score_place_pay as spp  # noqa: E402

LISBOA = {"place": "Lisboa, Portugal", "lat": 38.7223, "lon": -9.1393}
PERSON = {
    "location": "EU",
    "location_preferences": ["pt", "EU", "anywhere"],
    "residence": LISBOA,
    "commute_said": "20 min de carro",
    "preferences": {"work_mode": "hybrid", "only_big_cities": True},
}
PERSON_YAML = ("name: Example Person\ntarget_role: Data Analyst\nlocation: EU\nexperience_years: 4\nseniority_target: mid\n"
               "location_preferences: [pt, EU, anywhere]\nresidence:\n  place: Lisboa, Portugal\n  lat: null\n  lon: null\n"
               "commute_said: 20 min de carro\nskills:\n  primary: [SQL]\n"
               "languages:\n  - language: Español\n    level: native\n  - language: Português\n    level: C1\n"
               "  - language: English\n    level: B2\n"
               "preferences:\n  work_mode: hybrid\n  only_big_cities: true\n")


def _plan(tmp_path, monkeypatch, text):
    monkeypatch.setenv("JHT_HOME", str(tmp_path))
    spec = importlib.util.spec_from_file_location("scout_coverage_f02", ROOT / "shared" / "skills" / "scout_coverage.py")
    cov = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cov)
    path = tmp_path / "candidate_profile.yml"
    path.write_text(text, encoding="utf-8")
    return cov, path


# ── a lowercase code is a country only when another field confirms it ───────────────────────────────────────────────────
@pytest.mark.parametrize("entry, confirmed, country", [
    ("pt", {"pt"}, "pt"), ("pt", set(), None), ("ca", {"us"}, None), ("PT", set(), "pt"), ("EU", {"pt"}, None),
    ("anywhere", {"pt"}, None), ("Porto, Portugal", set(), "pt"),
])
def test_a_lowercase_code_counts_only_when_confirmed(entry, confirmed, country):
    assert scout_area.country_of_entry(entry, None, frozenset(confirmed)) == country


def test_the_plan_keeps_the_country_the_residence_confirms(tmp_path, monkeypatch):
    cov, path = _plan(tmp_path, monkeypatch, PERSON_YAML)
    assert cov.named_countries(path) == frozenset({"pt"})
    countries = {e["country"] for e in cov.load_plan(path)["entries"]}
    assert "pt" in countries and "es" not in countries


def test_a_region_written_in_lowercase_is_not_a_country(tmp_path, monkeypatch):
    text = ("location: Los Angeles, USA\nlocation_preferences: [ca]\nresidence:\n  place: Los Angeles, USA\n"
            "preferences:\n  work_mode: onsite\n  relocation: false\n")
    cov, path = _plan(tmp_path, monkeypatch, text)
    assert cov.named_countries(path) == frozenset({"us"})
    area = scout_area.read_area(path)
    assert area["home"] == ["us"]
    assert scout_area.verdict("Los Angeles, US", "onsite", area)["verdict"] == "ok"


def test_the_residence_is_home_for_the_gate_of_the_insert(tmp_path, monkeypatch):
    text = "location: anywhere\nresidence:\n  place: Lisboa, Portugal\npreferences:\n  work_mode: onsite\n"
    _, path = _plan(tmp_path, monkeypatch, text)
    assert scout_area.read_area(path)["home"] == ["pt"]


def test_an_office_across_a_border_is_not_refused_when_the_profile_has_a_radius(tmp_path, monkeypatch):
    text = ("location: Lisboa, Portugal\nresidence:\n  place: Lisboa, Portugal\ncommute_max_km: 30\n"
            "preferences:\n  work_mode: onsite\n  relocation: false\n")
    _, path = _plan(tmp_path, monkeypatch, text)
    assert scout_area.check_position("Badajoz, Spain", "onsite", path)["verdict"] == "ok"
    path.write_text(text.replace("commute_max_km: 30\n", ""), encoding="utf-8")
    assert scout_area.check_position("Badajoz, Spain", "onsite", path)["verdict"] == "outside"


@pytest.mark.parametrize("radius", ["", "commute_max_km: 30\n", "commute_said: 30 minutos de carro\n"])
@pytest.mark.parametrize("place", ["Stockholm, Sweden", "Zürich, CH", "Dublin, Ireland"])
def test_saying_the_radius_does_not_open_the_countries_far_from_home(tmp_path, monkeypatch, place, radius):
    """With a radius every country was let in, for the towns across a border: an office in Stockholm, refused to a person in Lisbon who
    said nothing, came in (and was analysed and scored) as soon as they said «30 minutes by car» (JHT-T351)."""
    text = f"location: Lisboa, Portugal\nresidence:\n  place: Lisboa, Portugal\n{radius}preferences:\n  work_mode: onsite\n  relocation: false\n"
    _, path = _plan(tmp_path, monkeypatch, text)
    assert scout_area.check_position(place, "onsite", path)["verdict"] == "outside"
    assert scout_area.check_position(place, "remote", path)["verdict"] == "ok"


def test_the_table_of_the_borders_says_the_same_from_both_sides():
    codes = set(scout_area._table()["country_names"])
    assert set(scout_area.BORDERS) == codes
    for code, near in scout_area.BORDERS.items():
        for other in near.split():
            assert other in codes and code in scout_area.BORDERS[other].split(), (code, other)


# ── the country in the language of the person ─────────────────────────────────────────────────────────────────────────
COUNTRIES_AS_PEOPLE_WRITE_THEM = {
    "de": {"it": "Italien", "es": "Spanien", "fr": "Frankreich", "ch": "Schweiz", "at": "Österreich", "hu": "Ungarn", "pl": "Polen",
           "gb": "Großbritannien", "nl": "Niederlande", "se": "Schweden", "gr": "Griechenland", "cz": "Tschechien"},
    "fr": {"it": "Italie", "es": "Espagne", "de": "Allemagne", "ch": "Suisse", "be": "Belgique", "nl": "Pays-Bas", "pt": "Portugal",
           "gb": "Royaume-Uni", "us": "États-Unis", "hu": "Hongrie", "ie": "Irlande", "ro": "Roumanie"},
    "es": {"it": "Italia", "de": "Alemania", "fr": "Francia", "gb": "Reino Unido", "nl": "Países Bajos", "ch": "Suiza", "se": "Suecia",
           "us": "Estados Unidos", "be": "Bélgica", "ie": "Irlanda", "hu": "Hungría", "dk": "Dinamarca"},
    "pt": {"it": "Itália", "es": "Espanha", "de": "Alemanha", "fr": "França", "gb": "Reino Unido", "nl": "Países Baixos", "ch": "Suíça",
           "se": "Suécia", "be": "Bélgica", "pl": "Polónia", "lu": "Luxemburgo", "ro": "Roménia"},
    "hu": {"it": "Olaszország", "es": "Spanyolország", "de": "Németország", "fr": "Franciaország", "at": "Ausztria", "gb": "Egyesült Királyság",
           "nl": "Hollandia", "ch": "Svájc", "dk": "Dánia", "sk": "Szlovákia", "ro": "Románia", "hr": "Horvátország"},
    "it": {"cz": "Repubblica Ceca", "nl": "Paesi Bassi", "gb": "Regno Unito", "ch": "Svizzera"},
}


@pytest.mark.parametrize("code, name", sorted({(c, n) for names in COUNTRIES_AS_PEOPLE_WRITE_THEM.values() for c, n in names.items()}))
def test_the_country_is_read_in_the_language_of_the_person(tmp_path, code, name):
    """«Rom, Italien» named no country: the residence was asked again, and with no country named the plan opened the portals of the
    languages the person speaks (JHT-T351 F-02)."""
    assert scout_area.country_of(f"Example Town, {name}") == code
    assert "residence" not in profile_gaps.gaps_of({"residence": {"place": f"Example Town, {name}"}}, tmp_path)


@pytest.mark.parametrize("place, country", [
    ("Zona Franca, Barcelona", None), ("Dania Beach, FL", None), ("Providence, Rhode Island", None), ("Franca, SP, Brasil", "br"),
    ("Cluj-Napoca, Romania", "ro"), ("Saint-Denis, Île-de-France", "fr"),
])
def test_a_place_that_looks_like_a_country_in_another_language_is_not_one(place, country):
    assert scout_area.country_of(place) == country


# ── the residence says its country; the searched country is not the residence ─────────────────────────────────────────
@pytest.mark.parametrize("residence, gap", [
    ({"place": "Lisboa"}, True), ({"place": "Lisboa, Portugal"}, False),
    ({"place": "Lisboa", "lat": 38.72, "lon": -9.14}, False), (None, True),
])
def test_a_residence_without_its_country_is_still_a_gap(tmp_path, residence, gap):
    profile = {"residence": residence} if residence else {}
    assert ("residence" in profile_gaps.gaps_of(profile, tmp_path)) is gap


def test_the_country_searched_in_is_not_the_country_of_the_residence():
    person = dict(PERSON, residence={"place": "Lisboa"})
    assert spp.home_country(person, "Lisboa") is None
    points, lines = spp.assess({"work_mode": "onsite", "work_country_code": "pt", "loc_city": "Porto"}, person)
    assert points == spp.UNVERIFIED_POINTS
    assert lines[0].startswith("PLACE not verified -10: the country of the residence is not known")


def test_an_office_in_another_country_loses_more_than_one_in_the_same_country_and_no_distance_is_said():
    """Nobody writes the coordinates of the residence, so no distance is ever measured: an office at home and one abroad lost the
    same 10 points, and the line said «DISTANCE» of a distance nobody knew (JHT-T351)."""
    person = dict(PERSON, residence={"place": "Lisboa, Portugal", "lat": None, "lon": None})
    home, home_lines = spp.assess({"work_mode": "onsite", "work_country_code": "pt", "loc_city": "Porto"}, person)
    abroad, abroad_lines = spp.assess({"work_mode": "onsite", "work_country_code": "es", "loc_city": "Badajoz"}, person)
    assert home == spp.UNVERIFIED_POINTS < abroad == spp.FOREIGN_POINTS < spp.DISTANCE_POINTS
    assert home_lines[0].startswith("PLACE not verified -10: ")
    assert abroad_lines[0] == ("COUNTRY -20: onsite job in ES, and the person lives in PT (how far it is was not measured)")
    # the coordinates of the office alone measure nothing
    with_office = {"work_mode": "onsite", "work_country_code": "es", "loc_city": "Badajoz", "office_lat": 38.88, "office_lon": -6.97}
    assert spp.assess(with_office, person) == (abroad, abroad_lines)
    assert not any("DISTANCE" in line for line in home_lines + abroad_lines)


@pytest.mark.parametrize("preferences, places, points", [
    ({"relocation": True}, ["Madrid, España"], "UNVERIFIED_POINTS"),      # would move, and named that country
    ({"relocation": True}, ["anywhere"], "FOREIGN_POINTS"),                # would move, and named no country
    ({"relocation": False}, ["Madrid, España"], "FOREIGN_POINTS"),
    (None, ["Madrid, España"], "FOREIGN_POINTS"),
])
def test_a_country_the_person_named_and_would_move_to_is_not_abroad(preferences, places, points):
    person = dict(PERSON, residence={"place": "Lisboa, Portugal"}, location_preferences=places, preferences=preferences)
    taken, _lines = spp.assess({"work_mode": "onsite", "work_country_code": "es", "salary_declared_min": 1}, person)
    assert taken == getattr(spp, points)


def test_a_code_that_is_no_country_is_not_abroad():
    person = dict(PERSON, residence={"place": "Lisboa, Portugal"})
    for code in ("eu", "ww", "remote"):
        assert spp.assess({"work_mode": "hybrid", "loc_country_code": code}, person)[0] == spp.UNVERIFIED_POINTS, code


# ── the radius: the person's words, only when read for sure ─────────────────────────────────────────────────────────────
@pytest.mark.parametrize("said, km, way", [
    ("20 min de carro", 16.0, "car"), ("20 minuti in auto", 16.0, "car"), ("20 perc autóval", 16.0, "car"),
    ("1 h mit der Bahn", 30.0, "transit"), ("45' in bici", 11.2, "bike"), ("30 minutes à pied", 2.4, "foot"),
    ("20 Minuten mit dem Auto in Belgrad", 16.0, "car"), ("20-30 min in auto", 24.0, "car"), ("1-2 ore in auto", 96.0, "car"),
    ("1,5 ore in auto", 72.0, "car"), ("1 ora in auto, 3 giorni a settimana", 48.0, "car"),
])
def test_a_duration_read_for_sure_becomes_km_by_the_declared_speed(said, km, way):
    found = spp.radius_from_words(said)
    assert found[:2] == (km, way)


@pytest.mark.parametrize("said", [
    "20 minuti in auto, non a piedi", "1 ora e mezza in auto", "un'ora in auto", "mezz'ora in treno", "20 minuti",
    "20 min in auto o in treno", "1 h 20 min in auto", "20 Minuten mit dem Rad, nicht mit dem Auto",
    "1h30min in auto", "1h30 min in auto", "1h30 in auto", "1h 30 in auto", "1 h 30 in auto", "1 ora e 30 in auto", "1h5 in auto",
    "1:30 ore in auto", "1:30 in auto", "1 Std. 30 mit dem Auto",
])
def test_words_not_read_for_sure_give_no_radius_and_the_person_is_asked(tmp_path, said):
    assert spp.radius_from_words(said) == spp.UNCERTAIN
    profile = {"residence": LISBOA, "commute_said": said, "preferences": {"work_mode": "hybrid"}}
    assert spp.commute_radius(profile) == (None, "uncertain")
    assert "commute" in profile_gaps.gaps_of(profile, tmp_path)
    points, lines = spp.assess({"work_mode": "hybrid", "office_lat": 38.80, "office_lon": -9.38}, profile)
    assert points == 0 and "cannot be turned into km with certainty" in lines[0]


@pytest.mark.parametrize("said", ["max 15 km", "", None])
def test_words_without_a_duration_leave_the_km_written(said):
    assert spp.radius_from_words(said) is None
    assert spp.commute_radius({"commute_said": said, "commute_max_km": 15}) == (15.0, "km")


def test_words_read_for_sure_close_the_gap_of_the_radius(tmp_path):
    profile = {"residence": LISBOA, "commute_said": "20 minuti in auto", "preferences": {"work_mode": "hybrid"}}
    assert "commute" not in profile_gaps.gaps_of(profile, tmp_path)
    assert "commute" in profile_gaps.gaps_of(dict(profile, commute_said=None), tmp_path)


def test_words_and_km_that_disagree_are_asked_and_neither_wins(tmp_path):
    profile = {"residence": LISBOA, "commute_said": "5 minuti a piedi", "commute_max_km": 10,
               "preferences": {"work_mode": "hybrid"}}
    assert spp.commute_radius(profile) == (None, "conflict")
    assert "commute" in profile_gaps.gaps_of(profile, tmp_path)
    points, lines = spp.assess({"work_mode": "hybrid", "office_lat": 38.75, "office_lon": -9.15}, profile)
    assert points == 0 and "disagree" in lines[0]


def test_words_and_km_that_agree_count_and_the_line_says_how():
    profile = dict(PERSON, commute_max_km=15)
    assert spp.commute_radius(profile) == (16.0, "words")
    points, lines = spp.assess({"work_mode": "hybrid", "office_lat": 38.80, "office_lon": -9.38, "loc_city": "Sintra",
                                "work_country_code": "pt"}, dict(profile, preferences={"work_mode": "hybrid"}))
    assert points == spp.DISTANCE_POINTS
    assert lines[0].endswith("beyond 16 km (20 min by car, 0.8 km a minute)")


# ── only big cities: a city missing from a list is not proven small ────────────────────────────────────────────────────
def test_a_city_missing_from_the_list_is_size_not_verified_never_small():
    near = {"work_mode": "hybrid", "office_lat": 38.75, "office_lon": -9.15, "loc_city": "Vila Franca", "work_country_code": "pt"}
    points, lines = spp.assess(near, PERSON)
    assert points == spp.SIZE_UNVERIFIED_POINTS < spp.UNVERIFIED_POINTS
    assert lines == ["SIZE not verified -5: hybrid job in a city that is not in the list of big cities of PT, and the person "
                     "works on site only in big cities"]
    assert not any("not a big one" in line or "SMALL" in line for line in lines)
    assert spp.assess(dict(near, loc_city="Amadora"), PERSON) == (0, [])
    assert spp.assess(dict(near, work_mode="remote"), PERSON) == (0, [])
    assert spp.assess(near, dict(PERSON, preferences={"work_mode": "hybrid"})) == (0, [])


def test_the_italian_list_is_complete_for_its_threshold():
    raw = json.loads((ROOT / "shared" / "data" / "big-cities.json").read_text(encoding="utf-8"))
    assert "COMPLETE" in raw["_doc"] and "100 000" in raw["_doc"] and "ISTAT" in raw["_doc"] and "1 January 2024" in raw["_doc"]
    for city in ("Milano", "Bolzano", "Giugliano in Campania", "Forlì", "Novara", "Piacenza", "Terni"):
        assert spp.big_city(city, "it") == ("big", ""), city


@pytest.mark.parametrize("city, country, why", [
    ("Roma", "br", "the list of big cities has no cities of BR"),
    ("Roma", None, "the country of the office is not known"),
    ("", "it", "the city of the office is not known"),
])
def test_what_the_list_cannot_say_takes_nothing_off_and_says_why(city, country, why):
    assert spp.big_city(city, country) == ("unchecked", why)
    row = {"work_mode": "onsite", "office_lat": 38.75, "office_lon": -9.15, "loc_city": city, "work_country_code": country}
    points, lines = spp.assess(row, PERSON)
    assert points == 0 and lines == [f"SIZE not checked: {why}, so no penalty for a onsite job"]


def test_a_list_that_cannot_be_read_takes_nothing_off_and_is_read_again(tmp_path, monkeypatch):
    monkeypatch.setattr(spp, "_BIG", None)
    monkeypatch.setattr(spp, "BIG_CITIES", tmp_path / "missing.json")
    row = {"work_mode": "onsite", "office_lat": 38.75, "office_lon": -9.15, "loc_city": "Milano", "work_country_code": "it"}
    points, lines = spp.assess(row, PERSON)
    assert points == 0 and lines == ["SIZE not checked: the list of big cities cannot be read, so no penalty for a onsite job"]
    (tmp_path / "broken.json").write_text("{not json", encoding="utf-8")
    monkeypatch.setattr(spp, "BIG_CITIES", tmp_path / "broken.json")
    assert spp.big_city("Milano", "it")[0] == "unchecked"
    monkeypatch.setattr(spp, "BIG_CITIES", ROOT / "shared" / "data" / "big-cities.json")
    assert spp.big_city("Milano", "it") == ("big", "")


# ── a distance that cannot be checked ───────────────────────────────────────────────────────────────────────────────────
def test_an_unverified_distance_says_so_and_loses_less_than_a_measured_one():
    points, lines = spp.assess({"work_mode": "hybrid", "loc_city": "Porto", "work_country_code": "pt"}, PERSON)
    assert points == spp.UNVERIFIED_POINTS < spp.DISTANCE_POINTS
    assert lines[0].startswith("PLACE not verified -10: an office in the country of the residence")


def test_without_a_residence_nothing_is_lowered_for_the_distance():
    points, lines = spp.assess({"work_mode": "hybrid", "loc_city": "Porto"}, {"commute_max_km": 30})
    assert points == 0 and lines[0].startswith("PLACE not checked")


# ── the profile is valid with the two new fields ────────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("extra, ok", [
    ("", True), ("commute_said: ''\n", False), ("commute_said: " + "x" * 201 + "\n", False),
])
def test_the_validator_knows_the_words_and_the_size_of_place(tmp_path, extra, ok):
    path = tmp_path / "p.yml"
    text = PERSON_YAML.replace("commute_said: 20 min de carro\n", "") if extra else PERSON_YAML
    path.write_text(text + extra, encoding="utf-8")
    done = subprocess.run([sys.executable, str(ROOT / "shared" / "skills" / "validate_profile.py"), str(path)],
                          capture_output=True, text=True, timeout=30)
    assert (done.returncode == 0) is ok, done.stdout + done.stderr


def test_the_validator_refuses_a_size_of_place_that_is_not_yes_or_no(tmp_path):
    path = tmp_path / "p.yml"
    path.write_text(PERSON_YAML.replace("only_big_cities: true", "only_big_cities: often"), encoding="utf-8")
    done = subprocess.run([sys.executable, str(ROOT / "shared" / "skills" / "validate_profile.py"), str(path)],
                          capture_output=True, text=True, timeout=30)
    assert done.returncode != 0 and "only_big_cities" in done.stdout + done.stderr
