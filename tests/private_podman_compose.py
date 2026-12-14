"""JHT's own podman-compose, for the tests that run the wrapper on Linux with a fake one.

On Linux the wrapper uses only the podman-compose it downloads by hash. Here the two files come from this disk, with their own
hashes, and the Python one hands over to the `podman-compose` the test put in PATH: the wrapper runs as it is, downloads and checks
included, and only the four constants that say where and what are other ones.
"""

from __future__ import annotations

import hashlib
import re
import zipfile
from pathlib import Path


def served_from_disk(wrapper: str, origin: Path, provider: Path) -> str:
    """The text of the wrapper with the addresses and the hashes of the files written in ``origin``."""
    origin.mkdir(parents=True, exist_ok=True)
    compose = origin / "podman_compose.py"
    compose.write_text(f"import os, sys\nos.execv({str(provider)!r}, ['podman-compose', *sys.argv[1:]])\n", encoding="utf-8")
    wheel = origin / "dotenv.whl"
    with zipfile.ZipFile(wheel, "w") as archive:
        archive.writestr("dotenv/__init__.py", "")
    for name, path in (("COMPOSE", compose), ("DOTENV", wheel)):
        for what, value in (("URL", path.as_uri()), ("SHA256", hashlib.sha256(path.read_bytes()).hexdigest())):
            wrapper, found = re.subn(rf'^PODMAN_PRIVATE_{name}_{what}="[^"]*"$', f'PODMAN_PRIVATE_{name}_{what}="{value}"', wrapper, flags=re.M)
            assert found == 1, (name, what)
    return wrapper


def serve_installed(wrapper: Path, runtime: Path, origin: Path, provider: Path) -> None:
    """The same for a wrapper already in its place: its hash in the manifest follows."""
    wrapper.write_text(served_from_disk(wrapper.read_text(encoding="utf-8"), origin, provider), encoding="utf-8")
    manifest = runtime / ".runtime-integrity"
    digest = hashlib.sha256(wrapper.read_bytes()).hexdigest()
    text, found = re.subn(r"^jht-wrapper\.sh=.*$", f"jht-wrapper.sh={digest}", manifest.read_text(encoding="utf-8"), flags=re.M)
    assert found == 1
    manifest.write_text(text, encoding="utf-8")
