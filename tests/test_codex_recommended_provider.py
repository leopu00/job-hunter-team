"""The providers of 0.4.0, said the same everywhere the product lists them.

What a release offers is one list, shared/runtime/release-providers.js: the guides are checked against it, so a service
the setup does not propose cannot stay in a guide as a choice. The Codex CLI with a ChatGPT subscription is not in 0.4.0. The desktop onboarding is the desktop app's, which 0.4.0 does not ship.
"""

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
RECOMMENDED = {
    "en": "recommended", "it": "consigliato", "es": "recomendado", "fr": "recommandé",
    "de": "empfohlen", "pt": "recomendado", "hu": "ajánlott",
}


def text(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


# How the guides write the name of each service, by its id in the code.
NAMES = {"openai": "OpenAI", "claude": "Claude", "glm": "GLM", "kimi": "Kimi"}
ALIASES = {"moonshot": "kimi", "anthropic": "claude"}

# The guides a person follows to choose and set up a provider. RESULTS, MONITORING and ADDING-A-PROVIDER are history or
# notes for contributors: they name the services that were measured, not the ones to choose.
GUIDES = [
    "README.md",
    "docs/about/FAQ.md",
    "docs/about/PROVIDERS.md",
    "docs/about/ROADMAP.md",
    "docs/about/STORY.md",
    "docs/guides/AI-AGENT-INTEGRATION.md",
    "docs/guides/BETA.md",
    "docs/guides/CHOOSE-WHERE-TO-RUN.md",
    "docs/guides/CLI-INSTALL.md",
    "docs/guides/CLI-REFERENCE.md",
    "docs/guides/QUICKSTART.md",
    "docs/guides/VPS-SETUP-WIZARD.md",
    "docs/guides/VPS-SETUP.md",
]


def release_offers() -> list[tuple[str, str, str]]:
    """(provider, harness, auth) of every way of this release, read from the one list the setup reads."""
    source = text("shared/runtime/release-providers.js")
    block = source[source.index("export const RELEASE_OFFERS"):]
    block = block[:block.index("\n]);")]
    offers = re.findall(r'\{ provider: "(\w+)", harness: "(\w+)", auth: "(\w+)" \}', block)
    assert offers and len(offers) == block.count("provider:"), "an offer is written in a form this test does not read"
    return offers


OFFERED = {provider for provider, _, _ in release_offers()}


def release_names() -> list[str]:
    """The offered services as the guides write them, in the order of the setup."""
    return [NAMES[provider] for provider in dict.fromkeys(provider for provider, _, _ in release_offers())]


def claims(source: str) -> list[str]:
    """The pieces a reader takes as one statement: a table row, a list item, or a paragraph."""
    pieces: list[str] = []
    for block in re.split(r"\n\s*\n", source):
        for line in block.split("\n"):
            if not pieces or line.startswith("|") or re.match(r"\s*(?:[-*]|\d+\.) ", line) or pieces[-1] == "":
                pieces.append(line)
            else:
                pieces[-1] += " " + line.strip()
        pieces.append("")
    return [piece for piece in pieces if piece]


def wrong_offers(source: str) -> list[str]:
    """What a guide says that the setup does not do: a command or a choice with a service that is not offered."""
    wrong = []
    for value in re.findall(r"(?:--provider|providers use) +([a-z|]+)", source):
        wrong += [f"command with {name}" for name in value.split("|") if ALIASES.get(name, name) not in OFFERED]
    for provider, name in NAMES.items():
        if provider in OFFERED:
            continue
        wrong += [
            piece for piece in claims(source)
            if re.search(rf"\b{name}\b", piece) and not re.search(r"\b(?:paused|archived|no longer offered)\b", piece, re.IGNORECASE)
        ]
    return wrong


def test_the_desktop_proposes_only_codex_and_already_chosen():
    flow = text("desktop/src/onboarding/OnboardingFlow.tsx")
    assert 'const PROPOSED_PROVIDER: SubscriptionProvider = "codex";' in flow
    listed = flow[flow.index("function providers("):]
    listed = listed[:listed.index("\n}\n")]
    assert re.findall(r'value: "(\w+)"', listed) == ["codex"]


@pytest.mark.parametrize("path", [
    "web/app/docs/guides/getting-started/page.tsx",
    "web/app/docs/guides/connect-ai-provider/page.tsx",
])
def test_the_web_guides_list_exactly_the_services_the_setup_offers(path):
    page = text(path)
    assert re.findall(r"🟢 <strong>(\w+)</strong>", page) == release_names()
    assert "🔵 <strong>Codex</strong>" not in page
    assert not [name for name in re.findall(r"--provider <([a-z|]+)>", page) if set(name.split("|")) != OFFERED]


def test_the_first_page_of_the_site_names_the_offered_services_and_codex_not_in_this_version_in_every_language():
    source = text("web/app/docs/guides/getting-started/page.i18n.ts")
    langs = re.findall(r"\n  (\w\w): \{", source)
    assert sorted(langs) == sorted(RECOMMENDED)
    assert len(re.findall(r'\n    subIntroA:\s*"[^"]*0\.4\.0', source)) == 7
    for name in release_names():
        assert len(re.findall(r'\n    subIntroB:\s*"[^"]*%s' % name, source)) == 7, name
    assert not re.search(r"GLM|Kimi", source)
    assert len(re.findall(r'\n    apiKeyOpenai:\s*"[^"]*ChatGPT', source)) == 7
    assert len(re.findall(r'\n    codex: " — ', source)) == 7
    for word in RECOMMENDED.values():
        assert word not in source.split("subIntroA")[1], word


@pytest.mark.parametrize("path", [
    "web/app/privacy/page.tsx",
    "web/app/terms/page.tsx",
])
def test_the_privacy_and_the_terms_name_the_providers_of_the_release_in_every_language(path):
    source = text(path)
    body = "s2_body" if "privacy" in path else "s3_body"
    texts = re.findall(r"\n    %s:\s*\"([^\"]+)\"" % body, source)
    assert len(texts) == 7, path
    for words in texts:
        assert "Pi" in words and "OpenAI" in words and "Claude (Anthropic)" in words and "ChatGPT" in words, (path, words[:60])
    assert not re.search(r"kimi|\bglm\b|codex", source, re.IGNORECASE), path


def test_the_privacy_pages_do_not_promise_an_encryption_the_setup_does_not_do():
    # the key store of the setup writes the API key as it is, in a 0600 file (cli/wizard/key-store.js)
    assert "createCipher" not in text("cli/wizard/key-store.js")
    for path in ("web/app/privacy/page.tsx", "web/app/docs/guides/privacy-and-security/page.i18n.ts"):
        assert not re.search(r"AES|Keychain|codex login", text(path)), path


@pytest.mark.parametrize("path", [
    "web/app/docs/guides/faq/page.i18n.ts",
    "web/app/pricing/page.tsx",
    "web/app/download/DownloadClient.tsx",
])
def test_the_site_texts_that_list_the_providers_name_the_ones_of_the_setup_and_not_another(path):
    source = text(path)
    for name in release_names():
        assert name in source, (path, name)
    # a service that is not offered is named only where the same text says that it is paused, in the seven languages
    for line in source.split("\n"):
        if re.search("|".join(NAMES[provider] for provider in NAMES if provider not in OFFERED), line):
            assert re.search(r"paused|in pausa|en pausa|en pause|pausiert|szünetel|em pausa", line), (path, line[:80])
    assert not re.search(r"Gemini|Mistral|DeepSeek", source), path


def test_the_guide_of_the_provider_says_the_ways_of_the_release_and_no_codex_in_every_language():
    source = text("web/app/docs/guides/connect-ai-provider/page.i18n.ts")
    # the formatter may put the string on the line after the key: whitespace between the two is not part of the claim
    assert len(re.findall(r'\n    whichProviderP:\s*"(?:In|Nella|En la|Dans la|A|Na) 0\.4\.0', source)) == 7
    assert len(re.findall(r'\n    whichProviderP:\s*"[^"]*OpenAI[^"]*Claude[^"]*ChatGPT[^"]*GLM[^"]*Kimi', source)) == 7
    assert len(re.findall(r'\n    coming:\s*"Codex — ', source)) == 7


def test_the_faq_says_the_offered_services_first_and_the_paused_ones_after_in_every_language():
    assert len(re.findall(r"\n    a1: \"[^\"]*— [^\"]*OpenAI[^\"]*Claude[^\"]*ChatGPT[^\"]*GLM[^\"]*Codex", text("web/app/docs/guides/faq/page.i18n.ts"))) == 7


def test_the_pricing_page_shows_the_services_of_the_setup_and_says_codex_is_not_in_this_version():
    page = text("web/app/pricing/page.tsx")
    providers = page[page.index("const PROVIDERS: Provider[] = ["):]
    providers = providers[:providers.index("\n];")]
    assert re.findall(r'name: "(\w+)"', providers) == release_names()
    assert page.count("Codex") >= 7, "every language says Codex is not in 0.4.0"


@pytest.mark.parametrize("path", GUIDES)
def test_a_guide_offers_only_the_services_the_setup_offers(path):
    assert wrong_offers(text(path)) == []


def test_the_check_of_the_guides_sees_a_service_that_is_not_offered():
    not_offered = next(provider for provider in NAMES if provider not in OFFERED)
    name = NAMES[not_offered]
    assert wrong_offers(f"jht setup --non-interactive --provider {not_offered} --api-key-stdin")
    assert wrong_offers(f"jht providers use {not_offered}")
    assert wrong_offers(f"| **{name}** | API key | Offered |\n| Other | paused |")
    assert wrong_offers(f"- A key for {name}\n  or another one.\n- Something else is paused.")
    assert not wrong_offers(f"{name} is paused\nin this release.")


def test_the_tables_of_the_readme_and_of_providers_have_one_row_for_every_way_of_the_release():
    pays = {"api_key": "API key", "subscription": "ChatGPT subscription"}
    for path in ("README.md", "docs/about/PROVIDERS.md"):
        rows = [line for line in text(path).split("\n") if line.startswith("|") and re.search(r"\| (?:✅ offered|Offered)", line)]
        assert len(rows) == len(release_offers()), path
        for provider, harness, auth in release_offers():
            assert harness == "pi"
            assert [row for row in rows if NAMES[provider] in row and pays[auth] in row and "Pi" in row], (path, provider, auth)


def test_the_guides_and_the_changelog_say_what_the_release_offers():
    quickstart = text("docs/guides/QUICKSTART.md")
    table = quickstart[quickstart.index("| Provider   |"):]
    table = table[:table.index("\n\n")]
    for name in ("**OpenAI**", "**Claude (Anthropic)**"):
        assert "| 🟢  | %s on the Pi harness | API key, per call | ✅ Offered in 0.4.0" % name in table, name
    assert "Not in 0.4.0" in table.split("Codex")[1].split("\n")[0]
    providers = text("docs/about/PROVIDERS.md")
    assert "**0.4.0 offers three ways to power the team, all on Pi: an API key from OpenAI, an API key from Claude (Anthropic), or OpenAI with a ChatGPT subscription.**" in providers
    assert "| 🔵 Codex (OpenAI) with a ChatGPT subscription | subscription | Codex CLI | ⏳ not in 0.4.0 |" in providers
    assert "shared/runtime/release-providers.js" in providers
    assert "An API key for OpenAI or Claude (Anthropic), or a ChatGPT subscription for OpenAI" in text("docs/guides/VPS-SETUP-WIZARD.md")
    changelog = text("CHANGELOG.md")
    release = changelog[changelog.index("## [0.4.0]"):]
    assert "team runs on Pi with a Claude (Anthropic) API key, an OpenAI API key or a ChatGPT subscription" in release[:4000].replace("\n", " ")
    assert "**Tested for 0.4.0: Pi with Claude (Anthropic)** and **Pi with OpenAI**" in release[:6000]
    assert "**GLM (Z.ai) and Kimi (Moonshot) are paused**" in release[:6000]
    assert "**The ChatGPT subscription on Pi** is offered" in release[:6000]
    assert "**The Claude subscription is not part of 0.4.0.**" in release[:6000]
    assert "**Teams set up with 0.3.x on Codex keep working**" in release[:6000]
    assert "## [0.4.0] — 2026-11-25" in release
    assert "To settle before the tag" not in release
    # the sync with the website: off by default, paused and resumed without losing the pairing
    assert "### Sync with the website: off by default" in release[:6000] and "`jht cloud resume`" in release[:6000]
    readme = text("README.md")
    assert "in 0.4.0, **OpenAI or Claude (Anthropic) with an API key, or OpenAI with a ChatGPT subscription**, on the Pi harness" in readme
    assert "**Codex** (recommended)" not in readme


def test_the_protected_setup_page_starts_on_codex_and_lists_only_it():
    page = text("web/app/(protected)/setup/page.tsx")
    assert 'provider: "openai",\n    model: "",' in page
    providers = page[page.index("const PROVIDERS = ["):page.index("const MODELS")]
    assert re.findall(r'v: "(\w+)"', providers) == ["openai"]
    # the initial value is one of the options, so a confirm without touching the menu sends it
    assert re.search(r'useState<FormState>\(\{\s*provider: "openai"', page)


def test_the_faq_does_not_call_codex_the_most_complete():
    faq = text("web/app/docs/guides/faq/page.i18n.ts")
    answers = re.findall(r"\n    a6:\s*\"([^\"]+)\"", faq)
    assert len(answers) == 7
    for answer in answers:
        assert not re.search(r"most complete|più completo|más completo|plus complet|umfassendsten|legteljesebb|mais completo", answer), answer
