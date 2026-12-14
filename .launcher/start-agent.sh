#!/usr/bin/env bash
# .launcher/start-agent.sh — Avvia un singolo agente del Job Hunter Team
# Uso: ./start-agent.sh <ruolo> [istanza] [mode]
#
# Ruoli: capitano, scout, analista, scorer, scrittore, critico, sentinella, assistente, closer
# Istanza: numero per agenti multipli (es: scout 1 → SCOUT-1) e per il
# Critico effimero posseduto dallo Scrittore (critico 1 → CRITICO-S1)
# Mode: default|fast (default se omesso)
#
# Il template CLAUDE.md viene copiato da agents/<ruolo>/<ruolo>.md nel workspace.
set -euo pipefail

# PATH robusto: senza questo, quando un agente Codex/Claude chiama
# `bash /app/.launcher/start-agent.sh scout 1` da dentro la sua TUI, il
# sub-shell eredita il PATH minimale della shell login (/usr/local/bin:
# /usr/bin:/bin:...) — manca /jht_home/.npm-global/bin dove vivono
# codex/claude/kimi, e lo script esce con "codex: command not found".
# Esportiamo esplicitamente sempre i path dei CLI qui.
export PATH="/app/agents/_tools:/opt/jht-deps/bin:/opt/jht-deps/npm-global/bin:/opt/jht-deps/python/bin:/jht_home/.npm-global/bin:/home/jht/.local/bin:${PATH:-/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin}"

DEV_TEAM_DIR="$(cd "$(dirname "$0")" && pwd)"
source "$DEV_TEAM_DIR/config.sh"
source "$DEV_TEAM_DIR/tui-helpers.sh"
# jht_kill_by_marker / jht_daemon_log — singleton dei daemon detached e log
# sotto $JHT_HOME/logs con rotazione (vedi daemon-lib.sh).
source "$DEV_TEAM_DIR/daemon-lib.sh"
# jht_spawn_user_locale — la cascata del locale utente, condivisa con
# spawn-doctor.sh/spawn-maintainer.sh: viveva qui e loro non la vedevano,
# quindi Dottore e Mantenitore restavano in inglese su ogni installazione.
source "$DEV_TEAM_DIR/spawn-lib.sh"
source "$DEV_TEAM_DIR/role-models.sh"

if [ -z "${1:-}" ]; then
  echo "Usage: $0 <role> [instance] [mode]"
  echo ""
  echo "Available roles:"
  echo "  capitano        → CAPITANO         (Job Hunter pipeline coordinator)"
  echo "  scout       → SCOUT-N      (Finds job openings)"
  echo "  analista    → ANALISTA-N   (Analyzes job descriptions and companies)"
  echo "  scorer      → SCORER-N     (Calculates match scores)"
  echo "  scrittore   → SCRITTORE-N  (Writes CVs and cover letters)"
  echo "  critico     → CRITICO[-SN] (CV quality review; SN is Writer-owned)"
  echo "  sentinella  → SENTINELLA   (Monitors token usage and rate limits)"
  echo "  assistente  → ASSISTENTE   (Helps the user navigate the platform)"
  echo "  closer      → CLOSER-1     (Sends the applications the user authorised)"
  echo ""
  echo "Examples:"
  echo "  $0 capitano              → start CAPITANO"
  echo "  $0 scout 1           → start SCOUT-1"
  echo "  $0 scrittore 2 fast  → start SCRITTORE-2 in fast mode"
  echo "  $0 critico 2         → start CRITICO-S2 via configured provider"
  echo "  $0 assistente        → start ASSISTENTE"
  exit 1
fi

ROLE="$1"
INSTANCE="${2:-}"
MODE="${3:-default}"

# ── Una riga strutturata per ogni tentativo di spawn ────────────────────────
# Il chiamante puo' perdere o troncare stdout/stderr; questa traccia vive nel
# bind mount di $JHT_HOME e viene scritta dalla trap anche quando `set -e`
# interrompe lo script in un punto che non ha un proprio ramo d'errore. Una
# sola riga conclusiva per invocazione evita di dover ricostruire coppie
# attempt/result fra processi concorrenti.
JHT_SPAWN_TRACE="$(jht_daemon_log spawn-attempts.jsonl)"
# The tmux server and every agent descend from this script: with the memory gone the kernel must pick THEM, not the person's
# session manager (a 7.7 GB server lost dbus, systemd --user, conmon and the container to the OOM killer). Raising the score is
# the one change a process may make to itself; any failure is ignored. Same as raiseOomScore() in the pid1.
if [ -w /proc/self/oom_score_adj ] && [ "$(cat /proc/self/oom_score_adj 2>/dev/null || echo 1000)" -lt 500 ] 2>/dev/null; then
  echo 500 > /proc/self/oom_score_adj 2>/dev/null || true
fi
# Le TUI esportano JHT_AGENT_NAME: una chiamata diretta del Capitano o di una
# skill conserva quindi il proprio autore anche senza un wrapper intermedio.
# I processi deterministici impostano invece JHT_SPAWN_SRC esplicitamente.
JHT_SPAWN_SOURCE="${JHT_SPAWN_SRC:-${JHT_AGENT_NAME:-unknown}}"
_spawn_started_s="$(date -u +%s)"
_spawn_flock_wait_s=0
_spawn_stage="role_validation"
# Prima che il ruolo sia validato non esiste ancora il nome tmux canonico.
# Questo valore viene sostituito da SESSION appena jht_spawn_session_name ha
# risposto; resta comunque azionabile sui rifiuti precoci.
SESSION="$ROLE${INSTANCE:+-$INSTANCE}"

_spawn_json_escape() {
  local value="${1:-}"
  # ROLE and source can arrive before validation. Strip ASCII control bytes
  # so even a hostile/local invocation cannot corrupt the JSONL framing.
  value="$(printf '%s' "$value" | LC_ALL=C tr -d '\000-\037')"
  value="${value//\\/\\\\}"
  value="${value//\"/\\\"}"
  value="${value//$'\n'/\\n}"
  value="${value//$'\r'/\\r}"
  value="${value//$'\t'/\\t}"
  printf '%s' "$value"
}

# `flock` sa dire solo che il tempo e' scaduto. Per rispondere alla domanda
# operativa (chi lo tiene?) leggiamo procfs senza lsof/fuser, assenti
# dall'immagine slim. Solo comm, PID ed eta': niente cmdline, che potrebbe
# contenere dati dell'utente. Tutto best-effort: una procfs non leggibile non
# deve trasformare un timeout gia' diagnosticato in un secondo errore.
_spawn_lock_holder() {
  local lock="$1" proc_root="${JHT_SPAWN_PROC_ROOT:-/proc}"
  local p pid fd target process started now age
  now="$(date -u +%s 2>/dev/null)" || now=0
  for p in "$proc_root"/[0-9]*; do
    [ -d "$p" ] || continue
    pid="${p##*/}"
    # La funzione gira in una command substitution: $$ resta il PID del
    # parent, mentre BASHPID identifica la subshell che esegue la scansione.
    # Entrambe possono avere aperto fd 9, ma nessuna possiede il lock fallito.
    if [ "$pid" = "$$" ] || [ "$pid" = "${BASHPID:-$$}" ]; then
      continue
    fi
    for fd in "$p"/fd/*; do
      target="$(readlink "$fd" 2>/dev/null)" || continue
      [ "$target" = "$lock" ] || continue
      process="$(head -n 1 "$p/comm" 2>/dev/null | cut -c1-64)"
      process="${process//$'\t'/ }"
      process="${process//\"/}"
      [ -n "$process" ] || process="unknown"
      started="$(stat -c %Y "$p" 2>/dev/null \
        || stat -f %m "$p" 2>/dev/null \
        || true)"
      case "$started" in
        ''|*[!0-9]*) printf 'pid=%s process=%s age=unknown' "$pid" "$process" ;;
        *)
          age=$((now - started))
          [ "$age" -ge 0 ] 2>/dev/null || age=0
          printf 'pid=%s process=%s age=%ss' "$pid" "$process" "$age"
          ;;
      esac
      return 0
    done
  done
  return 0
}

ROLE_REFUSALS_HELPER="/app/shared/skills/role_refusals.py"
[ -f "$ROLE_REFUSALS_HELPER" ] || ROLE_REFUSALS_HELPER="$DEV_TEAM_DIR/../shared/skills/role_refusals.py"
CAPTAIN_BOOT_HELPER="/app/shared/skills/captain_boot.py"
[ -f "$CAPTAIN_BOOT_HELPER" ] || CAPTAIN_BOOT_HELPER="$DEV_TEAM_DIR/../shared/skills/captain_boot.py"

_role_refusal_unavailable() {
  local marker_dir="${JHT_HOME:-/jht_home}/logs/role-refusals-unavailable"
  (umask 077; mkdir -p "$marker_dir" && [ ! -L "$marker_dir" ] && [ ! -L "$marker_dir/$ROLE.flag" ] && printf 'unavailable\n' > "$marker_dir/$ROLE.flag") 2>/dev/null || true
  echo "[role-refusals] notice could not be updated" >&2 || true
  return 0
}

jht_role_model_ready() {
  jht_timeout 3 python3 "$ROLE_REFUSALS_HELPER" ready --session "$SESSION" >/dev/null 2>&1
}

_spawn_on_exit() {
  local rc=$? now duration timestamp
  # Evita ricorsione se una futura modifica introducesse un `exit` qui.
  trap - EXIT
  # T362 13/15: only a refused start writes this private, per-role notice.
  # Fixed reason codes only; never capture stderr or the user's text.
  if [ "$rc" -eq 75 ] || { [ "$rc" -ne 0 ] && [ -n "${_role_refusal_reason:-}" ]; }; then
    jht_timeout 3 python3 "$ROLE_REFUSALS_HELPER" record "$ROLE" "${_role_refusal_reason:-unknown}" >/dev/null 2>&1 || _role_refusal_unavailable
  fi
  # Un solo handler EXIT deve coordinare anche eventuali cleanup aggiunti da
  # altri strati del launcher. Il callback e' opzionale in questo branch e
  # riceve l'rc originale; deve completare prima che la ricevuta venga scritta.
  if declare -F _spawn_abort_cleanup >/dev/null 2>&1; then
    _spawn_abort_cleanup "$rc"
  fi
  now="$(date -u +%s 2>/dev/null)" || now="$_spawn_started_s"
  if [ "$_spawn_stage" = "lock_wait" ] || [ "$_spawn_stage" = "lock_timeout" ]; then
    _spawn_flock_wait_s=$((now - _spawn_flock_started_s))
    [ "$rc" -eq 0 ] || _spawn_stage="lock_timeout"
  fi
  timestamp="$(date -u +%Y-%m-%dT%H:%M:%SZ 2>/dev/null)" || timestamp="1970-01-01T00:00:00Z"
  duration=$((now - _spawn_started_s))
  [ "$duration" -ge 0 ] 2>/dev/null || duration=0
  printf '{"timestamp":"%s","session":"%s","role":"%s","source":"%s","flock_wait_s":%s,"stage":"%s","rc":%s,"duration_s":%s}\n' \
    "$(_spawn_json_escape "$timestamp")" \
    "$(_spawn_json_escape "$SESSION")" \
    "$(_spawn_json_escape "$ROLE")" \
    "$(_spawn_json_escape "$JHT_SPAWN_SOURCE")" \
    "$_spawn_flock_wait_s" \
    "$(_spawn_json_escape "$_spawn_stage")" \
    "$rc" "$duration" >>"$JHT_SPAWN_TRACE" 2>/dev/null || true
}
trap _spawn_on_exit EXIT

# ── Budget di tempo dello spawn ─────────────────────────────────────────────
# Due numeri, un solo vincolo che li lega. Dall'esterno all'interno:
#
#   docker exec (CLI)          90s  ← cli/src/commands/team/start.js, fissato
#     └─ flock -w               75s  ← attesa di chi trova il lock occupato
#          ├─ probe tmux         5s  ← ogni domanda secca al server (esiste?)
#          ├─ warmup claude     30s  ← `timeout 30 claude -p ok`, piu' sotto
#          └─ tmux new-session  45s  ← la guardia sullo spawn, piu' sotto
#
# `flock -w` deve superare il tempo che il detentore puo' bruciare, altrimenti un ritardo legittimo del detentore arriva
# agli altri come "concurrent spawn" — un errore che incolpa la concorrenza mentre la causa e' la lentezza. 75 = 30 + 45,
# i due passi LUNGHI con un tetto esplicito; e resta sotto i 90s del chiamante, cosi' la CLI non tronca il `docker exec`
# prima che l'errore vero sia stampato (un troncamento a monte si vede come "unknown error" vuoto: regressione gia'
# osservata, vedi il commento accanto a `timeoutMs` in start.js). La coerenza RIDUCE i falsi "concurrent spawn", non li
# rende impossibili: i tratti senza tetto (preflight, copia delle skill) possono da soli avvicinarsi ai 30s.
#
# I probe (guard di idempotenza, pulizia del ramo d'errore) hanno un tetto piccolo e a parte: sono domande secche, o il
# server risponde subito o e' incantato e nessuna attesa piu' lunga cambia l'esito.
#
# 45s per la new-session e non 20: il caso sano e' sotto i 2s (l'avvio dell'agente ha budget suoi), ma su un bind mount
# Windows saturo la stessa manciata di syscall e' stata misurata a ~56ms l'una (docker-compose.yml) e la fascia 10-25s e'
# raggiungibile; 45s la scavalca e resta meta' del budget del chiamante. Il guasto e' bimodale (pochi secondi o mai):
# alzare ancora ritarderebbe solo il recupero.
JHT_SPAWN_TMUX_TIMEOUT_SEC="${JHT_SPAWN_TMUX_TIMEOUT_SEC:-45}"
JHT_SPAWN_LOCK_WAIT_SEC="${JHT_SPAWN_LOCK_WAIT_SEC:-75}"
JHT_SPAWN_TMUX_PROBE_SEC="${JHT_SPAWN_TMUX_PROBE_SEC:-5}"
# Un override non numerico non deve trasformarsi in un `flock -w abc` (che
# fallisce subito) o in un tetto assente: si torna al default, come per lo
# stagger piu' sotto.
case "$JHT_SPAWN_TMUX_TIMEOUT_SEC" in ''|*[!0-9]*) JHT_SPAWN_TMUX_TIMEOUT_SEC=45 ;; esac
case "$JHT_SPAWN_LOCK_WAIT_SEC" in ''|*[!0-9]*) JHT_SPAWN_LOCK_WAIT_SEC=75 ;; esac
case "$JHT_SPAWN_TMUX_PROBE_SEC" in ''|*[!0-9]*) JHT_SPAWN_TMUX_PROBE_SEC=5 ;; esac

# ── Provider claude: pre-seed onboarding (BUG-CLAUDE-TRUST-PROMPT) ─────
# Su una install fresca la CLI claude (TUI) blocca gli agenti sul wizard
# first-run: theme-picker → browser-login → "Bypass Permissions mode".
# Pre-seediamo i flag in ~/.claude.json così la TUI salta il wizard e usa
# direttamente il token (CLAUDE_CODE_OAUTH_TOKEN) / le credenziali persistite.
# Idempotente. IS_SANDBOX=1 (esportato sotto) salta anche il warning bypass.
_ensure_claude_onboarding() {
  local home="${1:-${JHT_HOME:-/jht_home}}"
  local _out
  # stderr catturato invece che buttato: qui dentro ora passa anche l'avviso
  # sull'effort sganciato (O-19), e un avviso in `2>/dev/null` non è un avviso.
  _out="$(python3 - "$home/.claude.json" <<'PY' 2>&1 || true
import json, sys, os
f = sys.argv[1]
try:
    d = json.load(open(f))
except Exception:
    d = {}
d["hasCompletedOnboarding"] = True
d.setdefault("theme", "dark")
d["bypassPermissionsModeAccepted"] = True

# O-19 — `--effort` dichiarato ma non applicato.
#
# Un tocco dell'utente sul selettore della TUI scrive qui dei flag
# `unpin<Modello>LaunchEffort`. Sganciano l'effort DI LANCIO: il processo
# nasce col suo `--effort high` (`ps` lo mostra) e gira lo stesso al default
# del modello. Gli agenti funzionano, quindi non se ne accorge nessuno —
# l'unico segnale e' la bolletta, ed e' denaro dell'utente.
#
# Il file e' UNO per container (HOME=/jht_home): un tocco vale per tutti gli
# agenti insieme, e resta vero a ogni riavvio finche' qualcuno non lo toglie.
# Qui si toglie, allo stesso punto in cui gia' normalizziamo l'onboarding.
#
# Per PREFISSO e non per elenco: i tre nomi noti oggi sono legati a modelli
# specifici (Opus 4.7, Opus 4.8, Fable 5) e il prossimo modello portera' il
# suo. Un elenco fisso tornerebbe muto proprio quando cambia il modello.
unpinned = sorted(
    k for k, v in d.items()
    if k.startswith("unpin") and k.endswith("LaunchEffort") and v
)
for k in unpinned:
    d[k] = False
os.makedirs(os.path.dirname(f), exist_ok=True)
json.dump(d, open(f, "w"), indent=2)
# Il disallineamento deve essere VISIBILE: dichiararlo e correggerlo in
# silenzio ripeterebbe il difetto in forma piu' educata.
if unpinned:
    print("effort-unpin cleared: " + ", ".join(unpinned), file=sys.stderr)
PY
)"
  # Solo l'avviso arriva a schermo: gli errori del normalizzatore restano
  # fail-open come prima (un .claude.json illeggibile non blocca lo spawn).
  case "$_out" in
    *effort-unpin*)
      echo "  ⚠ $_out — launch effort was unpinned in .claude.json:" \
           "agents were running at the model default, not at the effort" \
           "requested on the command line. Re-pinned for this start." ;;
  esac
}

# ── Worker sentinel (fallback /usage per bridge) ─────────────────────
# Short-circuit per un ruolo speciale "worker": spawna una sessione
# SENTINELLA-WORKER con un claude CLI idle, da interrogare col comando
# /usage quando l'HTTP /api/oauth/usage di Anthropic e' 429. Non e' un
# agente del team: niente template, niente profile sync, niente kickoff,
# niente bridge. Singleton: se gia' viva, exit 0 senza errori.
if [ "$ROLE" = "worker" ]; then
  WORKER_SESSION="${JHT_SENTINEL_WORKER:-SENTINELLA-WORKER}"
  SESSION="$WORKER_SESSION"
  _spawn_stage="worker_probe"
  # `=`: exact match, come il guard di idempotenza piu' sotto. Qui nessuna
  # sessione nota inizia per SENTINELLA-WORKER, quindi oggi non cambia esito;
  # e' la stessa domanda ("questa sessione esatta esiste?") e va posta nello
  # stesso modo, perche' un nome nuovo che ne estende il prefisso la
  # trasformerebbe di nuovo in un falso "e' gia' attivo".
  if tmux has-session -t "=$WORKER_SESSION" 2>/dev/null; then
    _spawn_stage="already_active"
    echo "✓ $WORKER_SESSION is already active"
    exit 0
  fi
  : "${JHT_HOME:=/jht_home}"
  # Disco quasi pieno (< 3%): un worker nuovo non nasce. Dopo la sonda, cosi'
  # quello gia' vivo resta com'e'.
  _spawn_stage="disk_guard"
  if ! jht_spawn_disk_guard; then
    _spawn_stage="disk_low"
    echo "Refusing to start $WORKER_SESSION: disk_low." >&2
    exit 1
  fi
  # Il worker legge /usage dell'ABBONAMENTO Claude: con un altro accesso (chiave
  # API, provider diverso) non c'e' niente da leggere, e un Claude Code acceso
  # nel container di un accesso a consumo non deve esistere («API Usage
  # Billing» nella testata del worker con `auth_method:
  # api_key`). Config assente o illeggibile = nessun abbonamento dichiarato.
  _spawn_stage="worker_access"
  _w_access="$(python3 - "$JHT_HOME/jht.config.json" <<'PYEOF' 2>/dev/null || echo "unreadable"
import json, sys
try:
    with open(sys.argv[1], encoding="utf-8") as handle:
        cfg = json.load(handle)
    active = str(cfg.get("active_provider") or "").lower()
    entry = (cfg.get("providers") or {}).get(cfg.get("active_provider") or "") or {}
    method = entry.get("auth_method") if isinstance(entry, dict) else None
except Exception:
    print("unreadable")
    raise SystemExit(0)
if active not in ("claude", "anthropic"):
    print("provider:" + (active or "none"))
elif method != "subscription":
    print("auth_method:" + str(method or "none"))
else:
    print("subscription")
PYEOF
)"
  if [ "$_w_access" != "subscription" ]; then
    _spawn_stage="worker_not_subscription"
    echo "Refusing to start $WORKER_SESSION: it reads /usage of a Claude subscription, and this access is not one ($_w_access)." >&2
    exit 1
  fi
  _ensure_claude_onboarding "$JHT_HOME"
  # Fiducia sulla cartella preimpostata: la finestra «Quick safety check» ha
  # «No, exit» come scelta predefinita, e un Enter alla cieca chiudeva il CLI.
  python3 - "$JHT_HOME/.claude.json" "$JHT_HOME" <<'PYEOF' 2>/dev/null || true
import json, sys
f, folder = sys.argv[1], sys.argv[2]
try:
    d = json.load(open(f))
except Exception:
    d = {}
projects = d.get("projects") if isinstance(d.get("projects"), dict) else {}
entry = projects.get(folder) if isinstance(projects.get(folder), dict) else {}
entry["hasTrustDialogAccepted"] = True
projects[folder] = entry
d["projects"] = projects
json.dump(d, open(f, "w"), indent=2)
PYEOF
  _spawn_stage="worker_tmux_new_session"
  tmux new-session -d -x 220 -y 50 -s "$WORKER_SESSION" -c "$JHT_HOME"
  tmux send-keys -t "$WORKER_SESSION" "export HOME='$JHT_HOME'" C-m
  # ⚠️ Le doppie esterne sono obbligatorie: con "export PATH='...:\$PATH'" il
  # \$ resta letterale e gli apici SINGOLI impediscono l'espansione, quindi al
  # pane arriva una directory chiamata "$PATH" e /usr/bin, /bin & co. spariscono
  # → `claude` non si trova → il pane resta bash per sempre. Era così fino al
  # 2026-07-30: è l'ultimo ramo rimasto col difetto documentato a riga 167.
  # I percorsi /opt/jht-deps/* non sono opzionali: da quando le dipendenze
  # vivono nel volume, `providers update` installa lì i CLI.
  tmux send-keys -t "$WORKER_SESSION" "export PATH='/app/agents/_tools:/opt/jht-deps/bin:/opt/jht-deps/npm-global/bin:/opt/jht-deps/python/bin:/jht_home/.npm-global/bin:$PATH'" C-m
  # marcatore per agent_vitals.py: il worker era l'unico senza flag
  tmux send-keys -t "$WORKER_SESSION" "export JHT_AGENT_NAME='sentinella-worker'" C-m
  # Niente --dangerously-skip-permissions (e quindi niente IS_SANDBOX): il
  # worker scrive solo /usage, che non usa strumenti, e senza il flag non c'e'
  # nemmeno la finestra «Bypass Permissions mode» a cui rispondere.
  tmux send-keys -t "$WORKER_SESSION" "claude" C-m
  # Pronto = il CLI gira E mostra il suo prompt, senza finestre aperte. Prima
  # bastava il processo vivo nei primi 12 s: la finestra di fiducia lo tiene
  # vivo, poi un Enter sceglieva «No, exit», il CLI usciva e restava bash, con
  # «started» gia' stampato e /usage digitato nella shell. Una finestra si
  # risponde portando il cursore sulla voce «Yes» (mai un Enter alla cieca);
  # un CLI visto vivo e poi sparito e' un fallimento subito, non un'attesa.
  _w_up=0
  _w_seen_cli=0
  _w_answered=0
  _spawn_stage="worker_repl_wait"
  for _i in $(seq 1 "${JHT_WORKER_READY_TIMEOUT_S:-30}"); do
    sleep 1
    # `=NOME:`: se la sessione sparisce durante l'attesa (pane chiuso dal CLI
    # che crasha), un nome nudo risolverebbe per PREFISSO sul pane di una
    # sorella con un CLI vivo e dichiarerebbe partito un worker che non c'e'.
    case "$(tmux display-message -p -t "=$WORKER_SESSION:" '#{pane_current_command}' 2>/dev/null || echo "")" in
      ""|bash|sh|zsh|dash|-bash|-sh|-zsh)
        [ "$_w_seen_cli" -eq 1 ] && break
        continue ;;
    esac
    _w_seen_cli=1
    # Solo lo schermo visibile: nello scrollback la finestra gia' risposta resterebbe per sempre.
    _w_pane="$(tmux capture-pane -p -t "=$WORKER_SESSION:" 2>/dev/null || echo "")"
    if printf '%s\n' "$_w_pane" | grep -qE 'No, exit|trust (the files|this folder|this directory)|Bypass Permissions mode'; then
      [ "$_w_answered" -lt 3 ] || continue
      _w_answered=$((_w_answered + 1))
      _w_cur="$(printf '%s\n' "$_w_pane" | grep -oE '❯ *[0-9]+\.' | grep -oE '[0-9]+' | tail -1 || true)"
      _w_yes="$(printf '%s\n' "$_w_pane" | grep -oE '[0-9]+\. *Yes' | grep -oE '^[0-9]+' | tail -1 || true)"
      [ -n "$_w_cur" ] && [ -n "$_w_yes" ] || continue
      while [ "$_w_cur" -lt "$_w_yes" ]; do tmux send-keys -t "$WORKER_SESSION" Down; _w_cur=$((_w_cur + 1)); done
      while [ "$_w_cur" -gt "$_w_yes" ]; do tmux send-keys -t "$WORKER_SESSION" Up; _w_cur=$((_w_cur - 1)); done
      sleep 0.3
      tmux send-keys -t "$WORKER_SESSION" Enter
      continue
    fi
    if printf '%s\n' "$_w_pane" | grep -qE 'for shortcuts|^([[:space:]]|│)*(>|❯)( |$)'; then
      _w_up=1
      break
    fi
  done
  if [ "$_w_up" -ne 1 ]; then
    echo "✗ $WORKER_SESSION: REPL did not start (no ready Claude prompt: the pane is a shell or a dialog) — session removed" >&2
    # `=`: un kill e' distruttivo e non deve mai poter atterrare su una
    # sessione sorella per prefisso. Qui la nostra esiste (l'abbiamo appena
    # creata) e l'exact match vincerebbe comunque, ma la regola vale sulla
    # forma: nessun kill senza target ancorato.
    tmux kill-session -t "=$WORKER_SESSION" 2>/dev/null || true
    exit 1
  fi
  _spawn_stage="complete"
  echo "✓ $WORKER_SESSION started (TUI /usage fallback for the bridge)"
  exit 0
fi

# ── Bridge sentinel (V5: ruolo dedicato, non più appiccicato al capitano) ──
# Short-circuit per "bridge": spawna il sentinel-bridge.py in background.
# Non è una sessione tmux, è un processo Python detached. Singleton: killa
# eventuali bridge preesistenti prima di spawnarne uno nuovo (bug storico:
# ogni restart del Capitano accumulava un bridge in più).
#
# Lanciato dopo che CAPITANO e SENTINELLA sono già partiti e stabili, così
# il primo [BRIDGE TICK] arriva alla SENTINELLA che è già pronta a riceverlo.
if [ "$ROLE" = "bridge" ]; then
  _spawn_stage="bridge_restart"
  _bridge_failures=""
  _bridge_mark_failed() {
    if [ -n "$_bridge_failures" ]; then
      _bridge_failures="$_bridge_failures, $1"
    else
      _bridge_failures="$1"
    fi
  }
  BRIDGE_SCRIPT="/app/.launcher/sentinel-bridge.py"
  if [ -f "$BRIDGE_SCRIPT" ]; then
    # Kill bridge preesistenti (pkill non è installato nell'immagine slim).
    # Matching sul path completo di sentinel-bridge.py: copre setsid wrapper +
    # python, e soltanto quelli di questa installazione (vedi daemon-lib.sh).
    # Bug 2026-05-17 20:42: dopo recreate restavano 2 coppie process vive
    # perché SIGTERM + sleep 1 era troppo permissivo. Doppio kill TERM→KILL.
    # La scansione passa da proc-kill.py (Python): il vecchio
    # `grep -l MARKER /proc/*/cmdline` trovava anche il proprio argv e
    # qualunque processo innocente che nominasse il marker.
    # NB: il singleton VERO è il flock dentro sentinel-bridge.py (copre anche
    # l'entry point bridge-control.sh); questo kill serve al restart pulito.
    if jht_kill_by_marker "$BRIDGE_SCRIPT" 1 0.5; then
      BRIDGE_LOG="$(jht_daemon_log sentinel-bridge.log)"
      setsid sh -c "
        JHT_TARGET_SESSION='${JHT_TARGET_SESSION:-CAPITANO}' \
          python3 -u $BRIDGE_SCRIPT >> '$BRIDGE_LOG' 2>&1
      " >/dev/null 2>&1 < /dev/null &
      echo "✓ sentinel-bridge started (target=${JHT_TARGET_SESSION:-CAPITANO}, log $BRIDGE_LOG)"
    else
      _bridge_mark_failed "sentinel-bridge"
    fi
  else
    echo "✗ $BRIDGE_SCRIPT not found — bridge did NOT start"
    _bridge_mark_failed "sentinel-bridge"
  fi

  # Pacing bridge — tick alla SENTINELLA (analista del pacing) sul ritmo del
  # team (2026-06-25 push→pull: NON più al Capitano, vedi bridge-to-sentinella
  # doc). Stesso
  # pattern del sentinel-bridge: setsid + singleton (kill by marker +
  # flock nel .py) + log in $JHT_HOME/logs. Indipendente dal sentinel-bridge:
  # legge sentinel-data.jsonl (scritto dal sentinel-bridge) + token logs
  # locali, calcola Δusage / vel_team / vel_target / %/h per agente, e
  # manda un [BRIDGE PACING] alla Sentinella allineato a :00,:15,:30,:45 UTC.
  PACING_SCRIPT="/app/.launcher/pacing-bridge.py"
  if [ -f "$PACING_SCRIPT" ]; then
    if jht_kill_by_marker "$PACING_SCRIPT" 1 0.5; then
      PACING_LOG="$(jht_daemon_log pacing-bridge.log)"
      # Niente PATH= esplicito: lo `export PATH` in cima a start-agent.sh
      # (riga 18) include già /app/agents/_tools, e setsid sh -c eredita
      # le env vars del parent. Setting PATH a single-quoted lo aveva
      # rotto (BUG: $PATH non espanso → python3 not found, bridge morto).
      setsid sh -c "
        JHT_PACING_TARGET_SESSION='${JHT_PACING_TARGET_SESSION:-SENTINELLA}' \
          python3 -u $PACING_SCRIPT >> '$PACING_LOG' 2>&1
      " >/dev/null 2>&1 < /dev/null &
      echo "✓ pacing-bridge started (target=${JHT_PACING_TARGET_SESSION:-SENTINELLA}, log $PACING_LOG)"
    else
      _bridge_mark_failed "pacing-bridge"
    fi
  else
    echo "⚠ $PACING_SCRIPT not found — pacing did NOT start (sentinel is OK)"
    _bridge_mark_failed "pacing-bridge"
  fi

  # Capitano heartbeat bridge — battito ORARIO al Capitano (2026-06-26). Col
  # push→pull il Capitano non riceve più il pacing ogni 15min e si incaglia
  # quando la Sentinella tace: questo lo risveglia 1×/ora con un nudge basato sui
  # dati DB (deterministico, NON LLM), così resta attivo senza essere passivo.
  HEARTBEAT_SCRIPT="/app/.launcher/heartbeat-bridge.py"
  if [ -f "$HEARTBEAT_SCRIPT" ]; then
    if jht_kill_by_marker "$HEARTBEAT_SCRIPT" 0.5 0.5; then
      HEARTBEAT_LOG="$(jht_daemon_log heartbeat-bridge.log)"
      setsid sh -c "
        JHT_HEARTBEAT_SESSION='${JHT_TARGET_SESSION:-CAPITANO}' \
          python3 -u $HEARTBEAT_SCRIPT >> '$HEARTBEAT_LOG' 2>&1
      " >/dev/null 2>&1 < /dev/null &
      echo "✓ heartbeat-bridge (hourly nudge to Capitano) started (log $HEARTBEAT_LOG)"
    else
      _bridge_mark_failed "heartbeat-bridge"
    fi
  else
    echo "⚠ $HEARTBEAT_SCRIPT not found — heartbeat did NOT start"
    _bridge_mark_failed "heartbeat-bridge"
  fi

  # Window ratio meter — calibrazione auto del rapporto cap-5h/cap-weekly.
  # Daemon leggero (un pass ogni 5 min su sentinel-data.jsonl), scrive
  # ~/.jht/logs/window-ratio-state.json che provider_capacity.py blenda
  # col seed table. Inattivo per Kimi (no weekly cap): il daemon parte
  # comunque ma update_ratio scarta tutti i sample senza weekly_usage.
  WRM_SCRIPT="/app/shared/skills/window_ratio_meter.py"
  if [ -f "$WRM_SCRIPT" ]; then
    if jht_kill_by_marker "$WRM_SCRIPT" 0.5 0; then
      WRM_LOG="$(jht_daemon_log window-ratio-meter.log)"
      setsid sh -c "
        python3 -u $WRM_SCRIPT --watch >> '$WRM_LOG' 2>&1
      " >/dev/null 2>&1 < /dev/null &
      echo "✓ window-ratio-meter started (log $WRM_LOG)"
    else
      _bridge_mark_failed "window-ratio-meter"
    fi
  else
    echo "⚠ $WRM_SCRIPT not found — automatic calibration unavailable (seed only)"
    _bridge_mark_failed "window-ratio-meter"
  fi

  # Token-meter — nella suite dal 19/07: prima partiva SOLO a mano
  # (start-agent.sh token-meter) e senza watchdog: morto il 13/07 è
  # rimasto giù 6 giorni. Ora vive e muore con la bridge-suite.
  METER_SCRIPT="/app/shared/skills/token-meter.py"
  if [ -f "$METER_SCRIPT" ]; then
    # JHT-T399: a signal, then up to eight seconds for the old meter to leave by itself, and a kill only if it is still
    # there after them. It used to be one signal and two and a half seconds: with the disk busy the old meter was still
    # leaving, and the start failed on it. No kill before the eight seconds: the meter may be writing the count of the spend.
    if jht_kill_by_marker "$METER_SCRIPT" 0 0.5 8; then
      METER_LOG="$(jht_daemon_log token-meter.log)"
      setsid sh -c "
        JHT_HOME='${JHT_HOME:-/jht_home}' \
          python3 -u $METER_SCRIPT >> '$METER_LOG' 2>&1
      " >/dev/null 2>&1 < /dev/null &
      echo "✓ token-meter started (log $METER_LOG)"
    else
      _bridge_mark_failed "token-meter"
    fi
  else
    echo "⚠ $METER_SCRIPT not found — token-meter unavailable"
    _bridge_mark_failed "token-meter"
  fi

  # Agent-vitals — CPU%/RSS PER-AGENTE nel tempo (richiesta Leone 19/07:
  # il meccanismo AGENT_ID del monitor di claude-team, portato su
  # /proc/*/environ via JHT_AGENT_NAME). Scrive agent-vitals.jsonl per
  # la scheda agente del gioco. Stesso pattern: setsid + singleton.
  AV_SCRIPT="/app/shared/skills/agent_vitals.py"
  if [ -f "$AV_SCRIPT" ]; then
    if jht_kill_by_marker "$AV_SCRIPT" 0 0.5; then
      AV_LOG="$(jht_daemon_log agent-vitals.log)"
      setsid sh -c "
        JHT_HOME='${JHT_HOME:-/jht_home}' \
          python3 -u $AV_SCRIPT >> '$AV_LOG' 2>&1
      " >/dev/null 2>&1 < /dev/null &
      echo "✓ agent-vitals started (per-agent CPU/RSS, log $AV_LOG)"
    else
      _bridge_mark_failed "agent-vitals"
    fi
  else
    echo "⚠ $AV_SCRIPT not found — per-agent vitals unavailable"
    _bridge_mark_failed "agent-vitals"
  fi

  # Codex auth-healer (#6) — rileva "session has ended"/refresh-fail nei pane
  # degli agenti e li riavvia per ri-leggere la auth.json CONDIVISA fresca
  # (l'ultimo refresh valido è sempre nel file → un restart cura l'agente con
  # token stale in memoria). Standalone, non tocca agent-watchdog/Dottore.
  # Stesso pattern: setsid + singleton via marker cmdline + cooldown anti-storm.
  HEALER_SCRIPT="/app/.launcher/codex-auth-healer.sh"
  # It heals the refresh token SHARED by the Codex agents and reads their panes for Codex's own messages: with the pi
  # harness there is nothing to heal. Not started, and not expected by process_health.py either (the same key), or the
  # watchdog of the bridge would see it «dead» and respawn the whole suite every ~38 s.
  # (the bridge branch runs before JHT_CONFIG_FILE is set further down: the same file, by its own path)
  if [ "$(jht_config_harness "${JHT_HOME:-/jht_home}/jht.config.json" 2>/dev/null)" = "pi" ]; then
    jht_kill_by_marker "$HEALER_SCRIPT" 0 0.5 || true
    echo "• codex-auth-healer not needed (the agents run on the pi harness)"
  elif [ -f "$HEALER_SCRIPT" ]; then
    if jht_kill_by_marker "$HEALER_SCRIPT" 0 0.5; then
      HEALER_LOG="$(jht_daemon_log codex-auth-healer.log)"
      setsid sh -c "
        JHT_HOME='${JHT_HOME:-/jht_home}' bash $HEALER_SCRIPT >> '$HEALER_LOG' 2>&1
      " >/dev/null 2>&1 < /dev/null &
      echo "✓ codex-auth-healer started (#6, log $HEALER_LOG)"
    else
      _bridge_mark_failed "codex-auth-healer"
    fi
  else
    echo "⚠ $HEALER_SCRIPT not found — auth healer unavailable"
    _bridge_mark_failed "codex-auth-healer"
  fi

  if [ -n "$_bridge_failures" ]; then
    _spawn_stage="bridge_restart_failed"
    echo "✗ bridge suite incomplete — not stopped or relaunched: $_bridge_failures" >&2
    exit 1
  fi

  _spawn_stage="complete"
  exit 0
fi

# ── Telegram inbound bridge (long-poll → tmux <agente>) ───────────────
# Short-circuit per "tg-bridge": spawna 3 istanze di tg-bridge.py in
# background, una per ogni bot user-facing (assistente, capitano, mentor —
# decisione 2026-05-13 rev2). Stesso pattern del sentinel-bridge (setsid +
# singleton via /proc cmdline). Lanciato dopo che le 3 sessioni tmux sono
# partite, cosi' i primi messaggi trovano gia' sessione pronta a ricevere.
if [ "$ROLE" = "tg-bridge" ]; then
  _spawn_stage="tg_bridge_preflight"
  if [ -f /run/jht-telegram/cutover ] || [ -f /run/jht-telegram/cutover-required ]; then
    echo "tg-bridge disabled: isolated Telegram service owns polling"
    exit 0
  fi
  # Accanto a questo script, non un path assoluto al container: in /app è la
  # stessa cosa, e fuori (test, host) lo script diventa eseguibile davvero
  # invece di fallire su una directory che non esiste.
  TG_SCRIPT="$DEV_TEAM_DIR/tg-bridge.py"
  if [ ! -f "$TG_SCRIPT" ]; then
    echo "✗ $TG_SCRIPT not found — tg-bridge did NOT start"
    exit 1
  fi

  # O-58 — un solo ruolo, se richiesto: `start-agent.sh tg-bridge mentor`.
  # Prima esisteva solo il rispawn di tutti e tre, e chi voleva rianimarne uno
  # ammazzava gli altri due che stavano lavorando. Il watchdog ora chiede il
  # ruolo mancante e basta; senza argomento il comportamento è quello storico
  # (tutti e tre), che serve al boot.
  TG_ROLES="assistente capitano mentor"
  if [ -n "$INSTANCE" ]; then
    case " $TG_ROLES " in
      *" $INSTANCE "*) TG_ROLES="$INSTANCE" ;;
      *)
        echo "Error: unknown tg-bridge role '$INSTANCE' (valid: assistente, capitano, mentor)." >&2
        exit 1
        ;;
    esac
  fi

  # O-58 — LOCK, come per le sessioni agente (vedi più sotto, stessa
  # motivazione: watchdog, Capitano e operatore chiedono lo stesso spawn quasi
  # nello stesso istante). Questo ramo ne era escluso, e senza lock due start
  # concorrenti si intrecciano così: A uccide, B uccide, A spawna 3, B spawna
  # 3 → SEI poller sugli stessi tre bot. Telegram risponde 409 a raffica a
  # getUpdates concorrenti, e da lì un messaggio dell'operatore è stato
  # ricevuto e mai consegnato (jht-tmux-send rc=141), per trenta ore.
  # UNA chiave sola, non una per ruolo: il boot chiede tutti e tre mentre il
  # watchdog può chiedere il mentor, e con due lock diversi quelle due
  # sequenze si intreccerebbero di nuovo. Serializzare costa l'attesa di uno
  # spawn (il python parte staccato, sono millisecondi) e toglie la classe
  # intera.
  _spawn_stage="lock_wait"
  _spawn_flock_started_s="$(date -u +%s)"
  _spawn_lock="${JHT_HOME:-/jht_home}/locks/start-tg-bridge.lock"
  if command -v flock >/dev/null 2>&1; then
    mkdir -p "${JHT_HOME:-/jht_home}/locks"
    exec 9>"${JHT_HOME:-/jht_home}/locks/start-tg-bridge.lock"
    if ! flock -w "$JHT_SPAWN_LOCK_WAIT_SEC" 9; then
      _holder="$(_spawn_lock_holder "$_spawn_lock" 9>&-)"
      echo "Error: timed out after ${JHT_SPAWN_LOCK_WAIT_SEC}s waiting for the concurrent spawn of tg-bridge [$TG_ROLES] (lock holder: ${_holder:-unknown})." >&2
      exit 1
    fi
  fi
  _spawn_flock_wait_s=$(( $(date -u +%s) - _spawn_flock_started_s ))
  _spawn_stage="tg_bridge_restart"

  # Kill MIRATO: il marker include il ruolo, che compare nel cmdline grazie a
  # `--role` (vedi tg-bridge.py). Prima si uccideva per marker `tg-bridge.py`,
  # cioè tutti e tre, anche quando ne serviva uno solo — ed è così che la
  # morte del mentor si portava dietro assistente e capitano. E il marker parte
  # dal path di QUESTO tg-bridge.py: un bridge con lo stesso nome lanciato da
  # un'altra installazione non è nostro e non si tocca (vedi daemon-lib.sh).
  # Un ruolo il cui bridge vecchio sopravvive al segnale non ne riceve un
  # secondo: due bridge sullo stesso bot si rubano gli update (409).
  _tg_refused=" "
  for _role in $TG_ROLES; do
    jht_kill_by_marker "$TG_SCRIPT --role $_role" 0 0 || _tg_refused="$_tg_refused$_role "
  done
  # UN solo settle per l'intera raffica, come quando il kill era uno solo:
  # tre attese da un secondo allungherebbero ogni boot senza motivo.
  sleep 1

  # JHT_TG_OFFSET_RESET=1 → al primo poll skippa il backlog (utile in fresh
  # install per non rifare replay di vecchi /start dell'utente).
  #
  # `9>&-` NON è decorativo: il lock di flock vive nella *open file
  # description*, che i figli EREDITANO. I bridge sono detached e restano vivi
  # per giorni, quindi senza questa chiusura il fd 9 resta aperto in loro e il
  # lock non viene mai rilasciato: il primo spawn della vita del container
  # bloccherebbe ogni respawn successivo, che andrebbe in timeout dopo 30s. Il
  # rimedio sarebbe stato peggiore del difetto — il watchdog non avrebbe più
  # potuto rianimare niente. Trovato dal test della race, non a occhio.
  for _role in $TG_ROLES; do
    case "$_tg_refused" in *" $_role "*) continue ;; esac
    _target=$(echo "$_role" | tr '[:lower:]' '[:upper:]')
    _log="$(jht_daemon_log "tg-bridge-${_role}.log")"
    setsid sh -c "
      JHT_TG_BOT_ROLE='$_role' \
      JHT_TG_TARGET_SESSION='$_target' \
      JHT_TG_OFFSET_RESET='${JHT_TG_OFFSET_RESET:-}' \
        python3 -u $TG_SCRIPT --role $_role >> '$_log' 2>&1
    " >/dev/null 2>&1 < /dev/null 9>&- &
    echo "✓ tg-bridge[$_role] started (target=$_target, log $_log)"
  done
  exit 0
fi

# ── Token meter daemon (Bridge V7 Step 5) ──────────────────────────────
# Short-circuit per "token-meter": spawna il daemon Python che osserva i
# log dei provider e calcola weighted/pct + EMA ratio + per-agent rate
# (vedi shared/skills/token-meter.py). Detached/setsid + singleton via
# /proc/cmdline come gli altri bridge. Output:
#   • $JHT_HOME/logs/token-meter-state.json  (consumer: /api/tokens/status)
#   • $JHT_HOME/logs/token-meter.csv
#   • $JHT_HOME/logs/token-meter.log
if [ "$ROLE" = "token-meter" ]; then
  METER_SCRIPT="/app/shared/skills/token-meter.py"
  if [ ! -f "$METER_SCRIPT" ]; then
    echo "✗ $METER_SCRIPT not found — token-meter did NOT start"
    exit 1
  fi
  # Kill istanze preesistenti.
  jht_kill_by_marker "$METER_SCRIPT" 0 1 8 || exit 1
  METER_LOG="$(jht_daemon_log token-meter.log)"
  setsid sh -c "
    JHT_HOME='${JHT_HOME:-/jht_home}' \
      python3 -u $METER_SCRIPT >> '$METER_LOG' 2>&1
  " >/dev/null 2>&1 < /dev/null &
  echo "✓ token-meter started (log $METER_LOG)"
  exit 0
fi

# ── Agent-vitals daemon (cpu/rss per-agente, 19/07) ───────────────────
# Short-circuit per "agent-vitals": avvio manuale del sampler (parte
# comunque da solo con la bridge-suite, vedi ROLE=bridge). Attribuzione
# via JHT_AGENT_NAME in /proc/*/environ; storico su agent-vitals.jsonl.
if [ "$ROLE" = "agent-vitals" ]; then
  AV_SCRIPT="/app/shared/skills/agent_vitals.py"
  if [ ! -f "$AV_SCRIPT" ]; then
    echo "✗ $AV_SCRIPT not found — agent-vitals did NOT start"
    exit 1
  fi
  jht_kill_by_marker "$AV_SCRIPT" 0 1 || exit 1
  AV_LOG="$(jht_daemon_log agent-vitals.log)"
  setsid sh -c "
    JHT_HOME='${JHT_HOME:-/jht_home}' \
      python3 -u $AV_SCRIPT >> '$AV_LOG' 2>&1
  " >/dev/null 2>&1 < /dev/null &
  echo "✓ agent-vitals started (log $AV_LOG)"
  exit 0
fi

# Mappa ruolo → prefisso sessione | effort | model
# model: "" = default pesante del provider; altrimenti alias come "sonnet".
# Claude riceve l'alias direttamente. Codex lo traduce con la mappa sotto;
# Kimi continua a usare il proprio default e non legge questa colonna.
#
# Scelta modelli:
#   - Assistente: Sonnet high — chat conversazionale con utente,
#     non serve reasoning pesante ma serve reattivita'; Sonnet costa
#     meno di Opus e un effort high compensa il gap di capability
#   - Tutti gli altri: default del provider (Opus su claude), effort per
#     ruolo calibrato (coordinatori/spawn high, scorer medium)
#
# Nota: il ruolo "sentinella" e' stato reintrodotto come watchdog leggero
# (2026-04-25). Il monitoraggio principale del rate-limit resta del
# bridge deterministico (.launcher/sentinel-bridge.py); la sentinella LLM
# e' un livello di sicurezza sopra che interviene quando il bridge fallisce
# o serve un check fresco indipendente. Vedi agents/sentinella/sentinella.md
# per il loop e le regole. Una sola istanza, polling 10 min, sonnet.

# ── [JHT-CLOSER] Il consenso dell'utente, PRIMA di qualunque spawn ──────────
#
# Il CLOSER e' l'unico ruolo che manda qualcosa fuori a nome dell'utente. Non
# deve esistere finche' l'utente non ha detto di si': il blocco
# `applications.auto_apply` nel config e' la prima delle due condizioni (la
# seconda e' il flag su quella posizione, e la applica la skill di invio).
#
# Il cancello sta QUI e non nel prompt dell'agente per la ragione di sempre: un
# vincolo scritto in un prompt e' una preferenza, un vincolo scritto prima
# dello spawn e' un fatto. E sta PRIMA di `get_agent_info`, cosi' il rifiuto
# resta lo stesso quando il ruolo entrera' nel case (fase D) — altrimenti oggi
# il no lo direbbe "unrecognized role" e domani nessuno.
#
# ⚠️ Fail-closed anche sull'infrastruttura: niente python3, niente modulo,
# niente config → NON si spawna. Un gate che non sa rispondere risponde no, e
# lo dice: `.launcher/agent-watchdog.sh` rispawna via questo stesso script, e
# un rifiuto silenzioso qui sarebbe indistinguibile da un agente sano.
if [ "$ROLE" = "closer" ]; then
  APPLY_GATE="/app/shared/skills/apply_gate.py"
  [ -f "$APPLY_GATE" ] || APPLY_GATE="$DEV_TEAM_DIR/../shared/skills/apply_gate.py"
  if ! command -v python3 >/dev/null 2>&1 || [ ! -f "$APPLY_GATE" ]; then
    _role_refusal_reason=unknown
    echo "Refusing to start closer: the apply gate is not available, and an" >&2
    echo "  application gate that cannot answer answers no." >&2
    exit 1
  fi
  if ! python3 "$APPLY_GATE" consent; then
    _role_refusal_reason=confirmation
    echo "Refusing to start closer: the user has not consented to auto-apply." >&2
    echo "  Set applications.auto_apply.enabled = true in jht.config.json." >&2
    exit 1
  fi
  # UNA istanza, sempre CLOSER-1. Due CLOSER vivi leggono la stessa coda e
  # possono aprire lo stesso form: il checkpoint di `apply_flow` è per
  # posizione, non un lock fra processi, e il secondo click è una seconda
  # lettera allo stesso recruiter. Con un tetto di poche candidature al giorno
  # una seconda istanza non compra niente e rischia tutto.
  if [ -n "$INSTANCE" ] && [ "$INSTANCE" != "1" ]; then
    _role_refusal_reason=unknown
    echo "Refusing to start closer $INSTANCE: the CLOSER runs as a single instance (CLOSER-1)," >&2
    echo "  two of them could submit the same application twice." >&2
    exit 1
  fi
fi

AGENT_INFO=$(get_agent_info "$ROLE")

if [ -z "$AGENT_INFO" ]; then
  echo "Error: unrecognized role '$ROLE'."
  echo "Valid roles: capitano, scout, analista, scorer, scrittore, critico, sentinella, assistente, mentor, closer"
  exit 1
fi

IFS='|' read -r session_prefix effort model_override <<< "$AGENT_INFO"

# Costruisci nome sessione tmux. I singleton restano senza suffisso; il
# Critico con istanza e' la sola eccezione, perche' SCRITTORE-N possiede una
# sessione effimera CRITICO-SN. Questa scelta NON riguarda il provider.
if ! SESSION="$(jht_spawn_session_name "$ROLE" "$session_prefix" "$INSTANCE")"; then
  echo "Error: instance must be a positive numeric identifier." >&2
  exit 1
fi
case "$ROLE" in
  capitano|critico|sentinella|assistente|mentor) ;;
  *)
    if [ -z "$INSTANCE" ]; then
      INSTANCE="1"
      echo "Note: no instance specified; using $ROLE $INSTANCE"
    fi
    ;;
esac

# --- cancello del Mentor
# Il Mentor non ha niente da leggere finche' le prime posizioni non hanno un punteggio (first_run.py mentor-due:
# 0 = e' ora, 1 = non ancora): nessuno lo accende prima, ne' il watchdog ne' il Dottore ne' un `jht team start`.
# Una sessione gia' viva non si tocca. Qualunque risposta diversa da 1 (script assente, crash) vale «e' ora».
# JHT_MENTOR_NOW=1 lo accende comunque (l'operatore che lo vuole subito).
if [ "$ROLE" = "mentor" ] && [ "${JHT_MENTOR_NOW:-}" != "1" ] && ! tmux has-session -t "=$SESSION" 2>/dev/null; then
  _mentor_rc=0
  python3 /app/shared/skills/first_run.py mentor-due >/dev/null 2>&1 || _mentor_rc=$?
  if [ "$_mentor_rc" -eq 1 ]; then
    echo "MENTOR not started: it has nothing to read until the first positions have a score (the watchdog starts it then; JHT_MENTOR_NOW=1 starts it anyway)." >&2
    _role_refusal_reason=queue_empty
    exit 75
  fi
  # The service roles have used their share of the budget (service_budget.py: exit 3): the money goes to finding and scoring.
  _mentor_rc=0
  python3 /app/shared/skills/service_budget.py allow mentor >/dev/null 2>&1 || _mentor_rc=$?
  if [ "$_mentor_rc" -eq 3 ]; then
    _role_refusal_reason=service_budget
    echo "MENTOR not started: the service roles (Dottore, Mantenitore, Mentor) have used their share of the budget (JHT_MENTOR_NOW=1 starts it anyway)." >&2
    exit 75
  fi
fi
# --- fine cancello del Mentor
# --- cancello del Capitano
# Capitano e Sentinella partono a onboarding chiuso (captain_gate.py: 1 = non ancora, altro = e' ora): a profilo vuoto
# spendono e non possono fare niente. Ne' il watchdog ne' `jht team start` li accendono prima; una sessione viva non si tocca.
# The Sentinella watches the budget FOR the Capitano: with the Capitano already up (an update brings back the sessions of
# before) it is due whatever the gate says, or the Capitano would spend unwatched.
_captain_session=""
if [ "$ROLE" = "sentinella" ]; then
  _captain_session="$(get_agent_info capitano 2>/dev/null | cut -d'|' -f1)" || _captain_session=""
fi
if { [ "$ROLE" = "capitano" ] || [ "$ROLE" = "sentinella" ]; } && ! tmux has-session -t "=$SESSION" 2>/dev/null \
  && ! { [ -n "$_captain_session" ] && tmux has-session -t "=$_captain_session" 2>/dev/null; }; then
  _captain_rc=0
  _captain_answer="$(python3 /app/shared/skills/captain_gate.py 2>/dev/null)" || _captain_rc=$?
  if [ "$_captain_rc" -eq 1 ]; then
    _role_refusal_reason=onboarding_open
    # the reason picks the words: an onboarding that is over and waits for the tools of the full image is not an open one
    case "$_captain_answer" in
      *'"tools_failed"'*)
        _role_refusal_reason=tools_failed
        echo "$(echo "$ROLE" | tr a-z A-Z) not started: the onboarding is done, but the download of the tools of the full image failed (the person runs jht tools pull; it starts by itself when they are here)." >&2 ;;
      *'"tools_pending"'*)
        _role_refusal_reason=tools_pending
        echo "$(echo "$ROLE" | tr a-z A-Z) not started yet: the onboarding is done and the tools of the full image are on their way (it starts by itself when they are ready)." >&2 ;;
      *)
        echo "$(echo "$ROLE" | tr a-z A-Z) not started: the onboarding with the Assistente is not done (it starts by itself when it is; JHT_CAPTAIN_BEFORE_ONBOARDING=1 starts it anyway)." >&2 ;;
    esac
    exit 75
  fi
fi
# --- fine cancello del Capitano
# --- cancello dello Scorer
# Lo Scorer da' i punteggi contro il profilo: parte a profilo valido (captain_gate.py scorer: ready.flag e VALID_PROFILE,
# onboarding-done.flag, o 30 min dopo ready.flag), non coi soli tre campi di ready.flag: prima spenderebbe per niente.
if [ "$ROLE" = "scorer" ] && ! tmux has-session -t "=$SESSION" 2>/dev/null; then
  _scorer_rc=0
  python3 /app/shared/skills/captain_gate.py scorer >/dev/null 2>&1 || _scorer_rc=$?
  if [ "$_scorer_rc" -eq 1 ]; then
    _role_refusal_reason=profile_open
    echo "SCORER not started: the profile does not pass the validator yet (it starts when it does, when the onboarding is over, or 30 minutes after ready.flag; JHT_SCORER_BEFORE_PROFILE=1 starts it anyway)." >&2
    exit 75
  fi
fi
# --- fine cancello dello Scorer

# --- cancello degli strumenti (tools_tier.py): l'immagine core non ha browser ne' pandoc; 1 = il ruolo ne ha bisogno, 75 = «non ora»
_tools_rc=0
tmux has-session -t "=$SESSION" 2>/dev/null || python3 /app/shared/skills/tools_tier.py role-ready "$ROLE" >/dev/null 2>&1 || _tools_rc=$?
if [ "$_tools_rc" -eq 1 ]; then _role_refusal_reason=tools_pending; echo "$ROLE not started: it needs the tools of the full image, still on their way." >&2; exit 75; fi
# --- fine cancello degli strumenti

# --- cancello dei posti (spawn_gate.py)
# Con host_agent_cap=4 il Capitano ha riempito i 4 posti di Scout e 12 posizioni sono rimaste ad aspettare un Analista e uno
# Scorer che nessuno ha acceso: il tetto era una frase del prompt, nessun codice decideva a chi andavano i posti. Un NUOVO
# Scout entra solo se resta un posto per l'Analista e per lo Scorer che hanno posizioni in coda e nessun worker; Analista e
# Scorer entrano sempre fino al tetto, e a posti pieni il gate dice quale Scout ritirare (non lo ritira: la decide il
# Capitano). Vale per gli spawn nuovi chiesti dal Capitano; il watchdog, l'operatore, il Dottore e il roster del primo avvio
# non passano di qui. Uscita 10 del gate = niente posto (75, come il Mentor: «non ora»); qualunque altra cosa (script assente,
# errore) = si parte. JHT_SPAWN_GATE=off lo spegne.
case "$ROLE" in
  scout|analista|scorer)
    case "$(printf '%s' "${JHT_AGENT_NAME:-}" | tr 'A-Z' 'a-z')" in
      capitano|capitano-*)
        # `jht team start <ruolo>` dato dal Capitano mette da solo JHT_SPAWN_SRC=cli-team-start: e' lo stesso spawn chiesto
        # dall'agente, non quello dell'operatore (che non ha JHT_AGENT_NAME), e deve passare dal cancello. Sulla VPS da 7,7 GB
        # il Capitano ne ha avviati 12 cosi', a 18 sessioni il kernel ha ucciso tutto.
        if { [ -z "${JHT_SPAWN_SRC:-}" ] || [ "${JHT_SPAWN_SRC:-}" = "cli-team-start" ]; } && [ "${JHT_SPAWN_GATE:-}" != "off" ] && ! tmux has-session -t "=$SESSION" 2>/dev/null; then
          _gate_rc=0
          python3 /app/shared/skills/spawn_gate.py check --role "$ROLE" || _gate_rc=$?
          if [ "$_gate_rc" -eq 10 ]; then
            _role_refusal_reason=capacity
            exit 75
          fi
        fi
        ;;
    esac
    ;;
esac
# --- fine cancello dei posti

# Capitano, watchdog e operatore possono chiedere lo stesso spawn quasi nello
# stesso istante. Prima il controllo `tmux has-session` arrivava DOPO `rm -rf`
# delle cartelle skill: due start concorrenti cancellavano la destinazione
# mentre l'altro processo la copiava (`cp: ... No such file or directory`).
# Serializziamo per sessione e riconosciamo l'idempotenza prima di toccare la
# workdir. `flock` è disponibile nel container Linux; fuori dal container il
# fallback conserva il comportamento storico.
_spawn_stage="lock_wait"
_spawn_flock_started_s="$(date -u +%s)"
_spawn_lock="${JHT_HOME:-/jht_home}/locks/start-${SESSION}.lock"
BURST_BUDGET="/app/shared/runtime/pi-harness/burst-budget.js"
[ -f "$BURST_BUDGET" ] || BURST_BUDGET="$DEV_TEAM_DIR/../shared/runtime/pi-harness/burst-budget.js"
if [ "$ROLE" = scout ] && jht_timeout 3 node "$BURST_BUDGET" mode >/dev/null 2>&1 9>&-; then
  _spawn_lock="${JHT_HOME:-/jht_home}/locks/start-SCOUT.lock"
fi
if command -v flock >/dev/null 2>&1; then
  mkdir -p "${JHT_HOME:-/jht_home}/locks"
  exec 9>"$_spawn_lock"
  if ! flock -w "$JHT_SPAWN_LOCK_WAIT_SEC" 9; then
    _spawn_stage="lock_timeout"
    _holder="$(_spawn_lock_holder "$_spawn_lock" 9>&-)"
    echo "Error: timed out after ${JHT_SPAWN_LOCK_WAIT_SEC}s waiting for the concurrent spawn of '$SESSION' (lock holder: ${_holder:-unknown})." >&2
    exit 1
  fi
fi
_spawn_flock_wait_s=$(( $(date -u +%s) - _spawn_flock_started_s ))
_spawn_stage="idempotence_probe"
# `=` forza l'EXACT match. Senza, la risoluzione dei target tmux prosegue col
# prefisso: `-t SENTINELLA` trova SENTINELLA-WORKER, `-t SCOUT-1` trova
# SCOUT-10, `-t CRITICO` trova CRITICO-S3. Su questa riga il prezzo e' il
# peggiore possibile: la sessione chiesta NON esiste, il guard la dichiara
# "already active" ed esce 0, quindi l'agente non nasce mai e nessun respawn
# lo ricreera' — il fallimento e' silenzioso e permanente. Non e' teorico:
# registrato in produzione come prefix-match SENTINELLA vs SENTINELLA-WORKER
# che ha bloccato un relaunch. Stessa convenzione di agent-watchdog.sh.
#
# E il tetto di tempo qui NON e' ridondante con quello della new-session piu'
# sotto: il PRIMO client tmux dopo la presa del lock e' questo. Se il server
# e' incantato — l'ipotesi di root cause dell'incidente da 756 respawn falliti
# — si appende QUI, col fd 9 in mano, e la guardia irrobustita 600 righe sotto
# non viene mai raggiunta. Sarebbe lo stesso lockout permanente, spostato di
# un client. `9>&-` per la stessa ragione degli altri: se il client sopravvive
# al proprio tetto, non deve portarsi via il lock.
_hs_rc=0
jht_timeout "$JHT_SPAWN_TMUX_PROBE_SEC" tmux has-session -t "=$SESSION" 2>/dev/null 9>&- || _hs_rc=$?
if [ "$_hs_rc" -eq 0 ]; then
  _spawn_stage="already_active"
  echo "Session '$SESSION' is already active."
  echo "Connect with: tmux attach -t \"$SESSION\""
  exit 0
fi
# Un rc diverso da 0 e 1 significa che la domanda "esiste?" non ha avuto
# risposta: ne' si', ne' no. Le due strade non sono simmetriche.
#
# Uscire 0 come se esistesse e' la scelta peggiore possibile: e' la stessa
# frase ("already active") che il difetto del prefix matching qui sopra
# produceva, ed e' INFALSIFICABILE a valle — nessun consumatore distingue una
# sessione viva da una dichiarata viva, quindi l'agente non nasce e nessuno
# lo cerchera' piu'. Un guasto silenzioso e permanente al posto di uno
# rumoroso e temporaneo.
#
# Si prosegue quindi come se NON esistesse, per quattro ragioni:
#  1. questo guard e' un'ottimizzazione (evita lavoro inutile e da' un
#     messaggio gentile), non il meccanismo di sicurezza. L'autorita' su "quel
#     nome e' occupato" e' tmux stesso, che rifiuta atomicamente la
#     new-session con `duplicate session`: quando l'ottimizzazione non sa
#     rispondere, si ricade sull'autorita';
#  2. quel rifiuto e' ora diagnosticabile e NON distruttivo — l'rc viene
#     discriminato e la pulizia vive solo nel ramo del tetto scaduto, quindi
#     ricadere sul `duplicate session` costa una riga d'errore veritiera e non
#     la sessione di un altro agente (prima di quel fix questa strada era
#     impraticabile);
#  3. ogni passo a valle ha un tetto (new-session, pulizia, attesa del REPL),
#     quindi proseguire non puo' ricreare l'attesa illimitata che stiamo
#     chiudendo: nel caso davvero incantato questo ramo degrada da solo a un
#     errore in meno di un minuto;
#  4. se il server era soltanto LENTO — probe scaduto ma tmux vivo — questa e'
#     la strada che riesce, invece di lasciare a terra proprio i ruoli
#     effimeri (CRITICO di uno Scrittore) i cui chiamanti non guardano l'rc e
#     resterebbero in attesa di un verdetto che non arriva.
# Il prezzo, se la sessione esisteva davvero: una ricopiatura delle skill
# sotto i piedi di un agente vivo (transitoria, e serializzata dal flock) e un
# fallimento rumoroso ma onesto. Accettabile in cambio del punto 1.
if [ "$_hs_rc" -ne 1 ]; then
  echo "  ⚠ 'tmux has-session' for '$SESSION' did not answer (rc=$_hs_rc) — continuing as if the session did not exist; tmux itself will reject a duplicate."
fi
# T362: same measured budget as the brake; only dollar bursts share the Scout spawn lock.
_burst_scout=0
_spawn_stage="burst_reserve"
case "$ROLE" in
  scout|analista)
    _burst_reason=0
    _burst_out="$(jht_timeout 3 node "$BURST_BUDGET" check "$ROLE" spawn 9>&-)" || _burst_reason=$?
    if [ "$_burst_reason" -eq 0 ] && [ "$ROLE" = scout ]; then
      _burst_out="$(jht_timeout 3 node "$BURST_BUDGET" stage 9>&-)" || _burst_reason=$?
    fi
    if [ "$ROLE" = scout ] && [[ "$_burst_out" = *'"applies":true'* ]]; then
      _burst_scout=1
      JHT_WORKER_BRIEF="${JHT_WORKER_BRIEF:-[@capitano -> @scout-$INSTANCE] [MSG] Start the main loop. First command: python3 /app/shared/skills/scout_coord.py auto scout-$INSTANCE}"
    fi
    if [ "$_burst_reason" -ne 0 ]; then
      # No answer from the check (a timeout, a tool that is not there) is not a decision of the reserve: the start is held all the same, and the reason says it could not be verified.
      _role_refusal_reason=burst-accounting-unavailable
      case "$_burst_out" in *burst-reserve*) _role_refusal_reason=burst-reserve ;; *snapshot-stale*) _role_refusal_reason=snapshot-stale ;; *snapshot-unavailable*) _role_refusal_reason=snapshot-unavailable ;; *burst-stage*) _role_refusal_reason=burst-stage ;; esac
      printf '%s\n' "$_burst_out" >&2
      exit 75
    fi
    ;;
esac
# ── Disco quasi pieno: nessun NUOVO avvio ───────────────────────────────────
# DOPO la sonda di idempotenza (un agente gia' vivo esce 0 qui sopra, intatto) e
# PRIMA di toccare workdir, skill e tmux. Sotto il 3% di spazio libero si rifiuta
# col codice chiuso `disk_low`: la frase la stampa host_vitals.py dalla tabella
# codice->frase, non questo script. Vedi jht_spawn_disk_guard in spawn-lib.sh.
_spawn_stage="disk_guard"
if ! jht_spawn_disk_guard; then
  _spawn_stage="disk_low"
  echo "Refusing to start '$SESSION': disk_low." >&2
  exit 1
fi
_spawn_stage="preflight"

# Determina effort in base al mode
if [ "$MODE" = "fast" ]; then
  effort="low"
fi

# ── Selezione provider CLI (multi-provider) ──────────────────────────────────
# Legge ~/.jht/jht.config.json per scegliere tra claude / codex / kimi
# e capire se usare api_key (env var) o subscription (sessione CLI esistente).
# Default: claude subscription (comportamento pre-multi-provider).

# In the JHT container HOME is overridden to /jht_home (the bind-mount
# that matches the host's ~/.jht), so the provider config lives at
# ${HOME}/jht.config.json — not ${HOME}/.jht/jht.config.json. On the
# host the same file is at ~/.jht/jht.config.json. Honour JHT_HOME
# when set (container path), fall back to ~/.jht for host runs.
if [ -n "${JHT_HOME:-}" ] && [ -f "${JHT_HOME}/jht.config.json" ]; then
  JHT_CONFIG_FILE="${JHT_HOME}/jht.config.json"
else
  JHT_CONFIG_FILE="${HOME}/.jht/jht.config.json"
fi

extract_provider_info() {
  local cfg="$1"
  if ! [ -f "$cfg" ]; then
    echo "||"
    return
  fi
  if command -v python3 &>/dev/null; then
    python3 - "$cfg" 2>/dev/null <<'PYEOF' || echo "||"
import json, os, sys
try:
    with open(sys.argv[1]) as f:
        c = json.load(f)
    active = c.get("active_provider", "") or ""
    prov = (c.get("providers") or {}).get(active, {}) if active else {}
    auth = prov.get("auth_method", "") or ""
    key = "" if os.environ.get("JHT_API_KEY_FILE") or prov.get("api_key_ref") else prov.get("api_key", "") or ""
    print(f"{active}|{auth}|{key}")
except Exception:
    print("||")
PYEOF
  elif command -v jq &>/dev/null; then
    local active auth key
    active=$(jq -r '.active_provider // ""' "$cfg" 2>/dev/null || echo "")
    if [ -n "$active" ]; then
      auth=$(jq -r ".providers[\"$active\"].auth_method // \"\"" "$cfg" 2>/dev/null || echo "")
      key=$([ -n "${JHT_API_KEY_FILE:-}" ] || jq -r ".providers[\"$active\"].api_key // \"\"" "$cfg" 2>/dev/null || echo "")
    else
      auth=""
      key=""
    fi
    echo "${active}|${auth}|${key}"
  else
    echo "||"
  fi
}

IFS='|' read -r PROVIDER AUTH_METHOD API_KEY <<< "$(extract_provider_info "$JHT_CONFIG_FILE")"

# Traduce gli alias semantici della mappa ruoli nei modelli Codex:
#   opus   == gpt-5.6-sol
#   sonnet == gpt-5.6-terra
# e le classi che `team.role_models` puo' chiedere (sol, terra, luna). Luna
# non ha un alias nella mappa ruoli: ci si arriva solo dalla config.

# Modello ed effort di QUESTO ruolo da `team.role_models.<ruolo>` del config:
# stampa «classe|effort», vuoti se non c'e' niente (allora vale la mappa
# ruoli, invariata). La classe e' sol/terra/luna, l'effort low/medium/high:
# gli stessi elenchi di shared/config/schema.ts. Un valore fuori elenco, o una
# chiave sconosciuta, ferma l'avvio: un refuso non deve diventare consumo sul
# modello sbagliato con l'aria di aver funzionato.
jht_role_model_override() {
  local cfg="$1" role="$2"
  if [ ! -f "$cfg" ] || ! command -v python3 >/dev/null 2>&1; then
    printf '|\n'
    return 0
  fi
  python3 - "$cfg" "$role" <<'PYEOF'
import json, sys
path, role = sys.argv[1], sys.argv[2]
try:
    with open(path, encoding="utf-8") as handle:
        cfg = json.load(handle)
except (OSError, ValueError):
    # Il config illeggibile lo rifiuta gia' la scelta del provider.
    print("|")
    raise SystemExit(0)
team = cfg.get("team") if isinstance(cfg, dict) else None
models = team.get("role_models") if isinstance(team, dict) else None
entry = models.get(role) if isinstance(models, dict) else None
if entry is None:
    print("|")
    raise SystemExit(0)
where = f"team.role_models.{role}"
allowed = {"model": ("sol", "terra", "luna"), "effort": ("low", "medium", "high")}
if not isinstance(entry, dict):
    print(f"Error: {where} must be an object with model and/or effort.", file=sys.stderr)
    raise SystemExit(1)
unknown = sorted(set(entry) - set(allowed))
if unknown:
    print(f"Error: {where} has unknown keys {unknown}; allowed: model, effort.", file=sys.stderr)
    raise SystemExit(1)
values = []
for key, choices in allowed.items():
    value = entry.get(key)
    if value is not None and value not in choices:
        print(f"Error: {where}.{key} '{value}' is not one of {', '.join(choices)}.", file=sys.stderr)
        raise SystemExit(1)
    values.append(value or "")
print("|".join(values))
PYEOF
}

# Chi è l'agente, per il Pannello Agenti: «cli|modello|effort» dei valori
# EFFETTIVI di questo spawn, quelli che il CLI riceve davvero. Un valore che
# non è fra gli ammessi resta vuoto, e uno vuoto non si scrive: sono gli stessi
# filtri di agent_control.py e del nativo. Kimi non riceve né modello né
# effort (usa il proprio default e il «thinking»), lo scorer locale nemmeno.
jht_agent_identity() {
  local cli_bin="$1" model_override="$2" codex_model="$3" pi_model="$4" effort="$5"
  local cli="" model="" eff=""
  case "$cli_bin" in
    claude)  cli="claude"; model="${model_override:-opus}"; eff="$effort" ;;
    codex)   cli="codex";  model="$codex_model";            eff="$effort" ;;
    pi)      cli="pi";     model="$pi_model";               eff="$effort" ;;
    kimi)    cli="kimi" ;;
    python3) cli="local" ;;
  esac
  case "$eff" in low|medium|high) ;; *) eff="" ;; esac
  [[ "$model" =~ ^[A-Za-z0-9][A-Za-z0-9._:-]{0,39}$ ]] || model=""
  printf '%s|%s|%s\n' "$cli" "$model" "$eff"
}

# Override per ruolo dal config (team.role_models). L'effort lo cambia per ogni
# CLI che lo riceve, ma non in modalita' fast, che e' una richiesta esplicita
# di QUESTO avvio. La classe vale solo per Codex e pi: le CLI di Claude e Kimi
# tengono la mappa ruoli, e lo si dice (più sotto, quando si sa l'harness)
# invece di ignorarlo in silenzio.
if ! _role_override="$(jht_role_model_override "$JHT_CONFIG_FILE" "$ROLE")"; then
  exit 1
fi
IFS='|' read -r role_model role_effort <<< "$_role_override"
if [ -n "$role_effort" ] && [ "$MODE" != "fast" ]; then
  effort="$role_effort"
fi

# Nessun default implicito: il provider e' configurazione utente. Se il file
# manca, e' illeggibile o contiene un valore sconosciuto, avviare un CLI
# diverso trasformerebbe un errore di configurazione in consumo e lavoro sul
# provider sbagliato.
CLI_BIN=""
CLI_ARGS=""
CLI_ENV_PREFIX=""

case "$PROVIDER" in
  anthropic|claude)
    CLI_BIN="claude"
    CLI_ARGS="--dangerously-skip-permissions --effort $effort"
    # Override modello per ruolo. I ruoli "Opus high" (capitano/scrittore/
    # critico/mentor) hanno model_override VUOTO: la CLI claude di oggi defaulta
    # a Sonnet (NON Opus), quindi passiamo Opus ESPLICITAMENTE invece di affidarci
    # a un "default account = opus" che non vale più. I ruoli con override
    # esplicito (es. sonnet per scout/analista/scorer/assistente/sentinella) lo usano.
    if [ -n "$model_override" ]; then
      CLI_ARGS="$CLI_ARGS --model $model_override"
    else
      CLI_ARGS="$CLI_ARGS --model opus"
    fi
    if [ "$AUTH_METHOD" = "api_key" ] && [ -n "$API_KEY" ]; then
      CLI_ENV_PREFIX="ANTHROPIC_API_KEY='${API_KEY}' "
    fi
    ;;
  openai|codex)
    CLI_BIN="codex"
    # without a pin, a light role (scout, analista, sentinella) takes the class provider-models.list gives it, as on GLM
    openai_table_class=""
    [ -n "$role_model" ] || openai_table_class="$(jht_provider_role_class openai "$ROLE")"
    if ! codex_model="$(resolve_codex_model "${role_model:-${openai_table_class:-$model_override}}")"; then
      exit 1
    fi
    # --yolo è alias di --dangerously-bypass-approvals-and-sandbox:
    # salta sia approval che sandbox FS, così l'agente può scrivere
    # chat.jsonl, creare la profile dir, ecc. senza bloccarsi sul
    # prompt di approval (equivalente di claude --dangerously-skip-permissions).
    # Codex non ha un --effort flag; l'effort passa via -c. Il modello invece
    # va passato separatamente: senza --model tutti i ruoli ereditavano il
    # default del CLI (gpt-5.6-sol), inclusi quelli calibrati su Terra.
    # project_doc_max_bytes: senza, Codex tronca AGENTS.md a 32 KiB (vedi
    # JHT_CODEX_PROJECT_DOC_MAX_BYTES in spawn-lib.sh).
    CLI_ARGS="$(python3 "$JHT_SPAWN_LIB_DIR/../shared/skills/codex_launch_policy.py" --model "$codex_model" --effort "$effort" --doc-max-bytes "$JHT_CODEX_PROJECT_DOC_MAX_BYTES")" || exit $?
    # --search: ricerca web nativa per i ruoli che la usano (parita' con
    # WebSearch di Claude; elenco in spawn-lib.sh), se il loro interruttore
    # negli arricchimenti è acceso (T325: quello dell'Analista è spento di default).
    if jht_web_search_switch_on "$ROLE"; then
      CLI_ARGS="$CLI_ARGS --search"
    fi
    if [ "$AUTH_METHOD" = "api_key" ] && [ -n "$API_KEY" ]; then
      CLI_ENV_PREFIX="OPENAI_API_KEY='${API_KEY}' "
    fi
    ;;
  kimi|moonshot)
    CLI_BIN="kimi"
    # --yolo auto-approves every shell command so the agent can write
    # chat.jsonl, create the profile dir, etc. without blocking on the
    # approval prompt (equivalent of Claude's --dangerously-skip-permissions).
    # --max-steps-per-turn 100 (2026-06-25): cap il loop autonomo di un turno
    # a 100 step (default kimi-cli = 1000). K2.7-Code tende a turni lunghissimi
    # (rabbit-hole: scraping a mano + processor custom, ~170k token / 0 output);
    # 100 cappa SOLO i runaway veri (un batch sano è ~20 step → non si pianta).
    # Quando un worker tocca il cap, la CLI termina il turno con "Max number of
    # steps reached" e ASPETTA input (max_ralph=0, niente auto-continue): è il
    # Capitano a sbloccarlo con un "Continua" (regola C-08 ter). Trasforma i
    # runaway in checkpoint controllabili invece che in burn cieco.
    # --no-thinking (#5, 2026-06-30): K2.7-Code ha il "thinking" (catena di reasoning
    # fatturata come output) ON di default; è la causa del coordinator-burn — i
    # coordinatori Kimi costavano ~7-12x un tick di Codex (vedi
    # docs/internal/_archive/2026-06-29-coordinator-burn-kimi-vs-codex.md). Lo spegniamo SOLO
    # per i COORDINATORI (Capitano + Sentinella): il loro lavoro non è user-facing,
    # lì il thinking è idle-burn puro (il Capitano congelato bruciava ~35 kT/h solo
    # per ri-deliberare "resto in coast"). I WORKER (Scout/Analista/Scorer/Scrittore/
    # Critico) e gli user-facing (Assistente/Mentor) LO TENGONO: a loro serve
    # l'intelligenza per trovare e valutare offerte (a thinking spento il team betaB
    # non trovava nulla). Revisione mirata del "tutti off" del 2026-06-29; il flag
    # commuta in "Instant mode", il ragionamento resta visibile nella risposta.
    # REVISIONE 2026-07-01: il CAPITANO torna a thinking ON. Prova sul campo (beta-3):
    # il Capitano Kimi a thinking OFF ha VIOLATO il gate writer-on-demand (C-10) —
    # ha invertito la regola ("il filtro è score>=50, non write_requested") e ordinato
    # 30 CV mai richiesti, bruciando il weekly all'88%. Il coordinamento del Capitano
    # (enforcement dei gate, giudizio pacing) richiede la catena di reasoning: senza,
    # Kimi delibera male e fa danni gravi. Costa di più del coast-burn ma è NECESSARIO.
    # La SENTINELLA resta OFF (compito più stretto: monitoraggio/soglie) — si osserva
    # nei prossimi giorni se regge. Doc: docs/internal/postmortems/2026-07-01-capitano-kimi-thinking-off-writer-gate.md
    THINKING_FLAG=""
    case "$(printf '%s' "$ROLE" | tr 'A-Z' 'a-z')" in
      sentinella) THINKING_FLAG=" --no-thinking" ;;
    esac
    CLI_ARGS="--yolo --max-steps-per-turn 100${THINKING_FLAG}"
    if [ "$AUTH_METHOD" = "api_key" ] && [ -n "$API_KEY" ]; then
      CLI_ENV_PREFIX="MOONSHOT_API_KEY='${API_KEY}' "
    fi
    ;;
  glm)
    # GLM (Z.ai) runs only on the pi harness, with an API key: the harness block below puts pi in place of this stub
    # (jht_pi_provider_check refuses it on any other harness).
    CLI_BIN="pi"
    CLI_ARGS=""
    ;;
  *)
    echo "Error: active_provider is missing or unsupported in '$JHT_CONFIG_FILE'." >&2
    echo "Configure it with jht setup or jht config before starting the team." >&2
    exit 1
    ;;
esac

# ── Harness dell'agente (codex | pi) ─────────────────────────────────────────
# `harness` nel config (jht setup, jht providers harness) fa girare TUTTI i
# ruoli su pi invece che sulla CLI del provider; JHT_AGENT_HARNESS_<RUOLO> lo
# cambia per quel solo ruolo. Senza, non cambia nulla. Regole e perché in
# spawn-harness.sh e spawn-lib.sh (jht_pi_provider_check). Il modello e
# l'effort sono quelli che lo stesso ruolo avrebbe su Codex; gli argomenti si
# compongono più sotto, quando la workdir con AGENTS.md e le skill esiste.
AGENT_HARNESS="$(jht_role_harness "$ROLE" "$JHT_CONFIG_FILE")" || exit 1
# Nota sul pin di classe ignorato: solo sulla CLI di Claude o Kimi. Sull'harness
# pi il pin vale per ogni provider (blocco pi qui sotto: role_model vince), e dire
# il contrario faceva credere che una prova con l'Analista su «terra» girasse sulla mappa.
if [ -n "$role_model" ] && [ "$AGENT_HARNESS" != "pi" ]; then
  case "$PROVIDER" in
    openai|codex) ;;
    *) echo "  Note: team.role_models.$ROLE.model applies to Codex and pi only; provider '$PROVIDER' keeps the role map." ;;
  esac
fi
# Fine della nota sul pin di classe.
if [ "$PROVIDER" = "glm" ] && [ "$AGENT_HARNESS" != "pi" ]; then
  echo "Error: GLM runs only on the pi harness (harness is '$AGENT_HARNESS'): jht setup --provider glm --harness pi, or jht providers harness pi." >&2
  exit 1
fi
if [ "$AGENT_HARNESS" = "pi" ]; then
  if ! jht_pi_provider_check "$PROVIDER" "$AUTH_METHOD"; then
    exit 1
  fi
  # glm and kimi: the model of the role's class from provider-models.list; openai: the Codex model of that class
  if pi_api="$(jht_pi_api_provider "$PROVIDER")"; then
    # a pin in the config wins; without it the table of the provider may give the role a class of its own (provider-models.list)
    pi_table_role=""
    [ -n "$role_model" ] || pi_table_role="$ROLE"
    pi_model="$(jht_provider_model "$pi_api" "${role_model:-$model_override}" "$pi_table_role")" || exit 1
  else
    # openai: the Codex table; without a pin a light role takes the class provider-models.list gives it, as on GLM
    pi_role_class=""
    [ -n "$role_model" ] || pi_role_class="$(jht_provider_role_class "$PROVIDER" "$ROLE")"
    pi_model="$(resolve_codex_model "${role_model:-${pi_role_class:-$model_override}}")" || exit 1
  fi
  CLI_BIN="pi"
  CLI_ARGS=""
  # La chiave API, se c'è, resta quella del ramo openai qui sopra.
  CLI_ENV_PREFIX="PI_CODING_AGENT_DIR='$(jht_pi_agent_dir)' PI_SKIP_VERSION_CHECK=1 PI_TELEMETRY=0 ${CLI_ENV_PREFIX}"
fi

# Override sperimentale e ROLE-SCOPED della missione M5. Non aggiunge un
# quarto provider globale: active_provider continua a governare tutti gli
# altri agenti. Il runner rilegge e valida la config (incluso host locale)
# prima di toccare la coda dello Scorer.
if [ "$(printf '%s' "$ROLE" | tr 'A-Z' 'a-z')" = "scorer" ] && \
   [ -f "$JHT_CONFIG_FILE" ] && command -v python3 >/dev/null 2>&1 && \
   python3 - "$JHT_CONFIG_FILE" >/dev/null 2>&1 <<'PYEOF'
import json, sys
try:
    with open(sys.argv[1], encoding="utf-8") as handle:
        cfg = json.load(handle)
    raise SystemExit(0 if cfg.get("team", {}).get("local_scorer", {}).get("enabled") is True else 1)
except (OSError, TypeError, ValueError):
    raise SystemExit(1)
PYEOF
then
  LOCAL_SCORER_RUNNER="/app/shared/skills/local_scorer.py"
  [ -f "$LOCAL_SCORER_RUNNER" ] || LOCAL_SCORER_RUNNER="$DEV_TEAM_DIR/../shared/skills/local_scorer.py"
  CLI_BIN="python3"
  CLI_ARGS="$LOCAL_SCORER_RUNNER serve"
  CLI_ENV_PREFIX=""
  PROVIDER="local-scorer"
  AUTH_METHOD="local-endpoint"
fi

# A team on the ChatGPT subscription (Codex) from before 0.4.0: it starts, with the one warning (release-providers.js,
# CODEX_LEGACY_WARNING; the CLI says the same in team start, doctor, status and the setup).
JHT_CODEX_LEGACY_WARNING="The ChatGPT subscription (Codex) is no longer offered to new users from 0.4.0: your team keeps working; to move to Pi, with an OpenAI or Claude API key or with the ChatGPT subscription: jht setup"
if [ "$CLI_BIN" = "codex" ]; then
  echo "Warning: $JHT_CODEX_LEGACY_WARNING" >&2
fi

# Verifica prerequisiti della CLI scelta
if ! command -v "$CLI_BIN" &>/dev/null; then
  echo "Error: command '$CLI_BIN' not found (configured provider: $PROVIDER)."
  case "$CLI_BIN" in
    # A team on the ChatGPT subscription (Codex) from before 0.4.0 keeps working: its CLI is installed again by the update.
    # The other CLIs are not offered in this release (shared/runtime/release-providers.js): the way out is the setup.
    codex)  echo "The Codex CLI is not installed: jht providers update codex. $JHT_CODEX_LEGACY_WARNING" ;;
    claude|kimi) echo "Provider '$PROVIDER' is not offered in this release: the team runs on Pi with an API key. Run: jht setup" ;;
    pi)     echo "Install pi: bash $JHT_PI_INSTALL" ;;
  esac
  exit 1
fi
if [ "$CLI_BIN" = "pi" ] && { ! jht_pi_version_check || ! jht_pi_credentials_check "$JHT_CONFIG_FILE"; }; then
  exit 1
fi
if ! command -v tmux &>/dev/null; then
  echo "Error: tmux not found. Install it with: sudo apt install tmux"
  exit 1
fi

# ── Soppressione auto-update interattivo di kimi ─────────────────────────────
# Kimi CLI mostra un blocking gate TUI "kimi-cli update available" con default
# Enter = "Upgrade now" che esegue `uv tool upgrade kimi-cli` e poi sys.exit.
# Stessa dinamica di codex: il nostro Enter auto-accept (anche dopo verify)
# trigga l'update che su NTFS/WSL2 bind-mount fallisce, kimi esce → sessione
# cade sulla shell. Il binario espone una env var ufficiale: settandola il
# gate viene saltato interamente. Applicata per tutti gli agenti (l'env var
# è innocua anche quando kimi non è il provider attivo).
export KIMI_CLI_NO_AUTO_UPDATE=1

# ── Soppressione auto-update interattivo di codex ────────────────────────────
# Codex mostra un prompt TUI "Update now / Skip / Skip until next version"
# quando rileva una versione più recente, con "Update now" selezionato di
# default. Gli auto-Enter che mandiamo per chiudere il trust-dialog finiscono
# sul prompt update, codex lancia `npm install -g @openai/codex` che fallisce
# con EACCES durante il rename() atomico su bind-mount NTFS/WSL2 (rename di
# @openai/codex mentre il binario è in uso non è supportato), exit 243 →
# sessione tmux torna al prompt shell, agente risulta "online" ma morto.
#
# Fix: settiamo dismissed_version = latest_version in $JHT_HOME/.codex/
# version.json prima del launch. Chiave confermata guardando le stringhe del
# binario Rust (dismissed_version accanto a latest_version/last_checked_at).
if [ "$CLI_BIN" = "codex" ]; then
  CODEX_VERSION_FILE="${JHT_HOME:-/jht_home}/.codex/version.json"
  if [ -f "$CODEX_VERSION_FILE" ] && command -v python3 &>/dev/null; then
    python3 - "$CODEX_VERSION_FILE" <<'PYEOF' || true
import json, sys
p = sys.argv[1]
try:
    with open(p) as f:
        data = json.load(f)
    latest = data.get("latest_version")
    if latest and data.get("dismissed_version") != latest:
        data["dismissed_version"] = latest
        with open(p, "w") as f:
            json.dump(data, f)
except Exception:
    pass
PYEOF
  fi
fi

# ── Cartelle JHT e stato SQLite di Codex ──────────────────────────────────────
source "$DEV_TEAM_DIR/agent-directories.sh"

# Directory di lavoro dell'agente nella zona nascosta. La stessa funzione che
# risolve il nome sessione rende CRITICO-SN anche un workspace separato: due
# Writer non condividono identita', tmp o skill durante review concorrenti.
if ! AGENT_NAME="$(jht_spawn_agent_name "$ROLE" "$INSTANCE")"; then
  echo "Error: invalid agent instance '$INSTANCE'." >&2
  exit 1
fi
AGENT_DIR="$JHT_AGENTS_DIR/$AGENT_NAME"
mkdir -p "$AGENT_DIR"

# ── DB di coordinamento Scout (issue #132) ───────────────────────────────────
# Nel run Windows del 2026-08-05 il primo Scout non è riuscito ad aprire il
# database di coordinamento — `$JHT_HOME/data/` non esisteva e nessuno la
# creava — e ha proseguito scegliendosi un fallback scrivibile: due agenti
# possono così credere di coordinarsi mentre guardano due file diversi. La
# cartella e il file si creano e si VERIFICANO qui, prima dello spawn, perché
# il primo a scoprire il problema non deve essere un agente a metà
# negoziazione. Un fallimento NON blocca lo Scout (sorgere si può anche da
# soli) ma resta a schermo: da lì in poi `scout_coord.py` esce 3 con un
# messaggio azionabile invece di inventarsi un secondo database.
if [ "$ROLE" = "scout" ] && command -v python3 >/dev/null 2>&1; then
  COORD_SCRIPT="/app/shared/skills/scout_coord.py"
  [ -f "$COORD_SCRIPT" ] || COORD_SCRIPT="$DEV_TEAM_DIR/../shared/skills/scout_coord.py"
  if [ -f "$COORD_SCRIPT" ]; then
    python3 "$COORD_SCRIPT" bootstrap || \
      echo "⚠️  scout coordination db NOT ready — see the message above (issue #132)"
  fi
fi

# Workspace layout (RULE-T12): agents must use these subdirs instead of
# scattering files at the root of $AGENT_DIR. tools/ holds helper
# scripts the agent wrote for itself; tmp/ holds throwaway intermediate
# scratch (downloaded JDs, draft buffers, …) and is wiped by the agent
# at boot for files older than 7 days.
mkdir -p "$AGENT_DIR/tools" "$AGENT_DIR/tmp"

# ── Pre-trust della cwd per Codex CLI ────────────────────────────────────────
# Codex mostra al primo avvio in una nuova working dir un prompt blocking
# "Do you trust the contents of this directory?" (default = nessuna scelta).
# Quando lo spawn avviene dentro `tmux new -s NAME 'codex ...'` il prompt
# resta in attesa, dopo qualche secondo codex esce silenziosamente → il
# pane tmux torna a bash e i messaggi successivi vengono interpretati come
# comandi shell ("command not found").
#
# Fix: scriviamo idempotentemente l'entry trust_level="trusted" per la
# AGENT_DIR corrente in $JHT_HOME/.codex/config.toml prima di lanciare la
# CLI. Funziona anche per gli scout/analista/scrittore/critico spawnati
# on-demand dal Capitano (cwd dinamiche non note al boot di pid1).
# Vedi docs/internal/_archive/2026-05-20-vps-bootstrap-bugs.md §Bug #2.
if [ "$CLI_BIN" = "codex" ]; then
  CODEX_CONFIG_FILE="${JHT_HOME:-/jht_home}/.codex/config.toml"
  mkdir -p "$(dirname "$CODEX_CONFIG_FILE")"
  touch "$CODEX_CONFIG_FILE"
  TRUST_KEY="[projects.\"$AGENT_DIR\"]"
  if ! grep -qF "$TRUST_KEY" "$CODEX_CONFIG_FILE"; then
    printf '\n%s\ntrust_level = "trusted"\n' "$TRUST_KEY" >> "$CODEX_CONFIG_FILE"
  fi
fi

# ── File d'identità per l'agente ──────────────────────────────────────────────
# Convenzione per provider:
#   - Claude Code legge CLAUDE.md
#   - Codex + Kimi leggono AGENTS.md (standard OpenAI / Moonshot)
# Il contenuto è identico, cambia solo il nome del file.
# Dal programma, non dal provider: Claude su pi (con una chiave API) legge AGENTS.md come ogni agente pi.
case "$CLI_BIN" in
  claude) IDENTITY_FILE="CLAUDE.md" ;;
  *)      IDENTITY_FILE="AGENTS.md" ;;
esac
IDENTITY_DEST="$AGENT_DIR/$IDENTITY_FILE"

# Risoluzione locale del template d'identità.
# Convenzione: agents/<role>/<role>.<locale>.md → fallback agents/<role>/<role>.md.
# La cascata (i18n-prefs.json → $JHT_LANG → host.env → 'en') vive in
# .launcher/spawn-lib.sh::jht_spawn_user_locale, sourceata in testa a questo
# file: era codice locale a start-agent.sh, e i due agenti che NON passano da
# qui (Dottore e Mantenitore, spawnati da spawn-doctor.sh/spawn-maintainer.sh)
# se ne restavano fuori. Il default 'en' è la lingua master dei template — il
# `DEFAULT_LOCALE` di shared/i18n/types.ts, che questa riga citava, è sparito
# il 2026-07-25 con lo scaffolding TS irraggiungibile.
# Il fallback al baseline (`<role>.md`, sempre EN dal 2026-05-18) è
# silenzioso perché 'en' è il master language.
# Vedi docs/internal/experiments/2026-05-06-agent-prompts-i18n.md.
USER_LOCALE="$(jht_spawn_user_locale)"

# #7 — welcome i18n: invece di hardcodare il body del welcome in EN nel
# _welcome_kickoff, pescalo dal catalogo locali (shared/locales/<lang>.json
# via `t welcome.<role>`), risolto su USER_LOCALE. Fallback al testo EN
# hardcoded passato dal caller se il catalogo non è disponibile (build legacy
# senza i18n.sh) o la chiave è vuota → non si rompe mai.
export JHT_LANG="$USER_LOCALE"
[ -f /app/shared/i18n.sh ] && . /app/shared/i18n.sh 2>/dev/null || true
_welcome_body() {
  local role="$1" fallback="$2" body=""
  if declare -F t >/dev/null 2>&1; then
    body="$(t "welcome.$role" 2>/dev/null)"
  fi
  if [ -n "$body" ]; then printf '%s' "$body"; else printf '%s' "$fallback"; fi
}

LOCALIZED_TEMPLATE="$REPO_ROOT/agents/$ROLE/$ROLE.$USER_LOCALE.md"
BASELINE_TEMPLATE="$REPO_ROOT/agents/$ROLE/$ROLE.md"
if [ -f "$LOCALIZED_TEMPLATE" ]; then
  TEMPLATE="$LOCALIZED_TEMPLATE"
else
  TEMPLATE="$BASELINE_TEMPLATE"
fi

if [ ! -f "$TEMPLATE" ] && [ ! -f "$IDENTITY_DEST" ]; then
  echo "Error: template $TEMPLATE not found and $IDENTITY_FILE does not exist in $AGENT_DIR."
  echo "Create agents/$ROLE/$ROLE.md (baseline) or agents/$ROLE/$ROLE.$USER_LOCALE.md, or create $IDENTITY_DEST manually."
  exit 1
fi
# Copia il template se il file runtime non esiste o differisce dal repo.
# Confronto sul contenuto (cmp), non su mtime: se l'mtime del runtime
# diventa più recente del template (es. spawn precedenti scritti in
# ordine fuori-fase, o tocchi accidentali), un check "-nt" si rompe per
# sempre — il repo non vince più anche quando il prompt è cambiato.
# Il repo è single source of truth: se il contenuto diverge, il template
# vince sempre.
if [ -f "$TEMPLATE" ] && { [ ! -f "$IDENTITY_DEST" ] || ! cmp -s "$TEMPLATE" "$IDENTITY_DEST"; }; then
  cp "$TEMPLATE" "$IDENTITY_DEST"
  echo "  → $IDENTITY_FILE synchronized from template ($(basename "$TEMPLATE"))"
fi

# ── Team docs (team-rules, architettura) — fix-radice-A 2026-06-14 ───────────
# I prompt agente linkano [..](../_team/team-rules.md): path RELATIVO alla
# workdir runtime ($JHT_AGENTS_DIR/<role>/). Senza copiare i doc team-wide
# accanto alle workdir quel link è rotto a runtime (il file vive solo in
# /app/agents/_team/). Copiandoli in $JHT_AGENTS_DIR/_team/ il "../_team/..."
# risolve per OGNI agente, e la tassonomia role_family team-wide diventa
# raggiungibile. Locale-aware come le skill (variante <name>.<locale>.md → <name>.md).
TEAM_SRC="$REPO_ROOT/agents/_team"
TEAM_DEST="$JHT_AGENTS_DIR/_team"
if [ -d "$TEAM_SRC" ]; then
  mkdir -p "$TEAM_DEST"
  for f in "$TEAM_SRC"/*.md; do
    [ -f "$f" ] || continue
    base="$(basename "$f")"
    case "$base" in *.??.md) continue;; esac   # salta le varianti localizzate
    cp "$f" "$TEAM_DEST/$base"
    localized="$TEAM_SRC/${base%.md}.$USER_LOCALE.md"
    if [ "$USER_LOCALE" != "en" ] && [ -f "$localized" ]; then
      cp "$localized" "$TEAM_DEST/$base"
    fi
  done
fi

# ── Skill distribution ──────────────────────────────────────────────────────
# Unica implementazione condivisa con gli spawn speciali. skills.list resta
# la source of truth delle shared; agents/<role>/_skills aggiunge solo le
# private del ruolo. CLI_BIN e' gia' la selezione provider normalizzata.
JHT_APP_ROOT="$REPO_ROOT" jht_spawn_copy_skills \
  "$ROLE" "$AGENT_DIR" "start-agent" "$CLI_BIN"

# ── Warmup ~/.claude.json se manca ──────────────────────────────────────────
# Bug osservato 2026-05-12: Claude Code 2.1.139 considera "loggato" solo se
# ESISTONO ENTRAMBI $JHT_HOME/.claude/.credentials.json E $JHT_HOME/.claude.json.
# `jht oauth-login` scrive solo credentials.json — .claude.json viene scritto
# da claude TUI al primo boot effettivo. Quindi il PRIMO agente del bootstrap
# cade su "Select login method" e premendo "1" fa un nuovo OAuth (ignorando
# le credentials esistenti). Fix: prima di lanciare il claude TUI, se
# .claude.json manca, lo creiamo via warmup con `claude -p "ok"` (modalita'
# one-shot non-TUI, usa credentials.json e popola .claude.json all'avvio).
# Skippato se gia' popolato (es. agenti successivi al primo).
if [ "$CLI_BIN" = "claude" ] && [ -n "${JHT_HOME:-}" ]; then
  # Salta il wizard first-run della TUI claude + il warning bypass-permissions
  # (vedi _ensure_claude_onboarding sopra). Senza, ogni agente si blocca.
  _ensure_claude_onboarding "$JHT_HOME"
  CLI_ENV_PREFIX="IS_SANDBOX=1 ${CLI_ENV_PREFIX}"
  _claude_json="$JHT_HOME/.claude.json"
  if [ ! -s "$_claude_json" ] && [ -s "$JHT_HOME/.claude/.credentials.json" ]; then
    echo "  → warming up ~/.claude.json (missing; populating via claude -p)"
    # `timeout` nudo e NON `jht_timeout`, deliberatamente: qui il tetto non e'
    # un guard-rail, e' la condizione per eseguire. Se `timeout` manca (host
    # macOS senza coreutils GNU) l'rc 127 + `|| true` fa SALTARE il warmup, e
    # saltarlo e' recuperabile — l'agente cade su "Select login method" e il
    # watcher auto-Enter piu' sotto lo gestisce. Degradare al comando nudo
    # significherebbe invece lanciare senza tetto una chiamata di rete
    # interattiva in mezzo alla sezione critica del lock: peggio del difetto.
    HOME="$JHT_HOME" timeout 30 claude --dangerously-skip-permissions -p "ok" \
      >/dev/null 2>&1 || true
    if [ -s "$_claude_json" ]; then
      echo "  ✓ .claude.json populated ($(wc -c <"$_claude_json") bytes)"
    else
      echo "  ⚠ warmup did not populate .claude.json — the agent may fall back to Select login method"
    fi
  fi
fi

# pi: identità e skill passano per percorso. `--append-system-prompt` prende
# il TESTO stesso quando il file non esiste, quindi un AGENTS.md mancante non
# darebbe errore: l'agente partirebbe con un percorso al posto dell'identità.
if [ "$CLI_BIN" = "pi" ]; then
  if [ ! -s "$AGENT_DIR/AGENTS.md" ] || [ ! -d "$AGENT_DIR/.agents/skills" ]; then
    echo "Error: pi needs $AGENT_DIR/AGENTS.md and $AGENT_DIR/.agents/skills before it starts; one is missing." >&2
    exit 1
  fi
  if ! jht_pi_settings "$(jht_pi_agent_dir)/settings.json"; then
    exit 1
  fi
  CLI_ARGS="$(jht_pi_args "$AGENT_DIR" "$pi_model" "$effort" "$PROVIDER")$(jht_pi_extension_args "$ROLE")"
  # the Assistente takes up its last conversation again after a restart (spawn-lib.sh, jht_pi_resume_args)
  CLI_ARGS="$CLI_ARGS$(jht_pi_resume_args "$ROLE" "$AGENT_DIR" "$pi_model" "$PROVIDER")"
fi

# Chiave da file (JHT_API_KEY_FILE): il wrapper sta dopo le assegnazioni e prima del binario; il comando del pane non la contiene.
KEY_WRAP="$(jht_key_wrap "$PROVIDER" "$JHT_CONFIG_FILE")" || exit $?
FULL_CMD="${CLI_ENV_PREFIX}${KEY_WRAP}$(jht_cli_exec "$CLI_BIN")${CLI_ARGS:+ $CLI_ARGS}"

# Guscio di uno spawn interrotto. Col tetto sui client tmux qui sotto, un server
# che non risponde non appende piu' lo script: lo fa USCIRE (set -e) dopo che
# la sessione e' gia' stata creata, con un pane rimasto bash. Quel guscio e'
# il difetto che la verifica del REPL piu' sotto esiste per rimuovere: il guard di
# idempotenza lo dichiarerebbe "already active" per sempre, e per un worker il
# roster lo vedrebbe vivo fino al TTL. Finche' la sessione non e' dell'agente
# (_SPAWN_SESSION_CREATED=1) ogni uscita non-zero la rimuove, col tetto e senza
# fd 9 come ogni altro client di questa regione.
#
# Bash tiene UN SOLO trap EXIT per processo, e un secondo `trap ... EXIT`
# sostituisce il primo in silenzio. Regola: un solo installer, `trap
# _spawn_on_exit EXIT` in testa allo script (traccia per tentativo), che chiama
# `_spawn_abort_cleanup "$rc"` prima di scrivere la ricevuta. Questa funzione
# non installa trap e non richiama nessun gestore: sarebbe una ricorsione.
_SPAWN_SESSION_CREATED=0
_spawn_abort_cleanup() {
  local rc="${1:-$?}"
  if [ "$rc" -ne 0 ] && [ "$_SPAWN_SESSION_CREATED" = 1 ]; then
    echo "Error: spawn of '$SESSION' aborted after its tmux session was created (rc=$rc) — removing the half-made session so the next attempt does not find it already active." >&2
    jht_timeout "$JHT_SPAWN_TMUX_PROBE_SEC" tmux kill-session -t "=$SESSION" 2>/dev/null 9>&- || true
  fi
  return 0
}

# Ogni `tmux` da qui in giu' passa da `jht_spawn_tmux` (spawn-lib.sh): gira col
# fd 9 del flock ereditato, e un client appeso — server tmux incantato, il caso
# dei 756 respawn falliti — terrebbe il lock per sempre. Il tetto c'era solo
# sul guard di idempotenza e sulla new-session: il lockout che #228 ha chiuso
# si era spostato di un client, sui send-keys qui sotto. Invariante sotto test
# in tests/test_start_agent_spawn_lock_tmux_bounded.py.
send_env_vars() {
  # Inside the JHT container a fresh tmux bash resets HOME to the OS
  # default (/home/jht, from /etc/passwd) — but the CLI credential
  # files live under /jht_home (the bind-mounted ~/.jht from the
  # host). Without this override, kimi/claude/codex would report
  # "not logged in" even when the user authed successfully.
  #
  # Nota: esportiamo SEMPRE HOME (senza il guard `$JHT_HOME != $HOME`
  # che prima saltava il send-keys quando il caller aveva già HOME
  # settato a $JHT_HOME). Motivo: quando il Capitano — che gira dentro
  # una tmux dove HOME è già /jht_home — invoca start-agent.sh per
  # spawnare un agente figlio, la nuova tmux parte con una bash fresca
  # che legge /etc/passwd → HOME torna a /home/jht. Senza l'export,
  # kimi/claude del nuovo agente cercano le credenziali nel posto
  # sbagliato e chiedono di rifare il login device.
  if [ -d "${JHT_HOME:-}" ]; then
    jht_spawn_tmux send-keys -t "$SESSION" "export HOME='$JHT_HOME'" C-m
  fi
  # Propagate our PATH into the tmux pane: a fresh interactive bash
  # re-reads /etc/profile and ~/.bashrc which can clobber the PATH
  # that docker's ENV set (e.g. /jht_home/.npm-global/bin where kimi
  # lives after uv tool install). Re-exporting here guarantees the
  # CLI binary resolves.
  # Prepend /app/agents/_tools: contiene wrapper come `jht-send` che
  # gli agenti usano per interagire con l'UI web senza toccare JSON/shell
  # quoting a mano. Da lì scriviamo chat.jsonl in modo sicuro.
  AGENT_TOOLS_DIR="/app/agents/_tools"
  jht_spawn_tmux send-keys -t "$SESSION" "export PATH='${AGENT_TOOLS_DIR}:$PATH'" C-m
  # KIMI_CLI_NO_AUTO_UPDATE disabilita il blocking gate di kimi. Lo
  # esportiamo sempre (anche quando il provider non è kimi) perché è
  # innocuo se il binario non lo legge.
  jht_spawn_tmux send-keys -t "$SESSION" "export KIMI_CLI_NO_AUTO_UPDATE=1" C-m
  # KIMI_SHARE_DIR esplicito: kimi-cli risolve di default a $HOME/.kimi,
  # ma quando lanciato in tmux/subprocess in una work_dir diversa da
  # quella del primo /login risulta "LLM not set" (issue osservato
  # 2026-05-16, vedi github.com/MoonshotAI/kimi-cli issue #1983 sui
  # subagents/sibling processes). Settare la env esplicita forza il
  # path della share dir e le credentials OAuth diventano visibili.
  jht_spawn_tmux send-keys -t "$SESSION" "export KIMI_SHARE_DIR='$JHT_HOME/.kimi'" C-m
  jht_spawn_tmux send-keys -t "$SESSION" "export JHT_HOME='$JHT_HOME'" C-m
  jht_spawn_tmux send-keys -t "$SESSION" "export JHT_USER_DIR='$JHT_USER_DIR'" C-m
  jht_spawn_tmux send-keys -t "$SESSION" "export JHT_DB='$JHT_DB'" C-m
  jht_spawn_tmux send-keys -t "$SESSION" "export JHT_CONFIG='$JHT_CONFIG'" C-m
  jht_spawn_tmux send-keys -t "$SESSION" "export JHT_AGENT_DIR='$AGENT_DIR'" C-m
  jht_spawn_tmux send-keys -t "$SESSION" "export JHT_AGENT_NAME='$AGENT_NAME'" C-m
  send_optional_env bash
}

# Rileva se siamo in WSL nativo (non dentro un container Docker Desktop, che
# condivide il kernel WSL2 ma non ha wslpath/powershell.exe): in WSL la CLI
# Claude è un binario Windows e va lanciata via PowerShell.
if [ "${IS_CONTAINER:-0}" != "1" ] && grep -qi microsoft /proc/version 2>/dev/null; then
  WIN_AGENT_DIR=$(wslpath -w "$AGENT_DIR")
  # `9>&-` come nel ramo container qui sotto: anche questa new-session può
  # forkare il server tmux, che sopravvive a start-agent.sh col fd 9 aperto.
  #
  # Tetto di tempo come nel ramo container: questa new-session gira col lock
  # in mano, e un client appeso qui lo terrebbe per sempre.
  _ns_rc=0
  jht_timeout "$JHT_SPAWN_TMUX_TIMEOUT_SEC" tmux new-session -d -x 220 -y 50 -s "$SESSION" powershell.exe 9>&- || _ns_rc=$?
  if [ "$_ns_rc" -ne 0 ]; then
    echo "Error: 'tmux new-session' for '$SESSION' (PowerShell) failed (rc=$_ns_rc; 124 = did not return within ${JHT_SPAWN_TMUX_TIMEOUT_SEC}s)." >&2
    exit 1
  fi
  _SPAWN_SESSION_CREATED=1
  sleep 2
  jht_spawn_tmux send-keys -t "$SESSION" "Set-Location '${WIN_AGENT_DIR}'" Enter
  sleep 1
  jht_spawn_tmux send-keys -t "$SESSION" "\$env:JHT_HOME='$JHT_HOME'" Enter
  jht_spawn_tmux send-keys -t "$SESSION" "\$env:JHT_USER_DIR='$JHT_USER_DIR'" Enter
  jht_spawn_tmux send-keys -t "$SESSION" "\$env:JHT_DB='$JHT_DB'" Enter
  jht_spawn_tmux send-keys -t "$SESSION" "\$env:JHT_CONFIG='$JHT_CONFIG'" Enter
  jht_spawn_tmux send-keys -t "$SESSION" "\$env:JHT_AGENT_DIR='$AGENT_DIR'" Enter
  jht_spawn_tmux send-keys -t "$SESSION" "\$env:JHT_AGENT_NAME='$AGENT_NAME'" Enter
  # Le stesse deroghe del ramo bash: qui una env dell'ambiente bash non
  # attraversa PowerShell in nessun modo implicito, quindi se non la si
  # scrive a mano, per l'agente Windows non esiste (issue #132).
  send_optional_env powershell
  jht_spawn_tmux send-keys -t "$SESSION" "$FULL_CMD" Enter
  # Su Codex il workspace e' gia' pre-autorizzato nella config: un Enter
  # cieco dopo 8 secondi puo' invece cadere nel turno operativo dell'agente.
  # Gli altri provider conservano il comportamento precedente.
  if [ "$CLI_BIN" != "python3" ] && [ "$CLI_BIN" != "codex" ] && [ "$CLI_BIN" != "pi" ]; then
    # Auto-accept workspace trust dialog ("Yes, I trust" è già selezionato, basta Enter)
    sleep 8
    jht_spawn_tmux send-keys -t "$SESSION" Enter
  fi
  _SPAWN_SESSION_CREATED=0
else
  # -x/-y: dimensioni pane senza client attaccato. Di default tmux usa
  # 80x24 quando la sessione è detached, e capture-pane restituisce output
  # troncato a 80 colonne — leggibilità terribile nella webUI. 220x50 dà
  # margine per dashboard / task lists del CLI senza esagerare con i byte
  # da leggere a ogni tick.
  #
  # Il tetto di tempo qui e' voluto: osservato in produzione (Docker Desktop /
  # bind mount Windows) un `tmux new-session` che non ritorna mai — ne'
  # crea la sessione ne' esce ne' fallisce, semplicemente resta appeso.
  # Senza un limite, il processo tiene aperto per sempre il fd 9 del
  # flock preso piu' sopra: ogni respawn successivo dello STESSO agente
  # (watchdog, utente, capitano) va in timeout allo scadere di `flock -w`
  # e fallisce con "concurrent spawn", indefinitamente — osservati 756
  # respawn falliti in 37h su una singola installazione prima che la
  # causa fosse isolata a un `tmux new-session` orfano di 15h+. Il tetto
  # garantisce che questo branch ritorni sempre, cosi' il lock si libera
  # e il prossimo tentativo puo' ripartire pulito invece di ripetere
  # all'infinito lo stesso fallimento silenzioso.
  #
  # `jht_timeout` (daemon-lib.sh) e non `timeout` nudo: `timeout` e' GNU
  # coreutils e su un host macOS non esiste. Nudo esce 127, e un 127 letto
  # come "spawn fallito" farebbe morire OGNI spawn per l'assenza della
  # protezione, non per un guasto. L'helper degrada al comando senza tetto,
  # come fa `.launcher/` con ogni altro binario opzionale.
  #
  # `9>&-`: stessa classe di difetto del ramo tg-bridge (vedi il commento
  # esteso più sopra), ma qui è peggio. Quando il server tmux non è ancora
  # vivo, è questa PRIMA `new-session` a forkarlo: il server eredita il fd 9
  # del flock, si stacca (PPid 1) e resta su quanto il container. Il lock di
  # questa sessione non viene quindi rilasciato MAI — nemmeno dopo che
  # start-agent.sh è uscito pulito — e ogni respawn dell'agente muore in
  # "concurrent spawn" allo scadere di `flock -w` finché il container non
  # riparte. Osservato in produzione: server tmux vivo da 11 giorni con
  # `fd 9 -> locks/start-<AGENTE>.lock`, 2.677 start falliti a valle. Chiuso
  # sull'intero comando cosi' il fd sparisce sia per il wrapper sia per tmux.
  #
  # L'rc va DISCRIMINATO: 124 e' il tetto scattato, 125/126/127 sono problemi
  # del wrapper (binario assente o non eseguibile), tutto il resto e' l'rc che
  # tmux ha propagato. Un `if !` nudo li collassa in uno e il messaggio
  # afferma un hang che il codice non ha verificato: `duplicate session`,
  # socket dir non scrivibile e nome sessione invalido finivano tutti sotto
  # "did not return within 20s". La diagnosi mentiva in ogni caso tranne uno,
  # e manda chi legge a cercare nel posto sbagliato — cioe' esattamente il
  # depistaggio che questo blocco esiste per chiudere.
  #
  # `|| _ns_rc=$?` e non `if ! cmd; then ... $?`: dentro il `then` di un
  # `if !`, `$?` vale la NEGAZIONE logica (0/1), non l'rc del comando, quindi
  # il 124 non sarebbe distinguibile. Ed e' anche l'unica forma che non fa
  # uscire lo script per il `set -e` di testa.
  #
  # Lo stderr di tmux va catturato e RIMESSO nella nostra riga: il chiamante
  # principale (cli/src/commands/team/start.js) conserva solo l'ULTIMA riga di
  # stderr, quindi la diagnosi nativa di tmux, se resta una riga a se', non
  # arriva mai ne' all'utente ne' alla dashboard.
  _spawn_stage="tmux_new_session"
  _ns_err="${TMPDIR:-/tmp}/jht-new-session-$$.err"
  _ns_rc=0
  jht_timeout "$JHT_SPAWN_TMUX_TIMEOUT_SEC" tmux new-session -d -x 220 -y 50 -s "$SESSION" -c "$AGENT_DIR" 2>"$_ns_err" 9>&- || _ns_rc=$?
  _ns_msg=""
  if [ -s "$_ns_err" ]; then
    _ns_msg="$(tr '\n' ' ' <"$_ns_err" | sed 's/  */ /g; s/ *$//')" || _ns_msg=""
  fi
  rm -f "$_ns_err" 2>/dev/null || true
  if [ "$_ns_rc" -ne 0 ]; then
    case "$_ns_rc" in
      124|137)
        echo "Error: 'tmux new-session' for '$SESSION' did not return within ${JHT_SPAWN_TMUX_TIMEOUT_SEC}s (hung spawn; tmux said: ${_ns_msg:-nothing})." >&2
        # Pulizia SOLO qui. `timeout` uccide il CLIENT tmux, non il server:
        # se il server era lento ma vivo — che e' precisamente il caso in cui
        # il tetto riesce a scattare — la sessione nasce QUALCHE SECONDO DOPO
        # il SIGTERM, con un pane bash nudo, senza env e senza CLI. Un kill
        # immediato sarebbe un no-op e lascerebbe quel guscio, che il guard di
        # idempotenza piu' sopra rende PERMANENTE ("already active" per
        # sempre). Diamo al server il tempo di decidersi prima di dichiarare
        # che non c'e' niente da pulire; il costo e' solo sul percorso che ha
        # gia' fallito.
        #
        # Su ogni ALTRO rc non si tocca niente: sul rc=1 `duplicate session`
        # la sessione esiste ma NON l'ha creata questo tentativo, e ucciderla
        # significherebbe ammazzare l'agente di qualcun altro (team-rules T01).
        # Il cleanup incondizionato faceva esattamente questo.
        #
        # `9>&-` anche qui: sono altri due client tmux nati mentre il lock e'
        # nostro. Se uno resta appeso oltre il proprio tetto, il tetto lo
        # abbandona ma il figlio sopravvive col fd 9 aperto, e il lock non si
        # rilascia piu'.
        _i=0
        while [ "$_i" -lt 5 ]; do
          jht_timeout "$JHT_SPAWN_TMUX_PROBE_SEC" tmux has-session -t "=$SESSION" 2>/dev/null 9>&- && break
          sleep 1
          _i=$((_i + 1))
        done
        # `=` obbligatorio: nel ramo d'errore la sessione tipicamente NON
        # esiste, quindi tmux passerebbe al prefix matching e il kill
        # atterrerebbe su una sessione SORELLA (`-t SCOUT-1` uccide SCOUT-10,
        # `-t CRITICO` uccide il CRITICO-S3 di uno Scrittore in mezzo a una
        # review). Stessa convenzione di agent-watchdog.sh. E il tetto qui non
        # e' decorativo: questo e' un altro client verso lo stesso server
        # sospetto di essere appeso, ed e' l'ultimo punto del ramo che potrebbe
        # ancora bloccarsi per sempre col fd 9 in mano — cioe' ricreare da
        # solo il lockout che tutta questa guardia esiste per impedire.
        jht_timeout "$JHT_SPAWN_TMUX_PROBE_SEC" tmux kill-session -t "=$SESSION" 2>/dev/null 9>&- || true
        ;;
      125|126|127)
        echo "Error: could not run the time-bounded 'tmux new-session' for '$SESSION' (rc=$_ns_rc: command missing or not executable). No session was created." >&2
        ;;
      *)
        echo "Error: 'tmux new-session' for '$SESSION' failed immediately (rc=$_ns_rc, not a timeout): ${_ns_msg:-no message from tmux}. No session was created by this attempt." >&2
        ;;
    esac
    exit 1
  fi
  _SPAWN_SESSION_CREATED=1
  # Chi legge o scrive nel pane (stepcap-watchdog, jht-tmux-send) deve sapere
  # che qui non gira la CLI del provider: il Ctrl-S che Kimi vuole dopo l'Enter
  # a pi non va mandato.
  if [ "$CLI_BIN" = "pi" ]; then
    jht_spawn_tmux set-option -t "=$SESSION" @jht_harness pi >/dev/null 2>&1 || true
  fi
  send_env_vars
  jht_spawn_tmux send-keys -t "$SESSION" "$FULL_CMD" C-m
  # Auto-respond a TUI startup prompt: detect-and-respond invece di blind
  # Enter. Claude Code 2.1.x mostra il "Bypass Permissions mode" warning
  # con default "1. No, exit" → blind Enter killa claude → CAPITANO/SENTINELLA
  # diventano fantasmi (sessione tmux esiste ma LLM exited). Vedi BACKLOG
  # [BUG-CLAUDE-TRUST-PROMPT]. Fix: capture-pane, se trova il warning manda
  # Down + sleep 1s + Enter (sceglie "2. Yes, I accept"); se trova il classico
  # folder-trust dialog manda Enter (default "Yes"); se trova "Select login
  # method" (capita quando il primo claude lanciato non ha ~/.claude.json
  # pre-esistente — bug 2026-05-12) manda Enter (default "1. Claude account
  # with subscription"); fallback Enter dopo timeout finale.
  # setsid scollega dalla sessione/process-group di chi ha chiamato
  # start-agent.sh: senza, quando start-agent.sh esce il suo caller
  # (Node.js del backend web) manda SIGTERM al process group e ammazza
  # la subshell prima che lo sleep finisca.
  #
  # Loop: 60 iterazioni × 2s = 120s totali. Il dialog appare 5-30s dopo il
  # CLI start; 120s copre anche partenze lente (rete, immagine grossa).
  # Exit immediato appena uno dei pattern matcha → no overhead a regime.
  # Questi pattern appartengono a Claude; soprattutto, armarne il fallback
  # per Codex significa lasciare un processo in background che, dopo
  # 120 secondi, preme Enter nel turno corrente dell'agente: non sblocca un
  # prompt noto e può invece inviare input mentre Codex sta già lavorando. Gli
  # altri provider conservano il comportamento precedente.
  if [ "$CLI_BIN" != "python3" ] && [ "$CLI_BIN" != "codex" ] && [ "$CLI_BIN" != "pi" ]; then
    setsid sh -c '
    _sess="'"$SESSION"'"
    _i=0
    _login_handled=0
    while [ $_i -lt 60 ]; do
      sleep 2
      _pane=$(tmux capture-pane -t "$_sess" -p -S -40 2>/dev/null)
      if echo "$_pane" | grep -q "Bypass Permissions mode"; then
        tmux send-keys -t "$_sess" Down
        sleep 1
        tmux send-keys -t "$_sess" Enter
        exit 0
      fi
      if echo "$_pane" | grep -qE "trust (the files|this folder|this directory)"; then
        tmux send-keys -t "$_sess" Enter
        exit 0
      fi
      # Select login method: primo claude lanciato in container fresh con
      # .credentials.json ma SENZA .claude.json popolato cade qui. Default
      # = "1. Claude account with subscription", Enter conferma. Subito
      # dopo claude mostra Bypass Permissions, gestito dal ramo sopra al
      # giro successivo. Niente exit qui: restiamo in loop per il prossimo.
      if [ "$_login_handled" = "0" ] && echo "$_pane" | grep -q "Select login method"; then
        tmux send-keys -t "$_sess" Enter
        _login_handled=1
        sleep 2
      fi
      _i=$((_i + 1))
    done
    tmux send-keys -t "$_sess" Enter
    ' >/dev/null 2>&1 < /dev/null 9>&- &
  fi
  # Il REPL e' partito DAVVERO? Questo ramo — l'unico che spawna gli agenti
  # del team — era il solo dei tre percorsi di spawn a non farsi la domanda:
  # SENTINELLA-WORKER la fa inline piu' sopra, spawn-doctor.sh e
  # spawn-maintainer.sh la fanno con questa stessa funzione. Senza, un pane
  # rimasto bash (CLI crashato al boot, PATH rotto, credenziali assenti,
  # sessione materializzata dopo il tetto della guardia qui sopra) diventa
  # DEFINITIVO: il guard di idempotenza dichiara "already active" e nessun
  # respawn lo ricreera' mai, mentre `✓ started` e il roster qui sotto
  # certificano un guscio vuoto. Per i ruoli core il watchdog se ne accorge
  # entro un tick, ma i worker numerati e i CRITICO effimeri non sono coperti
  # da nessuna sonda di liveness (il roster guarda solo `list-sessions`):
  # per loro il guscio dura fino al TTL di 12h, cioe' per sempre su una
  # review che vive minuti. Un guscio va segnalato e rimosso, non ereditato.
  #
  # Costo: la funzione esce al primo poll in cui il pane non e' piu' una
  # shell, cioe' ~1s nel percorso felice (il CLI viene exec-ato dalla bash del
  # pane subito dopo il send-keys); il tempo pieno lo paga solo lo spawn che
  # sarebbe comunque da buttare. Va DOPO il watcher auto-Enter qui sopra, che
  # e' in background: se il boot si fermasse su un dialog, l'attesa e la
  # risposta al dialog devono poter correre insieme.
  #
  # `python3` escluso: non e' una TUI e il suo pane non segue le stesse
  # regole. Codex e Kimi restano invece coperti dalla sonda del REPL anche se
  # non usano il watcher dei dialog Claude qui sopra.
  if [ "$CLI_BIN" != "python3" ]; then
    _spawn_stage="repl_wait"
    jht_spawn_wait_repl "$SESSION" "$FULL_CMD" "start-agent" "$ROLE" \
      "$JHT_LOGS_DIR" "start-agent.sh" || exit 1
  fi
  _SPAWN_SESSION_CREATED=0
fi

_spawn_stage="kickoff"

# ── Sfasamento iniziale del worker ──────────────────────────────────────────
# Due worker sullo STESSO gradino di throttle che partono insieme restano
# appaiati: ogni loro ciclo cade nello stesso istante e ogni coincidenza è un
# picco di richieste simultanee. Lo stagger che c'era prima era una costante
# (~10 min) scollegata dal periodo reale: più grande del periodo stesso sui
# gradini brevi (il primo worker aveva già ciclato due volte prima che partisse
# il secondo, quindi le fasi finivano dove capita) e per costruzione a rischio
# di lockstep quando coincideva col periodo. Ora la distanza la decide il
# gradino: T/N, con T letto da throttle-config e N i worker che quel gradino lo
# condividono davvero. Vedi shared/skills/spawn_stagger.py per limiti e
# aritmetica.
#
# L'attesa NON la fa questo script (bloccherebbe il Capitano che lo ha invocato,
# e le tool call dei provider scadono in 30-120s): si pre-arma il throttle del
# worker, che si ferma da solo al gate `jht-throttle-check` che il suo prompt
# gli impone già al primo giro di loop. Un worker solo sul gradino non aspetta
# niente — il primo spawn è il percorso anti-idle.
STAGGER_SCRIPT="/app/shared/skills/spawn_stagger.py"
[ -f "$STAGGER_SCRIPT" ] || STAGGER_SCRIPT="$DEV_TEAM_DIR/../shared/skills/spawn_stagger.py"
STAGGER_SEC=0
if [ -f "$STAGGER_SCRIPT" ] && command -v python3 >/dev/null 2>&1; then
  STAGGER_SEC=$(python3 "$STAGGER_SCRIPT" "$AGENT_NAME" --arm 2>/dev/null || echo 0)
fi
case "$STAGGER_SEC" in
  ''|*[!0-9]*) STAGGER_SEC=0 ;;
esac

# ── Chi è l'agente, sulla sua sessione ────────────────────────────────────
# Il Pannello Agenti (agent_control.py list) legge da qui cli, modello ed
# effort di questo spawn: opzioni utente della sessione tmux, che vivono e
# muoiono con lei (un respawn le riscrive, niente resta vecchio). Solo da
# mostrare: l'agente stesso le può riscrivere, e nessuna decisione le legge.
# Valori filtrati (jht_agent_identity), `--` prima del nome e del valore;
# best-effort: un set-option fallito non ferma lo spawn.
IFS='|' read -r _id_cli _id_model _id_effort <<< "$(jht_agent_identity "$CLI_BIN" "${model_override:-}" "${codex_model:-}" "${pi_model:-}" "$effort")"
for _id_pair in "cli=$_id_cli" "model=$_id_model" "effort=$_id_effort"; do
  _id_value="${_id_pair#*=}"
  [ -n "$_id_value" ] || continue
  jht_timeout "$JHT_SPAWN_TMUX_PROBE_SEC" tmux set-option -t "=$SESSION:" -- "@jht-${_id_pair%%=*}" "$_id_value" >/dev/null 2>&1 9>&- || true
done

# A real, verified session supersedes any earlier refused start. Never blocks it.
if jht_role_model_ready; then
  jht_timeout 3 python3 "$ROLE_REFUSALS_HELPER" clear "$ROLE" >/dev/null 2>&1 || _role_refusal_unavailable
fi

echo "✓ $SESSION started (cli: $CLI_BIN, provider: $PROVIDER, auth: ${AUTH_METHOD:-subscription}, effort: $effort, mode: $MODE)"

# ── Roster atteso ───────────────────────────────────────────────────────────
# Registra lo spawn nello STATO CONDIVISO letto da agent-watchdog.sh per
# sorvegliare i worker numerati. Fino al 2026-07-29 il watchdog guardava solo i
# quattro ruoli core: Scout/Analisti/Scorer/Scrittori morivano senza una riga di
# log e senza respawn (quattro persi nell'incidente 2026-07-28/29). Il roster
# non si può DEDURRE dalle sessioni vive — è esattamente la cosa da verificare —
# quindi va scritto qui, che è l'unico percorso per cui un agente esiste (le
# skill vietano il `tmux new-session` a mano).
# Best-effort e fail-open: un roster non scrivibile non deve impedire uno spawn.
if [ -f /app/shared/skills/team_roster.py ]; then
  JHT_HOME="${JHT_HOME:-/jht_home}" python3 /app/shared/skills/team_roster.py \
    record "$ROLE" "${INSTANCE:-}" --src start-agent.sh >/dev/null 2>&1 || true
fi
echo "  Agent dir:    $AGENT_DIR"
echo "  JHT_USER_DIR: $JHT_USER_DIR"
if [ "$STAGGER_SEC" -gt 0 ]; then
  echo "  Stagger:      ${STAGGER_SEC}s before the first cycle (pre-armed throttle, shared rung)"
else
  echo "  Stagger:      none (first worker on the rung, or role without a period)"
fi
echo "  Connect with: tmux attach -t \"$SESSION\""

# ── Kick-off Capitano / Assistente ──────────────────────────────────────────
# Dopo start-agent.sh il CLI e' bootato ma l'agente sta fermo in attesa di
# input. Il Capitano riceve l'ordine di avvio pipeline; l'Assistente riceve
# il prompt di presentazione CV-first.
#
# Detection di readiness: tui_wait_ready (idle-diff) — cerca un pane che
# rimane identico per 3s, invariante universale cross-provider (Claude /
# Codex / Kimi). Non dipende da marker hardcoded nei banner, che cambiano
# tra release (es. codex 0.124 ha aggiunto il banner "Tip: GPT-5.5...").
#
# Send: tui_send_verified — dopo il send -l del testo, capture-pane e
# verifica che la signature sia presente PRIMA di spingere Enter. Con 3
# retry recuperiamo i casi in cui la TUI non era davvero ricettiva. Dopo
# l'Enter verifica che la TUI lo abbia accettato (turno partito o testo
# uscito dal composer): "SENT OK" solo allora, altrimenti "SUBMIT NOT
# CONFIRMED" — il testo e' rimasto nel composer e l'agente non e' partito.
#
# setsid: scolleghiamo dal process-group di start-agent.sh cosi' il parent
# puo' uscire senza killare il sub-shell del kick-off.

_kickoff() {
  local sess="$1"
  local msg="$2"
  local kickoff_log
  # La lingua del team, detta per nome in testa a ogni kickoff (T140): la regola dei prompt dice
  # «la lingua dell'utente» e gli agenti la deducevano dalla conversazione.
  # Dopo l'intestazione «[@a -> @b] [TIPO]» se il messaggio ha piu' righe, in coda se ne ha una.
  case "$msg" in
    *$'\n'*) msg="${msg%%$'\n'*}"$'\n'"$(jht_team_language_line)"$'\n'"${msg#*$'\n'}" ;;
    *) msg="$msg $(jht_team_language_line)" ;;
  esac
  # Esportiamo via env var invece di interpolare nella stringa sh -c:
  # i messaggi contengono apostrofi e caratteri speciali che rompono
  # il quoting sh nested. Env var e' trasparente a qualsiasi charset.
  #
  # Il troubleshooting deve sopravvivere al recreate del container: /tmp e'
  # il layer effimero. jht_daemon_log risolve il bind mount logs/ e applica
  # la stessa rotazione dei daemon; il file resta idempotente e viene poi
  # sovrascritto dal child, perche' qui conta l'ultimo kickoff.
  kickoff_log="$(jht_daemon_log "kickoff-${sess}.log")"
  JHT_KICKOFF_SESS="$sess" JHT_KICKOFF_MSG="$msg" JHT_KICKOFF_LOG="$kickoff_log" \
  setsid sh -c '
    exec >"$JHT_KICKOFF_LOG" 2>&1
    echo "[$(date +%H:%M:%S)] kickoff start for $JHT_KICKOFF_SESS"
    . /app/.launcher/tui-helpers.sh
    echo "[$(date +%H:%M:%S)] waiting for ready..."
    if tui_wait_ready "$JHT_KICKOFF_SESS"; then
      # While the spending brake holds the team the pi spend gate HOLDS every message (handled and dropped, the sender cannot
      # tell): a brief sent now is lost and the worker stands at an empty prompt (banco build9, four Scouts). Wait for the pause to
      # lift. The Assistente is the one the gate leaves out.
      case "$JHT_KICKOFF_SESS" in
        ASSISTENTE*) ;;
        *)
          if python3 /app/shared/skills/spend_gate_state.py paused; then
            echo "[$(date +%H:%M:%S)] the spending brake holds the team: waiting for the pause to lift before sending"
            if python3 /app/shared/skills/spend_gate_state.py wait --max "${JHT_KICKOFF_PAUSE_MAX_S:-21600}"; then
              echo "[$(date +%H:%M:%S)] the pause is lifted"
            else
              echo "[$(date +%H:%M:%S)] SKIPPED: the pause still holds the team after ${JHT_KICKOFF_PAUSE_MAX_S:-21600} s, the message is not sent"
              exit 0
            fi
          fi ;;
      esac
      echo "[$(date +%H:%M:%S)] ready. sending message (${#JHT_KICKOFF_MSG} chars)..."
      tui_send_verified "$JHT_KICKOFF_SESS" "$JHT_KICKOFF_MSG"
      case $? in
        0) echo "[$(date +%H:%M:%S)] SENT OK" ;;
        2) echo "[$(date +%H:%M:%S)] SUBMIT NOT CONFIRMED (text left in the composer, Enter not accepted)" ;;
        *) echo "[$(date +%H:%M:%S)] SEND FAILED (retries exhausted)" ;;
      esac
    else
      echo "[$(date +%H:%M:%S)] WAIT_READY TIMEOUT"
    fi
  ' </dev/null 9>&- &
}

# ── Welcome kickoff helper ──────────────────────────────────────────────
# Marker [WELCOME-USER] (decisione utente 2026-05-16): il welcome parte SOLO con questo marker preciso, mai su "ciao"
# generici, [CHAT] vuoti o restart con context pieno (il prompt del ruolo ribadisce la regola). Lo stesso messaggio
# viene re-iniettato dal watchdog se il flag non appare (3 retry × 90s): copre boot lenti, trust dialog, contesto pieno.
#
# Il flag dura quanto il profilo, non quanto l'avvio: vale per QUESTO avvio solo
# se e' piu' recente del marcatore creato qui sotto prima del kickoff (e il
# prompt fa toccare il flag all'agente anche quando non manda niente). Il
# watchdog e' tui_welcome_watchdog in tui-helpers.sh.
_welcome_kickoff() {
  local role="$1" flag_name="$2" body="$3"
  local welcome_flag="${JHT_HOME:-/jht_home}/profile/${flag_name}"
  local welcome_dir="${JHT_HOME:-/jht_home}/profile"
  local welcome_log welcome_boot_marker
  local msg
  welcome_log="$(jht_daemon_log "welcome-watchdog-${role}.log")"
  if [ "$role" = "assistente" ]; then
    # The Assistente welcomes the user in the chat of the app, ALWAYS; Telegram is
    # an extra. One command does it and is the only thing that writes the flag,
    # after the line is in the chat (shared/skills/assistant_welcome.py). The text
    # is not in this message: the command takes it from the catalog.
    msg=$(printf '%s\n' \
      "[@system -> @assistente] [WELCOME-USER]" \
      "" \
      "User welcome protocol — idempotent. The welcome goes to the user's chat in the app, ALWAYS; Telegram is an extra, only when a bot is configured." \
      "" \
      "1. Run exactly this command, with no changes: python3 /app/shared/skills/assistant_welcome.py deliver" \
      "   It posts the welcome in the app chat (with the first question of the onboarding in the same message when the profile is not ready), reads the line back, sends it on Telegram too if a bot is configured, and ONLY THEN writes ${welcome_flag}. Running it again is safe: a welcome already in the chat is not sent twice." \
      "" \
      "2. If it prints WELCOME_DELIVERED: acknowledge the system with one line: '[@assistente -> @system] [WELCOME-ACK] delivered' (that line is the text of your reply: no command, nothing to look up). Never touch ${welcome_flag} by hand, not even to say 'skipped'." \
      "   If it prints WELCOME_NOT_DELIVERED or fails: do NOT create the flag, write the error to \$JHT_AGENT_DIR/welcome-error.log, acknowledge with '[@assistente -> @system] [WELCOME-ACK] failed'. The launcher asks you again, up to 3 times." \
      "" \
      "3. Then, until ${welcome_dir}/onboarding-done.flag exists, you lead the onboarding in the chat (skill onboarding-flow; ${welcome_dir}/ready.flag only starts the team, the questions go on after it): the welcome already asked the first question, so do not ask it again; wait for the answer and go on one question per turn until the eight fields and the questionnaire cards are done or the person says to stop, then write onboarding-done.flag (skill profile-yaml). After a restart ask only what is still missing; if nothing is, write onboarding-done.flag and ask nothing. If the user has already written in the chat, answer them. Do not wait for any Telegram signal."
    )
  else
  msg=$(printf '%s\n' \
    "[@system -> @${role}] [WELCOME-USER]" \
    "" \
    "User welcome protocol — idempotent:" \
    "" \
    "1. If ${welcome_flag} exists: DO NOT send anything. You were already introduced on a previous boot. Run touch ${welcome_flag} (it tells the launcher this boot handled the welcome), acknowledge the system with '[@${role} -> @system] [WELCOME-ACK] already sent' and wait for actual [CHAT] / [TG] messages." \
    "" \
    "2. Otherwise, Telegram is OPTIONAL (web-first). Check whether a Telegram bot is configured: python3 -c \"import json;b=(json.load(open('\${JHT_HOME:-/jht_home}/jht.config.json')).get('channels') or {}).get('telegram',{}).get('bots') or {};print(any((x or {}).get('bot_token','').strip() for x in b.values()))\"." \
    "   - If True: send the welcome message below via jht-telegram-send --from ${role} (telegram-send skill). Send ONE message in the user's language (the text below is already localized — send it EXACTLY as written), with real blank lines (\\n\\n)." \
    "   - If False (no Telegram): DO NOT send anything — the welcome is non-blocking and appears on the dashboard. React to [WELCOME-USER] and ONLY to this event; never welcome in response to [CHAT]/[TG]." \
    "" \
    "Welcome content to send (only when Telegram is configured):" \
    "${body}" \
    "" \
    "3. ALWAYS create the flag (whether sent via Telegram or skipped in web-first mode): mkdir -p ${welcome_dir} && touch ${welcome_flag}. The welcome is one-shot, NOT a gate for starting work." \
    "" \
    "4. Acknowledge the system with one line: '[@${role} -> @system] [WELCOME-ACK] sent/skipped + flag created'. THEN start working immediately (open pipeline-triage, read the budget, and act). DO NOT remain idle waiting for a Telegram signal."
  )
  fi
  if [ "$role" = "capitano" ]; then  # i fatti di avvio gia' letti (captain_boot.py): niente chiamate del modello per rileggerli
    msg="$msg"$'\n\n'"$(jht_timeout 60 python3 "$CAPTAIN_BOOT_HELPER" 2>/dev/null || true)"
  fi
  # Marcatore d'avvio: il flag conta solo se piu' recente di questo file.
  welcome_boot_marker="${welcome_log%.log}.boot"
  : >"$welcome_boot_marker" 2>/dev/null || true
  _kickoff "$SESSION" "$msg"

  # Watchdog: 3 retry × 90s.
  JHT_WELCOME_SESS="$SESSION" JHT_WELCOME_FLAG="$welcome_flag" JHT_WELCOME_MSG="$msg" JHT_WELCOME_LOG="$welcome_log" \
  JHT_WELCOME_BOOT="$welcome_boot_marker" \
  setsid sh -c '
    exec >"$JHT_WELCOME_LOG" 2>&1
    . /app/.launcher/tui-helpers.sh
    tui_welcome_watchdog "$JHT_WELCOME_SESS" "$JHT_WELCOME_MSG" "$JHT_WELCOME_FLAG" "$JHT_WELCOME_BOOT" 3 90
  ' </dev/null 9>&- &
}

# The text is not passed to the Assistente: assistant_welcome.py reads it from the catalog.
# Welcome already in the chat and onboarding over: the message would only be acknowledged (a call of the model at every restart,
# a `jht up` during the pause of the budget too). Nothing is sent; the Assistente waits for the person's [CHAT].
if [ "$ROLE" = "assistente" ]; then
  if _welcome_state="$(timeout 30 python3 /app/shared/skills/assistant_welcome.py settled 2>/dev/null)"; then
    printf '[%s] %s: no welcome message, nothing left for it to do\n' "$(date +%H:%M:%S)" "$_welcome_state" \
      >"$(jht_daemon_log "welcome-watchdog-assistente.log")" 2>/dev/null || true
  else
    _welcome_kickoff "assistente" "welcomed.flag" ""
  fi
fi

# The Captain introduced on an earlier start (its flag is there): the message would only be acknowledged, a call of the model
# at every start of the container and at every recovery of its session. Nothing is sent; the system's part of the boot still
# runs (captain_boot.py opens the first run and starts the roster when none of it is alive), and the Captain works on the
# messages that come to it.
if [ "$ROLE" = "capitano" ] && [ -f "${JHT_HOME:-/jht_home}/profile/capitano-welcomed.flag" ]; then
  JHT_CAPTAIN_BOOT_SILENT=1 jht_timeout 60 python3 "$CAPTAIN_BOOT_HELPER" >/dev/null 2>&1 || true
  printf '[%s] capitano-welcomed.flag present: no welcome message, nothing left for it to do\n' "$(date +%H:%M:%S)" \
    >"$(jht_daemon_log "welcome-watchdog-capitano.log")" 2>/dev/null || true
elif [ "$ROLE" = "capitano" ]; then
  _welcome_kickoff "capitano" "capitano-welcomed.flag" \
"$(_welcome_body capitano "I'm the Captain. 👨‍✈️

I coordinate the team that will work on your search: someone hunts positions, someone analyzes them, someone calculates the match against your profile, someone writes the CV tailored to each one, someone does the final review before applying.

For now I'll stay silent. As soon as your profile is ready I'll fire up the engine, and from there I'll write to you when I have something concrete: a batch of interesting positions, an application ready to review together, or a blocker worth flagging. Talk soon. 🎯")"
fi

# The Mentor introduced on an earlier start: as for the Captain, the message would only be acknowledged (a call of the model).
if [ "$ROLE" = "mentor" ] && [ -f "${JHT_HOME:-/jht_home}/profile/mentor-welcomed.flag" ]; then
  printf '[%s] mentor-welcomed.flag present: no welcome message, nothing left for it to do\n' "$(date +%H:%M:%S)" \
    >"$(jht_daemon_log "welcome-watchdog-mentor.log")" 2>/dev/null || true
elif [ "$ROLE" = "mentor" ]; then
  _welcome_kickoff "mentor" "mentor-welcomed.flag" \
"$(_welcome_body mentor "I'm the Mentor. 🧙‍♂️

I take care of the big picture of your search: once a week I'll bring you a reading of the numbers — patterns that emerged, market signals, career choices worth considering. Measured voice, I'll only write when there's something that really deserves your attention.

For now I'm listening. When I have enough data to tell you something useful, I'll write. 📊")"
fi

if [ "$ROLE" = "sentinella" ]; then
  # La Sentinella e' un watchdog LLM: senza kick-off resta idle nel CLI.
  # Tutto il protocollo sta nel suo prompt (agents/sentinella/sentinella.md).
  _msg="[@utente -> @sentinella] [MSG] Startup. Wait for the first [BRIDGE TICK]."
  _kickoff "$SESSION" "$_msg"
fi

# Il brief di un worker numerato mandato dal sistema (burst_roster.py, primo avvio): lo manda questo script, dopo la
# stessa attesa del REPL di ogni altro kick-off, invece di un `sleep 12` fisso scritto in un comando del Capitano.
case "$ROLE" in
  scout|analista|scorer)
    if [ -n "${JHT_WORKER_BRIEF:-}" ]; then
      _kickoff "$SESSION" "$JHT_WORKER_BRIEF"
    fi ;;
esac

# Keep the existing Scout spawn lock until the model is observed, after kickoff. The first message is typed some ten seconds
# after the session exists, and the state of the model is read from what the session writes then: a wait shorter than that
# called every good start unconfirmed, and the pause between two Scouts never applied. The wait stays under the wait for the
# spawn lock, so a second start that queues behind this one is not timed out by it.
if [ "${_burst_scout:-0}" = 1 ]; then
  _model_ready=0
  case "${JHT_SCOUT_STAGE_WAIT_SEC:-}" in ''|*[!0-9]*) _stage_wait=40 ;; *) _stage_wait="$JHT_SCOUT_STAGE_WAIT_SEC" ;; esac
  _stage_deadline=$(( $(date -u +%s) + _stage_wait ))
  while :; do
    _observed="$(jht_timeout 4 node "$BURST_BUDGET" stage-ok "$SESSION" 9>&-)" || _observed=""
    if [[ "$_observed" = *'"ready":true'* ]]; then _model_ready=1; break; fi
    [ "$(date -u +%s)" -lt "$_stage_deadline" ] || break
    sleep 2
  done
  if [ "$_model_ready" = 0 ]; then
    _role_refusal_reason=model_not_ready
    echo "Scout has no observed model state yet; start is not confirmed." >&2
    exit 75
  fi
  jht_timeout 3 python3 "$ROLE_REFUSALS_HELPER" clear "$ROLE" 9>&- >/dev/null 2>&1 || _role_refusal_unavailable
fi
_spawn_stage="complete"
