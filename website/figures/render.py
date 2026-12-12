# /// script
# requires-python = ">=3.11"
# dependencies = ["playwright", "pillow"]
# ///
"""Render HTML figures to images.

Each `figures/<post>--<name>.html` becomes `src/content/blog/<locale>/<post>/<name>.webp`
for every locale (`en`, `ru`, `fa`, `zh`);
`figures/hero--<slug>.html` becomes `src/assets/blog/<slug>-hero.webp`;
`figures/img--<name>.html` becomes `public/img/<name>.webp` (README and site images);
`figures/og.html` becomes the link preview cards `public/img/og.jpg` and `og-<locale>.jpg`,
titled with each locale's landing `hero.title`.
Run from the repository root:

    uv run website/figures/render.py            # every figure
    uv run website/figures/render.py 06-choosing # figures whose file name contains a filter

The first run may need `uv run --with playwright playwright install chromium`.
"""

import io
import re
import sys
from pathlib import Path
from urllib.parse import urlencode

from PIL import Image
from playwright.sync_api import sync_playwright

FIGURES = Path(__file__).resolve().parent
BLOG = FIGURES.parent / "src" / "content" / "blog"
BLOG_ASSETS = FIGURES.parent / "src" / "assets" / "blog"
SITE_IMAGES = FIGURES.parent / "public" / "img"
LANDING_STRINGS = FIGURES.parent / "src" / "i18n" / "landing"
LOCALES = ("en", "ru", "fa", "zh")


def main(filters: list[str]) -> None:
    sources = sorted(path for path in FIGURES.glob("*--*.html") if not filters or any(f in path.name for f in filters))
    og = not filters or any(f in "og.html" for f in filters)
    if not sources and not og:
        sys.exit("No figures matched.")
    with sync_playwright() as playwright:
        try:
            browser = playwright.chromium.launch()
        except Exception:
            browser = playwright.chromium.launch(channel="chrome")
        if og:
            render_og(browser)
        page = browser.new_page(viewport={"width": 1280, "height": 900}, device_scale_factor=2)
        for source in sources:
            prefix, name = source.stem.split("--", 1)
            if prefix == "img":
                render_one(page, source.as_uri(), SITE_IMAGES / f"{name}.webp", source.name)
            elif prefix == "hero":
                BLOG_ASSETS.mkdir(parents=True, exist_ok=True)
                render_one(page, source.as_uri(), BLOG_ASSETS / f"{name}-hero.webp", source.name)
            else:
                for locale in LOCALES:
                    folder = BLOG / locale / prefix
                    folder.mkdir(parents=True, exist_ok=True)
                    url = f"{source.as_uri()}?{urlencode({'lang': locale})}"
                    render_one(page, url, folder / f"{name}.webp", f"{source.name} ({locale})")
        browser.close()


def render_one(page, url: str, target: Path, label: str) -> None:
    page.goto(url)
    page.evaluate("document.fonts.ready")
    png = page.locator(".fig").screenshot()
    Image.open(io.BytesIO(png)).save(target, "WEBP", quality=90, method=6)
    print(f"{label} -> {target.relative_to(FIGURES.parent)} ({target.stat().st_size // 1024} KB)")


def hero_title(locale: str) -> str:
    source = (LANDING_STRINGS / f"{locale}.ts").read_text(encoding="utf-8")
    match = re.search(r"'hero\.title':\s*'((?:[^'\\]|\\.)*)'", source)
    if not match:
        sys.exit(f"{locale}.ts: no hero.title")
    return match.group(1).replace("\\'", "'")


def render_og(browser) -> None:
    """Draw each card at 2x and downsample, so hairlines and type stay crisp at 1200x630."""
    page = browser.new_page(viewport={"width": 1200, "height": 630}, device_scale_factor=2)
    for locale in LOCALES:
        page.goto(f"{(FIGURES / 'og.html').as_uri()}?{urlencode({'lang': locale, 'title': hero_title(locale)})}")
        page.evaluate("document.fonts.ready")
        png = page.locator(".fig").screenshot()
        card = Image.open(io.BytesIO(png)).convert("RGB").resize((1200, 630), Image.LANCZOS)
        target = SITE_IMAGES / ("og.jpg" if locale == "en" else f"og-{locale}.jpg")
        card.save(target, "JPEG", quality=86, optimize=True, progressive=True)
        print(f"og.html ({locale}) -> {target.relative_to(FIGURES.parent)} ({target.stat().st_size // 1024} KB)")
    page.close()


if __name__ == "__main__":
    main(sys.argv[1:])
