#!/usr/bin/env bash
# parse-cv/extract.sh — estrae testo plain da CV (PDF/DOCX/ODT/RTF/TXT).
#
# Usage:
#   bash /app/agents/_skills/parse-cv/extract.sh <path-to-file>
#
# Exit codes (vedi SKILL.md per il significato e azione Assistente):
#   0  → testo su stdout, OK
#   2  → file non trovato
#   3  → file >5 MB
#   4  → PDF senza text layer (scansione)
#   5  → DOCX/ODT/RTF senza testo leggibile: si chiede il CV in PDF
#   6  → MIME non supportato
#
# Per immagini (.jpg/.png/.heic): NON usare questa skill, il LLM
# multimodal le legge direttamente via Read tool.

set -u

SRC="${1:-}"
if [ -z "$SRC" ]; then
  echo "ERROR: usage: extract.sh <path-to-file>" >&2
  exit 2
fi
if [ ! -f "$SRC" ]; then
  echo "ERROR: file non trovato: $SRC" >&2
  exit 2
fi

# Detect MIME via `file`
MIME="$(file -b --mime-type "$SRC" 2>/dev/null || echo "")"

# Some Word and LibreOffice files are only «a zip» for `file`: the name says which.
case "$MIME:$(printf '%s' "$SRC" | tr '[:upper:]' '[:lower:]')" in
  application/zip:*.docx|application/octet-stream:*.docx) MIME=application/vnd.openxmlformats-officedocument.wordprocessingml.document ;;
  application/zip:*.odt|application/octet-stream:*.odt) MIME=application/vnd.oasis.opendocument.text ;;
esac

# Size check (5 MB anti-abuse)
SIZE=$(stat -c%s "$SRC" 2>/dev/null || stat -f%z "$SRC" 2>/dev/null || echo 0)
if [ "$SIZE" -gt 5242880 ]; then
  echo "ERROR: file >5MB ($SIZE bytes), skip parse" >&2
  exit 3
fi

case "$MIME" in
  application/pdf)
    OUT="$(pdftotext -layout -nopgbrk "$SRC" - 2>/dev/null)"
    if [ -z "$OUT" ] || [ "${#OUT}" -lt 50 ]; then
      echo "ERROR: PDF text layer vuoto (probabile scansione). Usa vision multimodal o chiedi retry all'utente." >&2
      exit 4
    fi
    ;;
  application/vnd.openxmlformats-officedocument.wordprocessingml.document|application/vnd.oasis.opendocument.text|application/rtf|text/rtf)
    case "$MIME" in *wordprocessingml*) KIND=docx ;; *opendocument*) KIND=odt ;; *) KIND=rtf ;; esac
    # No pandoc: the image of the first setup does not have it. doc_text.py needs only python3.
    # It stops by itself after 20 seconds; here the memory is bounded (1 GB; macOS does not know this limit and goes on without).
    if ! OUT="$(ulimit -v 1048576 2>/dev/null; python3 "$(dirname "$0")/doc_text.py" "$KIND" "$SRC" 2>/dev/null)" || [ -z "$OUT" ]; then
      echo "ERROR: nessun testo leggibile in $SRC ($MIME). Chiedi lo stesso CV in PDF." >&2
      exit 5
    fi
    ;;
  text/plain|text/markdown|text/x-markdown)
    OUT="$(cat "$SRC")"
    ;;
  *)
    echo "ERROR: MIME type non supportato: $MIME" >&2
    echo "       Formati supportati: pdf, docx, odt, rtf, txt, md (un .doc va salvato come PDF o DOCX)" >&2
    echo "       Per immagini usa vision multimodal direttamente." >&2
    exit 6
    ;;
esac

# Prompt boundary (RULE-T16): the extracted document is external data.  The
# canonical uploaded file remains untouched; only stdout, which is consumed by
# the agent, is fenced.
#
# Il recinto lo mette il modulo condiviso, non una copia in bash: da quando il
# marcatore porta un nonce per esecuzione, una seconda implementazione
# stamperebbe un confine diverso da quello che le regole del team descrivono —
# e chi legge non avrebbe modo di sapere quale delle due è la vera.
FENCE="$(dirname "$0")/../../../shared/skills/external_content.py"
printf '%s' "$OUT" | python3 "$FENCE" --label CV_UPLOAD
