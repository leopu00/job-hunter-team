"""Configurazione pytest per la suite Job Hunter Team QA."""
import os
import shutil
import subprocess
import tempfile

import pytest

# The screens of the CLI follow the language of the system (LC_ALL, LANG): the tests read their English, so they run
# with the system's language off, as on the CI, and not with the one of the computer of whoever runs them.
os.environ["LC_ALL"] = "C.UTF-8"
# The writers of the database (db_insert, db_update) wake an idle agent of the role through tmux when one exists. A test
# that writes must never reach a real session of the computer that runs it, nor start a process that outlives the
# test: the wake is off for the whole suite (the tests of event_wake pass their own environment).
os.environ["JHT_EVENT_WAKE"] = "0"
# T325 A: no test starts the detached office/logo step of db_update (it would call Nominatim and company sites).
os.environ["JHT_POSITION_ENRICH"] = "0"
# The installers stop on a Mac and on Windows for now (refuse_unsupported_platform): the tests of what they do there are our
# own tests. tests/test_installer_linux_only.py builds its environment without this.
os.environ["JHT_ALLOW_UNSUPPORTED_PLATFORM"] = "1"
# No test counts as an installation (count_new_install). tests/test_install_count.py builds its environment without this.
os.environ["JHT_NO_INSTALL_COUNT"] = "1"


def pytest_configure(config):
    config.addinivalue_line(
        "markers",
        "slow: test che creano risorse reali (venv, processi pesanti) — "
        "skippabili con pytest -m 'not slow'",
    )


# ── Una fetta della raccolta (gate Windows a job paralleli) ──────────────
#
# `JHT_TEST_SLICE=k/n` (k da 0 a n-1) tiene solo i test di posto k, k+n, k+2n... della raccolta: n job con k diverso
# provano insieme tutta la raccolta, ognuno una parte, e nessun test si perde ne' si ripete. Il giro e' per posto e non
# per file perche' i test lenti stanno in pochi file, uno accanto all'altro (le varianti di una stessa prova). I test
# fuori dalla fetta si tolgono dalla lista SENZA dirli «deselected»: la riga finale di una fetta e' «N passed», e il
# gate legge quella. Con xdist ogni worker raccoglie tutto e tiene la stessa fetta: l'ordine della raccolta e' uguale.
def pytest_collection_modifyitems(config, items):
    spec = os.environ.get("JHT_TEST_SLICE", "").strip()
    if not spec:
        return
    try:
        k, n = (int(part) for part in spec.split("/"))
    except ValueError:
        raise pytest.UsageError(f"JHT_TEST_SLICE must be k/n, got {spec!r}")
    if n < 1 or not 0 <= k < n:
        raise pytest.UsageError(f"JHT_TEST_SLICE must be k/n with 0 <= k < n, got {spec!r}")
    items[:] = [item for index, item in enumerate(items) if index % n == k]


# ── I deselezionati nella riga finale anche con pytest-xdist ─────────────
#
# Con xdist la raccolta la fanno i worker, e la riga finale del controller
# perde «38 deselected»: il conto che il job pytest della CI deve stampare
# uguale a quello in un processo solo. Ogni worker raccoglie tutta la suite e
# deseleziona gli stessi test; il primo che chiude passa il suo numero al
# controller, che lo rimette fra le statistiche del riepilogo.
_deselected_here = 0


def pytest_deselected(items):
    global _deselected_here
    _deselected_here += len(items)


def pytest_sessionfinish(session):
    workeroutput = getattr(session.config, "workeroutput", None)
    if workeroutput is not None:
        workeroutput["jht_deselected"] = _deselected_here


@pytest.hookimpl(optionalhook=True)
def pytest_testnodedown(node, error):
    config = node.config
    count = getattr(node, "workeroutput", {}).get("jht_deselected")
    if not count or getattr(config, "_jht_deselected_reported", False):
        return
    config._jht_deselected_reported = True
    reporter = config.pluginmanager.get_plugin("terminalreporter")
    if reporter is not None:
        reporter.stats.setdefault("deselected", []).extend([None] * count)


# ── Nessun server tmux sopravvive alla sessione (T74) ────────────────────
#
# I test con un tmux vero prendono la cartella da private_tmux.private_dir().
# All'avvio si chiudono i server dei giri uccisi (cartelle il cui processo non
# c'è più); alla fine della sessione ogni server ancora acceso sotto le nostre
# cartelle viene chiuso e la sessione FALLISCE con l'elenco: un test che
# lascia un server è un difetto del test, anche se è verde. Con xdist ogni
# worker controlla le sue cartelle, e l'errore arriva al controller come
# errore di teardown.
def pytest_sessionstart(session):
    import private_tmux

    stale = private_tmux.sweep_stale()
    if stale:
        print(f"\nchiusi {len(stale)} server tmux lasciati da giri interrotti: {', '.join(stale)}")


@pytest.fixture(scope="session", autouse=True)
def no_tmux_server_outlives_the_session():
    import private_tmux

    yield
    left = private_tmux.leftovers(private_tmux.made_dirs())
    if left:
        pytest.fail(
            f"{len(left)} server tmux ancora accesi a fine sessione (chiusi ora): " + ", ".join(left),
            pytrace=False,
        )


# ── Un bash che ESEGUE davvero, non solo che esiste ─────────────────────
#
# Perché serve: su un host Windows con WSL installato, il primo `bash` del PATH
# è `C:\WINDOWS\system32\bash.EXE`, cioè il launcher di WSL. Avviato da un
# processo Windows quel bash parte, stampa, e supera qualunque controllo di
# presenza — ma non riesce a forkare: la command substitution torna vuota, le
# redirezioni su file non creano niente, e i binari esterni non vengono
# eseguiti restituendo comunque rc 0. Un test comportamentale che ci gira
# sopra non fallisce perché il codice è rotto: fallisce perché l'interprete
# non ha eseguito niente. Osservato dal vivo: `jht_timeout 1 sleep 5` che
# risponde `rc=0` dopo 0 secondi e fa concludere che il tetto non scatta,
# mentre con git-bash gli stessi test sono verdi.
#
# È la stessa lezione già pagata da questo repo due volte — la fixture
# `isolated_jht_home` qui sotto, e la nota nel `.gitattributes` sui `.tsx`:
# «un gate che sembra rosso qui e verde in CI è il modo migliore per imparare
# a non fidarsi del gate». Un rosso fantasma vale meno di zero.
#
# La sonda quindi non chiede "esiste un bash?" ma "questo bash esegue?", e lo
# chiede in un modo che il launcher WSL non può superare per sbaglio: un
# marker su stdout non basterebbe (`echo` è un builtin e funziona anche là).
# Servono tre cose insieme, tutte rotte nel caso WSL: una command
# substitution che sopravvive al fork, un file scritto e riletto, e un binario
# esterno il cui exit code arriva indietro.
_BASH_PROBE = r"""
d="$(mktemp -d)" || exit 1
[ -n "$d" ] || exit 1
printf ok >"$d/probe" || exit 1
[ "$(cat "$d/probe")" = ok ] || exit 1
/bin/sh -c 'exit 7'
[ "$?" -eq 7 ] || exit 1
rm -rf "$d" 2>/dev/null || true
echo JHT-BASH-CAPABLE
"""

_BASH_CACHE = {}


def _bash_candidates():
    """I bash da provare, in ordine di preferenza e senza duplicati.

    `JHT_TEST_BASH` è la via di fuga: chi sa quale interprete vuole lo impone
    senza dipendere dall'ordine del PATH.
    """
    seen = set()
    for candidate in _raw_bash_candidates():
        if not candidate:
            continue
        key = os.path.normcase(os.path.abspath(candidate))
        if key in seen or not os.path.isfile(candidate):
            continue
        seen.add(key)
        yield candidate


def _raw_bash_candidates():
    yield os.environ.get("JHT_TEST_BASH")
    yield shutil.which("bash")
    # Ogni altro bash del PATH: il primo può essere il launcher WSL e il
    # secondo quello buono.
    for entry in os.environ.get("PATH", "").split(os.pathsep):
        if not entry:
            continue
        for name in ("bash.exe", "bash"):
            yield os.path.join(entry, name)
    # Git for Windows porta il suo bash ma non sempre lo mette in PATH.
    # Derivato dall'installazione di git invece che scritto a mano: un path
    # assoluto hardcoded sarebbe specifico di una macchina.
    git = shutil.which("git")
    if git:
        git_root = os.path.dirname(os.path.dirname(git))
        for relative in (("bin", "bash.exe"), ("usr", "bin", "bash.exe")):
            yield os.path.join(git_root, *relative)


def _is_capable(bash: str) -> bool:
    if bash in _BASH_CACHE:
        return _BASH_CACHE[bash]
    try:
        result = subprocess.run(
            [bash, "-c", _BASH_PROBE],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=30,
        )
        capable = "JHT-BASH-CAPABLE" in (result.stdout or "")
    except (OSError, subprocess.SubprocessError):
        capable = False
    _BASH_CACHE[bash] = capable
    return capable


@pytest.fixture(scope="session")
def any_bash():
    """Un bash qualsiasi, per ciò che NON richiede il fork (`bash -n`).

    La verifica sintattica legge un file e non esegue niente, quindi funziona
    anche col launcher WSL: gatarla sulla capacità di eseguire farebbe perdere
    copertura reale dove copertura ce n'è.
    """
    for candidate in _bash_candidates():
        return candidate
    pytest.skip("nessun bash trovato su questo host")


@pytest.fixture(scope="session")
def capable_bash():
    """Un bash che esegue davvero, per i test comportamentali.

    Skip esplicito — non fallimento — se nessun candidato passa la sonda: un
    host senza un interprete utilizzabile non è una regressione del codice
    sotto test.
    """
    # Un override che punta a un path inesistente non deve essere ignorato in
    # silenzio: chi lo ha impostato crederebbe di stare testando con quello.
    override = os.environ.get("JHT_TEST_BASH")
    if override and not os.path.isfile(override):
        pytest.skip(f"JHT_TEST_BASH punta a un path inesistente: {override}")
    tried = []
    for candidate in _bash_candidates():
        if _is_capable(candidate):
            return candidate
        tried.append(candidate)
    pytest.skip(
        "nessun bash in grado di eseguire comandi esterni "
        f"(provati: {tried or 'nessuno'}); su Windows il `bash` del PATH puo' "
        "essere il launcher WSL, che non forka se avviato da un processo "
        "Windows. Imponi un interprete con JHT_TEST_BASH=<path>."
    )


# ── JHT_HOME isolato per l'intera sessione ──────────────────────────────
#
# Perché serve: le skill risolvono i loro path da `$JHT_HOME` con fallback su
# `~/.jht`, cioè sull'installazione REALE di chi lancia i test. Due conseguenze
# spiacevoli, entrambe viste dal vivo:
#
#   1. I test leggevano il profilo candidato vero della macchina. Da quando lo
#      Scorer ha il gate "niente profilo → niente score" (2026-07-24),
#      `db_insert.py score` passava in locale (profilo presente) e falliva in
#      CI (profilo assente): sei test rossi che non dicevano niente sul codice,
#      solo su chi li stava eseguendo. Emerso al primo giro del job pytest in
#      CI, il 2026-07-25.
#   2. Un test distratto potrebbe scrivere dentro `~/.jht` dell'utente.
#
# La fixture punta `JHT_HOME` a una directory temporanea che contiene un
# profilo candidato **minimo ma valido** (target_role + un secondo segnale: i
# due requisiti di shared/skills/profile_gate.py). Chi vuole testare il gate
# con un profilo assente o rotto sovrascrive `JHT_HOME` per conto suo — è
# quello che fa già tests/test_score_profile_gate.py.
_MINIMAL_PROFILE = """\
# Profilo minimo generato dalla suite di test (tests/conftest.py).
# Non è un profilo reale: serve solo a superare il gate minimo dello Scorer.
target_role: Backend Engineer
name: Test Candidate
location: Remote
skills:
  - python
  - sql
experience_years: 5
"""


@pytest.fixture(scope="session", autouse=True)
def placeholder_pdfs_pass_the_layout_check_in_subprocesses():
    """The same pass for CLIs the suite spawns: a sitecustomize in the test tree."""
    fixture = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures", "pdf_layout_pass")
    previous = os.environ.get("PYTHONPATH")
    os.environ["PYTHONPATH"] = fixture + (os.pathsep + previous if previous else "")
    yield
    if previous is None:
        os.environ.pop("PYTHONPATH", None)
    else:
        os.environ["PYTHONPATH"] = previous


@pytest.fixture(autouse=True)
def placeholder_pdfs_pass_the_layout_check(request, monkeypatch):
    """The suite attaches placeholder PDFs that poppler cannot measure.

    Production has no switch for the CV layout check (`apply_gate.cv_layout_hold`):
    here the check itself is replaced in-process with a pass. Tests of the check
    use the real functions (`pdf_layout_check.REAL_ANALYZE` in their module, or
    their own stub); `test_pdf_layout_check.py` is left untouched.
    """
    if request.node.module.__name__.endswith("test_pdf_layout_check"):
        yield
        return
    import sys

    skills = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "shared", "skills")
    if skills not in sys.path:
        sys.path.insert(0, skills)
    import pdf_layout_check

    monkeypatch.setattr(pdf_layout_check, "analyze", lambda _path, **_kw: {"ok": True, "reasons": []})
    yield


@pytest.fixture(autouse=True)
def every_flag_is_recorded_in_the_broker(request, monkeypatch):
    """The suite has no broker: by default the register says yes to every flag the tests write
    (tests/fixtures/pdf_layout_pass/suite_notary.py). The tests of the register and of the gate's
    use of it talk to a real notary; they are left untouched."""
    if request.node.module.__name__.endswith(("test_apply_notary_gate", "test_broker_notary")):
        yield
        return
    import sys

    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for path in (os.path.join(root, "shared", "skills"), os.path.join(root, "tests", "fixtures", "pdf_layout_pass")):
        if path not in sys.path:
            sys.path.insert(0, path)
    import apply_notary
    import suite_notary

    monkeypatch.setattr(apply_notary, "call", suite_notary.call)
    # A page filled with `page.set_content` is `about:blank`: it claims for a stand-in company site.
    flow = sys.modules.get("apply_flow_engine") or sys.modules.get("apply_flow")
    claimer = getattr(flow, "_default_authorisation_claimer", None)
    if claimer is not None:
        monkeypatch.setattr(
            flow, "_default_authorisation_claimer",
            lambda *, position_id, url: claimer(position_id=position_id, url=suite_notary.claim_page_url(url)),
        )
    yield


@pytest.fixture(autouse=True)
def company_pages_wait_three_seconds_for_a_form(monkeypatch):
    """The CLOSER gives a company page 10 s to build its form; tests give it 3.

    Both waits are paid in full exactly when nothing ever renders, which is
    the outcome many tests assert: a dozen of them spent 10 s each on it in
    CI. The longest late render a test builds is 1.5 s
    (test_generic_flow_hook.py, which already used 3 s for its flows), so
    3 s still proves that a late form is waited for.
    """
    import sys

    skills = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "shared", "skills")
    if skills not in sys.path:
        sys.path.insert(0, skills)
    import apply_flow
    import apply_generic

    monkeypatch.setattr(apply_flow.ApplicationFlow, "GENERIC_RENDER_WAIT_MS", 3_000)
    monkeypatch.setattr(apply_generic.GenericRecipe, "FORM_WAIT_MS", 3_000)
    yield


@pytest.fixture(scope="module")
def module_chromium():
    """One headless Chromium per test module.

    Every CLOSER test used to start Playwright and launch a browser of its
    own: a few hundred launches per run, the largest single cost of the job.
    The isolation that matters is per test and comes from the browser context
    (cookies, storage, routes), which `chromium` below closes after each one.

    The runtime stays up until the module ends, so a test in the same module
    cannot start a second `sync_playwright()`: such a module keeps a browser
    of its own instead of using this.
    """
    playwright = pytest.importorskip("playwright.sync_api")
    with playwright.sync_playwright() as runtime:
        launched = runtime.chromium.launch(headless=True)
        yield launched
        launched.close()


@pytest.fixture
def chromium(module_chromium):
    """The module's browser, with every context the test opened closed after it."""
    yield module_chromium
    for context in list(module_chromium.contexts):
        context.close()


@pytest.fixture
def chromium_per_test():
    """A browser of the test's own, for modules that also run `sync_playwright()`
    inside their tests. Such a module overrides `chromium` with this one."""
    playwright = pytest.importorskip("playwright.sync_api")
    with playwright.sync_playwright() as runtime:
        launched = runtime.chromium.launch(headless=True)
        yield launched
        launched.close()


@pytest.fixture(scope="session", autouse=True)
def isolated_jht_home():
    if os.environ.get("JHT_TESTS_KEEP_HOME") == "1":
        # Via di fuga per chi vuole deliberatamente girare contro la propria
        # installazione (debug di un caso reale).
        yield os.environ.get("JHT_HOME")
        return

    previous = os.environ.get("JHT_HOME")
    with tempfile.TemporaryDirectory(prefix="jht-tests-home-") as home:
        profile_dir = os.path.join(home, "profile")
        os.makedirs(profile_dir, exist_ok=True)
        with open(
            os.path.join(profile_dir, "candidate_profile.yml"),
            "w",
            encoding="utf-8",
        ) as f:
            f.write(_MINIMAL_PROFILE)
        os.environ["JHT_HOME"] = home
        try:
            yield home
        finally:
            if previous is None:
                os.environ.pop("JHT_HOME", None)
            else:
                os.environ["JHT_HOME"] = previous


@pytest.fixture(autouse=True)
def fresh_source_rate_state():
    """The shared request cap and pause per source (source_rate.py) live in `$JHT_HOME/state`, and that directory lasts the
    whole session: a test that makes a fake site answer 403 would otherwise suspend that site for the tests that come after."""
    home = os.environ.get("JHT_HOME")
    if home:
        for name in ("source-rate.json", "source-rate.lock"):
            try:
                os.remove(os.path.join(home, "state", name))
            except OSError:
                pass
    yield


@pytest.fixture(autouse=True)
def fresh_dedup_skip_log():
    """db_insert remembers the URLs it refused as duplicates in `$JHT_HOME/logs/scout-dedup.log`, and that directory lasts the whole
    session: a test that refuses a URL would otherwise refuse it again in the test after, which builds the same rows from scratch."""
    home = os.environ.get("JHT_HOME")
    if home:
        try:
            os.remove(os.path.join(home, "logs", "scout-dedup.log"))
        except OSError:
            pass
    yield


# ── Un disco sano e FINTO per i test che lanciano launcher, wrapper o CLI ─────
#
# `start-agent.sh`, `jht team start` e `jht upgrade` rifiutano con `disk_low`
# sotto il 3% di spazio libero. Lo spazio libero e' della macchina su cui il
# test gira, non del codice: senza un disco finto lo stesso test sarebbe verde
# o rosso a seconda del volume (un Mac al 4% o un runner pieno). La fixture
# mette nei sottoprocessi del test: un `df` finto davanti nel PATH (wrapper), un
# `sitecustomize` che finge `os.statvfs` (host_vitals.py, dal launcher) e un
# preload che finge `fs.statfsSync` (CLI Node, via NODE_OPTIONS). Il codice di
# produzione non ha nessun gancio di test. `pct` si cambia con
# `healthy_disk(pct)`: la fixture ritorna una funzione.
_HEALTHY_DISK_SITECUSTOMIZE = '''
import os
_pct = float(os.environ.get("FAKE_DISK_FREE_PCT", "50"))
def _fake(path):
    total = 1_000_000
    free = int(total * _pct / 100)
    return os.statvfs_result((4096, 4096, total, free, free, 100, 50, 50, 0, 255))
os.statvfs = _fake
'''

_HEALTHY_DISK_NODE_PRELOAD = '''import fs from "node:fs";
const pct = Number(process.env.FAKE_DISK_FREE_PCT ?? 50);
fs.statfsSync = () => {
  const blocks = 1000000;
  const bavail = Math.floor((blocks * pct) / 100);
  return { bsize: 4096, blocks, bfree: bavail, bavail };
};
'''

_HEALTHY_DISK_DF = '''#!/bin/sh
pct="${FAKE_DISK_FREE_PCT:-50}"
total=1048576000
avail=$((total * pct / 100))
printf 'Filesystem 1024-blocks Used Available Capacity Mounted on\\n'
printf '/dev/fake %s %s %s 1%% /\\n' "$total" "$((total - avail))" "$avail"
'''


@pytest.fixture
def healthy_disk(monkeypatch, tmp_path_factory):
    """Disco finto e sano (50% libero) per i sottoprocessi del test.

    Ritorna `set_free_pct(pct)` per portarlo a un'altra percentuale.
    """
    from pathlib import Path

    base = Path(tmp_path_factory.mktemp("healthy-disk"))
    (base / "bin").mkdir()
    df = base / "bin" / "df"
    df.write_text(_HEALTHY_DISK_DF, encoding="utf-8")
    df.chmod(0o755)
    (base / "py").mkdir()
    (base / "py" / "sitecustomize.py").write_text(_HEALTHY_DISK_SITECUSTOMIZE, encoding="utf-8")
    preload = base / "fake-statfs.mjs"
    preload.write_text(_HEALTHY_DISK_NODE_PRELOAD, encoding="utf-8")

    monkeypatch.setenv("PATH", f"{base / 'bin'}{os.pathsep}{os.environ.get('PATH', '')}")
    old_py = os.environ.get("PYTHONPATH")
    monkeypatch.setenv("PYTHONPATH", f"{base / 'py'}{os.pathsep}{old_py}" if old_py else str(base / "py"))
    old_node = os.environ.get("NODE_OPTIONS", "")
    monkeypatch.setenv("NODE_OPTIONS", f"{old_node} --import {preload.as_uri()}".strip())
    monkeypatch.setenv("FAKE_DISK_FREE_PCT", "50")

    def set_free_pct(pct):
        monkeypatch.setenv("FAKE_DISK_FREE_PCT", str(pct))

    return set_free_pct
