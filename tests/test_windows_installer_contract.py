"""The 0.4.0 download page starts from the CLI and links no app: the desktop app is not in 0.4.0.

The Tauri NSIS installer is not built or attached by the release (D13) and the funnel has no slug for it. The page has
no platform cards any more: it gives the one-liner and the assistant prompt, and says as the README does that
0.4.0 installs from scratch on Linux only. When the app comes back, this file is what has to change first.
"""

from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DOWNLOAD_CLIENT = ROOT / "web" / "app" / "download" / "DownloadClient.tsx"
DOWNLOAD_FUNNEL = ROOT / "web" / "lib" / "download-funnel.ts"


def test_download_page_links_no_windows_installer() -> None:
    client = DOWNLOAD_CLIENT.read_text(encoding="utf-8")
    funnel = DOWNLOAD_FUNNEL.read_text(encoding="utf-8")

    assert "win-setup" not in client and "win-setup" not in funnel
    assert "win-portable" not in funnel
    assert "windows-x64-setup" not in funnel and ".exe" not in funnel
    # no app in 0.4.0: no card, no slug, no link to a file; the page opens on the CLI
    assert "DOWNLOAD_SLUG" not in client and "downloadHref" not in client and "PLATFORMS" not in client
    assert 'id: "desktop"' not in client and 'useState<InstallMode>("terminal")' in client
    # what is said of Windows sits next to the command, as in the README
    assert "data-windows-cli-preview" in client and 't("dl_windows_cli_preview")' in client
    assert '{ id: "linux"' not in client and "data-linux" not in client and "dl_linux" not in client
    assert "linux" not in funnel.split("DOWNLOAD_TARGETS", 1)[1].split("} as const", 1)[0].lower()


LINUX_ONLY = "0.4.0 installs from scratch on Linux only"
OLD_SENTENCE = "Windows is a preview in 0.4.0"


def test_every_install_instruction_says_that_0_4_0_installs_from_scratch_on_linux_only() -> None:
    # the installers stop on a Mac and on Windows, so no page may still offer Windows as a preview to install
    guides = ROOT / "docs" / "guides"
    for name in ("QUICKSTART.md", "CLI-INSTALL.md", "AI-AGENT-INTEGRATION.md"):
        text = (guides / name).read_text(encoding="utf-8")
        assert LINUX_ONLY in text and OLD_SENTENCE not in text, name
    assert "wsl_not_ready" not in (guides / "CLI-INSTALL.md").read_text(encoding="utf-8")
    # the website's getting-started page has no Windows block either
    started = ROOT / "web" / "app" / "docs" / "guides" / "getting-started"
    page = (started / "page.i18n.ts").read_text(encoding="utf-8")
    assert LINUX_ONLY in page and OLD_SENTENCE not in page and "path3WinIntro" not in page
    assert "install.ps1" not in (started / "page.tsx").read_text(encoding="utf-8")
