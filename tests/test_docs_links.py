"""Drift-guard tests keeping CLI, console UI, PWA, and website documentation links in sync."""

from __future__ import annotations

import ast
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import get_args

from meridian.core.docs_links import DOCS_LOCALES, DOCS_SITE, DocsSlug, docs_url

ROOT = Path(__file__).resolve().parents[1]
SRC_ROOT = ROOT / "src" / "meridian"
DOCS_DIR = ROOT / "website" / "src" / "content" / "docs"
SIDEBAR_FILE = ROOT / "website" / "src" / "lib" / "docs-sidebar.mjs"
AI_DOCS_FILE = ROOT / "website" / "scripts" / "ai-docs.mjs"

_DIRECT_URL_RE = re.compile(r"https://getmeridian\.org/(?P<path>[^\s\"'`<>)\]]+)")
_EXCLUDED_URL_PATH_RE = re.compile(r"^(?:docs/?|install\.sh|agents\.md|llms[^/]*\.txt|ai(?:/.*)?)$")
_LOCALIZED_DOC_PATH_RE = re.compile(
    r"^(?:en|ru|fa|zh|\{lang\})/(?P<slug>[^/#?\s]+?)(?:/(?:#(?P<anchor1>[^/?#\s]+))?|#(?P<anchor2>[^/?#\s]+))?$"
)
_JS_STRING_RE = re.compile(r"""'((?:\\.|[^'\\])*)'|"((?:\\.|[^"\\])*)""" + '"')
_JS_DOCS_CALL_RE = re.compile(r"\bM\.(docsLink|docsUrl)\s*\(")
_HEADING_RE = re.compile(r"^ {0,3}(#{1,6})[ \t]+(.+?)(?:[ \t]+#+[ \t]*)?$")
_CUSTOM_ID_RE = re.compile(r"[ \t]+\{#([A-Za-z0-9_-]+)\}[ \t]*$")
_FENCE_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})")

_REGEX_PRECEDING_CHARS = frozenset("(=:,[!&|?{};\n+-*%^~<>")
_REGEX_PRECEDING_KEYWORDS = frozenset({"return", "case", "throw", "typeof", "void", "delete", "in", "of", "else"})


@dataclass(frozen=True)
class DocsRef:
    slug: str
    anchor: str | None
    source: str


def _strip_js_comments(source: str) -> str:
    """Remove JS // and /* */ comments while preserving string literals, regex literals, and line numbers."""
    out: list[str] = []
    i = 0
    n = len(source)
    last_non_ws = "\n"
    last_word = ""

    while i < n:
        ch = source[i]

        # String or template literal
        if ch in ("'", '"', "`"):
            quote = ch
            out.append(ch)
            i += 1
            while i < n:
                c = source[i]
                out.append(c)
                i += 1
                if c == "\\" and i < n:
                    out.append(source[i])
                    i += 1
                elif c == quote:
                    break
            last_non_ws = quote
            last_word = ""
            continue

        # Single-line comment
        if ch == "/" and i + 1 < n and source[i + 1] == "/":
            i += 2
            while i < n and source[i] != "\n":
                i += 1
            continue

        # Block comment (preserve newlines for accurate line numbers)
        if ch == "/" and i + 1 < n and source[i + 1] == "*":
            i += 2
            while i + 1 < n and not (source[i] == "*" and source[i + 1] == "/"):
                if source[i] == "\n":
                    out.append("\n")
                i += 1
            i = min(i + 2, n)
            continue

        # Regex literal (avoid misinterpreting quotes or slashes inside /.../ patterns)
        if ch == "/" and (last_non_ws in _REGEX_PRECEDING_CHARS or last_word in _REGEX_PRECEDING_KEYWORDS):
            out.append(ch)
            i += 1
            in_class = False
            while i < n and source[i] != "\n":
                c = source[i]
                out.append(c)
                i += 1
                if c == "\\" and i < n:
                    out.append(source[i])
                    i += 1
                elif c == "[":
                    in_class = True
                elif c == "]":
                    in_class = False
                elif c == "/" and not in_class:
                    break
            last_non_ws = "/"
            last_word = ""
            continue

        out.append(ch)
        if ch.isalnum() or ch in ("_", "$"):
            last_word = (last_word + ch) if (last_non_ws.isalnum() or last_non_ws in ("_", "$")) else ch
            last_non_ws = ch
        elif not ch.isspace():
            last_non_ws = ch
            last_word = ""
        elif ch == "\n":
            last_non_ws = "\n"
            last_word = ""
        i += 1

    return "".join(out)


def _balanced_slice(text: str, open_index: int, open_ch: str, close_ch: str) -> tuple[str, int]:
    """Return the substring inside balanced delimiters starting at open_index and the closing index."""
    assert text[open_index] == open_ch
    depth = 0
    i = open_index
    n = len(text)
    while i < n:
        ch = text[i]
        if ch in ("'", '"', "`"):
            quote = ch
            i += 1
            while i < n:
                if text[i] == "\\" and i + 1 < n:
                    i += 2
                    continue
                if text[i] == quote:
                    i += 1
                    break
                i += 1
            continue
        if ch == open_ch:
            depth += 1
        elif ch == close_ch:
            depth -= 1
            if depth == 0:
                return text[open_index + 1 : i], i
        i += 1
    raise ValueError(f"Unbalanced {open_ch}...{close_ch} starting at index {open_index}")


def _split_top_level_args(arg_text: str) -> list[str]:
    """Split a JS call argument string on top-level commas."""
    args: list[str] = []
    start = 0
    depth = 0
    i = 0
    n = len(arg_text)
    while i < n:
        ch = arg_text[i]
        if ch in ("'", '"', "`"):
            quote = ch
            i += 1
            while i < n:
                if arg_text[i] == "\\" and i + 1 < n:
                    i += 2
                    continue
                if arg_text[i] == quote:
                    i += 1
                    break
                i += 1
            continue
        if ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
        elif ch == "," and depth == 0:
            args.append(arg_text[start:i].strip())
            start = i + 1
        i += 1
    tail = arg_text[start:].strip()
    if tail:
        args.append(tail)
    return args


def _js_string_literals(expr: str) -> list[str]:
    """Extract all single- or double-quoted string literals from a JS expression."""
    return [m.group(1) if m.group(1) is not None else m.group(2) for m in _JS_STRING_RE.finditer(expr)]


def _parse_docs_slugs() -> list[str]:
    """Parse DOCS_SLUGS from website/src/lib/docs-sidebar.mjs."""
    cleaned = _strip_js_comments(SIDEBAR_FILE.read_text(encoding="utf-8"))
    match = re.search(r"export\s+const\s+DOCS_SIDEBAR\s*=\s*\[", cleaned)
    assert match is not None, f"Could not find DOCS_SIDEBAR in {SIDEBAR_FILE}"
    sidebar_body, _ = _balanced_slice(cleaned, match.end() - 1, "[", "]")

    slugs: list[str] = []
    for items_match in re.finditer(r"\bitems\s*:\s*\[", sidebar_body):
        items_body, _ = _balanced_slice(sidebar_body, items_match.end() - 1, "[", "]")
        slugs.extend(_js_string_literals(items_body))
    assert slugs, f"Parsed zero slugs from {SIDEBAR_FILE}"
    return slugs


def _parse_ai_reference_pages() -> list[str]:
    """Parse AI_REFERENCE_PAGES from website/scripts/ai-docs.mjs."""
    cleaned = _strip_js_comments(AI_DOCS_FILE.read_text(encoding="utf-8"))
    match = re.search(r"export\s+const\s+AI_REFERENCE_PAGES\s*=\s*\[", cleaned)
    assert match is not None, f"Could not find AI_REFERENCE_PAGES in {AI_DOCS_FILE}"
    body, _ = _balanced_slice(cleaned, match.end() - 1, "[", "]")
    pages = _js_string_literals(body)
    assert pages, f"Parsed zero AI_REFERENCE_PAGES from {AI_DOCS_FILE}"
    return pages


def _strip_inline_markdown(text: str) -> str:
    """Strip Markdown inline formatting from a heading before GitHub/Starlight slugging."""
    text = re.sub(r"!\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"`+([^`]*)`+", r"\1", text)
    text = re.sub(r"<[^>]+>", "", text)
    text = re.sub(r"\*\*(.+?)\*\*|~~(.+?)~~", lambda m: m.group(1) or m.group(2) or "", text)
    text = re.sub(r"(?<!\\)\*([^*]+)\*", r"\1", text)
    text = re.sub(r"\\([\\`*_{}\[\]()#+\-.!])", r"\1", text)
    return text.strip()


def _github_slug(heading_text: str) -> str:
    """Compute github-slugger v2 (used by Astro/Starlight rehype-heading-ids) slug for a heading."""
    cleaned = _strip_inline_markdown(heading_text).lower()
    kept = "".join(
        ch
        for ch in cleaned
        if ch in (" ", "-") or unicodedata.category(ch)[0] in ("L", "M", "N") or unicodedata.category(ch) == "Pc"
    )
    return kept.replace(" ", "-")


def _markdown_heading_slugs(markdown: str) -> set[str]:
    """Return every GitHub/Starlight heading anchor slug in a Markdown document."""
    lines = markdown.splitlines()
    idx = 0
    if lines and lines[0].strip() == "---":
        idx = 1
        while idx < len(lines) and lines[idx].strip() != "---":
            idx += 1
        idx += 1

    slugs: set[str] = set()
    counts: dict[str, int] = {}
    fence_char: str | None = None
    fence_len = 0

    for line in lines[idx:]:
        fence_match = _FENCE_RE.match(line)
        if fence_match:
            marker = fence_match.group(1)
            if fence_char is None:
                fence_char = marker[0]
                fence_len = len(marker)
                continue
            if marker[0] == fence_char and len(marker) >= fence_len and line[fence_match.end() :].strip() == "":
                fence_char = None
                fence_len = 0
                continue
        if fence_char is not None:
            continue

        heading_match = _HEADING_RE.match(line)
        if not heading_match:
            continue

        raw_heading = heading_match.group(2).strip()
        custom_id = _CUSTOM_ID_RE.search(raw_heading)
        if custom_id:
            base = custom_id.group(1)
        else:
            base = _github_slug(raw_heading)
        if not base:
            continue

        if base not in counts:
            counts[base] = 0
            slugs.add(base)
        else:
            counts[base] += 1
            candidate = f"{base}-{counts[base]}"
            while candidate in slugs:
                counts[base] += 1
                candidate = f"{base}-{counts[base]}"
            slugs.add(candidate)

    return slugs


def _ast_string_literals(node: ast.AST | None) -> list[str]:
    """Extract string literals from a constant or ternary/conditional Python AST expression."""
    if node is None:
        return []
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return [node.value]
    if isinstance(node, ast.IfExp):
        return _ast_string_literals(node.body) + _ast_string_literals(node.orelse)
    return []


def _annotation_mentions_docs_slug(node: ast.AST) -> bool:
    return any(isinstance(sub, ast.Name) and sub.id == "DocsSlug" for sub in ast.walk(node))


def _extract_direct_url_refs(text: str, rel_path: str) -> list[DocsRef]:
    """Extract localized https://getmeridian.org/<locale>/<slug>/[#anchor] references from text."""
    refs: list[DocsRef] = []
    for match in _DIRECT_URL_RE.finditer(text):
        path = match.group("path")
        if _EXCLUDED_URL_PATH_RE.match(path):
            continue
        loc_match = _LOCALIZED_DOC_PATH_RE.match(path)
        if not loc_match:
            continue
        slug = loc_match.group("slug")
        anchor = loc_match.group("anchor1") or loc_match.group("anchor2")
        lineno = text.count("\n", 0, match.start()) + 1
        refs.append(DocsRef(slug=slug, anchor=anchor.lstrip("#") if anchor else None, source=f"{rel_path}:{lineno}"))
    return refs


def _pair_slugs_and_anchors(slugs: list[str], anchors: list[str], source: str) -> list[DocsRef]:
    if not anchors:
        return [DocsRef(slug=slug, anchor=None, source=source) for slug in slugs]
    if len(slugs) == len(anchors):
        return [DocsRef(slug=s, anchor=a.lstrip("#") or None, source=source) for s, a in zip(slugs, anchors)]
    return [DocsRef(slug=s, anchor=a.lstrip("#") or None, source=source) for s in slugs for a in anchors]


def _extract_python_docs_refs(source: str, rel_path: str) -> list[DocsRef]:
    """Extract docs_url(...), DocsSlug-typed mappings, and direct URL references from Python source."""
    refs = _extract_direct_url_refs(source, rel_path)
    tree = ast.parse(source, filename=rel_path)

    has_docs_slug_annotation = False
    for node in ast.walk(tree):
        if isinstance(node, ast.AnnAssign) and _annotation_mentions_docs_slug(node.annotation) and node.value:
            has_docs_slug_annotation = True
            values: list[ast.AST] = []
            if isinstance(node.value, ast.Dict):
                values.extend(v for v in node.value.values if v is not None)
            elif isinstance(node.value, (ast.List, ast.Tuple, ast.Set)):
                values.extend(node.value.elts)
            else:
                values.append(node.value)
            for item in values:
                for slug in _ast_string_literals(item):
                    refs.append(DocsRef(slug=slug, anchor=None, source=f"{rel_path}:{item.lineno}"))

    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        func_name: str | None = None
        if isinstance(node.func, ast.Name):
            func_name = node.func.id
        elif isinstance(node.func, ast.Attribute):
            func_name = node.func.attr

        if func_name == "docs_url":
            slug_node = (
                node.args[0] if node.args else next((kw.value for kw in node.keywords if kw.arg == "slug"), None)
            )
            anchor_node = next((kw.value for kw in node.keywords if kw.arg == "anchor"), None)
            slugs = _ast_string_literals(slug_node)
            anchors = _ast_string_literals(anchor_node)
            if slugs:
                refs.extend(_pair_slugs_and_anchors(slugs, anchors, f"{rel_path}:{node.lineno}"))
            elif not has_docs_slug_annotation:
                raise AssertionError(
                    f"{rel_path}:{node.lineno}: dynamic docs_url() slug without a DocsSlug-typed mapping in module"
                )
        elif func_name == "telegram_proxy_docs_url":
            anchor_node = next((kw.value for kw in node.keywords if kw.arg == "anchor"), None)
            anchors = _ast_string_literals(anchor_node)
            refs.extend(_pair_slugs_and_anchors(["telegram-proxy"], anchors, f"{rel_path}:{node.lineno}"))

    return refs


def _extract_js_docs_refs(source: str, rel_path: str) -> list[DocsRef]:
    """Extract M.docsLink(...), M.docsUrl(...), and direct URL references from JS source."""
    cleaned = _strip_js_comments(source)
    refs = _extract_direct_url_refs(cleaned, rel_path)

    for match in _JS_DOCS_CALL_RE.finditer(cleaned):
        method = match.group(1)
        arg_text, _ = _balanced_slice(cleaned, match.end() - 1, "(", ")")
        args = _split_top_level_args(arg_text)
        lineno = cleaned.count("\n", 0, match.start()) + 1
        loc = f"{rel_path}:{lineno}"

        if not args:
            raise AssertionError(f"{loc}: M.{method}() called with no arguments")

        # Internal pass-through helper inside M.docsLink definition in components.js.
        if rel_path.endswith("control/ui/components.js") and method == "docsUrl" and args[0] == "slug":
            continue

        slugs = _js_string_literals(args[0])
        if not slugs:
            raise AssertionError(
                f"{loc}: M.{method}({args[0]}) must pass string literal slug(s) so drift guard can verify them"
            )

        anchor_index = 2 if method == "docsLink" else 1
        anchors = _js_string_literals(args[anchor_index]) if len(args) > anchor_index else []
        refs.extend(_pair_slugs_and_anchors(slugs, anchors, loc))

    return refs


def _collect_all_code_docs_refs() -> tuple[list[DocsRef], list[DocsRef]]:
    py_refs: list[DocsRef] = []
    for path in sorted(SRC_ROOT.rglob("*.py")):
        rel = str(path.relative_to(ROOT))
        py_refs.extend(_extract_python_docs_refs(path.read_text(encoding="utf-8"), rel))

    js_refs: list[DocsRef] = []
    js_files = sorted((SRC_ROOT / "control" / "ui").glob("*.js")) + sorted(
        (SRC_ROOT / "templates" / "pwa").glob("*.js")
    )
    for path in js_files:
        rel = str(path.relative_to(ROOT))
        js_refs.extend(_extract_js_docs_refs(path.read_text(encoding="utf-8"), rel))

    return py_refs, js_refs


# --- Drift-guard tests -------------------------------------------------------


def test_docs_slug_matches_website_sidebar() -> None:
    assert DOCS_LOCALES == ("en", "ru", "fa", "zh")
    sidebar_slugs = _parse_docs_slugs()
    assert len(sidebar_slugs) == len(set(sidebar_slugs)), "Duplicate slug in docs-sidebar.mjs"

    python_slugs = get_args(DocsSlug)
    assert len(python_slugs) == len(set(python_slugs)), "Duplicate slug in DocsSlug"
    assert set(python_slugs) == set(sidebar_slugs), (
        f"DocsSlug drifted from docs-sidebar.mjs: "
        f"only in DocsSlug={sorted(set(python_slugs) - set(sidebar_slugs))}, "
        f"only in sidebar={sorted(set(sidebar_slugs) - set(python_slugs))}"
    )


def test_every_docs_slug_exists_in_all_locales() -> None:
    sidebar_slugs = _parse_docs_slugs()
    missing = [
        f"{locale}/{slug}.md"
        for slug in sidebar_slugs
        for locale in DOCS_LOCALES
        if not (DOCS_DIR / locale / f"{slug}.md").is_file()
    ]
    assert not missing, f"Missing localized docs files under website/src/content/docs/: {missing}"


def test_code_docs_references_are_valid() -> None:
    sidebar_slugs = set(_parse_docs_slugs())
    py_refs, js_refs = _collect_all_code_docs_refs()

    assert py_refs, "Expected at least one Python docs reference in src/meridian/"
    assert js_refs, "Expected at least one JS docs reference in src/meridian/{control/ui,templates/pwa}/"

    heading_cache: dict[str, set[str]] = {}
    errors: list[str] = []

    for ref in py_refs + js_refs:
        if ref.slug not in sidebar_slugs:
            errors.append(f"{ref.source}: unknown docs slug {ref.slug!r} (not in DOCS_SLUGS)")
            continue
        for locale in DOCS_LOCALES:
            doc_path = DOCS_DIR / locale / f"{ref.slug}.md"
            if not doc_path.is_file():
                errors.append(f"{ref.source}: missing localized doc {doc_path.relative_to(ROOT)}")
        if ref.anchor:
            en_path = DOCS_DIR / "en" / f"{ref.slug}.md"
            if en_path.is_file():
                headings = heading_cache.setdefault(
                    ref.slug, _markdown_heading_slugs(en_path.read_text(encoding="utf-8"))
                )
                if ref.anchor not in headings:
                    errors.append(
                        f"{ref.source}: unknown anchor #{ref.anchor} in {en_path.relative_to(ROOT)} "
                        f"(available: {sorted(headings)})"
                    )

    assert not errors, "Broken documentation references:\n" + "\n".join(f"  - {e}" for e in errors)


def test_ai_reference_pages_are_valid_docs_slugs() -> None:
    sidebar_slugs = set(_parse_docs_slugs())
    ai_pages = _parse_ai_reference_pages()
    assert len(ai_pages) == len(set(ai_pages)), "Duplicate slug in AI_REFERENCE_PAGES"

    invalid = [slug for slug in ai_pages if slug not in sidebar_slugs]
    assert not invalid, f"AI_REFERENCE_PAGES contains slugs missing from DOCS_SLUGS: {invalid}"

    missing_en = [slug for slug in ai_pages if not (DOCS_DIR / "en" / f"{slug}.md").is_file()]
    assert not missing_en, f"AI_REFERENCE_PAGES missing English Markdown files: {missing_en}"


# --- Scanner & slugger self-tests --------------------------------------------


def test_markdown_heading_slugger_matches_starlight_rules() -> None:
    sample = """---
title: Example
---

## Choosing a hostname
### Quick test without a domain (`--auto`)
### VLESS + Reality
#### Censor's view: `meridian test --probe`
## Upgrading from 3.x
## Duplicate
### Duplicate

```bash
# not-a-heading
## still-not-a-heading
```

## Explicit Anchor {#custom-anchor}
"""
    slugs = _markdown_heading_slugs(sample)
    assert slugs == {
        "choosing-a-hostname",
        "quick-test-without-a-domain---auto",
        "vless--reality",
        "censors-view-meridian-test---probe",
        "upgrading-from-3x",
        "duplicate",
        "duplicate-1",
        "custom-anchor",
    }


def test_js_scanner_handles_ternaries_anchors_comments_and_regex_literals() -> None:
    js = r"""
// M.docsLink("commented-out", "docs.fake")
/* https://getmeridian.org/en/also-commented/ */
function esc(s) {
  return s.replace(/"/g, '&quot;').replace(/'/g, '&#39;');
}
var a = M.docsLink(ok ? "security" : "domain-mode", "docs.x");
var b = M.docsUrl("telegram-proxy", "#choosing-a-hostname");
var c = M.docsLink("deploy", "docs.deploy", "backups");
var d = "https://getmeridian.org/{lang}/routers/#openwrt";
var ignored = "https://getmeridian.org/docs https://getmeridian.org/install.sh https://getmeridian.org/llms-full.txt";
"""
    refs = _extract_js_docs_refs(js, "sample.js")
    assert [(r.slug, r.anchor) for r in refs] == [
        ("routers", "openwrt"),
        ("security", None),
        ("domain-mode", None),
        ("telegram-proxy", "choosing-a-hostname"),
        ("deploy", "backups"),
    ]


def test_docs_url_normalizes_locale_and_anchor() -> None:
    assert docs_url("telegram-proxy", lang="RU", anchor="#choosing-a-hostname") == (
        f"{DOCS_SITE}/ru/telegram-proxy/#choosing-a-hostname"
    )
    assert docs_url("recovery", lang="de") == f"{DOCS_SITE}/en/recovery/"
