#!/usr/bin/env python3
"""artifact.py — read a document produced by the team, or hand one to it.

Two directions across the same boundary, the user's data area:

    fetch   the team wrote a CV, a cover letter, a critique → give me the bytes
    upload  this is my CV → put it where the agents can read it

Both existed only inside the Godot office and the web dashboard, so an agent
driving `jht` could read every field of a position but not the document
attached to it. See [JHT-CLI-AGENT-PARITY] in BACKLOG.md.

    python3 artifact.py fetch /jht_user/cv/cv_42.pdf --kind pdf
    python3 artifact.py upload --name cv.pdf   # bytes as base64 on stdin
    python3 artifact.py upload --name cv.pdf --raw  # raw bytes on stdin

Output: one JSON row on stdout; exit 0 on success, 1 on refusal or failure.
  {"ok": true, "path": "/jht_user/cv/cv_42.pdf", "kind": "pdf",
   "bytes": 20841, "b64": "JVBERi0..."}
  {"ok": false, "error": "invalid document"}

WHY THE PATH IS NOT TRUSTED. `path` comes from `cv_path`/`cl_path` in jobs.db,
written by agents from data scraped off the internet. It is an untrusted string
that names a file, so it gets the same treatment as the desktop client gives it
(`game/scripts/backend/payloads/artifact.py`): only the four data roots, no
traversal, the declared kind must match the suffix, no double extension, and
every path component is opened with openat + O_NOFOLLOW — no window between
checking a path and opening it in which a component can become a symlink.
Where that does not exist (Windows: no O_DIRECTORY, no O_NOFOLLOW, no dir_fd)
the same refusal is made in two steps: no component under the root may be a
symlink or a junction (a reparse point), and what is opened is then asked its
own final path, which must be the root plus the components that were meant —
a link swapped in between the two steps shows up there, before a byte is read
or the file is truncated.
`tests/test_artifact_skill.py` runs the adversarial table against BOTH
implementations and fails when they disagree, because two copies of a security
rule that drift are worse than one.
"""
from __future__ import annotations

import argparse
import base64
import errno
import json
import os
import stat
import sys

# La zona visibile dell'utente. Nel container è /jht_user (bind mount di
# ~/Documents/Job Hunter Team); i test la spostano in una cartella temporanea.
DEFAULT_ROOT = "/jht_user"
CONTAINER_ROOT = "/jht_user"

# Le stesse quattro aree del client desktop, nello stesso ordine.
SUBDIRS = ("cv", "allegati", "output", "critiche")
UPLOAD_SUBDIR = "allegati"

EXTS = {"markdown": ".md", "pdf": ".pdf"}
MAX_BYTES = 10 * 1024 * 1024

# Quello che il team sa leggere, non "qualunque file". `odt` e `rtf` si caricano solo da qui (`jht artifact upload`):
# gli elenchi dell'app desktop e del sito non li hanno.
UPLOAD_EXTS = (
    "pdf", "doc", "docx", "odt", "rtf", "txt", "md", "png", "jpg", "jpeg",
    "csv", "xlsx", "xls", "json", "yaml", "yml",
)


def user_root() -> str:
    """La radice dell'area dati. `JHT_ARTIFACT_ROOT` esiste per i test e per
    il fallback host: fuori dal container /jht_user non c'è, e senza override
    ogni fetch fallirebbe con "file non trovato" invece di dire dove ha
    guardato."""
    return (os.environ.get("JHT_ARTIFACT_ROOT")
            or os.environ.get("JHT_USER_DIR")
            or DEFAULT_ROOT).rstrip("/") or "/"


def roots(base: str | None = None) -> tuple[str, ...]:
    base = user_root() if base is None else base
    return tuple(base + "/" + name for name in SUBDIRS)


def emit(payload: dict) -> int:
    print(json.dumps(payload))
    return 0 if payload.get("ok") else 1


# openat con O_NOFOLLOW dove il sistema li ha (Linux, macOS); altrove (Windows) il controllo equivalente sotto.
_BACKEND = "posix" if (hasattr(os, "O_DIRECTORY") and hasattr(os, "O_NOFOLLOW")
                       and os.open in getattr(os, "supports_dir_fd", ())) else "portable"

_IO_REPARSE_TAG_MOUNT_POINT = 0xA0000003  # junction
_IO_REPARSE_TAG_SYMLINK = 0xA000000C


def _refused_link(what: str) -> OSError:
    return OSError(errno.ELOOP, f"{what} is a link: refused")


def _is_link(info: os.stat_result) -> bool:
    """Symlink o junction. Gli altri reparse point (i segnaposto di OneDrive, per esempio) non sono link: se fanno
    uscire dalla radice li ferma il controllo del percorso finale; se il sistema non dice il tipo, vale come link."""
    if stat.S_ISLNK(info.st_mode):
        return True
    if not getattr(info, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400):
        return False
    tag = getattr(info, "st_reparse_tag", None)
    return tag is None or tag in (_IO_REPARSE_TAG_MOUNT_POINT, _IO_REPARSE_TAG_SYMLINK)


def _strip_extended_prefix(path: str) -> str:
    if path.startswith("\\\\?\\UNC\\"):
        return "\\\\" + path[8:]
    if path.startswith("\\\\?\\"):
        return path[4:]
    return path


def _final_path_of_fd(fd: int) -> str:
    """Il percorso che il sistema dà al file GIÀ aperto (non quello con cui lo abbiamo chiesto)."""
    if os.name != "nt":
        raise OSError(errno.ENOSYS, "no way to ask an open file its path here")
    import ctypes
    import msvcrt
    from ctypes import wintypes
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.GetFinalPathNameByHandleW.argtypes = [wintypes.HANDLE, wintypes.LPWSTR, wintypes.DWORD, wintypes.DWORD]
    kernel.GetFinalPathNameByHandleW.restype = wintypes.DWORD
    handle = msvcrt.get_osfhandle(fd)
    size = 1024
    while True:
        buffer = ctypes.create_unicode_buffer(size)
        length = kernel.GetFinalPathNameByHandleW(handle, buffer, size, 0)
        if length == 0:
            raise ctypes.WinError(ctypes.get_last_error())
        if length < size:
            return _strip_extended_prefix(buffer.value)
        size = length + 1


def _same_path(left: str, right: str) -> bool:
    return os.path.normcase(os.path.normpath(left)) == os.path.normcase(os.path.normpath(right))


def _portable_root(root: str) -> str:
    """La radice è il confine fidato: una directory vera (non un link), e il suo nome vero è la base dei confronti."""
    info = os.lstat(root)
    if _is_link(info) or not stat.S_ISDIR(info.st_mode):
        raise _refused_link("the root of the documents")
    return os.path.realpath(root)


def _portable_check_dirs(real_root: str, parts: list[str]) -> None:
    here = real_root
    for part in parts:
        here = os.path.join(here, part)
        info = os.lstat(here)
        if _is_link(info):
            raise _refused_link("a folder of the path")
        if not stat.S_ISDIR(info.st_mode):
            raise NotADirectoryError(errno.ENOTDIR, os.strerror(errno.ENOTDIR))


def _portable_confirm(fd: int, real_root: str, parts: list[str]) -> None:
    """Il file aperto è proprio quello che il percorso diceva? Se un componente è diventato un link dopo il
    controllo, il sistema lo dice qui: prima di leggere un byte o di troncare il file."""
    if not _same_path(_final_path_of_fd(fd), os.path.join(real_root, *parts)):
        raise _refused_link("the opened document")


def _open_beneath(root: str, relative: str) -> int:
    """openat + O_NOFOLLOW su ogni componente. Copia fedele di
    `open_beneath` nel payload del client desktop: qualunque componente sia (o
    diventi) un symlink fa fallire l'apertura, invece di seguire il link fuori
    dalla radice. Senza openat (Windows): controllo dei link componente per
    componente e poi del percorso finale del file aperto."""
    if _BACKEND == "portable":
        return _portable_open_beneath(root, relative)
    dflags = os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC | os.O_NOFOLLOW
    fd = os.open(root, dflags)
    try:
        parts = relative.split("/")
        for part in parts[:-1]:
            child = os.open(part, dflags, dir_fd=fd)
            os.close(fd)
            fd = child
        return os.open(parts[-1],
                       os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW | os.O_NONBLOCK,
                       dir_fd=fd)
    finally:
        os.close(fd)


def _portable_open_beneath(root: str, relative: str) -> int:
    parts = relative.split("/")
    real_root = _portable_root(root)
    _portable_check_dirs(real_root, parts[:-1])
    leaf = os.path.join(real_root, *parts)
    info = os.lstat(leaf)
    if _is_link(info):
        raise _refused_link("the document")
    if not stat.S_ISREG(info.st_mode):
        raise OSError(errno.EINVAL, "the document must be a regular file")
    fd = os.open(leaf, os.O_RDONLY | getattr(os, "O_BINARY", 0))
    try:
        _portable_confirm(fd, real_root, parts)
    except BaseException:
        os.close(fd)
        raise
    return fd


def is_allowed_request(path: str, kind: str, base: str | None = None) -> bool:
    """Il path è canonico, dentro una radice nota e coerente col tipo
    dichiarato? Nessuna normalizzazione permissiva: traversal, slash doppi,
    spazi ai bordi e separatori Windows sono input non canonico, non modi
    alternativi di scrivere lo stesso path."""
    if not path or path != path.strip() or not path.startswith("/") \
            or "\\" in path or "\0" in path:
        return False
    parts = path.split("/")
    if "." in parts or ".." in parts or "//" in path:
        return False
    if not any(path.startswith(root + "/") for root in roots(base)):
        return False
    suffix = EXTS.get(kind, "")
    if not suffix:
        return False
    name = os.path.basename(path)
    if not name.lower().endswith(suffix):
        return False
    stem = name[:-len(suffix)]
    # Doppia estensione: payload.pdf.exe e payload.exe.pdf sono entrambi "no".
    return bool(stem) and "." not in stem


def is_pdf_bytes(data: bytes) -> bool:
    """Header al byte zero e EOF vicino alla coda: un prefisso MZ/HTML seguito
    da %PDF è polimorfo, e il solo magic non basta a dire "è un PDF"."""
    return (len(data) >= 10 and data.startswith(b"%PDF-")
            and b"%%EOF" in data[-1024:])


def fetch(path: str, kind: str) -> dict:
    requested = path
    # Il path si giudica nella forma in cui arriva (quella del container, o già sotto la radice di qui): è la stringa non
    # fidata, e deve essere canonica così com'è. Solo dopo si sceglie la cartella vera, che su Windows ha lettera di
    # unità e barre rovesciate e non è mai passata da quei controlli.
    base = CONTAINER_ROOT if requested.startswith(CONTAINER_ROOT + "/") else user_root()
    if not is_allowed_request(requested, kind, base):
        return {"ok": False, "error": "invalid document", "path": requested}
    area = next(name for name in SUBDIRS if requested.startswith(base + "/" + name + "/"))
    root = os.path.join(user_root(), area)
    path = requested[len(base) + len(area) + 2:]
    try:
        fd = _open_beneath(root, path)
    except FileNotFoundError:
        return {"ok": False, "error": "file not found", "path": requested}
    except OSError:
        return {"ok": False, "error": "invalid document", "path": requested}
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode):
            return {"ok": False, "error": "invalid document", "path": requested}
        if info.st_size > MAX_BYTES:
            return {"ok": False, "error": "file over 10 MB", "path": requested}
        with os.fdopen(fd, "rb", closefd=False) as fh:
            data = fh.read(MAX_BYTES + 1)
    finally:
        os.close(fd)
    if len(data) > MAX_BYTES:
        return {"ok": False, "error": "file over 10 MB", "path": requested}
    if kind == "pdf" and not is_pdf_bytes(data):
        return {"ok": False, "error": "invalid document", "path": requested}
    return {"ok": True, "path": requested, "kind": kind, "bytes": len(data),
            "b64": base64.b64encode(data).decode()}


def safe_filename(name: str) -> str:
    """Solo [A-Za-z0-9._-], il resto diventa `_`. Stessa igiene di
    `VpsBackend._safe_filename` e della route web: il nome arriva dall'utente e
    finisce in un path e nel payload di un agente, quindi deve essere stabile e
    indipendente dalla lingua."""
    keep = []
    for ch in os.path.basename(name):
        keep.append(ch if (ch.isascii() and (ch.isalnum() or ch in "._-")) else "_")
    cleaned = "".join(keep).lstrip(".")
    return cleaned or "document"


def is_uploaded_document_path(path: str) -> bool:
    """È un riferimento canonico alla drop-zone condivisa?

    Il ticket non riceve i byte: riceve il path già restituito da ``upload``.
    Validarlo qui evita che le tre superfici inventino ciascuna una propria
    idea di path allegato e, soprattutto, che un valore scritto dall'utente
    trasformi il ticket in un riferimento arbitrario sul filesystem.
    """
    prefix = CONTAINER_ROOT + "/" + UPLOAD_SUBDIR + "/"
    if not isinstance(path, str) or path != path.strip() \
            or not path.startswith(prefix) or "\\" in path or "\0" in path:
        return False
    name = path[len(prefix):]
    if not name or "/" in name or name != safe_filename(name):
        return False
    ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""
    return ext in UPLOAD_EXTS


def _write_document(safe: str, data: bytes) -> None:
    if _BACKEND == "portable":
        return _portable_write_document(safe, data)
    root_fd = None
    target_fd = None
    fd = None
    dflags = os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC | os.O_NOFOLLOW
    flags = os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW | os.O_CLOEXEC
    try:
        # La root configurata è il confine fidato. Ogni componente sotto di
        # essa viene creato/aperto rispetto al descriptor precedente: se
        # `allegati` è (o diventa) un symlink, O_NOFOLLOW chiude la scrittura.
        root_fd = os.open(user_root(), dflags)
        try:
            os.mkdir(UPLOAD_SUBDIR, 0o755, dir_fd=root_fd)
        except FileExistsError:
            pass
        target_fd = os.open(UPLOAD_SUBDIR, dflags, dir_fd=root_fd)
        # Ricaricare un documento sovrascrive quello omonimo, ma il file
        # finale è aperto rispetto alla directory già attestata.
        fd = os.open(safe, flags, 0o644, dir_fd=target_fd)
        with os.fdopen(fd, "wb") as fh:
            fd = None  # ownership passata al file object
            fh.write(data)
    finally:
        if fd is not None:
            os.close(fd)
        if target_fd is not None:
            os.close(target_fd)
        if root_fd is not None:
            os.close(root_fd)


def _portable_write_document(safe: str, data: bytes) -> None:
    """Senza openat: radice e `allegati` vere directory (non link), il file creato o aperto SENZA troncarlo, il suo
    percorso finale confermato, e solo allora svuotato e scritto: un link comparso nel frattempo non porta via niente."""
    real_root = _portable_root(user_root())
    folder = os.path.join(real_root, UPLOAD_SUBDIR)
    try:
        os.mkdir(folder, 0o755)
    except FileExistsError:
        pass
    _portable_check_dirs(real_root, [UPLOAD_SUBDIR])
    leaf = os.path.join(folder, safe)
    binary = getattr(os, "O_BINARY", 0)
    created = False
    try:
        fd = os.open(leaf, os.O_WRONLY | os.O_CREAT | os.O_EXCL | binary, 0o644)
        created = True
    except FileExistsError:
        info = os.lstat(leaf)
        if _is_link(info):
            raise _refused_link("the document")
        if not stat.S_ISREG(info.st_mode):
            raise OSError(errno.EINVAL, "the document must be a regular file")
        fd = os.open(leaf, os.O_WRONLY | binary)
    try:
        _portable_confirm(fd, real_root, [UPLOAD_SUBDIR, safe])
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise OSError(errno.EINVAL, "the document must be a regular file")
        with os.fdopen(fd, "wb") as fh:
            fd = None  # ownership passata al file object
            fh.truncate(0)
            fh.write(data)
    except BaseException:
        if fd is not None:
            os.close(fd)
            fd = None
        if created:  # il file vuoto è nostro (O_EXCL): se non si è potuto confermare dov'è, non lo lasciamo
            try:
                os.unlink(leaf)
            except OSError:
                pass
        raise


def upload(name: str, data: bytes) -> dict:
    safe = safe_filename(name)
    ext = safe.rsplit(".", 1)[-1].lower() if "." in safe else ""
    if ext not in UPLOAD_EXTS:
        return {"ok": False,
                "error": f"extension not allowed: {ext or '(none)'} (allowed: {', '.join(UPLOAD_EXTS)})",
                "allowed": list(UPLOAD_EXTS)}
    if not data:
        return {"ok": False, "error": "empty file"}
    if len(data) > MAX_BYTES:
        return {"ok": False, "error": "file over 10 MB"}
    try:
        _write_document(safe, data)
    except OSError as exc:
        return {"ok": False, "error": f"cannot write the document: {exc.strerror}"}
    # Il path tornato è quello che il team userà: sempre in forma container,
    # perché è quella che finisce nel jobs.db e nei prompt degli agenti.
    container_path = CONTAINER_ROOT + "/" + UPLOAD_SUBDIR + "/" + safe
    return {"ok": True, "path": container_path, "name": safe, "bytes": len(data)}


def upload_file(relative: str) -> dict:
    """CLI-only host paths are relative to the existing mounted user root.

    The same openat reader as fetch anchors every component; read and limit
    the opened regular file before upload can replace an existing document.
    """
    if not relative or relative.startswith('/') or '\\' in relative or '\0' in relative \
            or any(part in ('', '.', '..') for part in relative.split('/')):
        return {"ok": False, "error": "artifact_source_invalid: invalid mounted document path"}
    fd = None
    try:
        fd = _open_beneath(user_root(), relative)
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode):
            return {"ok": False, "error": "artifact_source_invalid: the document must be a regular file"}
        if info.st_size > MAX_BYTES:
            return {"ok": False, "error": "file over 10 MB"}
        with os.fdopen(fd, 'rb') as document:
            fd = None
            data = document.read(MAX_BYTES + 1)
    except OSError:
        return {"ok": False, "error": "artifact_source_unavailable: cannot read the mounted document"}
    finally:
        if fd is not None:
            os.close(fd)
    return upload(os.path.basename(relative), data)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    p_fetch = sub.add_parser("fetch", help="read a document produced by the team")
    p_fetch.add_argument("path", help="absolute path inside the user data area")
    p_fetch.add_argument("--kind", choices=sorted(EXTS), required=True,
                         help="declared type; must match the suffix")

    p_upload = sub.add_parser("upload", help="hand a document to the team")
    p_upload.add_argument("--name", required=True,
                          help="file name (the bytes arrive base64 on stdin)")
    p_upload.add_argument("--raw", action="store_true",
                          help="read raw bytes instead of base64")

    p_file = sub.add_parser("upload-file", help="hand a document from the mounted user root to the team")
    p_file.add_argument("relative", help="relative path beneath the mounted user root")

    p_roots = sub.add_parser("roots", help="the data areas this skill can read")

    args = parser.parse_args()
    if args.command == "fetch":
        return emit(fetch(args.path, args.kind))
    if args.command == "upload-file":
        return emit(upload_file(args.relative))
    if args.command == "roots":
        return emit({"ok": True, "root": user_root(), "roots": list(roots()),
                     "upload_dir": user_root() + "/" + UPLOAD_SUBDIR})
    raw = sys.stdin.buffer.read()
    if args.raw:
        data = raw
    else:
        try:
            data = base64.b64decode(raw, validate=True)
        except Exception:
            return emit({"ok": False, "error": "stdin is not valid base64"})
    return emit(upload(args.name, data))


if __name__ == "__main__":
    sys.exit(main())
