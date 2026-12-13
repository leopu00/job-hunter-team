"""Is this address on LinkedIn? One small module, so the gate and the flow ask the same question. JHT never applies there."""
from __future__ import annotations

import urllib.parse
from typing import Any

# lnkd.in is LinkedIn's link shortener. Twin of `isLinkedInAddress` (web/lib/apply-request-rule.ts) and of the runtime's closer.ts.
LINKEDIN_HOSTS = ("linkedin.com", "lnkd.in")


def is_linkedin_address(url: Any) -> bool:
    """Any address on LinkedIn (a country page, a list, a short link), with or without its scheme."""
    raw = str(url or "").strip()
    try:
        host = urllib.parse.urlsplit(raw if "://" in raw else f"//{raw}").hostname or ""
    except ValueError:
        return False
    host = host.casefold().rstrip(".")
    return any(host == known or host.endswith("." + known) for known in LINKEDIN_HOSTS)
