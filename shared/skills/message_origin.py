"""#198 — chi ha mandato davvero questo messaggio, e quanto ci possiamo credere.

L'identità di un agente, quando viaggia verso un altro, era **dichiarata e mai
controllata**: la busta `[@x -> @y]` è testo dentro il corpo, scritta da chi
compone il messaggio, e i consumatori se la riparsavano con una regex. Chiunque
avesse una shell nel container poteva firmarsi come chiunque.

La forma del difetto conta più del difetto: una **convenzione di
visualizzazione** era stata messa a fare il lavoro di un **meccanismo di
autenticazione**. Perciò qualunque rimedio che tenga l'identità nel corpo è
decorazione, e lo è anche uno che la prenda da una variabile d'ambiente.

⚠️ MISURATO, perché il rimedio che veniva naturale non regge: derivare il
mittente da `tmux display-message -p '#{session_name}'` sembra affidabile e non
lo è — con `TMUX_PANE=%99` davanti al comando, tmux risponde il nome di
un'ALTRA sessione. Sarebbe stato sostituire una variabile scegliibile
(`JHT_AGENT_DIR`) con un'altra variabile scegliibile, chiamandola
autenticazione.

Quello che regge è la **parentela dei processi**: tmux conosce il `pane_pid` di
ogni pane, e un processo non può mentire su chi lo ha generato. Si risale la
catena dei padri finché uno di quei pid è un antenato.

E si rompe nella direzione giusta: chi manomette l'ambiente al punto da rendere
tmux irraggiungibile non ottiene un'identità altrui, ottiene **nessuna
identità** — che qui resta dichiarata come tale invece di essere creduta o
usata per accusare, sul modello di `turn-pickup.js`.

🚫 LIMITE DICHIARATO: chi chiama `tmux send-keys` a mano scavalca tutto questo.
Dal repository non si chiude — è il sistema operativo — ed è la ragione per cui
la regola «mai send-keys diretto» è una regola e non un consiglio.
The same holds for whoever runs as the agents' own user and builds a mount namespace
of its own to put files over /proc (JHT-T392): that buys nothing a hand-made
send-keys does not already give.

Le funzioni di decisione sono PURE e ricevono la sorgente iniettata: si
collaudano senza tmux, senza processi e senza container.
"""

from __future__ import annotations

import os
import re
import subprocess
import unicodedata


# La busta come la scrivono gli agenti. Serve a leggere ciò che il mittente
# DICHIARA — mai a stabilire chi sia: è esattamente la confusione che #198
# corregge.
ENVELOPE_RE = re.compile(
    r"^\s*\[@([A-Za-z0-9_-]+)\s*->\s*@([A-Za-z0-9_-]+)\]"
)

# Mittenti che non sono agenti: nessuna sessione può esibirli, e chi li usa sta
# inoltrando per conto d'altri (il bridge Telegram consegna come `@utente`, il
# launcher come `@system`). Non sono un'identità verificata e non devono
# esserlo: sono un RELAY, e come tale vanno marcati.
RELAY_SENDERS = frozenset({"utente", "user", "sistema", "system", "bridge", "pacing"})

# Le origini che possono legittimamente inoltrare per conto d'altri. È una
# proprietà di DOVE si è, non di come ci si firma: senza questo elenco «relay»
# sarebbe una categoria che si ottiene dichiarandola, cioè nessuna difesa.
RELAY_ORIGINS = frozenset({"bridge", "pacing", "sentinella", "sentinella-worker"})

# ⚠️ QUI NON C'È UNA SCORCIATOIA, ed è stata provata e scartata dopo averla
# attaccata. I daemon del launcher (`tg-bridge.py`, `pacing-bridge.py`, …)
# partono con `setsid`, staccati da ogni pane: la risalita non li trova, quindi
# ogni messaggio che l'utente manda da Telegram esce `unverified`.
#
# Il rimedio ovvio era riconoscerli dalla riga di comando di un antenato. NON
# REGGE, misurato: `ps` classificava come «bridge» la shell che stava
# semplicemente CERCANDO la stringa `tg-bridge.py`. La cmdline la sceglie chi
# lancia il processo — `sleep 1 /app/.launcher/tg-bridge.py` basterebbe a
# ottenere il timbro del relay. Sarebbe stato rifare il difetto di #198 in un
# altro posto: un'identità che si ottiene DICHIARANDOLA.
#
# Ciò che regge, per un pane, è che a registrare il `pane_pid` è tmux — un
# terzo che il processo non controlla. Per i daemon quel terzo oggi non
# esiste, e inventarne uno debole sarebbe peggio che non averlo: l'unica
# strada pulita è che i bridge nascano dentro un'origine verificabile, il che
# è un cambiamento del launcher e non di questo modulo.
#
# Conseguenza dichiarata, non nascosta: i messaggi inoltrati dai daemon
# arrivano marcati `unverified`. È vero — quel mittente NON è verificabile — ma
# se resta così a lungo il marchio diventa rumore e si impara a ignorarlo.

# Gli esiti. `impersonation` è l'unico che blocca: dichiarare di essere un
# agente che esiste, non essendolo.
VERIFIED = "verified"
RELAYED = "relayed"
UNVERIFIED = "unverified"
IMPERSONATION = "impersonation"
UNSIGNED = "unsigned"
# JHT-T392: the person, writing from their own computer (`jht team chat`, `jht team send`, the app's chat). The
# only verdict a message signed `@utente` gets without a mark; see `host_exec_ancestry` for what it rests on.
PERSON = "person"
PERSON_SENDER = "utente"


# Il gioco può anteporre alla busta un blocco di contesto che compone lui (le risposte
# dell'onboarding dichiarate dall'utente): `[CONTESTO ONBOARDING LOCALE …]\n…\n[FINE
# CONTESTO]\n\n[@utente -> @x] [CHAT] <testo>` (vps_backend.gd, `_do_send_chat`). Il
# blocco lo scrive il gioco, il testo dopo la busta lo scrive l'utente. La forma è
# STRETTA: comincia con quella riga, finisce al PRIMO `[FINE CONTESTO]` seguito da una
# busta `@utente`. Chi ci scrive dentro non sposta il confine verso il proprio testo:
# può solo farne finire di più dentro il recinto.
CONTEXT_FRAME_RE = re.compile(
    r"\A(\[CONTESTO ONBOARDING LOCALE[^\n]*\]\n.*?\n\[FINE CONTESTO\]\n\n)(?=\[@utente\s*->)",
    re.DOTALL,
)


def split_context_frame(message):
    """`(blocco di contesto, resto)`; il blocco è '' se il messaggio non comincia con uno."""
    found = CONTEXT_FRAME_RE.match(message or "")
    if not found:
        return "", message or ""
    return found.group(1), (message or "")[found.end():]


# ── JHT-T21-b (review) · il verdetto si calcola su ciò che si LEGGE, non sui byte ──
# `^\s*[@x -> @y]` lavora sul testo grezzo: uno ZWSP o un ESC davanti alla busta non sono
# spazio, quindi la busta non veniva riconosciuta (`claimed=None`) e un agente poteva
# firmarsi «capitano» senza che nessuno se ne accorgesse — l'LLM che legge il pane non
# vede lo ZWSP, e il terminale non mostra l'ESC. Si salta il RUMORE iniziale, deciso da
# `external_content.leading_noise_length` (la lista unica degli invisibili e le categorie
# dei controlli). Non cambia un byte del messaggio: serve a trovare dove comincia la busta.
_NOISE_FALLBACK = frozenset({"Cc", "Cf", "Zl", "Zp", "Zs"})


def _noise_length(text):
    try:
        import sys as _sys

        here = os.path.dirname(os.path.abspath(__file__))
        if here not in _sys.path:
            _sys.path.insert(0, here)
        from external_content import leading_noise_length

        return leading_noise_length(text)
    except Exception:
        # Se la funzione non si carica il verdetto non deve diventare piu' cieco: si salta
        # almeno ESC e le categorie dei controlli e degli invisibili.
        i = 0
        while i < len(text) and (text[i] == "\x1b" or unicodedata.category(text[i]) in _NOISE_FALLBACK):
            i += 1
        return i


def _reading_view(text):
    """Il testo come lo legge il destinatario (vedi `external_content.reading_view`)."""
    try:
        import sys as _sys

        here = os.path.dirname(os.path.abspath(__file__))
        if here not in _sys.path:
            _sys.path.insert(0, here)
        from external_content import reading_view

        return reading_view(text)
    except Exception:
        # Se la funzione non si carica il verdetto non deve diventare piu' cieco: via ESC, i
        # controlli e gli invisibili (categorie Cc/Cf) da tutto il testo.
        return "".join(
            ch for ch in text.replace("\x1b", "")
            if ch in "\n\r\t" or unicodedata.category(ch) not in ("Cc", "Cf")
        )


# ── JHT-T22 · caratteri VISIBILI davanti alla busta o dentro la parentesi ─────────────────────
# Con i controlli del terminale tolti dal testo consegnato (strip_terminal_controls) restano forme
# che un LLM legge ancora come la busta di un collega, con un refuso: `[]@capitano -> …]`,
# `[P@capitano …`, `O[@capitano …`, `(B[@capitano …`, `31m[@capitano …`, `x[@capitano …`. Un agente
# poteva scriverle anche prima, senza nessun ESC. Quindi, sulla PRIMA riga: una busta preceduta da
# al massimo MAX_PREFIX caratteri non spazio, o con al massimo MAX_GAP caratteri fra «[» e «@», conta
# come una busta dichiarata (e se e' di un altro agente noto e' impersonation). Un «ciao [@capitano …»
# a meta' frase, o qualunque cosa sulle righe dopo la prima, resta una citazione.
MAX_PREFIX = 3
MAX_GAP = 2
NEAR_ENVELOPE_RE = re.compile(
    r"^[ \t]*[^\s]{0,%d}\[[^\n]{0,%d}@([A-Za-z0-9_-]+)\s*->\s*@([A-Za-z0-9_-]+)\]" % (MAX_PREFIX, MAX_GAP)
)


def _claim(view):
    view = _reading_view(view)
    view = view[_noise_length(view):]
    found = ENVELOPE_RE.match(view) or NEAR_ENVELOPE_RE.match(view)
    return found.group(1).lower() if found else None


def claimed_sender(message: str, raw: str | None = None) -> str | None:
    """Il mittente che il messaggio DICHIARA, o None se non c'è busta.

    `raw` e' il messaggio prima di togliere i controlli (se diverso): si guarda anche quello. Un
    verdetto che guarda piu' di un testo e' piu' severo, mai meno.

    Con un blocco di contesto davanti si guarda la busta che lo segue: altrimenti chi
    lo antepone a una firma falsa scavalcherebbe il controllo d'identità. Si guarda dopo il
    rumore iniziale (ZWSP, ESC, invisibili), e una busta con un breve prefisso visibile o un
    breve vuoto dopo «[» conta (vedi NEAR_ENVELOPE_RE).
    """
    name = _claim(split_context_frame(message)[1])
    if name is None and raw is not None and raw != message:
        name = _claim(split_context_frame(raw)[1])
    return name


def session_from_ancestry(pid, parent_of, pane_owner):
    """La sessione del pane in cui questo processo gira DAVVERO.

    `parent_of(pid)` e `pane_owner(pid)` sono iniettate: la prima dà il padre,
    la seconda la sessione se quel pid è il processo di un pane. Nessuna delle
    due si legge dall'ambiente, che è il punto.

    Il giro è limitato: una catena di padri circolare o troppo lunga non deve
    trasformarsi in un ciclo infinito dentro il trasporto dei messaggi.
    """
    seen = set()
    for _ in range(64):
        if pid is None or pid <= 1 or pid in seen:
            return None
        seen.add(pid)
        owner = pane_owner(pid)
        if owner:
            return owner
        pid = parent_of(pid)
    return None


# JHT-T348: the sessions of the team are named after its roles (`CAPITANO`, `SCOUT-1`, `CRITICO-S1`, `SENTINELLA-WORKER`).
# A pane with another name (a tmux the person opened on the host) is not an agent of the team.
TEAM_ROLES = ("analista", "assistente", "capitano", "closer", "critico", "dottore", "mantenitore", "mentor", "scorer",
              "scout", "scrittore", "sentinella")
_TEAM_SESSION_RE = re.compile(r"^(?:%s)(?:-[a-z0-9]+)*$" % "|".join(TEAM_ROLES))


def is_team_session(origin):
    """True when `origin` (a tmux session name) is one of the team's agents."""
    return bool(origin) and bool(_TEAM_SESSION_RE.match(str(origin).lower()))


def classify_sender(claimed, origin, known_agents, source="", host=False):
    """Quanto possiamo credere alla firma di questo messaggio.

    - `unsigned`      → nessuna busta: non c'è niente da credere né da negare;
    - `verified`      → chi dichiara di essere coincide con da dove arriva;
    - `relayed`       → si firma `utente`/`system`: sta inoltrando, non fingendo;
    - `impersonation` → dichiara un agente ESISTENTE che non è lui. È l'unico
                        caso che va fermato: è il difetto, in atto;
    - `unverified`    → l'origine non è derivabile. Non si accusa e non si
                        crede: si dichiara;
    - `person`        → signed `utente`, from no pane, and `host` is true: the
                        caller showed that the message was typed on the person's
                        computer (`written_on_the_persons_computer`).

    ⚠️ Un mittente dichiarato che non corrisponde a nessuna sessione viva NON è
    un'impersonazione provata — potrebbe essere un agente spento, o un nome
    scritto male. Resta `unverified`: accusare su un'assenza è il modo di
    trasformare una difesa in un generatore di falsi allarmi.
    """
    known = {str(name).lower() for name in (known_agents or ())}
    origin = origin.lower() if origin else None
    if claimed is None:
        return VERIFIED if origin else UNSIGNED
    claimed = claimed.lower()
    if claimed in RELAY_SENDERS:
        # ⚠️ Firmarsi `utente` è il bersaglio PIÙ prezioso che esista, molto più
        # che impersonare un pari: un agente che crede di leggere un ordine
        # dell'operatore fa cose che a un collega non concederebbe. Se `relayed`
        # si ottenesse dichiarandolo, avremmo chiuso la porta dei pari e
        # lasciato aperta quella che vale di più.
        if origin is None:
            # Un daemon fuori da tmux (il bridge Telegram) non è verificabile:
            # non lo si blocca — spegnerebbe la corsia dell'utente — ma non
            # ottiene il timbro del relay. Resta non verificato, e chi legge lo
            # vede scritto addosso al messaggio.
            # JHT-T392: unless the process came in from the host with exec, which no agent can do from inside.
            return PERSON if host and claimed == PERSON_SENDER else UNVERIFIED
        if origin in RELAY_ORIGINS:
            return RELAYED
        if source == CONSOLE_SOURCE and not is_team_session(origin):
            # JHT-T348: the person's own terminal. `jht team chat` run from a tmux of theirs on the host signs `@utente`
            # from a pane that is not an agent of the team: not an agent wearing the person, not a relay either. Asking
            # for the console does not help an agent: from its own pane it is still the case below.
            return UNVERIFIED
        # Un agente vivo che si firma «utente» sta impersonando l'operatore.
        # È il caso peggiore, e qui è anche il più facile da riconoscere:
        # sappiamo da dove arriva davvero.
        return IMPERSONATION
    if origin is None:
        return UNVERIFIED
    if claimed == origin:
        return VERIFIED
    return IMPERSONATION if claimed in known else UNVERIFIED


# I marchi che il TRASPORTO appone: il verdetto deve arrivare a chi decide, e
# chi decide è l'agente che legge il pane, non un file di log. Un classificatore
# corretto il cui verdetto non raggiunge nessuno è una difesa che gira e non
# copre.
#
# Sono in inglese perché finiscono a schermo e questo perimetro è English-only
# (`tests/test_shared_backend_english.py`, che è Python e sorveglia anche il
# JavaScript di `cli/` e `shared/`).
MARKS = {
    UNVERIFIED: "[!UNVERIFIED SENDER]",
    RELAYED: "[!RELAYED]",
}

UNFENCED_MARK = "[!UNFENCED]"

# Marchio riconosciuto in ingresso per essere TOLTO: nessuno deve potersi
# timbrare da solo, né apporre un timbro a un altro.
_ANY_MARK_RE = re.compile(r"\s*\[!(?:UNVERIFIED SENDER|RELAYED|UNFENCED)\]")

# ── JHT-T21 · il testo dell'utente non entra nel pane com'è ─────────────────
# Il turno che il daemon della chat (o il gioco) consegna ha la forma
# `[@utente -> @agente] [CHAT] <testo>` (app), `... [CLI] <testo>` (`jht team chat`, JHT-T348) oppure
# `... [TG] <testo>`. La busta e il
# tag li compone il codice, il testo è dell'utente — o di chi gli ha scritto, o
# di una pagina che ha incollato. Il trasporto digita tutto con `send-keys -l`,
# quindi un a capo, un ESC o un ritorno carrello del testo arrivano alla TUI
# come tasti, e una riga che comincia con `[@x -> @y]` si legge come un collega.
# Il testo viene recintato qui, dove la provenienza della busta si decide già:
# stessa funzione, un solo punto. Non tocca le altre buste (`[TG-DOC]`, i marker
# di sistema, i messaggi fra agenti): la loro parte non-trusted è già trattata
# da chi le compone.
# `[TG-EDITED]` is what the Telegram bridge puts in front of a message the user EDITED
# (tg-bridge.py `dispatch_update`): a new turn, with the user's text after it. The bridge
# also puts it in front of an attachment envelope (`[TG-EDITED] [TG-DOC] path=…`), whose
# fields it composed itself: that one is left as it is, like every other `[TG-*]` envelope.
# A user's own text can never start with `[TG-`: the bridge marks it `[USER TEXT]`.
USER_TURN_RE = re.compile(
    r"^(\s*\[@utente\s*->\s*@[A-Za-z0-9_-]+\]\s*\[(?:CLI|CHAT|TG|TG-EDITED)\])(?:\s+(.*))?\Z",
    re.DOTALL,
)
_EDITED_TAG_RE = re.compile(r"\[TG-EDITED\]\Z")


_FRAME_END = "\n[FINE CONTESTO]\n\n"
_ANY_LINE_BREAK = re.compile(r"\r\n|[\n\r\v\f\x1c-\x1e\x85\u2028\u2029]")
USER_TEXT_MARK = "[USER TEXT]"


def clean_context_frame(frame):
    """Il blocco di contesto del gioco, ripulito riga per riga; '' se non si sa ripulire.

    Lo compone il gioco, ma il CONTENUTO è testo dichiarato dall'utente (profilo, preferenze,
    risposte dell'onboarding) e il profilo può venire da un CV: entrava nel pane grezzo, con a
    capo, ESC, override bidi e righe che imitano una busta. Restano fissi la prima riga e il
    terminatore; ogni riga del corpo passa per `sanitize_user_text` (una riga, invisibili tolti
    con la lista unica, marcatori finti disinnescati) e una che comincia con `[` — dove una
    busta finta sarebbe credibile — porta davanti `[USER TEXT]`, come fa il bridge. Un blocco
    legittimo (righe di testo e di elenco) esce identico.
    """
    if not frame:
        return frame
    try:
        import sys as _sys

        here = os.path.dirname(os.path.abspath(__file__))
        if here not in _sys.path:
            _sys.path.insert(0, here)
        from external_content import sanitize_user_text

        first, _, rest = frame.partition("\n")
        body = rest[: len(rest) - len(_FRAME_END)]
        lines = []
        for line in _ANY_LINE_BREAK.split(body):
            clean = sanitize_user_text(line)
            lines.append(f"{USER_TEXT_MARK} {clean}" if clean.startswith("[") else clean)
        return sanitize_user_text(first) + "\n" + "\n".join(lines) + _FRAME_END
    except Exception:
        return ""


def fence_user_turn_message(message):
    """Il messaggio con il testo dell'utente recintato; gli altri, identici."""
    frame, rest = split_context_frame(message)
    found = USER_TURN_RE.match((rest or "")[_noise_length(rest or ""):])
    if not found:
        return message
    head, text = found.group(1), found.group(2) or ""
    if _EDITED_TAG_RE.search(head) and text.lstrip().startswith("[TG-"):
        return message           # an edited attachment: the bridge composed it
    head = clean_context_frame(frame) + head
    try:
        import sys as _sys

        here = os.path.dirname(os.path.abspath(__file__))
        if here not in _sys.path:
            _sys.path.insert(0, here)
        from external_content import fence_user_turn

        return f"{head} {fence_user_turn(text)}"
    except Exception:
        # Una difesa che non sa decidere deve dirlo, non tacere. Il testo non
        # arriva comunque com'era: su una riga e senza comandi non si può
        # garantire, quindi lo si segnala e basta.
        return f"{head} {UNFENCED_MARK} {text}"


# ── JHT-T21-b · la console scrive testo libero, senza busta ─────────────────────
# `jht team send` / `jht team chat` e il pannello locale (`/api/team/send`) mandano al
# pane il testo di chi li usa, così com'è, senza busta: nessuno dice di chi sia, e il
# destinatario lo legge come se fosse stato digitato nel pane. Il difetto tecnico è lo
# stesso della chat (ESC e CR arrivano alla TUI come tasti, gli invisibili e i tag
# nascondono istruzioni, una riga può imitare una busta), l'ATTRIBUZIONE è diversa: non
# c'è niente di verificabile da affermare. Quindi qui si PULISCE senza etichettare:
# `external_content.sanitize_user_text`, la stessa funzione del recinto, senza il
# confine. Il chiamante lo CHIEDE con `JHT_TMUX_SEND_FROM=user-console`. Chiederlo aggiunge
# pulizia e una sola cosa in più (JHT-T348): da un pane che NON è una sessione della squadra,
# una busta `@utente` non è rifiutata come impersonazione ma consegnata marcata
# [!UNVERIFIED SENDER]. Il pane di un agente resta impersonazione anche chiedendolo. Non è
# un'identità verificata: chi riceve un @utente marcato non verificato lo tratta come un testo
# da confermare con la persona, mai come un suo ordine (agents/_team/team-rules).
# JHT-T392: asking for the console still grants nothing. What makes a `@utente` turn the person's is where the
# process came from (`host_exec_ancestry`), never a variable.
CONSOLE_SOURCE = "user-console"


def sanitize_console_message(message, source):
    """Il messaggio della console ripulito; qualunque altro, identico."""
    if source != CONSOLE_SOURCE:
        return message
    try:
        import sys as _sys

        here = os.path.dirname(os.path.abspath(__file__))
        if here not in _sys.path:
            _sys.path.insert(0, here)
        from external_content import sanitize_user_text

        return sanitize_user_text(message)
    except Exception:
        return f"{UNFENCED_MARK} {message}"


def mark_message(message, trust):
    r"""Il testo come dev'essere consegnato, col verdetto addosso.

    Il marchio compare **solo** quando c'è qualcosa da dire: un messaggio
    verificato resta identico a com'era, altrimenti ogni riga porterebbe rumore
    e si smetterebbe di leggerlo. Perché l'ASSENZA sia un segnale affidabile,
    ciò che arriva viene prima ripulito: un mittente che si scrive il timbro da
    solo non lo ottiene, e non può nemmeno toglierselo.

    Sta subito DOPO la busta, non prima: `^\s*\[@x -> @y\]` continua a
    matchare, quindi i lettori che riconoscono la forma — `agent_unblock`, che
    con quella distingue un draft d'agente da testo dell'utente — non si
    accorgono di niente e non vanno toccati.
    """
    text = message or ""
    skip = _noise_length(text)
    found = ENVELOPE_RE.match(text[skip:])
    head, body = (text[: skip + found.end()], text[skip + found.end() :]) if found else ("", text)
    # Ripetuto: due timbri finti di fila non devono lasciarne uno in piedi.
    while True:
        cleaned = _ANY_MARK_RE.sub("", body, count=1)
        if cleaned == body:
            break
        body = cleaned
    mark = MARKS.get(trust)
    if not mark:
        return f"{head}{body}" if found else body
    if found:
        return f"{head} {mark}{body}"
    return f"{mark} {body.lstrip()}"


# ── sorgenti reali: sottili per costruzione, così la decisione resta pura ────

def _run(argv):
    # JHT-T392: a tmux or a ps that does not answer in time, or is not there, is «no answer», not a crash. A
    # crash here left the transport with no verdict at all, and the message went in with no mark.
    try:
        return subprocess.run(
            argv, text=True, capture_output=True, timeout=5, check=False
        )
    except (OSError, subprocess.SubprocessError):
        return subprocess.CompletedProcess(argv, 1, "", "")


def tmux_pane_owners():
    """`{pane_pid: sessione}` di ogni pane vivo, in minuscolo.

    Un fallimento di tmux non è un'identità: restituisce vuoto, e da lì la
    classificazione scende a `unverified`.
    """
    done = _run(["tmux", "list-panes", "-a", "-F", "#{pane_pid} #{session_name}"])
    owners = {}
    if done.returncode != 0:
        return owners
    for line in done.stdout.splitlines():
        pid, _, session = line.partition(" ")
        if pid.isdigit() and session.strip():
            owners[int(pid)] = session.strip().lower()
    return owners


def parent_of(pid):
    done = _run(["ps", "-o", "ppid=", "-p", str(pid)])
    value = done.stdout.strip()
    return int(value) if value.isdigit() else None


def verified_origin(pid):
    """L'origine da cui il messaggio parte davvero, o None."""
    owners = tmux_pane_owners()
    if not owners:
        return None
    return session_from_ancestry(pid, parent_of, owners.get)


# ── JHT-T392 · the person's own computer ────────────────────────────────────────────────────────────────────────
# `jht team chat`, `jht team send` and the app's chat reach the container with `docker exec` / `podman exec`, sign
# `@utente` and come from no pane: they were always [!UNVERIFIED SENDER], and an agent told not to act on that
# mark asked for a confirmation that arrived with the same mark. What tells them from an agent is, again, the
# parentage of the processes. A process the engine starts with exec has, at the top of its chain of parents, a
# process whose parent is 0 (it is outside the pid namespace of the container) and that is NOT pid 1. Whatever
# is born inside (a pane, a setsid, a double fork, the orphan an exec left behind) ends at pid 1. Measured with
# Docker and with rootless Podman on the real image; an agent has no way to start a process whose parent is 0.
#
# The chain is read from /proc, so the reading is guarded:
#   - every hop comes from a real procfs (`fstatfs`) and carries the pid that was asked: a file put over
#     /proc, or the entry of another process bound over this one, does not pass;
#   - in a pid namespace of its own `os.getpid()` is a number of that namespace while /proc is still the
#     container's, so the climb would start from somebody else's process: /proc/self must be this very pid and
#     the process must have one pid only (`NSpid`);
#   - a parent can die and its pid be used again while climbing: the chain is read twice, with the start time
#     of every process, and the two readings must be the same;
#   - if tmux does not answer nobody knows whether a pane is among the parents: nothing is granted.
# Any doubt is the verdict of before. And the caller has to say that the text was received in this very call
# (`JHT_TMUX_SEND_DIRECT=1`): a process that came in with exec but delivers a text it read from a file the agents
# can write (the queue of the chat, a relay) does not say so. The variable can only withhold: without the
# parentage it grants nothing.
HOST_EXEC = "host-exec"
DIRECT_ENV = "JHT_TMUX_SEND_DIRECT"
_PROC_SUPER_MAGIC = 0x9FA0
_PF_KTHREAD = 0x00200000
_PERSON_TAG_RE = re.compile(r"\[(?:CLI|CHAT)\]\Z")


def is_person_turn(message):
    """True for `[@utente -> @x] [CLI] …` and `… [CHAT] …`: what the terminal and the app send for the person."""
    rest = split_context_frame(message)[1] or ""
    found = USER_TURN_RE.match(rest[_noise_length(rest):])
    return bool(found) and bool(_PERSON_TAG_RE.search(found.group(1)))


def _procfs_text(path):
    """The text of a file that IS on a procfs, else None."""
    try:
        import ctypes

        fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_CLOEXEC", 0))
    except Exception:
        return None
    try:
        buffer = ctypes.create_string_buffer(256)
        if ctypes.CDLL(None, use_errno=True).fstatfs(fd, buffer) != 0:
            return None
        if ctypes.c_long.from_buffer(buffer).value != _PROC_SUPER_MAGIC:
            return None
        return os.read(fd, 65536).decode("utf-8", "replace")
    except Exception:
        return None
    finally:
        os.close(fd)


def proc_entry(pid, read=_procfs_text):
    """What /proc says of `pid`: `{pid, ppid, start, kernel, nspids}`, or None when it cannot be trusted."""
    status, stat = read(f"/proc/{int(pid)}/status"), read(f"/proc/{int(pid)}/stat")
    if not status or not stat:
        return None
    fields = {}
    for line in status.splitlines():
        key, _, value = line.partition(":")
        fields[key] = value.strip()
    try:
        own, ppid = int(fields["Pid"]), int(fields["PPid"])
        nspids = tuple(int(value) for value in fields["NSpid"].split())
        # the name of the process is between brackets and may hold anything: the numbers come after the LAST one
        rest = stat[stat.rindex(")") + 1:].split()
        if int(stat.split(" ", 1)[0]) != own or int(rest[1]) != ppid:
            return None
        flags, start = int(rest[6]), int(rest[19])
    except (KeyError, ValueError, IndexError):
        return None
    if own != pid or not nspids:
        return None
    return {"pid": own, "ppid": ppid, "start": start, "kernel": bool(flags & _PF_KTHREAD), "nspids": nspids}


def _self_link():
    try:
        return int(os.readlink("/proc/self"))
    except (OSError, ValueError):
        return None


def _parents(pid, entry):
    """`[(pid, ppid, start, kernel), …]` from `pid` up to the process whose parent is 0, or None."""
    chain, seen = [], set()
    for _ in range(64):
        if not isinstance(pid, int) or pid <= 0 or pid in seen:
            return None
        seen.add(pid)
        found = entry(pid)
        if not found or found.get("pid") != pid:
            return None
        chain.append((pid, found["ppid"], found["start"], found["kernel"]))
        if found["ppid"] == 0:
            return chain
        pid = found["ppid"]
    return None


def host_exec_ancestry(pid, entry=proc_entry, self_link=_self_link, own_pid=os.getpid):
    """The pids from `pid` up to the process the HOST started in this container with exec, or None.

    None is every other case: a chain that ends at pid 1 (born inside), one that cannot be read whole, a pid
    namespace of our own, a chain that changed between two readings.
    """
    try:
        me = own_pid()
        mine = entry(me)
        if self_link() != me or not mine or tuple(mine["nspids"]) != (me,):
            return None
        first = _parents(pid, entry)
        if not first or first[0][0] != pid:
            return None
        top = first[-1]
        if top[0] == 1 or top[1] != 0 or any(hop[3] for hop in first):
            return None
        if _parents(pid, entry) != first:
            return None
        return [hop[0] for hop in first]
    except Exception:
        return None


def written_on_the_persons_computer(pid, message, panes, direct, ancestry=host_exec_ancestry):
    """True when this `@utente` turn was typed on the person's computer and handed to us in this very call.

    `panes` is `{pane_pid: session}` as tmux gave it: empty means tmux did not answer, and then nobody knows
    whether one of our parents is a pane.
    """
    if not direct or not panes or not is_person_turn(message):
        return False
    chain = ancestry(pid)
    return bool(chain) and not any(hop in panes for hop in chain)


def inspect_message(pid, message, raw=None, source="", direct=False, ancestry=host_exec_ancestry):
    """`(trust, claimed, origin)` con una sola interrogazione a tmux.

    Le sessioni vive escono dalla stessa lettura dei pane: chiederle due volte
    aprirebbe una finestra in cui l'elenco cambia fra un controllo e l'altro.
    """
    panes = tmux_pane_owners()
    origin = session_from_ancestry(pid, parent_of, panes.get) if panes else None
    claimed = claimed_sender(message, raw)
    host = (origin is None and claimed == PERSON_SENDER
            and written_on_the_persons_computer(pid, message, panes, direct, ancestry))
    trust = classify_sender(claimed, origin, set(panes.values()), source, host)
    return trust, claimed, HOST_EXEC if trust == PERSON else origin


def strip_controls(message):
    """Il messaggio senza ESC, sequenze complete e controlli: quello che il CLI ricevera' davvero."""
    try:
        import sys as _sys

        here = os.path.dirname(os.path.abspath(__file__))
        if here not in _sys.path:
            _sys.path.insert(0, here)
        from external_content import strip_terminal_controls

        return strip_terminal_controls(message)
    except Exception:
        # Senza la funzione si tolgono almeno ESC e controlli: meglio un testo piu' povero che grezzo.
        return "".join(
            ch for ch in str(message or "")
            if ch in "\n\t" or not (ord(ch) < 0x20 or ord(ch) == 0x7F or 0x80 <= ord(ch) <= 0x9F)
        )


def prepare_message(message, source=""):
    """Il messaggio come verra' consegnato, prima di ogni verdetto: senza controlli del terminale
    (fra agenti un ESC non ha nessun uso legittimo, un log colorato resta leggibile), poi recintato
    o ripulito."""
    cleaned = strip_controls(message)
    delivered = fence_user_turn_message(cleaned)
    if delivered == cleaned:     # not a chat envelope: the console may ask for it to be cleaned
        delivered = sanitize_console_message(cleaned, source)
    return delivered


def main(argv):
    """Uso dal trasporto: verdetto sulla prima riga, messaggio marcato sotto.

    Esce sempre 0: a decidere se fermare l'invio è il chiamante, che è l'unico
    a sapere cosa sta consegnando. Un helper che esce non-zero verrebbe
    inghiottito da un `|| true` e la difesa sparirebbe senza rumore.
    """
    message = argv[1] if len(argv) > 1 else ""
    # Si ripulisce PRIMA di giudicare: la pulizia può far comparire una busta che il
    # controllo, sul testo grezzo, non vedeva (uno ZWSP davanti), e il verdetto deve
    # valere per ciò che verrà davvero consegnato.
    source = os.environ.get("JHT_TMUX_SEND_FROM", "")
    delivered = prepare_message(message, source)
    trust, claimed, origin = inspect_message(os.getpid(), delivered, message, source,
                                             direct=os.environ.get(DIRECT_ENV) == "1")
    # Prima riga il verdetto, dal resto il messaggio come va consegnato. Un
    # solo giro: chiedere due volte aprirebbe una finestra in cui l'elenco dei
    # pane cambia fra il controllo e la marcatura.
    print(f"{trust}\t{claimed or ''}\t{origin or ''}")
    print(mark_message(delivered, trust), end="")
    return 0


if __name__ == "__main__":
    import sys

    raise SystemExit(main(sys.argv))
