#!/usr/bin/env bash
# .launcher/daemon-lib.sh — helper condivisi dagli script che avviano i daemon
# detached del team (bridge-suite, tg-bridge, token-meter, agent-vitals, …).
#
# Sourced da: start-agent.sh, bridge-control.sh.
# Non esegue nulla di per sé: definisce solo funzioni.
#
# Espone:
#   jht_kill_by_marker <marker> [grace_sec] [settle_sec]
#       Termina i processi il cui cmdline contiene <marker>. grace>0 → dopo
#       SIGTERM attende e manda SIGKILL ai sopravvissuti; settle>0 → attesa
#       finale di quiescenza. Delega a proc-kill.py (scansione /proc in Python,
#       NIENTE self-match — vedi il docstring lì e process_health.py).
#       Il marker è il PATH ASSOLUTO dello script che questa installazione
#       lancia (es. "$BRIDGE_SCRIPT", "$TG_SCRIPT --role $_role"), mai il solo
#       nome: un nome nudo prende anche i processi omonimi di un'altra
#       installazione o di un altro utente sulla stessa macchina. Nel container
#       i path sono quelli dell'immagine (/app/...), quindi gli orfani di un run
#       precedente dello stesso container restano presi. tests/
#       test_process_kill_scope.py rifiuta un marker che non parte da `"$`.
#       Esce 1 se un bersaglio è ancora vivo dopo il segnale (rifiutato, per
#       esempio da AppArmor nel container, oppure ignorato): lo scrive su
#       stderr e in $JHT_HOME/logs/daemon-kill.log, e chi chiama NON lancia
#       un secondo daemon accanto a quello vecchio.
#
#   jht_daemon_log <nome-file>
#       Stampa il path del log del daemon sotto $JHT_HOME/logs (bind-mount,
#       sopravvive al recreate del container — /tmp è il layer effimero e i log
#       ci sparivano a ogni `docker compose up --force-recreate`), creando la
#       directory e ruotando il file se supera la soglia.
#
#   jht_timeout <secondi> <comando...>
#       Esegue <comando> con un tetto di tempo DOVE il tetto è disponibile.
#       Propaga sempre il rc del comando (124 se il tetto è scattato).

# Directory di questo file — risolta una volta sola, funziona anche quando lo
# script sorgente viene invocato via path relativo.
JHT_LAUNCHER_DIR="${JHT_LAUNCHER_DIR:-$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)}"
JHT_PROC_KILL_PY="${JHT_PROC_KILL_PY:-$JHT_LAUNCHER_DIR/proc-kill.py}"
# Stessa soglia della rotazione di pid1 (cli/src/commands/pid1.js, spawnLabeled).
JHT_DAEMON_LOG_MAX_BYTES="${JHT_DAEMON_LOG_MAX_BYTES:-5242880}"

# `timeout` è GNU coreutils: c'è sempre nel container (Dockerfile: Debian
# bookworm) e sugli host Linux, NON su macOS/BSD — lì al più si chiama
# `gtimeout`, e solo con `brew install coreutils`. Senza questa cascata un
# `timeout` assente esce 127 e ogni chiamante che tratta il non-zero come
# errore fatale trasforma un guard-rail mancante nel fallimento
# dell'operazione che doveva proteggere. `.launcher/` non si è mai concesso
# quella scelta per un binario opzionale: la cascata `stat -c`/`stat -f`/`wc`
# qui sotto e il `flock` di codex-auth-healer.sh degradano invece di morire.
# Nudo significa "senza tetto", non "non eseguito": chi vuole discriminare il
# tetto scattato guarda il 124, che solo `timeout`/`gtimeout` producono.
#
# Niente `-k`: SIGKILL non scioglie un processo bloccato in I/O
# ininterrompibile (stato D su un bind mount stallato) più di quanto faccia
# SIGTERM, e nel caso in cui il tetto serve davvero — un client tmux appeso —
# il processo non ignora SIGTERM, quindi `-k` non copre nessuno scenario in
# più. In cambio costerebbe un rischio: un `timeout` che non conosce `-k`
# risponde 125 (errore d'uso), e chi discrimina l'rc leggerebbe "wrapper
# rotto" a ogni spawn. L'assicurazione contro il figlio che sopravvive è
# altrove ed è già in casa: la chiusura del fd del lock (`9>&-`) nei figli,
# che rende irrilevante quanto a lungo essi restino vivi.
jht_timeout() {
  local secs="$1"
  shift
  if command -v timeout >/dev/null 2>&1; then
    timeout "$secs" "$@"
  elif command -v gtimeout >/dev/null 2>&1; then
    gtimeout "$secs" "$@"
  else
    "$@"
  fi
}

jht_daemon_log_dir() {
  printf '%s\n' "${JHT_LOGS_DIR:-${JHT_HOME:-/jht_home}/logs}"
}

jht_daemon_log() {
  local name="$1" dir path size
  dir="$(jht_daemon_log_dir)"
  path="$dir/$name"
  mkdir -p "$dir" 2>/dev/null || true
  size=0
  if [ -f "$path" ]; then
    # stat -c = GNU (container), stat -f = BSD (host macOS), wc = fallback
    size="$(stat -c %s "$path" 2>/dev/null \
      || stat -f %z "$path" 2>/dev/null \
      || wc -c <"$path" 2>/dev/null \
      || echo 0)"
    size="${size// /}"
  fi
  if [ "${size:-0}" -gt "$JHT_DAEMON_LOG_MAX_BYTES" ] 2>/dev/null; then
    # Rotazione singola (come pid1): il precedente resta come .old, il resto
    # se ne va. Se il mv fallisce (fs read-only) tronchiamo e proseguiamo.
    mv -f "$path" "$path.old" 2>/dev/null || : >"$path" 2>/dev/null || true
  fi
  printf '%s\n' "$path"
}

# Fallback shell usato solo se python3 non è disponibile: scan di /proc con
# esclusione esplicita del proprio PID e del parent (il pattern storico non le
# faceva → si auto-matchava).
# Con sig=0 non manda niente: stampa i pid ancora vivi (la verifica).
_jht_kill_scan_fallback() {
  local marker="$1" sig="$2" f pid
  for f in /proc/[0-9]*/cmdline; do
    [ -e "$f" ] || continue
    pid="${f#/proc/}"
    pid="${pid%/cmdline}"
    [ "$pid" = "$$" ] && continue
    [ "$pid" = "${PPID:-0}" ] && continue
    grep -qF -- "$marker" "$f" 2>/dev/null || continue
    if [ "$sig" = "0" ]; then
      echo "$pid"
    else
      kill -"$sig" "$pid" 2>/dev/null || true
    fi
  done
}

# $4 (JHT-T399), optional: how many seconds the old process is given to leave by itself after the signal; only if it is
# still there after them it is killed. Without it the old process had about two seconds: on a computer whose disk is busy a
# daemon in the middle of a write takes longer than that to leave, the start said «an old process is still running» and one
# start of the team in four failed on it. The wait ends as soon as the process is gone.
jht_kill_by_marker() {
  local marker="$1" grace="${2:-0}" settle="${3:-0}" leave="${4:-}" detail="" waited=0
  [ -n "$marker" ] || return 0
  case "$leave" in ''|*[!0-9]*) leave="" ;; esac
  if command -v python3 >/dev/null 2>&1 && [ -f "$JHT_PROC_KILL_PY" ]; then
    if detail="$(python3 "$JHT_PROC_KILL_PY" "$marker" --grace "$grace" \
        --settle "$settle" ${leave:+--leave "$leave"} 2>&1 >/dev/null)"; then
      return 0
    fi
  else
    _jht_kill_scan_fallback "$marker" TERM
    if [ -n "$leave" ]; then
      while [ "$waited" -lt "$leave" ] && [ -n "$(_jht_kill_scan_fallback "$marker" 0)" ]; do
        sleep 1 2>/dev/null || true
        waited=$((waited + 1))
      done
      [ -z "$(_jht_kill_scan_fallback "$marker" 0)" ] || _jht_kill_scan_fallback "$marker" KILL
    fi
    if [ "$grace" != "0" ]; then
      sleep "$grace" 2>/dev/null || true
      _jht_kill_scan_fallback "$marker" KILL
    fi
    if [ "$settle" != "0" ]; then
      sleep "$settle" 2>/dev/null || true
    fi
    sleep 1 2>/dev/null || true
    [ -n "$(_jht_kill_scan_fallback "$marker" 0)" ] || return 0
    detail="still running after the signal"
  fi
  _jht_kill_refused "$marker" "$detail"
  return 1
}

# Un kill che non riesce lo dice: su stderr (per chi guarda lo spawn) e in un
# log durevole (per chi arriva dopo). Il daemon vecchio resta vivo e chi
# chiama non ne lancia un secondo.
_jht_kill_log_field() {
  local value="${1:-}"
  value="${value//\\/\\\\}"
  value="${value//$'\n'/\\n}"
  value="${value//$'\r'/\\r}"
  value="${value//$'\t'/\\t}"
  printf '%s' "$value"
}

_jht_kill_refused() {
  local marker="$1" detail="$2" log marker_log detail_log
  echo "✗ $marker: an old process is still running after the signal — not starting a second one (${detail:-no detail})" >&2
  log="${JHT_HOME:-/jht_home}/logs/daemon-kill.log"
  mkdir -p "$(dirname "$log")" 2>/dev/null || true
  marker_log="$(_jht_kill_log_field "$marker")"
  detail_log="$(_jht_kill_log_field "$detail")"
  printf '%s refused marker=%s detail=%s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" \
    "$marker_log" "$detail_log" >>"$log" 2>/dev/null || true
}
