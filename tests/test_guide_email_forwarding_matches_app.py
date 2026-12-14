"""The email-forwarding guides send the reader to the command that saves the mailbox in 0.4.0.

0.4.0 has no desktop app: the mailbox is saved with `jht mail setup`. The guide, in the seven languages of the site and in
English in docs/, names that command, what it asks, and where 0.3.x did the same. The Mail page of the app that is not
released yet must not come back in it, nor the old credentials/ folder.
"""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

LANGS = ["en", "it", "es", "fr", "de", "hu", "pt"]
PAGE = (ROOT / "web/app/docs/guides/email-forwarding/page.i18n.tsx").read_text(encoding="utf-8")
GMAIL = (ROOT / "web/app/docs/guides/team-gmail/page.i18n.tsx").read_text(encoding="utf-8")
MD = (ROOT / "docs/guides/EMAIL-FORWARDING.md").read_text(encoding="utf-8")
WRAPPER = (ROOT / "scripts/jht-wrapper.sh").read_text(encoding="utf-8")
MAIL = (ROOT / "desktop/src/pages/mail/mail.i18n.ts").read_text(encoding="utf-8")

# Where 0.3.x saved the mailbox: the one place of the app the guide still names, next to its version.
OLD_PLACE = {
    "en": "Settings → Team email",
    "it": "Impostazioni → Email del team",
    "es": "Ajustes → Correo del equipo",
    "fr": "Paramètres → E-mail de l'équipe",
    "de": "Einstellungen → Team-E-Mail",
    "hu": "Beállítások → Csapat e-mail",
    "pt": "Configurações → E-mail da equipe",
}


def plain(markup: str) -> str:
    """The text a reader sees: no tags, no entities, one space between words, one kind of apostrophe."""
    text = re.sub(r"<[^>]+>", "", markup)
    text = text.replace('{" "}', " ").replace("&apos;", "'").replace("&quot;", '"').replace("’", "'")
    return re.sub(r"\s+", " ", text)


def page_blocks() -> dict[str, str]:
    parts = re.split(r"(?m)^  (en|it|es|fr|de|hu|pt): \{\n", PAGE)
    return {parts[i]: plain(parts[i + 1]) for i in range(1, len(parts), 2)}


def gmail_blocks() -> dict[str, str]:
    parts = re.split(r"(?m)^const (EN|IT|ES|FR|DE|HU|PT): Strings = \{\n", GMAIL)
    return {parts[i].lower(): plain(parts[i + 1]) for i in range(1, len(parts), 2)}


def app_labels() -> dict[str, dict[str, str]]:
    found = {}
    for block in re.finditer(r"^const (\w+)(?::\s*MailCopy)? = \{\n(.*?)\n\};", MAIL, re.S | re.M):
        found[block.group(1)] = dict(re.findall(r'^\s+(\w+): "(.*)",$', block.group(2), re.M))
    return found


BLOCKS = page_blocks()


def test_both_guides_have_the_seven_languages_and_name_the_command():
    for blocks in (BLOCKS, gmail_blocks()):
        assert sorted(blocks) == sorted(LANGS)
        for lang in LANGS:
            assert "jht mail setup" in blocks[lang], lang


def test_the_command_is_there_and_asks_what_the_guide_says():
    setup = re.search(r"^mail_setup\(\) \{\n(.*?)^\}", WRAPPER, re.S | re.M).group(1)
    assert "line.mail.address_prompt" in setup and "line.mail.dedicated_prompt" in setup and "line.mail.app_password_prompt" in setup
    assert "read -rs password" in setup  # «it does not show while you type it»
    assert "s|S|si|sì|y|Y|yes) dedicated=yes" in setup  # the answers the guides give, «s» and «y»


def test_the_place_of_the_app_is_told_only_for_0_3():
    for lang in LANGS:
        assert BLOCKS[lang].count(OLD_PLACE[lang]) == 1, lang
        assert "0.3.x" in BLOCKS[lang][: BLOCKS[lang].index(OLD_PLACE[lang])][-80:], lang
    assert re.search(r"In 0\.3\.x you do this from the desktop app: \*\*Settings → Team email\*\*", MD)


def test_the_form_of_an_app_that_is_not_released_is_not_in_the_guides():
    labels = app_labels()
    assert sorted(labels) == sorted(LANGS)
    for lang in LANGS:
        for key in ("formTitle", "save", "saved"):
            assert plain(labels[lang][key]) not in BLOCKS[lang], (lang, key)
        assert "credentials/" not in BLOCKS[lang], lang
    for key in ("formTitle", "save", "saved"):
        assert labels["en"][key] not in MD, key
    assert "credentials/" not in MD


def test_the_english_guide_gives_the_command():
    assert "```bash\njht mail setup\n```" in MD
