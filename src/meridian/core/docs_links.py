"""Canonical documentation slugs and localized URL builder for getmeridian.org.

Every operator-facing link emitted by the CLI, setup wizard, or tests flows through
``docs_url`` so ``tests/test_docs_links.py`` can verify that every referenced slug
exists in all four locales (en, ru, fa, zh) and matches ``website/src/lib/docs-sidebar.mjs``.
"""

from __future__ import annotations

from typing import Literal

DOCS_SITE = "https://getmeridian.org"
DOCS_LOCALES = ("en", "ru", "fa", "zh")

DocsSlug = Literal[
    "getting-started",
    "installation",
    "wsl",
    "hosting",
    "deploy",
    "domain-mode",
    "telegram-proxy",
    "relay",
    "split-routing",
    "connecting",
    "routers",
    "client-management",
    "privacy",
    "how-blocking-works",
    "recovery",
    "troubleshooting",
    "architecture",
    "cli-reference",
    "agents",
    "security",
    "contributing",
]


def docs_url(slug: DocsSlug, *, lang: str = "en", anchor: str = "") -> str:
    """Return a localized ``https://getmeridian.org/<locale>/<slug>/`` documentation URL."""
    code = lang.strip().lower()
    locale = code if code in DOCS_LOCALES else "en"
    fragment = f"#{anchor.lstrip('#')}" if anchor else ""
    return f"{DOCS_SITE}/{locale}/{slug}/{fragment}"
