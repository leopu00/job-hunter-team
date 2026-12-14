#!/usr/bin/env python3
"""The plain text of a CV in DOCX, ODT or RTF, with the standard library only.

The image of the first setup has no pandoc, and `pandoc -f auto` never was a format: every Word CV came back as «corrupted».
The file comes from outside: what is read of it is bounded, and an XML with a DTD (entities that grow) is refused.

Usage: doc_text.py <docx|odt|rtf> <file>. The text on stdout; 1 and one line on stderr when there is none to read.
"""
import re
import sys
import zipfile
from xml.etree import ElementTree

MAX_XML = 20 * 1024 * 1024
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
T = "{urn:oasis:names:tc:opendocument:xmlns:text:1.0}"


def _xml(archive, name):
    with archive.open(name) as part:
        data = part.read(MAX_XML + 1)
    if len(data) > MAX_XML:
        raise ValueError("the document is too large once opened")
    root_at = re.search(rb"<[A-Za-z]", data)
    if not root_at or b"<!DOCTYPE" in data[:root_at.start()] or b"<!ENTITY" in data or b"\0" in data[:200]:
        raise ValueError("not the XML of a document")
    return ElementTree.fromstring(data)


def docx(path):
    with zipfile.ZipFile(path) as archive:
        names = set(archive.namelist())
        parts = sorted(n for n in names if re.fullmatch(r"word/header\d*\.xml", n))[:3] + ["word/document.xml"]
        out = []
        for part in parts:
            for node in _xml(archive, part).iter():
                if node.tag == W + "p":
                    out.append("\n")
                elif node.tag == W + "t":
                    out.append(node.text or "")
                elif node.tag == W + "tab":
                    out.append("\t")
                elif node.tag in (W + "br", W + "cr"):
                    out.append("\n")
    return "".join(out)


def odt(path):
    out = []

    def walk(node):
        if node.tag in (T + "p", T + "h"):
            out.append("\n")
        elif node.tag == T + "s":
            out.append(" " * min(int(node.get(T + "c") or 1), 100))
        elif node.tag == T + "tab":
            out.append("\t")
        elif node.tag == T + "line-break":
            out.append("\n")
        if node.tag != T + "tracked-changes":
            out.append(node.text or "")
            for child in node:
                walk(child)
                out.append(child.tail or "")

    with zipfile.ZipFile(path) as archive:
        root = _xml(archive, "content.xml")
    body = next((n for n in root if n.tag.endswith("}body")), None)
    if body is None:
        raise ValueError("no text in the document")
    walk(body)
    return "".join(out)


RTF_SKIP = {"fonttbl", "colortbl", "stylesheet", "info", "pict", "object", "themedata", "colorschememapping", "listtable",
            "listoverridetable", "rsidtbl", "generator", "latentstyles", "datastore", "xmlnstbl", "fldinst"}
RTF_WORDS = {"par": "\n", "line": "\n", "row": "\n", "sect": "\n", "page": "\n", "tab": "\t", "cell": "\t", "emdash": "—", "endash": "–",
             "bullet": "•", "lquote": "‘", "rquote": "’", "ldblquote": "“", "rdblquote": "”"}
RTF_TOKEN = re.compile(r"\\([a-z]{1,32})(-?\d{1,10})? ?|\\'([0-9a-f]{2})|\\([^a-z])|([{}])|[\r\n]+|([^\\{}\r\n]+)", re.I)


def rtf(path):
    with open(path, "rb") as source:
        data = source.read(MAX_XML).decode("latin-1")
    if not data.startswith("{\\rtf"):
        raise ValueError("not an RTF document")
    page = re.search(r"\\ansicpg(\d{3,5})", data)
    codec = "cp" + page.group(1) if page else "cp1252"
    try:
        b"a".decode(codec)
    except LookupError:
        codec = "cp1252"
    out, stack, skip, after, pending = [], [], False, 1, 0
    for word, number, byte, symbol, brace, text in RTF_TOKEN.findall(data):
        if brace == "{":
            stack.append((skip, after))
            pending = 0
        elif brace == "}":
            skip, after = stack.pop() if stack else (False, 1)
            pending = 0
        elif symbol == "*" or word in RTF_SKIP:
            skip = True
        elif word == "uc":
            after = int(number or 1)
        elif skip:
            continue
        elif word == "u" and number:
            out.append(chr(int(number) % 65536))
            pending = after
        elif word:
            out.append(RTF_WORDS.get(word, ""))
        elif byte:
            if pending:
                pending -= 1
            else:
                out.append(bytes([int(byte, 16)]).decode(codec, "replace"))
        elif symbol:
            out.append({"\n": "\n", "\r": "\n", "~": " ", "_": "-", "\\": "\\", "{": "{", "}": "}"}.get(symbol, ""))
        elif text:
            out.append(text[pending:])
            pending = max(0, pending - len(text))
    return "".join(out).encode("utf-16", "surrogatepass").decode("utf-16", "replace")


def main(argv):
    readers = {"docx": docx, "odt": odt, "rtf": rtf}
    if len(argv) != 3 or argv[1] not in readers:
        print("usage: doc_text.py <docx|odt|rtf> <file>", file=sys.stderr)
        return 2
    try:
        text = readers[argv[1]](argv[2])
    except (OSError, ValueError, KeyError, RuntimeError, RecursionError, NotImplementedError,
            zipfile.BadZipFile, ElementTree.ParseError) as error:
        print(f"ERROR: {type(error).__name__}: {error}", file=sys.stderr)
        return 1
    text = re.sub(r"\n{3,}", "\n\n", re.sub(r"[ \t]+\n", "\n", text)).strip()
    if not text:
        print("ERROR: no text in the document", file=sys.stderr)
        return 1
    sys.stdout.buffer.write(text.encode("utf-8", "replace"))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
