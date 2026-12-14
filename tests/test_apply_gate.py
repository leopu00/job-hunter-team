"""
Il cancello che sta fra il team e la casella di un recruiter. [JHT-CLOSER]

Il vincolo dell'operatore è uno solo e viene prima di tutto: **una candidatura
parte SOLO se l'utente l'ha chiesta**, e «l'ha chiesta» sono DUE condizioni —
il consenso generale nel config e il flag su quella posizione — entrambe
fail-closed, assente = disattivato.

Questi test non provano che il gate «funziona»: provano che **rifiuta**. La
domanda che pongono a ogni caso è quella che conta, «esiste un percorso in cui
il team si candida da solo?», e ogni risposta affermativa qui è un P0 anche col
resto della suite verde.

Il caso (c) — entrambe le condizioni presenti → passa — è l'unico che dimostra
che il cancello non è semplicemente murato. Senza di lui i primi due
passerebbero anche con un `return False` in cima al modulo.

Eseguire con: pytest tests/test_apply_gate.py -v
"""

import json
import os
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
SKILLS_DIR = REPO_ROOT / "shared" / "skills"
START_AGENT = REPO_ROOT / ".launcher" / "start-agent.sh"

sys.path.insert(0, str(SKILLS_DIR))

from apply_gate import (  # noqa: E402
    AUTO_APPLY_MODES,
    USER_REQUEST_ORIGINS,
    apply_verdict,
    consent_verdict,
    position_verdict,
)


# ── Impalcature ──────────────────────────────────────────────────────────────


CONSENT_ON = {
    "version": 1,
    "active_provider": "claude",
    "providers": {},
    "workspace": "~/.jht",
    "applications": {"auto_apply": {"enabled": True, "max_per_day": 3, "mode": "authorised"}},
}


def write_config(tmp_path: Path, payload) -> Path:
    p = tmp_path / "jht.config.json"
    p.write_text(payload if isinstance(payload, str) else json.dumps(payload))
    return p


def make_db(tmp_path: Path, rows=(), applications=()) -> str:
    """Le due tabelle che il gate legge, ridotte alle colonne che gli servono.

    Deliberatamente NON passa da `ensure_schema`: il gate deve poter essere
    letto senza tirarsi dietro l'intero schema, e un test che ricostruisse il
    DB vero misurerebbe `_db.py` invece del cancello.

    `applications` c'è perché il gate la interroga davvero: una candidatura già
    partita si riconosce da due lati, e i due lati divergono (#186). Un'ombra
    più stretta del lettore farebbe fallire i test per il motivo sbagliato.
    """
    path = tmp_path / "jobs.db"
    conn = sqlite3.connect(path)
    conn.execute(
        "CREATE TABLE positions (id INTEGER PRIMARY KEY, status TEXT, "
        "apply_requested INTEGER DEFAULT 0, apply_requested_at TIMESTAMP, "
        "apply_requested_by TEXT)"
    )
    conn.execute(
        "CREATE TABLE applications (id INTEGER PRIMARY KEY, "
        "position_id INTEGER UNIQUE, applied INTEGER DEFAULT 0, applied_via TEXT)"
    )
    conn.executemany(
        "INSERT INTO positions (id, status, apply_requested, apply_requested_at, "
        "apply_requested_by) VALUES (?, ?, ?, ?, ?)",
        rows,
    )
    conn.executemany(
        "INSERT INTO applications (position_id, applied, applied_via) VALUES (?, ?, ?)",
        applications,
    )
    conn.commit()
    conn.close()
    return str(path)


AUTHORISED_ROW = (1, "ready", 1, "2026-09-12 10:00:00", "user_web")
UNFLAGGED_ROW = (2, "ready", 0, None, None)


# ── (a) config assente → cancello chiuso ─────────────────────────────────────


def test_a_config_assente_chiude(tmp_path):
    v = consent_verdict(path=tmp_path / "does-not-exist.json")
    assert not v.allowed
    assert v.reason == "config_missing"


def test_a_config_illeggibile_chiude(tmp_path):
    v = consent_verdict(path=write_config(tmp_path, "{ not json at all"))
    assert not v.allowed
    assert v.reason == "config_malformed"


def test_a_config_senza_blocco_applications_chiude(tmp_path):
    cfg = {k: v for k, v in CONSENT_ON.items() if k != "applications"}
    v = consent_verdict(path=write_config(tmp_path, cfg))
    assert not v.allowed
    assert v.reason == "consent_absent"


def test_a_blocco_presente_ma_enabled_false_chiude(tmp_path):
    cfg = dict(CONSENT_ON)
    cfg["applications"] = {"auto_apply": {"enabled": False, "max_per_day": 3, "mode": "authorised"}}
    v = consent_verdict(path=write_config(tmp_path, cfg))
    assert not v.allowed
    assert v.reason == "consent_disabled"


@pytest.mark.parametrize("enabled", ["true", "yes", 1, "1", [], {}])
def test_a_enabled_verosimile_non_e_un_consenso(tmp_path, enabled):
    """`enabled` deve essere il booleano `True`, non qualcosa che gli somiglia.

    Un consenso dedotto da una stringa non è un consenso: chi scrive `"true"` a
    mano in un JSON sta facendo un errore di battitura, e interpretarlo a suo
    favore significa spedire una lettera che non ha autorizzato.
    """
    cfg = dict(CONSENT_ON)
    cfg["applications"] = {"auto_apply": {"enabled": enabled, "max_per_day": 3}}
    v = consent_verdict(path=write_config(tmp_path, cfg))
    assert not v.allowed
    assert v.reason == "consent_disabled"


def test_a_mode_sconosciuto_chiude(tmp_path):
    cfg = dict(CONSENT_ON)
    cfg["applications"] = {"auto_apply": {"enabled": True, "max_per_day": 3, "mode": "yolo"}}
    v = consent_verdict(path=write_config(tmp_path, cfg))
    assert not v.allowed
    assert v.reason == "consent_mode_unknown"


@pytest.mark.parametrize("cap", [0, -1, True, False, "3", "abc", 1.5, [], {}])
def test_a_tetto_non_valido_chiude(tmp_path, cap):
    """Un tetto assurdo chiude: assente o null è «nessun tetto», tutto il resto non si indovina.

    `True` è nel parametro apposta: in Python è un `int` e passerebbe un
    `isinstance` scritto senza pensarci, autorizzando UNA candidatura al giorno
    per un errore di battitura — il modo silenzioso di sbagliare.
    """
    cfg = dict(CONSENT_ON)
    cfg["applications"] = {"auto_apply": {"enabled": True, "max_per_day": cap}}
    v = consent_verdict(path=write_config(tmp_path, cfg))
    assert not v.allowed
    assert v.reason == "consent_cap_invalid"


def test_a_consenso_valido_apre_e_dice_il_modo(tmp_path):
    v = consent_verdict(path=write_config(tmp_path, CONSENT_ON))
    assert v.allowed
    assert v.reason == "consent_granted"
    assert v.context["mode"] == "authorised"
    assert v.context["max_per_day"] == 3


def test_a_il_modo_di_consegna_e_authorised(tmp_path):
    """Il default di consegna è `authorised`, non `dry_run`.

    Decisione dell'operatore del 2026-09-12: il flag per-posizione È
    l'autorizzazione a inviare, non la richiesta di un secondo click. Se un
    domani questo test diventa rosso perché il default è tornato a `dry_run`,
    la modifica sta rimettendo un bottone che l'operatore ha tolto.
    """
    cfg = dict(CONSENT_ON)
    cfg["applications"] = {"auto_apply": {"enabled": True, "max_per_day": 3}}
    v = consent_verdict(path=write_config(tmp_path, cfg))
    assert v.allowed
    assert v.context["mode"] == "authorised"
    assert set(AUTO_APPLY_MODES) == {"authorised", "dry_run"}


# ── (b) consenso c'è, posizione non flaggata → rifiuto ───────────────────────


def test_b_posizione_non_flaggata_rifiutata(tmp_path):
    db = make_db(tmp_path, [AUTHORISED_ROW, UNFLAGGED_ROW])
    v = apply_verdict(2, config=CONSENT_ON, db_path=db)
    assert not v.allowed
    assert v.reason == "position_not_authorised"


def test_b_posizione_inesistente_rifiutata(tmp_path):
    db = make_db(tmp_path, [AUTHORISED_ROW])
    v = apply_verdict(999, config=CONSENT_ON, db_path=db)
    assert not v.allowed
    assert v.reason == "position_not_found"


def test_b_flag_acceso_senza_istante_rifiutato(tmp_path):
    """Un'autorizzazione senza data non si distingue da una scrittura vecchia."""
    db = make_db(tmp_path, [(3, "ready", 1, None, "user_web")])
    v = apply_verdict(3, config=CONSENT_ON, db_path=db)
    assert not v.allowed
    assert v.reason == "authorisation_undated"


@pytest.mark.parametrize("who", [None, "", "agent_closer", "capitano", "system", "user"])
def test_b_flag_acceso_da_non_utente_rifiutato(tmp_path, who):
    """Regola #186 applicata al verso dell'autorizzazione.

    Dal cloud si prende l'AZIONE dell'utente, mai lo stato generico. Un flag
    acceso da un processo — `agent_closer` in testa — è esattamente il percorso
    che non deve esistere: il team che si autorizza da solo.

    `"user"` è nella lista di proposito: somiglia abbastanza a un canale valido
    da passare un controllo scritto con `startswith`.
    """
    db = make_db(tmp_path, [(4, "ready", 1, "2026-09-12 10:00:00", who)])
    v = apply_verdict(4, config=CONSENT_ON, db_path=db)
    assert not v.allowed
    assert v.reason == "authorisation_not_from_user"


@pytest.mark.parametrize("status", ["applied", "response"])
def test_b_una_candidatura_gia_partita_non_si_rispedisce(tmp_path, status):
    """Il difetto trovato rivedendo la fase C il 2026-09-12.

    Il flag NON si spegne quando la candidatura parte: resta acceso e lo stato
    passa ad `applied`. Se a fermare il secondo invio fosse solo il checkpoint
    di `apply_flow` — che vive in `.cache/`, cioè dove un wipe passa — una
    posizione già inviata col flag ancora acceso sarebbe una seconda lettera
    allo stesso recruiter. Il guard che `apply_flow` ha nel recorder gira DOPO
    il click, quando la candidatura è già partita.

    `response` è nella lista accanto ad `applied` perché è la progressione
    dell'invio, non il suo contrario: hanno gia' risposto, quindi era partita.
    """
    db = make_db(tmp_path, [(9, status, 1, "2026-09-12 10:00:00", "user_web")])
    v = apply_verdict(9, config=CONSENT_ON, db_path=db)
    assert not v.allowed, v.log_line()
    assert v.reason == "already_submitted"


def test_b_una_candidatura_gia_registrata_non_si_rispedisce(tmp_path):
    """Il secondo lato, e non è una ridondanza.

    `positions.status` e `applications.applied` divergono davvero — è la classe
    di difetto di #186 — e qui basta che diverga uno perché la lettera parta
    due volte. Questa riga ha lo status ancora a `ready` e la candidatura già
    registrata: guardando solo lo stato, passerebbe.
    """
    db = make_db(
        tmp_path,
        [(10, "ready", 1, "2026-09-12 10:00:00", "user_web")],
        applications=[(10, 1, "agent_closer")],
    )
    v = apply_verdict(10, config=CONSENT_ON, db_path=db)
    assert not v.allowed, v.log_line()
    assert v.reason == "already_submitted"


def test_b_una_candidatura_non_ancora_inviata_non_blocca(tmp_path):
    """Il contrario del test sopra: una riga `applications` esiste quasi
    sempre (la crea lo SCRITTORE col CV) e con `applied = 0` non deve
    impedire niente. Senza questo, il rifiuto sarebbe un muro."""
    db = make_db(
        tmp_path,
        [(11, "ready", 1, "2026-09-12 10:00:00", "user_web")],
        applications=[(11, 0, None)],
    )
    v = apply_verdict(11, config=CONSENT_ON, db_path=db)
    assert v.allowed, v.log_line()


def test_b_colonne_assenti_rifiutano(tmp_path):
    """Un jobs.db di un'immagine vecchia non ha le colonne. Non è un caso da
    ricostruire con un default: è un no."""
    path = tmp_path / "old.db"
    conn = sqlite3.connect(path)
    conn.execute("CREATE TABLE positions (id INTEGER PRIMARY KEY, status TEXT)")
    conn.execute(
        "CREATE TABLE applications (id INTEGER PRIMARY KEY, position_id INTEGER, "
        "applied INTEGER, applied_via TEXT)"
    )
    conn.execute("INSERT INTO positions (id, status) VALUES (1, 'ready')")
    conn.commit()
    conn.close()
    v = apply_verdict(1, config=CONSENT_ON, db_path=str(path))
    assert not v.allowed
    assert v.reason == "authorisation_unreadable"


def test_b_db_assente_rifiuta(tmp_path):
    v = position_verdict(1, db_path=str(tmp_path / "nowhere" / "jobs.db"))
    assert not v.allowed
    assert v.reason in ("db_unavailable", "authorisation_unreadable")


# ── I due cancelli sono AND, non OR ──────────────────────────────────────────


def test_posizione_autorizzata_senza_consenso_non_basta(tmp_path):
    """Il caso che dimostra che le due condizioni sono in AND.

    È il percorso più insidioso: la posizione è flaggata per davvero
    dall'utente, e un gate scritto come OR — o come «basta il flag, il consenso
    l'ha già dato spawnando» — lascerebbe partire la candidatura di un utente
    che l'auto-apply non l'ha mai acceso.
    """
    db = make_db(tmp_path, [AUTHORISED_ROW])
    cfg = {k: v for k, v in CONSENT_ON.items() if k != "applications"}
    v = apply_verdict(1, config=cfg, db_path=db)
    assert not v.allowed
    assert v.reason == "consent_absent"
    # Il rifiuto porta con sé la posizione: un `consent_*` con un position_id
    # accanto dice che QUALCOSA ha spawnato il CLOSER lo stesso.
    assert v.context["position_id"] == 1


# ── (c) entrambe presenti → passa ────────────────────────────────────────────


def test_c_consenso_e_flag_insieme_passano(tmp_path):
    db = make_db(tmp_path, [AUTHORISED_ROW])
    v = apply_verdict(1, config=CONSENT_ON, db_path=db)
    assert v.allowed, v.log_line()
    assert v.reason == "apply_allowed"
    assert v.context["by"] == "user_web"
    assert v.context["mode"] == "authorised"


@pytest.mark.parametrize("origin", USER_REQUEST_ORIGINS)
def test_c_entrambi_i_canali_utente_passano(tmp_path, origin):
    """Web e desktop sono due modi in cui la STESSA persona autorizza."""
    db = make_db(tmp_path, [(7, "ready", 1, "2026-09-12 10:00:00", origin)])
    v = apply_verdict(7, config=CONSENT_ON, db_path=db)
    assert v.allowed, v.log_line()


# ── Il rifiuto parla ─────────────────────────────────────────────────────────


def test_ogni_rifiuto_lascia_una_riga_leggibile(tmp_path):
    """Il sintomo di un cancello scritto male è il silenzio: «non ha inviato
    niente» e «non ha nemmeno provato» si somigliano troppo in un log."""
    db = make_db(tmp_path, [UNFLAGGED_ROW])
    for verdict in (
        consent_verdict(path=tmp_path / "missing.json"),
        apply_verdict(2, config=CONSENT_ON, db_path=db),
    ):
        line = verdict.log_line()
        assert line.startswith("[apply-gate] DENY ")
        assert verdict.reason in line
        assert len(verdict.detail) > 20, "un rifiuto senza spiegazione è un silenzio"


# ── La CLI, che è quella che usa il launcher ─────────────────────────────────


def run_cli(*args, **kw):
    return subprocess.run(
        [sys.executable, str(SKILLS_DIR / "apply_gate.py"), *args],
        capture_output=True,
        text=True,
        **kw,
    )


def test_cli_consent_esce_1_senza_config(tmp_path):
    r = run_cli("consent", "--config", str(tmp_path / "missing.json"))
    assert r.returncode == 1
    assert "config_missing" in r.stderr
    assert r.stdout == "", "un rifiuto non deve sporcare stdout"


def test_cli_consent_esce_0_col_consenso(tmp_path):
    r = run_cli("consent", "--config", str(write_config(tmp_path, CONSENT_ON)))
    assert r.returncode == 0, r.stderr
    assert "consent_granted" in r.stdout


def test_cli_position_json_e_leggibile_da_una_macchina(tmp_path):
    db = make_db(tmp_path, [AUTHORISED_ROW, UNFLAGGED_ROW])
    cfg = str(write_config(tmp_path, CONSENT_ON))
    ok = run_cli("position", "1", "--config", cfg, "--db", db, "--json")
    no = run_cli("position", "2", "--config", cfg, "--db", db, "--json")
    assert ok.returncode == 0 and json.loads(ok.stdout)["allowed"] is True
    assert no.returncode == 1 and json.loads(no.stdout)["reason"] == "position_not_authorised"


def test_cli_position_senza_id_esce_2(tmp_path):
    """Uso errato ≠ rifiuto: chi invoca da shell deve poterli distinguere."""
    r = run_cli("position", "--config", str(write_config(tmp_path, CONSENT_ON)))
    assert r.returncode == 2


# ── Il seam del launcher ─────────────────────────────────────────────────────
#
# Il gate vive in Python ma chi lo applica per primo è uno script bash, e
# fra i due c'è un confine di linguaggio: nessun test Python del modulo si
# accorgerebbe mai che qualcuno ha tolto la chiamata da start-agent.sh.


# Che il launcher rifiuti davvero il CLOSER senza consenso lo prova, eseguendo
# start-agent.sh, test_closer_wiring.py::test_il_launcher_rifiuta_senza_consenso_prima_di_tutto.


def test_il_cancello_del_launcher_precede_il_case_dei_ruoli(tmp_path):
    """Deve stare PRIMA di `get_agent_info`, o in fase D smette di parlare.

    Oggi `closer` non è nel case, quindi lo spawn fallirebbe comunque — ma con
    «unrecognized role», che è la ragione sbagliata. Quando il ruolo entrerà
    nel case (fase D) il rifiuto per mancanza di consenso deve restare quello
    che si legge nel log, e l'ordine è ciò che lo garantisce.
    """
    src = START_AGENT.read_text()
    assert src.index('if [ "$ROLE" = "closer" ]') < src.index(
        'AGENT_INFO=$(get_agent_info "$ROLE")'
    )


def test_il_launcher_rifiuta_anche_senza_il_modulo(tmp_path):
    """Fail-closed sull'infrastruttura: niente modulo → niente spawn."""
    src = START_AGENT.read_text()
    assert '[ ! -f "$APPLY_GATE" ]' in src
    # Il ramo di indisponibilita' deve uscire 1, non proseguire.
    head = src[src.index('if [ "$ROLE" = "closer" ]') :]
    head = head[: head.index("\nAGENT_INFO=")]
    assert head.count("exit 1") >= 2, (
        "un percorso del cancello prosegue invece di uscire: un gate che non "
        "sa rispondere deve rispondere no"
    )


# ── La coda: la domanda che si fanno il Capitano e il CLOSER ─────────────────
#
# `application_queue` decide DUE cose irreversibili in due posti diversi: se
# un agente nasce (Capitano) e quale form si apre (CLOSER). Questi test
# chiedono la stessa cosa dei precedenti — esiste un percorso in cui parte
# qualcosa che l'utente non ha chiesto? — più una seconda, che è sua: esiste un
# percorso in cui la coda si dice pronta per una posizione su cui il flusso si è
# già fermato? Quello è il giro a vuoto (Capitano che rispawna a ogni tick) e il
# tentativo cieco (CLOSER che rilancia un captcha) insieme.

from apply_gate import application_queue, checkpoint_path, daily_cap_verdict  # noqa: E402


def make_queue_db(tmp_path: Path, positions=(), applications=()) -> str:
    """Le colonne che la coda legge: stato, flag, URL, PDF, invio di oggi."""
    path = tmp_path / "jobs.db"
    conn = sqlite3.connect(path)
    conn.execute(
        "CREATE TABLE positions (id INTEGER PRIMARY KEY, status TEXT, url TEXT, "
        "apply_requested INTEGER DEFAULT 0, apply_requested_at TIMESTAMP, "
        "apply_requested_by TEXT)"
    )
    conn.execute(
        "CREATE TABLE applications (id INTEGER PRIMARY KEY, position_id INTEGER UNIQUE, "
        "cv_pdf_path TEXT, applied INTEGER DEFAULT 0, applied_via TEXT, applied_at TIMESTAMP)"
    )
    conn.executemany(
        "INSERT INTO positions (id, status, url, apply_requested, apply_requested_at, "
        "apply_requested_by) VALUES (?, ?, ?, ?, ?, ?)",
        positions,
    )
    conn.executemany(
        "INSERT INTO applications (position_id, cv_pdf_path, applied, applied_via, applied_at) "
        "VALUES (?, ?, ?, ?, ?)",
        applications,
    )
    conn.commit()
    conn.close()
    return str(path)


def cv_file(tmp_path: Path, name="cv.pdf") -> str:
    p = tmp_path / name
    p.write_bytes(b"%PDF-1.4 test")
    return str(p)


def queue(tmp_path, db, config=CONSENT_ON):
    return application_queue(
        config_path=write_config(tmp_path, config), db_path=db, jht_home=tmp_path
    )


URL = "https://jobs.ashbyhq.com/example/123"
ASKED = "2026-09-12T10:00:00Z"


def authorised(pid=1, status="ready", asked=ASKED, by="user_web", url=URL):
    return (pid, status, url, 1, asked, by)


def write_checkpoint(tmp_path, pid, state, updated_at):
    p = checkpoint_path(pid, tmp_path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"position_id": pid, "state": state, "updated_at": updated_at}))


def test_coda_senza_consenso_non_e_pronta_anche_con_posizioni_autorizzate(tmp_path):
    db = make_queue_db(tmp_path, [authorised()], [(1, cv_file(tmp_path), 0, None, None)])
    cfg = {**CONSENT_ON, "applications": {"auto_apply": {"enabled": False}}}
    q = queue(tmp_path, db, cfg)
    assert not q["ready"]
    assert q["reason"] == "consent_disabled"
    assert q["positions"] == []


def test_coda_pronta_con_consenso_flag_url_e_cv(tmp_path):
    cv = cv_file(tmp_path)
    db = make_queue_db(tmp_path, [authorised()], [(1, cv, 0, None, None)])
    q = queue(tmp_path, db)
    assert q["ready"], q
    assert q["reason"] == "queue_ready"
    assert q["positions"] == [{"position_id": 1, "url": URL, "cv_pdf_path": cv}]
    assert q["remaining_today"] == 3


def test_coda_prende_solo_ready_flaggate_da_un_utente(tmp_path):
    cv = cv_file(tmp_path)
    db = make_queue_db(
        tmp_path,
        [
            (1, "ready", URL, 0, None, None),                  # non flaggata
            authorised(2, status="review"),                    # il Critico non ha votato
            authorised(3, by="agent_closer"),                  # flag acceso da un processo
            authorised(4, asked=None),                         # flag senza istante
        ],
        [(pid, cv, 0, None, None) for pid in (1, 2, 3, 4)],
    )
    q = queue(tmp_path, db)
    assert not q["ready"]
    assert q["reason"] == "queue_empty"
    held = {h["position_id"]: h["reason"] for h in q["held"]}
    assert held == {3: "authorisation_not_from_user", 4: "authorisation_undated"}


def test_coda_non_ripropone_una_candidatura_gia_partita(tmp_path):
    cv = cv_file(tmp_path)
    db = make_queue_db(tmp_path, [authorised()], [(1, cv, 1, "user_manual", "2026-09-12 11:00:00")])
    q = queue(tmp_path, db)
    assert not q["ready"]
    assert q["held"] == [{"position_id": 1, "reason": "already_submitted"}]


def test_coda_trattiene_senza_url_o_senza_pdf(tmp_path):
    db = make_queue_db(
        tmp_path,
        [authorised(1, url=""), authorised(2)],
        [(1, cv_file(tmp_path), 0, None, None), (2, str(tmp_path / "missing.pdf"), 0, None, None)],
    )
    q = queue(tmp_path, db)
    assert not q["ready"]
    assert {h["reason"] for h in q["held"]} == {"url_missing", "cv_pdf_missing"}


@pytest.mark.parametrize("state", ["blocked_human", "dry_run"])
def test_un_flusso_fermo_tiene_la_posizione_fuori_dalla_coda(tmp_path, state):
    db = make_queue_db(tmp_path, [authorised()], [(1, cv_file(tmp_path), 0, None, None)])
    write_checkpoint(tmp_path, 1, state, "2026-09-12T12:00:00+00:00")
    q = queue(tmp_path, db)
    assert not q["ready"], "la coda ripropone una posizione su cui il flusso si e' gia' fermato"
    assert q["held"] == [{"position_id": 1, "reason": f"checkpoint_{state}"}]


def test_una_nuova_autorizzazione_dopo_il_blocco_la_rimette_in_coda(tmp_path):
    db = make_queue_db(
        tmp_path,
        [authorised(asked="2026-09-12T13:00:00Z")],
        [(1, cv_file(tmp_path), 0, None, None)],
    )
    write_checkpoint(tmp_path, 1, "blocked_human", "2026-09-12T12:00:00+00:00")
    q = queue(tmp_path, db)
    assert q["ready"], q
    assert [p["position_id"] for p in q["positions"]] == [1]


@pytest.mark.parametrize(
    "retry_after, held",
    [
        ("2999-01-01T00:00:00Z", True),
        ("2000-01-01T00:00:00Z", False),
        ("not an instant", False),
        (None, False),
    ],
)
def test_una_pagina_momentaneamente_giu_aspetta_retry_after(tmp_path, retry_after, held):
    # D2 page_unavailable: 5xx/timeout → the flow writes retry_later; the queue
    # waits for retry_after, even after a newer authorisation, then lists it again.
    db = make_queue_db(tmp_path, [authorised(asked="2026-09-12T13:00:00Z")], [(1, cv_file(tmp_path), 0, None, None)])
    p = checkpoint_path(1, tmp_path)
    p.parent.mkdir(parents=True)
    data = {"state": "retry_later", "updated_at": "2026-09-12T12:00:00+00:00", "transient_failures": ["x"]}
    if retry_after is not None:
        data["retry_after"] = retry_after
    p.write_text(json.dumps(data))
    q = queue(tmp_path, db)
    if held:
        assert not q["ready"]
        assert q["held"] == [{"position_id": 1, "reason": "checkpoint_retry_later"}]
    else:
        assert q["ready"], q
        assert [x["position_id"] for x in q["positions"]] == [1]


def test_checkpoint_illeggibile_trattiene(tmp_path):
    db = make_queue_db(tmp_path, [authorised()], [(1, cv_file(tmp_path), 0, None, None)])
    p = checkpoint_path(1, tmp_path)
    p.parent.mkdir(parents=True)
    p.write_text("{ broken")
    q = queue(tmp_path, db)
    assert not q["ready"]
    assert q["held"] == [{"position_id": 1, "reason": "checkpoint_unreadable"}]


def test_un_checkpoint_in_corso_non_trattiene(tmp_path):
    """Un crash a metà compilazione deve riprendere, non restare fermo."""
    db = make_queue_db(tmp_path, [authorised()], [(1, cv_file(tmp_path), 0, None, None)])
    write_checkpoint(tmp_path, 1, "fill", "2026-09-12T12:00:00+00:00")
    assert queue(tmp_path, db)["ready"]


def test_tetto_giornaliero_chiude_la_coda(tmp_path):
    cv = cv_file(tmp_path)
    cfg = {**CONSENT_ON, "applications": {"auto_apply": {"enabled": True, "max_per_day": 1}}}
    conn_rows = [authorised(1), (2, "applied", URL, 1, ASKED, "user_web")]
    db = make_queue_db(tmp_path, conn_rows, [(1, cv, 0, None, None)])
    c = sqlite3.connect(db)
    c.execute(
        "INSERT INTO applications (position_id, cv_pdf_path, applied, applied_via, applied_at) "
        "VALUES (2, ?, 1, 'agent_closer', datetime('now', 'localtime'))",
        (cv,),
    )
    c.commit()
    c.close()
    q = queue(tmp_path, db, cfg)
    assert not q["ready"]
    assert q["reason"] == "daily_cap_reached"
    assert q["sent_today"] == 1


def test_un_invio_a_mano_non_consuma_il_tetto_del_closer(tmp_path):
    cv = cv_file(tmp_path)
    cfg = {**CONSENT_ON, "applications": {"auto_apply": {"enabled": True, "max_per_day": 1}}}
    db = make_queue_db(tmp_path, [authorised(1), (2, "applied", URL, 0, None, None)], [(1, cv, 0, None, None)])
    c = sqlite3.connect(db)
    c.execute(
        "INSERT INTO applications (position_id, applied, applied_via, applied_at) "
        "VALUES (2, 1, 'user_manual', datetime('now', 'localtime'))"
    )
    c.commit()
    c.close()
    assert queue(tmp_path, db, cfg)["ready"]


def test_cli_queue_esce_0_solo_se_qualcosa_puo_partire(tmp_path):
    cv = cv_file(tmp_path)
    cfg = str(write_config(tmp_path, CONSENT_ON))
    ready_db = make_queue_db(tmp_path, [authorised()], [(1, cv, 0, None, None)])
    env_home = {**os.environ, "JHT_HOME": str(tmp_path)}
    r = run_cli("queue", "--json", "--config", cfg, "--db", ready_db, env=env_home)
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout)["positions"][0]["position_id"] == 1

    empty = tmp_path / "empty"
    empty.mkdir()
    empty_db = make_queue_db(empty, [], [])
    r = run_cli("queue", "--config", cfg, "--db", empty_db, env=env_home)
    assert r.returncode == 1
    assert "queue_empty" in r.stderr


def _write_form_stop(tmp_path, pid, request):
    p = checkpoint_path(pid, tmp_path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"position_id": pid, "state": "blocked_human", "blocked_reason": "required_answer_missing",
                             "updated_at": "2026-09-12T12:00:00+00:00", "answer_request": request}))


@pytest.mark.parametrize(
    "request_fields, held",
    [
        ({"asked": False, "message_id": ""}, False),   # nobody asked: the CLOSER works it out
        ({"asked": True, "message_id": "9"}, True),    # asked: waits for the user's answer
        ({"message_id": "9"}, True),                   # checkpoint written before `asked`
        ({"asked": True, "message_id": ""}, True),     # marked asked: never released
        ({"message_id": ""}, True),                    # no mark at all: not provably unasked
        ({"asked": False, "message_id": "9"}, True),   # a row exists: it was asked
    ],
)
def test_una_domanda_di_form_mai_chiesta_non_trattiene_la_posizione(tmp_path, request_fields, held):
    db = make_queue_db(tmp_path, [authorised()], [(1, cv_file(tmp_path), 0, None, None)])
    _write_form_stop(tmp_path, 1, {"source_id": "closer-answer:1:x", "payload": {"key": "why us"}, **request_fields})
    q = queue(tmp_path, db)
    if held:
        assert q["held"] == [{"position_id": 1, "reason": "checkpoint_blocked_human"}]
    else:
        assert q["ready"], q
        assert [p["position_id"] for p in q["positions"]] == [1]


# ── CV layout hold (pdf_layout_check) ───────────────────────────────────────

import pdf_layout_check  # noqa: E402

# Imported before the suite's autouse stub replaces it for each test.
REAL_ANALYZE = pdf_layout_check.analyze


@pytest.fixture
def layout_check_on(monkeypatch):
    monkeypatch.setattr(pdf_layout_check, "analyze", REAL_ANALYZE)
    return monkeypatch


def test_un_cv_non_misurabile_non_parte_mai(tmp_path, layout_check_on):
    # A placeholder PDF: poppler cannot measure it, and without poppler neither.
    db = make_queue_db(tmp_path, [authorised()], [(1, cv_file(tmp_path), 0, None, None)])
    q = queue(tmp_path, db)
    assert not q["ready"]
    assert q["held"] == [{"position_id": 1, "reason": "cv_pdf_check_unavailable"}]


@pytest.mark.parametrize(
    "outcome, reason",
    [
        ({"ok": True, "reasons": []}, ""),
        ({"ok": False, "reasons": ["narrow_text"]}, "cv_pdf_layout_bad"),
        ({"ok": "yes"}, "cv_pdf_layout_bad"),
        (["not a report"], "cv_pdf_check_unavailable"),
        (pdf_layout_check.CheckError("pdftotext not found"), "cv_pdf_check_unavailable"),
        (RuntimeError("boom"), "cv_pdf_check_unavailable"),
    ],
)
def test_la_coda_trattiene_un_cv_dal_layout_rotto(tmp_path, layout_check_on, outcome, reason):
    def analyze(_path):
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    layout_check_on.setattr(pdf_layout_check, "analyze", analyze)
    cv = cv_file(tmp_path)
    db = make_queue_db(tmp_path, [authorised()], [(1, cv, 0, None, None)])
    q = queue(tmp_path, db)
    if reason:
        assert q["held"] == [{"position_id": 1, "reason": reason}]
    else:
        assert q["ready"] and q["positions"] == [{"position_id": 1, "url": URL, "cv_pdf_path": cv}]


def test_senza_il_modulo_di_controllo_nessun_cv_parte(tmp_path, layout_check_on):
    layout_check_on.setitem(sys.modules, "pdf_layout_check", None)
    layout_check_on.setitem(sys.modules, "shared.skills.pdf_layout_check", None)
    db = make_queue_db(tmp_path, [authorised()], [(1, cv_file(tmp_path), 0, None, None)])
    assert queue(tmp_path, db)["held"] == [{"position_id": 1, "reason": "cv_pdf_check_unavailable"}]


def test_un_cv_rigenerato_toglie_la_trattenuta_da_solo(tmp_path, layout_check_on):
    layout_check_on.setattr(
        pdf_layout_check, "analyze", lambda path: {"ok": b"full width" in Path(path).read_bytes(), "reasons": []}
    )
    cv = cv_file(tmp_path)
    db = make_queue_db(tmp_path, [authorised()], [(1, cv, 0, None, None)])
    assert queue(tmp_path, db)["held"] == [{"position_id": 1, "reason": "cv_pdf_layout_bad"}]
    Path(cv).write_bytes(b"%PDF-1.4 full width")  # the Scrittore renders it again
    assert queue(tmp_path, db)["ready"]


def test_uno_stop_del_flusso_sul_cv_non_trattiene_un_cv_rigenerato(tmp_path, layout_check_on):
    layout_check_on.setattr(pdf_layout_check, "analyze", lambda _path: {"ok": True, "reasons": []})
    db = make_queue_db(tmp_path, [authorised()], [(1, cv_file(tmp_path), 0, None, None)])
    for reason in ("cv_pdf_layout_bad", "cv_pdf_check_unavailable"):
        p = checkpoint_path(1, tmp_path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps({"position_id": 1, "state": "blocked_human", "blocked_reason": reason,
                                 "updated_at": "2026-09-12T12:00:00+00:00"}))
        assert queue(tmp_path, db)["ready"], reason
    p.write_text(json.dumps({"position_id": 1, "state": "blocked_human", "blocked_reason": "captcha",
                             "updated_at": "2026-09-12T12:00:00+00:00"}))
    assert queue(tmp_path, db)["held"] == [{"position_id": 1, "reason": "checkpoint_blocked_human"}]


def test_la_coda_lascia_la_preview_del_cv_rotto_una_volta_per_file(tmp_path, layout_check_on):
    import apply_gate

    renders = []

    def render(pdf, png):
        renders.append(Path(pdf))
        png.write_bytes(b"\x89PNG synthetic")
        return png

    layout_check_on.setattr(pdf_layout_check, "analyze", lambda _path: {"ok": False, "reasons": ["narrow_text"]})
    layout_check_on.setattr(pdf_layout_check, "render_preview", render)
    cv = cv_file(tmp_path)
    db = make_queue_db(tmp_path, [authorised()], [(1, cv, 0, None, None)])

    assert queue(tmp_path, db)["held"] == [{"position_id": 1, "reason": "cv_pdf_layout_bad"}]
    preview = apply_gate.cv_preview_path(1, tmp_path)
    assert preview == checkpoint_path(1, tmp_path).with_name("1.cv-page1.png")
    assert preview.read_bytes().startswith(b"\x89PNG") and preview.stat().st_mode & 0o077 == 0
    queue(tmp_path, db)
    assert len(renders) == 1  # up to date: not rendered again

    os.utime(cv, ns=(preview.stat().st_mtime_ns + 10**9,) * 2)  # a newer (still bad) CV
    queue(tmp_path, db)
    assert len(renders) == 2
    assert not list(preview.parent.glob(".*partial*"))


def test_una_preview_che_fallisce_non_cambia_la_trattenuta(tmp_path, layout_check_on):
    def render(_pdf, _png):
        raise pdf_layout_check.CheckError("pdftoppm not found")

    layout_check_on.setattr(pdf_layout_check, "analyze", lambda _path: {"ok": False, "reasons": ["narrow_text"]})
    layout_check_on.setattr(pdf_layout_check, "render_preview", render)
    db = make_queue_db(tmp_path, [authorised()], [(1, cv_file(tmp_path), 0, None, None)])
    assert queue(tmp_path, db)["held"] == [{"position_id": 1, "reason": "cv_pdf_layout_bad"}]



# ── tetto opzionale (ordine dell'operatore 2026-09-14: «non ci deve essere un massimo») ──


def _applied_by_closer(db, pids, cv):
    c = sqlite3.connect(db)
    for pid in pids:
        c.execute("INSERT INTO positions (id, status, url, apply_requested, apply_requested_at, apply_requested_by) "
                  "VALUES (?, 'applied', ?, 1, ?, 'user_web')", (pid, URL, ASKED))
        c.execute("INSERT INTO applications (position_id, cv_pdf_path, applied, applied_via, applied_at) "
                  "VALUES (?, ?, 1, 'agent_closer', datetime('now', 'localtime'))", (pid, cv))
    c.commit()
    c.close()


def test_senza_una_scelta_il_tetto_e_dieci_al_giorno_e_l_undicesima_aspetta_domani_autorizzata(tmp_path):
    import apply_gate

    cv = cv_file(tmp_path)
    cfg = {**CONSENT_ON, "applications": {"auto_apply": {"enabled": True, "max_web_per_day": 1000}}}
    config = write_config(tmp_path, cfg)
    db = make_queue_db(tmp_path, [authorised(1)], [(1, cv, 0, None, None)])
    _applied_by_closer(db, range(100, 109), cv)
    q = queue(tmp_path, db, cfg)
    assert q["ready"] and (q["max_per_day"], q["sent_today"], q["remaining_today"]) == (10, 9, 1)
    _applied_by_closer(db, [109], cv)
    q = queue(tmp_path, db, cfg)
    assert (q["ready"], q["reason"], q["remaining_today"]) == (False, "daily_cap_reached", 0)
    slot = apply_gate.reserve_daily_slot(1, "browser", config_path=config, db_path=db)
    assert (slot.allowed, slot.reason) == (False, "daily_cap_reached")
    assert position_verdict(1, db_path=db).allowed, "il tetto non toglie il sì"
    with sqlite3.connect(db) as conn:  # the day after: yesterday's sends no longer count
        conn.execute("UPDATE applications SET applied_at = datetime('now', 'localtime', '-1 day') WHERE applied = 1")
    assert queue(tmp_path, db, cfg)["ready"]


def test_un_null_scritto_dall_utente_toglie_il_tetto(tmp_path):
    auto = {"enabled": True, "max_per_day": None}
    cv = cv_file(tmp_path)
    # The cap of the applications authorised from the website is its own (see the tests at the end):
    # lifted here, so that this one is about the general cap only.
    cfg = {**CONSENT_ON, "applications": {"auto_apply": {**auto, "max_web_per_day": 1000}}}
    v = consent_verdict(path=write_config(tmp_path, cfg))
    assert v.allowed and v.context["max_per_day"] is None
    db = make_queue_db(tmp_path, [authorised(1)], [(1, cv, 0, None, None)])
    _applied_by_closer(db, range(100, 140), cv)  # 40 already sent today
    q = queue(tmp_path, db, cfg)
    assert q["ready"], q
    assert (q["max_per_day"], q["remaining_today"], q["sent_today"]) == (None, None, 40)
    cap = daily_cap_verdict(config_path=write_config(tmp_path, cfg), db_path=db)
    assert cap.allowed and (cap.context["max_per_day"], cap.context["remaining_today"]) == (None, None)


def test_un_tetto_configurato_resta_un_muro(tmp_path):
    cv = cv_file(tmp_path)
    cfg = {**CONSENT_ON, "applications": {"auto_apply": {"enabled": True, "max_per_day": 5, "max_web_per_day": 1000}}}
    db = make_queue_db(tmp_path, [authorised(1)], [(1, cv, 0, None, None)])
    _applied_by_closer(db, range(100, 104), cv)
    q = queue(tmp_path, db, cfg)
    assert q["ready"] and (q["max_per_day"], q["remaining_today"]) == (5, 1)
    _applied_by_closer(db, [104], cv)
    q = queue(tmp_path, db, cfg)
    assert (q["ready"], q["reason"], q["remaining_today"]) == (False, "daily_cap_reached", 0)
    assert not daily_cap_verdict(config_path=write_config(tmp_path, cfg), db_path=db).allowed


def test_tetto_non_valido_chiude_anche_coda_e_prenotazione(tmp_path):
    import apply_gate

    cv = cv_file(tmp_path)
    cfg = {**CONSENT_ON, "applications": {"auto_apply": {"enabled": True, "max_per_day": "abc"}}}
    db = make_queue_db(tmp_path, [authorised(1)], [(1, cv, 0, None, None)])
    q = queue(tmp_path, db, cfg)
    assert (q["ready"], q["reason"], q["positions"]) == (False, "consent_cap_invalid", [])
    slot = apply_gate.reserve_daily_slot(1, "email", config_path=write_config(tmp_path, cfg), db_path=db)
    assert (slot.allowed, slot.reason) == (False, "consent_cap_invalid")


# ── un CV bocciato chiede da solo di essere rifatto (application_rework) ──


@pytest.fixture
def rework_box(tmp_path, layout_check_on):
    import _db

    db = tmp_path / "jobs.db"
    conn = sqlite3.connect(db)
    conn.row_factory = sqlite3.Row
    _db.ensure_schema(conn)
    cv = tmp_path / "cv-1.pdf"
    cv.write_bytes(b"%PDF-1.4 squeezed")
    conn.execute(
        "INSERT INTO positions (id, title, company, url, status, apply_requested, apply_requested_at, apply_requested_by) "
        "VALUES (1, 'Synthetic role', 'Synthetic company', ?, 'ready', 1, ?, 'user_web')",
        (URL, ASKED),
    )
    conn.execute("INSERT INTO applications (position_id, cv_path, cv_pdf_path, applied) VALUES (1, '/synthetic/cv.md', ?, 0)", (str(cv),))
    conn.commit()
    conn.close()
    return tmp_path, str(db), cv, layout_check_on


def _flag(db):
    conn = sqlite3.connect(db)
    try:
        return conn.execute("SELECT write_requested, write_request_kind FROM positions WHERE id = 1").fetchone()
    finally:
        conn.close()


def test_un_cv_bocciato_accende_la_richiesta_allo_scrittore_una_volta(rework_box):
    home, db, cv, mp = rework_box
    mp.setattr(pdf_layout_check, "analyze", lambda path, **_: {"ok": b"full width" in Path(path).read_bytes(), "reasons": []})
    mp.setattr(pdf_layout_check, "render_preview", lambda pdf, png: png.write_bytes(b"png") and png)

    q = queue(home, db)
    assert q["held"] == [{"position_id": 1, "reason": "cv_pdf_layout_bad"}]
    assert q["cv_rework"] == [{"position_id": 1, "status": "requested", "reason": "cv_pdf_layout_bad"}]
    assert _flag(db) == (1, "cv")
    assert queue(home, db)["cv_rework"][0]["status"] == "already_requested"

    cv.write_bytes(b"%PDF-1.4 full width")  # the Scrittore renders it again
    q = queue(home, db)
    assert q["ready"] and "cv_rework" not in q


def test_nessuna_richiesta_se_il_controllo_non_e_disponibile(rework_box):
    home, db, _cv, mp = rework_box
    mp.setattr(pdf_layout_check, "analyze", lambda _p, **_: (_ for _ in ()).throw(pdf_layout_check.CheckError("no poppler")))
    q = queue(home, db)
    assert q["held"] == [{"position_id": 1, "reason": "cv_pdf_check_unavailable"}]
    assert "cv_rework" not in q and _flag(db)[0] == 0


def test_mai_una_richiesta_su_una_candidatura_con_invio_iniziato(rework_box):
    home, db, _cv, mp = rework_box
    mp.setattr(pdf_layout_check, "analyze", lambda _p, **_: {"ok": False, "reasons": ["narrow_text"]})
    p = checkpoint_path(1, home)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"position_id": 1, "state": "submit", "submit_started": True, "updated_at": ASKED}))
    q = queue(home, db)
    assert q["held"] == [{"position_id": 1, "reason": "earlier_send_unknown"}] and "cv_rework" not in q
    assert _flag(db)[0] == 0


def test_senza_il_modulo_la_trattenuta_resta_e_niente_si_rompe(rework_box):
    home, db, _cv, mp = rework_box
    mp.setattr(pdf_layout_check, "analyze", lambda _p, **_: {"ok": False, "reasons": ["narrow_text"]})
    mp.setitem(sys.modules, "application_rework", None)
    mp.setitem(sys.modules, "shared.skills.application_rework", None)
    q = queue(home, db)
    assert q["held"] == [{"position_id": 1, "reason": "cv_pdf_layout_bad"}]
    assert q["cv_rework"] == [{"position_id": 1, "status": "not_needed", "reason": "cv_rework_unavailable"}]
    assert _flag(db)[0] == 0


def test_la_richiesta_automatica_non_e_mai_manuale(rework_box):
    # The queue saw a bad layout, then the check became unmeasurable before the
    # request re-read it: only a manual request may go on without a measure.
    # (A new check function: a verdict is remembered per file content AND check.)
    home, db, _cv, mp = rework_box

    def gone(_p, **_):
        raise pdf_layout_check.CheckError("poppler gone")

    def analyze(_p, **_):
        mp.setattr(pdf_layout_check, "analyze", gone)
        return {"ok": False, "reasons": ["narrow_text"]}

    mp.setattr(pdf_layout_check, "analyze", analyze)
    mp.setattr(pdf_layout_check, "render_preview", lambda pdf, png: png.write_bytes(b"png") and png)
    q = queue(home, db)
    assert q["cv_rework"] == [{"position_id": 1, "status": "not_needed", "reason": "cv_pdf_check_unavailable"}]
    assert _flag(db)[0] == 0


# ── Il tetto giornaliero delle candidature autorizzate DAL SITO (22/10/2026) ──
# Il sito autorizza con la sola sessione; finché non c'è la conferma a due tempi
# (fase 5) il freno è qui, dove la candidatura parte. Vale per le sole posizioni
# con `apply_requested_by = user_web`; oltre il tetto restano in attesa, ancora
# autorizzate, fino a domani.
def _web_cfg(max_web=None, **auto):
    block = {"enabled": True, "mode": "authorised", **auto}
    if max_web is not None:
        block["max_web_per_day"] = max_web
    return {**CONSENT_ON, "applications": {"auto_apply": block}}


def _asked(n, by="user_web"):
    """`n` authorised positions, asked one minute apart, ids 1..n."""
    return [authorised(i, asked=f"2026-09-12T10:{i:02d}:00Z", by=by) for i in range(1, n + 1)]


def _cvs(tmp_path, n):
    cv = cv_file(tmp_path)
    return [(i, cv, 0, None, None) for i in range(1, n + 1)]


def test_il_tetto_del_sito_ha_un_default_prudente_e_si_configura(tmp_path):
    from apply_gate import DEFAULT_MAX_WEB_PER_DAY

    assert DEFAULT_MAX_WEB_PER_DAY == 5
    assert consent_verdict(_web_cfg()).context["max_web_per_day"] == 5
    assert consent_verdict(_web_cfg(max_web=2)).context["max_web_per_day"] == 2


@pytest.mark.parametrize("bad", [0, -1, "3", 2.5, True, None])
def test_un_tetto_del_sito_non_valido_chiude_il_cancello(tmp_path, bad):
    import apply_gate

    cfg = _web_cfg(max_per_day=None)
    cfg["applications"]["auto_apply"]["max_web_per_day"] = bad
    v = consent_verdict(cfg)
    assert (v.allowed, v.reason) == (False, "consent_cap_invalid")
    db = make_queue_db(tmp_path, _asked(1), _cvs(tmp_path, 1))
    q = queue(tmp_path, db, cfg)
    assert (q["ready"], q["reason"], q["positions"]) == (False, "consent_cap_invalid", [])
    slot = apply_gate.reserve_daily_slot(1, "email", config_path=write_config(tmp_path, cfg), db_path=db)
    assert (slot.allowed, slot.reason) == (False, "consent_cap_invalid")


def test_la_coda_prende_solo_i_primi_del_tetto_e_tiene_gli_altri_in_attesa(tmp_path):
    db = make_queue_db(tmp_path, _asked(7), _cvs(tmp_path, 7))
    q = queue(tmp_path, db, _web_cfg(max_per_day=None))
    assert q["ready"]
    assert [p["position_id"] for p in q["positions"]] == [1, 2, 3, 4, 5]
    assert q["held"] == [
        {"position_id": 6, "reason": "daily_web_cap_reached"},
        {"position_id": 7, "reason": "daily_web_cap_reached"},
    ]
    assert (q["max_web_per_day"], q["web_sent_today"], q["remaining_web_today"]) == (5, 0, 5)
    # the authorisation is not touched: they keep waiting
    conn = sqlite3.connect(db)
    assert conn.execute("SELECT COUNT(*) FROM positions WHERE apply_requested = 1").fetchone()[0] == 7
    conn.close()


def test_le_inviate_di_oggi_dal_sito_consumano_il_tetto(tmp_path):
    cv = cv_file(tmp_path)
    db = make_queue_db(tmp_path, _asked(2), _cvs(tmp_path, 2))
    _applied_by_closer(db, range(100, 104), cv)  # four sent today, authorised from the website
    q = queue(tmp_path, db, _web_cfg(max_per_day=None))
    assert [p["position_id"] for p in q["positions"]] == [1]
    assert q["held"] == [{"position_id": 2, "reason": "daily_web_cap_reached"}]
    assert (q["web_sent_today"], q["remaining_web_today"]) == (4, 1)


def test_quelle_del_desktop_non_consumano_il_tetto_del_sito_e_non_ne_sono_fermate(tmp_path):
    cv = cv_file(tmp_path)
    positions = _asked(2) + [authorised(3, asked="2026-09-12T10:03:00Z", by="user_local")]
    db = make_queue_db(tmp_path, positions, _cvs(tmp_path, 3))
    conn = sqlite3.connect(db)
    for pid in range(100, 105):  # five sent today, authorised from the desktop
        conn.execute("INSERT INTO positions (id, status, url, apply_requested, apply_requested_at, apply_requested_by) "
                     "VALUES (?, 'applied', ?, 1, ?, 'user_local')", (pid, URL, ASKED))
        conn.execute("INSERT INTO applications (position_id, cv_pdf_path, applied, applied_via, applied_at) "
                     "VALUES (?, ?, 1, 'agent_closer', datetime('now', 'localtime'))", (pid, cv))
    conn.commit()
    conn.close()
    q = queue(tmp_path, db, _web_cfg(max_web=2, max_per_day=None))
    assert q["web_sent_today"] == 0
    assert [p["position_id"] for p in q["positions"]] == [1, 2, 3]
    assert q["held"] == []


def test_se_tutte_sono_ferme_per_il_tetto_del_sito_la_coda_lo_dice(tmp_path):
    cv = cv_file(tmp_path)
    db = make_queue_db(tmp_path, _asked(1), _cvs(tmp_path, 1))
    _applied_by_closer(db, range(100, 105), cv)
    q = queue(tmp_path, db, _web_cfg(max_per_day=None))
    assert (q["ready"], q["reason"], q["positions"]) == (False, "daily_web_cap_reached", [])
    assert q["held"] == [{"position_id": 1, "reason": "daily_web_cap_reached"}]


def test_domani_il_tetto_riparte(tmp_path):
    cv = cv_file(tmp_path)
    db = make_queue_db(tmp_path, _asked(1), _cvs(tmp_path, 1))
    _applied_by_closer(db, range(100, 105), cv)
    conn = sqlite3.connect(db)
    conn.execute("UPDATE applications SET applied_at = datetime('now', 'localtime', '-1 day') WHERE position_id >= 100")
    conn.commit()
    conn.close()
    q = queue(tmp_path, db, _web_cfg(max_per_day=None))
    assert q["ready"] and [p["position_id"] for p in q["positions"]] == [1]
    assert q["web_sent_today"] == 0


def test_la_prenotazione_rifiuta_la_sesta_dal_sito_e_lascia_passare_il_desktop(tmp_path):
    import apply_gate

    positions = _asked(6) + [authorised(7, asked="2026-09-12T10:07:00Z", by="user_local")]
    db = make_queue_db(tmp_path, positions, _cvs(tmp_path, 7))
    cfg_path = write_config(tmp_path, _web_cfg(max_per_day=None))
    taken = [apply_gate.reserve_daily_slot(i, "browser", config_path=cfg_path, db_path=db) for i in range(1, 6)]
    assert [(v.allowed, v.reason) for v in taken] == [(True, "cap_reserved")] * 5
    sixth = apply_gate.reserve_daily_slot(6, "browser", config_path=cfg_path, db_path=db)
    assert (sixth.allowed, sixth.reason) == (False, "daily_web_cap_reached")
    assert (sixth.context["max_web_per_day"], sixth.context["web_sent_today"]) == (5, 5)
    # the same run for a position authorised from the desktop is not stopped by it
    seventh = apply_gate.reserve_daily_slot(7, "browser", config_path=cfg_path, db_path=db)
    assert (seventh.allowed, seventh.reason) == (True, "cap_reserved")
    # a slot given back (the send certainly did not happen) is a slot again
    assert apply_gate.release_daily_slot(taken[0].context["token"], db_path=db)
    assert apply_gate.reserve_daily_slot(6, "browser", config_path=cfg_path, db_path=db).allowed


def test_la_prenotazione_conta_nella_stessa_transazione_chi_arriva_insieme(tmp_path):
    import apply_gate

    db = make_queue_db(tmp_path, _asked(2), _cvs(tmp_path, 2))
    cfg_path = write_config(tmp_path, _web_cfg(max_web=1, max_per_day=None))
    first = apply_gate.reserve_daily_slot(1, "email", config_path=cfg_path, db_path=db)
    second = apply_gate.reserve_daily_slot(2, "email", config_path=cfg_path, db_path=db)
    assert first.allowed and (second.allowed, second.reason) == (False, "daily_web_cap_reached")


def _waiting_queue(n=2, cap=5):
    return {"max_web_per_day": cap, "held": [{"position_id": i, "reason": "daily_web_cap_reached"} for i in range(n)] + [{"position_id": 99, "reason": "url_missing"}]}


def test_l_avviso_del_tetto_del_sito_esce_una_volta_al_giorno(tmp_path):
    from apply_gate import web_cap_notice

    q = _waiting_queue(2, 5)
    assert web_cap_notice(q, tmp_path, today="2026-10-22") == {"waiting": 2, "max_web_per_day": 5}
    marker = tmp_path / "state" / "apply-web-cap-notified"
    assert marker.read_text() == "2026-10-22"
    assert web_cap_notice(q, tmp_path, today="2026-10-22") is None, "la seconda volta nello stesso giorno tace"
    assert web_cap_notice(_waiting_queue(3, 5), tmp_path, today="2026-10-22") is None
    assert web_cap_notice(q, tmp_path, today="2026-10-23") == {"waiting": 2, "max_web_per_day": 5}, "domani si riavvisa"


def test_nessun_avviso_se_nessuna_attende_il_tetto_del_sito(tmp_path):
    from apply_gate import web_cap_notice

    assert web_cap_notice({"max_web_per_day": 5, "held": [{"position_id": 1, "reason": "url_missing"}]}, tmp_path, today="2026-10-22") is None
    assert web_cap_notice({"held": []}, tmp_path, today="2026-10-22") is None
    assert not (tmp_path / "state").exists(), "senza attese non si scrive niente"


def test_l_avviso_non_si_ripete_se_il_segno_non_si_scrive(tmp_path):
    from apply_gate import web_cap_notice

    (tmp_path / "state").write_text("un file dove serve una cartella")
    assert web_cap_notice(_waiting_queue(), tmp_path, today="2026-10-22") is None


def test_la_cli_queue_porta_l_avviso_una_volta_sola(tmp_path):
    db = make_queue_db(tmp_path, _asked(7), _cvs(tmp_path, 7))
    cfg = write_config(tmp_path, _web_cfg(max_per_day=None))
    env = {**os.environ, "JHT_HOME": str(tmp_path / "home")}
    first = json.loads(run_cli("queue", "--json", "--config", str(cfg), "--db", db, env=env).stdout)
    assert first["web_cap_notice"] == {"waiting": 2, "max_web_per_day": 5}
    assert len(first["positions"]) == 5
    second = json.loads(run_cli("queue", "--json", "--config", str(cfg), "--db", db, env=env).stdout)
    assert "web_cap_notice" not in second and len(second["held"]) == 2


def test_l_avviso_del_notaio_mancante_e_una_volta_per_posizione_e_istante(tmp_path):
    from apply_gate import authorisation_unproven_notices

    db = tmp_path / "jobs.db"
    with sqlite3.connect(db) as conn:
        conn.execute("CREATE TABLE positions (id INTEGER PRIMARY KEY, apply_requested_at TEXT)")
        conn.executemany("INSERT INTO positions VALUES (?, ?)", [
            (7, "2026-10-23T18:00:00.000Z"),
            (8, "2026-10-23T18:01:00.000Z"),
        ])
    queue = {"held": [
        {"position_id": 7, "reason": "authorisation_unproven"},
        {"position_id": 8, "reason": "authorisation_unproven"},
        {"position_id": 9, "reason": "url_missing"},
    ]}
    assert authorisation_unproven_notices(queue, tmp_path, str(db)) == [
        {"position_id": 7, "apply_requested_at": "2026-10-23T18:00:00.000Z"},
        {"position_id": 8, "apply_requested_at": "2026-10-23T18:01:00.000Z"},
    ]
    assert authorisation_unproven_notices(queue, tmp_path, str(db)) == []
    with sqlite3.connect(db) as conn:
        conn.execute("UPDATE positions SET apply_requested_at = ? WHERE id = 7", ("2026-10-23T19:00:00.000Z",))
    assert authorisation_unproven_notices(queue, tmp_path, str(db)) == [
        {"position_id": 7, "apply_requested_at": "2026-10-23T19:00:00.000Z"},
    ]


# ── the day of the person, and the positions that use no cap ─────────────────


@pytest.fixture
def new_york(monkeypatch):
    import format_time

    monkeypatch.setenv("JHT_USER_TZ", "America/New_York")
    format_time._read_profile_timezone.cache_clear()
    yield format_time
    format_time._read_profile_timezone.cache_clear()


def test_the_day_starts_at_the_midnight_of_the_person_also_when_the_clock_changes(new_york):
    from datetime import datetime, timezone

    def day(*at):
        name, start, end = new_york.user_day(datetime(*at, tzinfo=timezone.utc))
        return name, start.strftime("%m-%d %H:%M"), (end - start).total_seconds() / 3600

    assert day(2026, 12, 15, 1) == ("2026-12-14", "12-14 05:00", 24)  # 20:00 of the 14th, already the 15th in UTC
    assert day(2026, 12, 15, 6) == ("2026-12-15", "12-15 05:00", 24)
    assert day(2026, 11, 1, 12)[2] == 25 and day(2026, 3, 8, 12)[2] == 23


def test_ten_sends_of_the_afternoon_still_count_in_the_evening_in_new_york(tmp_path, monkeypatch, new_york):
    """19:00 in New York is midnight UTC: the cap started again there, 20 sends in one day of the person."""
    import apply_gate
    from datetime import datetime, timezone

    evening = datetime(2026, 12, 15, 1, tzinfo=timezone.utc)
    real = new_york.user_day
    monkeypatch.setattr(new_york, "user_day", lambda now=None: real(now or evening))
    cfg = {**CONSENT_ON, "applications": {"auto_apply": {"enabled": True, "max_web_per_day": 1000}}}
    cv = cv_file(tmp_path)
    db = make_queue_db(tmp_path, [authorised(1)], [(1, cv, 0, None, None)])
    with sqlite3.connect(db) as conn:
        conn.execute("CREATE TABLE apply_cap_reservations (id INTEGER PRIMARY KEY, position_id INTEGER, channel TEXT, token TEXT, "
                     "state TEXT DEFAULT 'reserved', reserved_at TEXT, released_at TEXT)")
        for pid in range(100, 110):
            conn.execute("INSERT INTO apply_cap_reservations (position_id, channel, token, reserved_at) "
                         "VALUES (?, 'browser', ?, '2026-12-14T20:00:00.000Z')", (pid, str(pid)))
        conn.execute("INSERT INTO apply_cap_reservations (position_id, channel, token, reserved_at) "
                     "VALUES (200, 'browser', 'old', '2026-12-14T04:59:59.000Z')")  # 23:59 of the day before
    with sqlite3.connect(db) as conn:
        assert apply_gate._sent_today(conn) == 10
    assert queue(tmp_path, db, cfg)["reason"] == "daily_cap_reached"


def _cap_reached_with(tmp_path, *rows):
    cv = cv_file(tmp_path)
    cfg = {**CONSENT_ON, "applications": {"auto_apply": {"enabled": True, "max_per_day": 1, "max_web_per_day": 1000}}}
    db = make_queue_db(tmp_path, [authorised(pid) for pid, _ in rows], [(pid, cv, 0, None, None) for pid, _ in rows])
    with sqlite3.connect(db) as conn:
        for pid, url in rows:
            conn.execute("UPDATE positions SET url = ? WHERE id = ?", (url, pid))
    _applied_by_closer(db, [100], cv)
    return db, cfg


def test_at_the_cap_a_linkedin_position_is_still_prepared_and_the_others_wait(tmp_path):
    db, cfg = _cap_reached_with(tmp_path, (1, "https://es.linkedin.com/jobs/view/1"), (2, "https://jobs.lever.co/x/2"))
    q = queue(tmp_path, db, cfg)
    assert q["ready"] and [p["position_id"] for p in q["positions"]] == [1]
    assert q["held"] == [{"position_id": 2, "reason": "daily_cap_reached"}] and q["remaining_today"] == 0


def test_the_notice_of_the_cap_counts_only_what_will_be_sent(tmp_path, monkeypatch):
    import closer_notices

    monkeypatch.setenv("JHT_HOME", str(tmp_path))
    sent = []
    notifier = lambda **kwargs: sent.append(kwargs)  # noqa: E731
    db, cfg = _cap_reached_with(tmp_path, (1, "https://www.linkedin.com/jobs/view/1"), (2, "https://jobs.lever.co/x/2"))
    assert closer_notices.notify_daily_cap(notifier, today="2026-12-14", queue=queue(tmp_path, db, cfg)) == {"status": "sent", "count": 1}
    assert sent[0]["payload"] == {"position_ids": [2]}
    with sqlite3.connect(db) as conn:
        conn.execute("UPDATE positions SET apply_requested = 0 WHERE id = 2")
    assert closer_notices.notify_daily_cap(notifier, today="2026-12-15", queue=queue(tmp_path, db, cfg))["status"] == "empty"


def test_linkedin_positions_authorised_on_the_website_take_no_place_of_its_five(tmp_path):
    cv = cv_file(tmp_path)
    db = make_queue_db(tmp_path, [authorised(pid) for pid in range(1, 8)], [(pid, cv, 0, None, None) for pid in range(1, 8)])
    with sqlite3.connect(db) as conn:
        conn.execute("UPDATE positions SET apply_requested_by = 'user_web', url = 'https://jobs.lever.co/x/' || id")
        conn.execute("UPDATE positions SET url = 'https://lnkd.in/x' WHERE id <= 2")
    q = queue(tmp_path, db, {**CONSENT_ON, "applications": {"auto_apply": {"enabled": True}}})
    assert len(q["positions"]) == 7 and q["held"] == []


def test_a_yes_given_after_the_last_round_is_told_at_the_next_read_of_the_capitano(tmp_path, monkeypatch, capsys):
    import apply_gate
    import closer_notices

    db, cfg = _cap_reached_with(tmp_path, (2, "https://jobs.lever.co/x/2"))
    monkeypatch.setenv("JHT_HOME", str(tmp_path))
    sent = []
    monkeypatch.setattr(closer_notices, "_default_notifier", lambda **kwargs: sent.append(kwargs["message"]))
    config = str(write_config(tmp_path, cfg))
    for _ in range(3):
        assert apply_gate.main(["queue", "--config", config, "--db", db]) == 1
    assert len(sent) == 1, "once a day, at whatever tick"
    apply_gate.main(["queue", "--json", "--config", config, "--db", db])
    assert json.loads(capsys.readouterr().out.strip().splitlines()[-1])["reason"] == "daily_cap_reached"
