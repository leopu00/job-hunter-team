"""A CV in DOCX, ODT or RTF is read (parse-cv/extract.sh), and the upload says which formats it takes.

`pandoc -f auto` is not a format and the image of the first setup has no pandoc: every Word CV came back as «corrupted file». The
documents here are built by the test, and the PATH of the script has no pandoc.
"""
import os
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
EXTRACT = ROOT / "agents" / "_skills" / "parse-cv" / "extract.sh"
W = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
ODT_MIME = "application/vnd.oasis.opendocument.text"


def _docx(path, body, head='<?xml version="1.0" encoding="UTF-8"?>'):
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", "<Types/>")
        archive.writestr("word/document.xml", f"{head}<w:document {W}><w:body>{body}</w:body></w:document>")


def _odt(path):
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("mimetype", ODT_MIME)
        archive.writestr("content.xml", (
            '<?xml version="1.0"?><office:document-content xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" '
            'xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0"><office:body><office:text><text:h>Ada Esempio</text:h>'
            '<text:p>Sviluppatrice, <text:span>2019</text:span>–2024</text:p></office:text></office:body></office:document-content>'))


def _extract(tmp_path, document, mime):
    """Runs the script with a PATH of its own: the programs it needs, a `file` that says `mime`, and no pandoc."""
    tools = tmp_path / "tools"
    tools.mkdir(exist_ok=True)
    for name in ("bash", "dirname", "stat", "cat", "tr"):
        if not (tools / name).exists():
            (tools / name).symlink_to(shutil.which(name))
    if not (tools / "python3").exists():
        (tools / "python3").symlink_to(sys.executable)
    (tools / "file").write_text(f"#!{shutil.which('bash')}\necho '{mime}'\n")
    (tools / "file").chmod(0o755)
    return subprocess.run([shutil.which("bash"), str(EXTRACT), str(document)], capture_output=True, text=True,
                          env={"PATH": str(tools), "LC_ALL": "C.UTF-8", "HOME": str(tmp_path)}, timeout=60)


@pytest.mark.parametrize("mime", [DOCX_MIME, "application/zip", "application/octet-stream"])
def test_a_word_cv_is_read_also_when_file_calls_it_a_zip(tmp_path, mime):
    cv = tmp_path / "My CV.DOCX"
    _docx(cv, "<w:p><w:r><w:t>Ada Esempio</w:t></w:r></w:p><w:p><w:r><w:t>Sviluppatrice,</w:t><w:tab/><w:t>2019–2024</w:t></w:r></w:p>")
    done = _extract(tmp_path, cv, mime)
    assert done.returncode == 0, done.stderr
    assert "Ada Esempio\nSviluppatrice,\t2019–2024" in done.stdout
    assert "[CV_UPLOAD]" in done.stdout, "still fenced as a text from outside"


def test_an_odt_cv_is_read(tmp_path):
    cv = tmp_path / "cv.odt"
    _odt(cv)
    done = _extract(tmp_path, cv, ODT_MIME)
    assert done.returncode == 0, done.stderr
    assert "Ada Esempio\nSviluppatrice, 2019–2024" in done.stdout


def test_an_rtf_cv_is_read_with_its_accents_and_without_its_tables_of_fonts(tmp_path):
    cv = tmp_path / "cv.rtf"
    cv.write_bytes(rb"{\rtf1\ansi\ansicpg1252{\fonttbl{\f0 Hidden Font;}}{\*\generator Hidden}\f0 Ada Esempio\par "
                   rb"Citt\'e0, 2019\u8211?2024" + b"\\\n" + rb"Per\u249\'f9}")
    done = _extract(tmp_path, cv, "text/rtf")
    assert done.returncode == 0, done.stderr
    assert "Ada Esempio\nCittà, 2019–2024\nPerù" in done.stdout
    assert "Hidden" not in done.stdout


def test_a_broken_one_an_empty_one_and_one_with_entities_are_refused(tmp_path):
    broken = tmp_path / "broken.docx"
    broken.write_bytes(b"PK\x03\x04 not a zip")
    empty = tmp_path / "empty.docx"
    _docx(empty, "<w:p/>")
    grows = tmp_path / "grows.docx"
    _docx(grows, "<w:p><w:r><w:t>&a;</w:t></w:r></w:p>", head='<?xml version="1.0"?><!DOCTYPE d [<!ENTITY a "boom">]>')
    for cv in (broken, empty, grows):
        done = _extract(tmp_path, cv, DOCX_MIME)
        assert (done.returncode, done.stdout) == (5, ""), cv.name


def test_a_document_that_opens_into_too_much_is_refused(tmp_path):
    cv = tmp_path / "bomb.docx"
    _docx(cv, "<w:p><w:r><w:t>" + "a" * (21 * 1024 * 1024) + "</w:t></w:r></w:p>")
    assert cv.stat().st_size < 1024 * 1024
    done = _extract(tmp_path, cv, DOCX_MIME)
    assert (done.returncode, done.stdout) == (5, "")


def test_an_old_word_file_is_not_called_corrupted(tmp_path):
    cv = tmp_path / "cv.doc"
    cv.write_bytes(b"\xd0\xcf\x11\xe0 old word")
    done = _extract(tmp_path, cv, "application/msword")
    assert done.returncode == 6, "the Assistente asks for a PDF, and does not say the file is broken"


def test_the_upload_takes_odt_and_rtf_and_says_what_it_takes(tmp_path):
    def upload(name):
        return subprocess.run([sys.executable, str(ROOT / "shared" / "skills" / "artifact.py"), "upload", "--name", name],
                              input="YQ==", capture_output=True, text=True, timeout=60,
                              env={**os.environ, "JHT_ARTIFACT_ROOT": str(tmp_path)})
    for name in ("cv.odt", "cv.rtf"):
        assert upload(name).returncode == 0, name
    refused = upload("cv.pages")
    assert refused.returncode != 0
    assert "extension not allowed: pages (allowed: pdf, doc, docx, odt, rtf," in refused.stdout + refused.stderr
