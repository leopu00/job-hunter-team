"""A CV in DOCX, ODT or RTF is read (parse-cv/extract.sh), and the upload says which formats it takes.

`pandoc -f auto` is not a format and the image of the first setup has no pandoc: every Word CV came back as «corrupted file». The
documents here are built by the test, and the PATH of the script has no pandoc.
"""
import os
import shutil
import signal
import subprocess
import sys
import time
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


@pytest.mark.parametrize("head", ['<?xml version="1.0"?><!-- <a --><!DOCTYPE d>', '<?xml version="1.0"?><!DOCTYPE d>'])
def test_a_doctype_is_refused_wherever_it_is(tmp_path, head):
    cv = tmp_path / "cv.docx"
    _docx(cv, "<w:p><w:r><w:t>Ada</w:t></w:r></w:p>", head=head)
    done = _extract(tmp_path, cv, DOCX_MIME)
    assert (done.returncode, done.stdout) == (5, "")


@pytest.mark.skipif(sys.platform == "darwin", reason="macOS does not know the limit of memory")
def test_the_reader_runs_with_its_memory_bounded(tmp_path):
    cv = tmp_path / "cv.docx"
    _docx(cv, "<w:p/>")
    (tmp_path / "tools").mkdir()
    python = tmp_path / "tools" / "python3"
    python.write_text(f"#!{shutil.which('bash')}\nulimit -v > '{tmp_path}/limit'\nexit 1\n")
    python.chmod(0o755)
    assert _extract(tmp_path, cv, DOCX_MIME).returncode == 5
    assert (tmp_path / "limit").read_text().strip() == "1048576"


def test_a_document_that_opens_into_too_much_is_refused(tmp_path):
    cv = tmp_path / "bomb.docx"
    _docx(cv, "<w:p><w:r><w:t>" + "a" * (6 * 1024 * 1024) + "</w:t></w:r></w:p>")
    assert cv.stat().st_size < 1024 * 1024
    done = _extract(tmp_path, cv, DOCX_MIME)
    assert (done.returncode, done.stdout) == (5, "")


def test_the_words_of_a_text_box_come_out_once(tmp_path):
    cv = tmp_path / "cv.docx"
    box = "<w:txbxContent><w:p><w:r><w:t>Side column</w:t></w:r></w:p></w:txbxContent>"
    _docx(cv, '<w:p><w:r><mc:AlternateContent xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006">'
              f'<mc:Choice Requires="wps">{box}</mc:Choice><mc:Fallback><w:pict>{box}</w:pict></mc:Fallback>'
              "</mc:AlternateContent></w:r><w:r><w:t>Main column</w:t></w:r></w:p>")
    done = _extract(tmp_path, cv, DOCX_MIME)
    assert done.returncode == 0, done.stderr
    assert done.stdout.count("Side column") == 1
    assert done.stdout.count("Main column") == 1


def test_a_long_row_of_spaces_takes_no_time(tmp_path):
    cv = tmp_path / "cv.docx"
    _docx(cv, '<w:p><w:r><w:t xml:space="preserve">Ada' + " " * 1_000_000 + "Esempio</w:t></w:r></w:p>")
    began = time.monotonic()
    assert _extract(tmp_path, cv, DOCX_MIME).returncode == 0
    assert time.monotonic() - began < 10


def test_a_text_too_long_is_cut_and_says_so(tmp_path):
    cv = tmp_path / "cv.docx"
    _docx(cv, "<w:p><w:r><w:t>" + "a" * 300_000 + "</w:t></w:r></w:p>")
    done = _extract(tmp_path, cv, DOCX_MIME)
    assert done.returncode == 0, done.stderr
    assert "a" * 200_000 in done.stdout and "a" * 200_001 not in done.stdout
    assert "[CUT HERE: the document has 300000 characters, only the first 200000 are given]" in done.stdout


def test_a_reading_that_does_not_end_is_stopped(tmp_path):
    never = tmp_path / "never.rtf"
    os.mkfifo(never)  # nobody writes in it: opening it waits for ever
    code = f"import sys; sys.path.insert(0, {str(EXTRACT.parent)!r}); import doc_text; doc_text.TIME_LIMIT_S = 1; doc_text.main(['', 'rtf', {str(never)!r}])"
    done = subprocess.run([sys.executable, "-B", "-c", code], capture_output=True, timeout=30)
    assert done.returncode == -signal.SIGALRM


def test_an_entity_that_reads_another_file_and_a_path_that_leaves_the_archive_do_nothing(tmp_path):
    secret = tmp_path / "secret.txt"
    secret.write_text("do not read me")
    outside = tmp_path / "outside.docx"
    _docx(outside, "<w:p><w:r><w:t>&x;</w:t></w:r></w:p>", head=f'<?xml version="1.0"?><!DOCTYPE d [<!ENTITY x SYSTEM "file://{secret}">]>')
    done = _extract(tmp_path, outside, DOCX_MIME)
    assert (done.returncode, done.stdout) == (5, "")
    folder = tmp_path / "in" / "side"
    folder.mkdir(parents=True)
    climbs = folder / "climbs.docx"
    _docx(climbs, "<w:p><w:r><w:t>Ada</w:t></w:r></w:p>")
    with zipfile.ZipFile(climbs, "a") as archive:
        archive.writestr("../../planted.txt", "planted")
    assert _extract(tmp_path, climbs, DOCX_MIME).returncode == 0
    assert not list(tmp_path.rglob("planted.txt"))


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
