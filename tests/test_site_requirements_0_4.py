"""The site's requirements say what the 0.4 is: a Mac with Apple silicon, Podman managed by the app.

The setup guide of the desktop app (now gone: /setup-guide leads to Getting Started), its requirements card and
the «how it runs» page used to say
that Docker is required on macOS and Linux, that the app installs Podman in WSL
on Windows, and carried a measurement taken on Windows with Docker Desktop in
0.3.9. None of that is true for 0.4: the app installs and manages Podman on the
Mac, Windows is not supported and Linux is experimental. A number that was not
measured on this version is not written.

What the Mac needs before the app is read from the installer the app runs
(`install.sh --runtime podman`), not written from memory: Homebrew must already
be there (the app stops with `homebrew_missing` otherwise), and the container
machine it creates has the CPUs, memory and disk that the installer sets.
"""

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
LANGS = ["en", "it", "es", "fr", "de", "pt", "hu"]


def text(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


INSTALL = text("scripts/install.sh")
ONBOARDING = text("desktop/src-tauri/src/onboarding.rs")
RUN = text("web/app/run/page.tsx")


def test_the_run_page_asks_for_no_docker_and_says_who_prepares_the_runtime():
    assert "Docker" not in RUN
    # the desktop app is told as part of 0.3, which ran on another engine: its text names none
    assert len(re.findall(r'ctrlDesktopLabel: "[^"\n]* \(0\.3\)"', RUN)) == 7
    app = re.findall(r'ctrlDesktopBody:\s+"([^"\n]*)"', RUN)
    assert len(app) == 7 and all("0.3" in text and "0.4.0" in text and "Podman" not in text for text in app)
    # a new installation is on Linux only for now: the local mode says so, and what happens on a Mac and on Windows
    local = [req for req in re.findall(r'req: "([^"\n]*)"', RUN) if "0.4.0" in req]
    assert len(local) == 7 and all("Linux" in req and "Mac" in req and "Windows" in req and "Podman" in req for req in local)
    assert "Only requirement: Docker" not in RUN
    for lang_text in re.findall(r'req: "([^"\n]*)"', RUN):
        assert "Docker" not in lang_text
    assert "apple silicon" not in RUN.lower() and "Homebrew" not in RUN


def installer_constant(name: str) -> int:
    match = re.search(rf"^{name}=(\d+)$", INSTALL, re.MULTILINE)
    assert match, name
    return int(match.group(1))


def test_the_homebrew_requirement_is_the_one_the_app_enforces_and_the_app_runs_podman_on_the_mac():
    # the app's local install on a Mac is `install.sh --runtime podman`, with Homebrew checked before anything runs
    assert re.search(r'LOCAL_PODMAN_INSTALL_ARGS: \[&str; 6\] = \[[^\]]*"--runtime",\s*"podman"', ONBOARDING)
    assert 'return Err("homebrew_missing")' in ONBOARDING
    assert "printf 'homebrew_missing: %s\\n' \"$(ts installer.mac.homebrew_missing 'JHT installs Podman with Homebrew" in INSTALL
    assert "brew install podman" in INSTALL
    # the installer's free-space check is not run on a Mac (the disk is inside the machine): no free-space claim on the pages
    assert "case \"$OS\" in linux|wsl) ;; *) return 0 ;; esac" in INSTALL


# ---- the rest of the guide, the download page and the getting-started guide

DOWNLOAD = text("web/app/download/DownloadClient.tsx")
STARTED_I18N = text("web/app/docs/guides/getting-started/page.i18n.ts")
STARTED_PAGE = text("web/app/docs/guides/getting-started/page.tsx")
LANDING = text("web/app/components/landing/LandingI18n.tsx")


def test_the_linux_step_says_what_the_linux_installer_needs():
    # rootless Podman at the versions the installer enforces (Ubuntu 24.04 LTS keeps its own 4.9.3); podman-compose is JHT's own
    assert 'PODMAN_MIN_VERSION="5.0.0"' in INSTALL and 'PODMAN_NOBLE_MIN_VERSION="4.9.3"' in INSTALL
    assert "podman-compose-ensure" in INSTALL and "PODMAN_COMPOSE_MIN_VERSION" not in INSTALL
    assert "sudo -n" in INSTALL


def test_no_page_asks_for_docker_or_gives_the_old_unmeasured_figures():
    for name, source in {"download page": DOWNLOAD, "landing": LANDING, "started page": STARTED_PAGE}.items():
        assert "Docker" not in source, name
    # the key names carry no product name either
    assert "docker" not in STARTED_I18N.lower()
    for stale in ["4 GB minimum", "8 GB recommended", "~35 GB", "Colima", "Docker Desktop"]:
        assert stale not in DOWNLOAD, stale
    tables = re.findall(r"reqRows: \[(.*?)\n    \],\n  \}", DOWNLOAD, re.S)
    assert len(tables) == 7
    # a new installation is on Linux only for now: no figure of the Mac's machine, and what the Linux installer does
    for lang_rows in tables:
        assert "apt, dnf" in lang_rows and "root" in lang_rows and '"Podman"' in lang_rows
        assert "Homebrew" not in lang_rows and "GiB" not in lang_rows
    assert "Homebrew" not in DOWNLOAD and "macOS" not in DOWNLOAD
    assert "detect_pkg_mgr" in INSTALL and "check_free_disk" in INSTALL and "podman_rootful_refused" in INSTALL
    assert not (ROOT / "web/public/setup-guide/S02-docker-missing-linux.png").exists()


def test_the_site_says_where_the_installers_stop_in_every_language():
    # install.sh and install.ps1 stop on a Mac and on Windows (tests/test_installer_linux_only.py): the pages say it before the command is run
    assert "refuse_unsupported_platform" in INSTALL
    landing = LANDING + "".join(text(f"web/app/components/landing/i18n/{lang}.ts") for lang in ["pt", "fr", "es", "de"])
    notes = re.findall(r'"([^"\n]*Job Hunter Team[^"\n]*)"', landing)
    notes = [note for note in notes if "0.4.0" in note and "Linux" in note and "Windows" in note and "Mac" in note]
    assert len(notes) == 7, notes
    for note in notes:
        assert note in STARTED_I18N, note


def test_the_getting_started_guide_names_the_0_4_systems_in_every_language():
    assert "<strong>Linux</strong>" in STARTED_PAGE and "Homebrew" not in STARTED_PAGE + STARTED_I18N
    blocks = re.findall(r"requirementB:\s*\n?\s*\"((?:[^\"\\\n]|\\.)*)\"", STARTED_I18N)
    assert len(blocks) == 7
    for body in blocks:
        assert "Windows" in body and "Mac" in body and "Job Hunter Team" in body
        assert "WSL" not in body and "Docker" not in body


# ── What is not in 0.4.0 is written "not in this version", and the Mac pages match the app ──

FUTURE_PROMISES = re.compile(
    r"coming soon|\bin arrivo\b|Presto disponibile|Arriverà presto|próximamente|Llegará pronto|bientôt|"
    r"demnächst|Er kommt bald|em breve|Chega em breve|Hamarosan érkezik|hamarosan érkező|hamarosan az asztali|"
    r"\"Hamarosan\"|is on its way|ist unterwegs|está en camino|úton van|está a caminho|upcoming desktop|future version|prossima versione|"
    r"A Windows nem része a 0\.4\.0-nak: ebben a kiadásban még nincs",
    re.IGNORECASE,
)
PAGES_WITHOUT_PROMISES = [
    "web/app/download/DownloadClient.tsx",
    "web/lib/download-funnel.ts",
    "web/app/components/landing/LandingI18n.tsx",
    "web/app/components/landing/i18n/pt.ts",
    "web/app/components/landing/i18n/fr.ts",
    "web/app/components/landing/i18n/es.ts",
    "web/app/components/landing/i18n/de.ts",
    "web/app/docs/guides/getting-started/page.i18n.ts",
    "web/app/docs/guides/getting-started/page.tsx",
    "web/app/docs/guides/team-gmail/page.i18n.tsx",
    "web/app/docs/guides/email-forwarding/page.i18n.tsx",
    "web/app/docs/guides/faq/page.i18n.ts",
    "web/app/docs/guides/beta/page.i18n.ts",
    "web/app/docs/guides/cli/page.tsx",
    "web/app/docs/guides/dashboard-and-results/page.tsx",
    "web/app/(protected)/settings/page.i18n.ts",
    "web/app/(protected)/settings/page.tsx",
    "README.md",
    "docs/guides/CHOOSE-WHERE-TO-RUN.md",
    "docs/guides/QUICKSTART.md",
    "docs/guides/TUTORIALS.md",
    "docs/guides/TUTORIALS-LOCALIZATIONS.md",
]


@pytest.mark.parametrize("path", PAGES_WITHOUT_PROMISES)
def test_no_page_promises_a_feature_that_is_not_in_this_version(path):
    # A feature that is not in 0.4.0 is "not in this version": no date, no promise.
    # (Windows and the sign-in with ChatGPT are in progress, and may say so.)
    found = [m.group(0) for m in FUTURE_PROMISES.finditer(text(path))]
    assert not found, f"{path}: {found}"


@pytest.mark.parametrize("lang", ["pt", "fr", "es", "de"])
def test_the_windows_card_says_not_in_this_version_in_the_split_dictionaries(lang):
    source = text(f"web/app/components/landing/i18n/{lang}.ts")
    assert re.search(r'dl_windows_not_in_version: "[^"]+"', source)
    assert "dl_windows_coming_soon" not in source


def test_the_windows_card_says_not_in_this_version_in_it_en_hu():
    block = re.search(r"dl_windows_not_in_version: \{\n((?:    [a-z]{2}: .*\n){3})", LANDING)
    assert block, "it, en and hu"
    assert 'en: "Not in this version"' in block.group(1) and "dl_windows_coming_soon" not in LANDING
    # the page itself has no Windows card any more (no app in 0.4.0): it says the CLI preview
    assert 't("dl_windows_cli_preview")' in DOWNLOAD and "data-windows-cli-preview" in DOWNLOAD


@pytest.mark.parametrize("lang", LANGS)
def test_the_getting_started_desktop_path_says_the_app_is_not_in_0_4_0_with_a_link_to_the_download(lang):
    start = re.search(rf"\n  {lang}: \{{", STARTED_I18N)
    block = STARTED_I18N[start.end():STARTED_I18N.find("\n  },\n", start.end())]
    title = re.search(r'path2Title: "([^"]*)"', block).group(1)
    # the desktop app is not in 0.4.0: the path says so and sends to the CLI
    assert "0.4.0" in title and "Apple silicon" not in title
    body = re.search(r'path2A:\s*"([^"]*)"', block).group(1) + re.search(r'path2B:\s*"([^"]*)"', block).group(1)
    assert "Podman" in body and "Windows" in body and "Mac" in body and "Linux" in body
    assert "path2Soon" not in block and "path3WinIntro" not in block
    assert 'href="/download"' in STARTED_PAGE


def test_the_getting_started_one_liner_has_no_windows_block_and_names_podman():
    assert "install.ps1" not in STARTED_PAGE and "iwr " not in STARTED_PAGE
    assert "path3WinIntro" not in STARTED_PAGE and "path3WinIntro" not in STARTED_I18N
    assert "install.sh | bash -s -- --runtime podman" in STARTED_PAGE
    for mac in re.findall(r'path3Mac: "([^"]*)"', STARTED_I18N):
        assert "WSL" not in mac and "Linux" in mac


@pytest.mark.parametrize("path", [
    "web/app/download/DownloadClient.tsx", "README.md",
    "docs/guides/CLI-INSTALL.md", "docs/guides/QUICKSTART.md", "web/app/docs/guides/getting-started/page.tsx",
])
def test_the_mac_install_command_names_podman_so_it_does_not_land_on_colima(path):
    # Podman is the only engine since 0.4 (no flag is Podman too); the pages name it, as the app does
    source = text(path)
    commands = re.findall(r"install\.sh \| bash[^\n`\"]*", source)
    assert commands, path
    assert all("-s -- --runtime podman" in c for c in commands), (path, commands)
    assert '--runtime) \n' not in INSTALL and "--runtime" in INSTALL and '""|auto|podman) RUNTIME_CHOICE="podman" ;;' in INSTALL


@pytest.mark.parametrize("path", [
    "web/app/privacy/page.tsx", "web/app/docs/guides/run-on-a-vps/page.tsx", "web/app/docs/guides/cli/page.tsx", "README.md",
])
def test_no_page_of_the_site_or_the_readme_says_the_team_runs_in_docker(path):
    for line in text(path).splitlines():
        # the README says only that there is no Docker Desktop to install
        assert "Docker" not in line or "no Docker Desktop to install" in line, (path, line)


def test_the_choose_where_guide_names_docker_only_for_an_old_installation_or_to_say_it_is_not_needed():
    for line in text("docs/guides/CHOOSE-WHERE-TO-RUN.md").splitlines():
        if "Docker" in line:
            assert "Docker Desktop is not needed" in line or "earlier installation" in line, line
    assert "WSL" not in text("docs/guides/CHOOSE-WHERE-TO-RUN.md")


# ── The install guides in docs/guides say what 0.4 is: Podman, no Windows, the installer's figures ──

INSTALL_DOCS = ["docs/guides/QUICKSTART.md", "docs/guides/TUTORIALS.md", "docs/guides/CLI-INSTALL.md"]


@pytest.mark.parametrize("path", INSTALL_DOCS + ["docs/guides/TUTORIALS-LOCALIZATIONS.md"])
def test_no_install_guide_says_windows_runs_the_team_in_podman_inside_wsl_in_0_4(path):
    body = text(path)
    assert not re.search(r"Windows 0\.4|Windows 0\.4", body), path
    assert not re.search(r"Podman\s+(inside|dentro|dans|in|dentro de|dentro do)\s+(de\s+|do\s+)?WSL", body, re.IGNORECASE), path
    assert "WSL-en belül" not in body and "WSL-en belül futó Podman" not in body


@pytest.mark.parametrize("path", INSTALL_DOCS)
def test_the_install_guides_carry_the_figures_of_the_installer(path):
    body = " ".join(text(path).split())
    memory = f"{installer_constant('PODMAN_MACHINE_MEMORY_MIB') // 1024} GiB"
    disk = f"{installer_constant('PODMAN_MACHINE_DISK_GIB')} GiB"
    assert memory in body and disk in body and "16 GB" in body, path
    assert f"{installer_constant('PODMAN_MACHINE_CPUS')} CPUs" in body, path
    assert "macOS 15" in body and "Homebrew" in body, path
    assert "8 GB" not in body, path


def test_the_translated_tutorial_carries_the_same_figures_in_six_languages():
    body = " ".join(text("docs/guides/TUTORIALS-LOCALIZATIONS.md").split())
    assert body.count("4 GiB") >= 6 and body.count("30 GiB") >= 6
    assert len(re.findall(r"16 G[BoB]", body)) >= 6 and body.count("macOS 15") >= 6


@pytest.mark.parametrize("path", INSTALL_DOCS + ["docs/guides/TUTORIALS-LOCALIZATIONS.md"])
def test_the_install_guides_do_not_send_the_app_to_docker(path):
    body = text(path)
    assert not re.search(r"(app|aplicaci[oó]n|application|App|aplica[cç][aã]o|alkalmaz[aá]s)\s+(uses|usa|utilise|verwendet|Dockert)\s+(el\s+|o\s+)?Docker", body), path
    assert "Docker Engine and its Compose plugin" not in body and "Installs the **Docker runtime**" not in body
    assert "Docker Desktop is not needed" not in body


def test_the_quickstart_commands_name_podman_and_the_guides_do_not_call_it_a_preview():
    quick = text("docs/guides/QUICKSTART.md")
    for line in re.findall(r"^bash install\.sh[^\n]*$", quick, re.M):
        assert "--runtime podman" in line, line
    for path in INSTALL_DOCS:
        assert not re.search(r"podman[^\n]{0,80}preview|preview[^\n]{0,80}podman|Podman preparation preview", text(path), re.IGNORECASE), path


def test_no_page_of_the_site_names_docker_as_what_the_team_needs_or_runs_in():
    # run, download, privacy, the landing and the docs guides say nothing of Docker
    folders = ["web/app/run", "web/app/download", "web/app/privacy", "web/app/components/landing", "web/app/docs"]
    for folder in folders:
        for path in sorted((ROOT / folder).rglob("*")):
            if path.suffix in {".ts", ".tsx"} and ".test." not in path.name:
                assert "Docker" not in path.read_text(encoding="utf-8"), path.relative_to(ROOT)
    for lang in ["pt", "fr", "es", "de"]:
        assert "Docker" not in text(f"web/app/components/landing/i18n/{lang}.ts"), lang


def test_the_setup_guide_of_the_desktop_app_is_gone_and_its_address_leads_to_the_cli_guide():
    # 0.4.0 is installed and set up from the terminal: the guide of the desktop app (Codex, the subscription, «never asks
    # for an API key») is not on the site any more; its address and /tutorials lead to Getting Started for good
    target = 'permanentRedirect("/docs/guides/getting-started")'
    assert [p.name for p in (ROOT / "web/app/setup-guide").iterdir()] == ["page.tsx"]
    assert target in text("web/app/setup-guide/page.tsx") and target in text("web/app/tutorials/page.tsx")
    # no page of the site links the old address, and the sitemap does not list it
    for path in sorted((ROOT / "web/app").rglob("*")):
        if path.suffix in {".ts", ".tsx"} and path.parent.name != "setup-guide":
            assert "/setup-guide" not in path.read_text(encoding="utf-8"), path.relative_to(ROOT)
    assert "/docs/guides/getting-started" in text("web/app/components/landing/LandingCTA.tsx")
    assert DOWNLOAD.count("https://jobhunterteam.ai/docs/guides/getting-started") == 7
