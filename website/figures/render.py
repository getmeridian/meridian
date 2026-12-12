# /// script
# requires-python = ">=3.11"
# dependencies = ["playwright", "pillow", "pyyaml"]
# ///
"""Render HTML figures and Open Graph social cards to images.

- `figures/<post>--<name>.html` -> `src/content/blog/<locale>/<post>/<name>.webp` (en, ru, fa, zh)
- `figures/img--<name>.html` -> `public/img/<name>.webp` (README and site images)
- `figures/og.html` -> `public/img/og.jpg`, `og-{ru,fa,zh}.jpg` (site-wide OG cards)
- `figures/og-blog.html` -> `public/img/og/blog-{en,ru,fa,zh}.jpg` and
  `public/img/og/{locale}-{slug}.jpg` (dedicated 1200x630 editorial social cards)

Run from the repository root:

    uv run website/figures/render.py            # every figure and OG card
    uv run website/figures/render.py og         # all OG cards (site + blog)
    uv run website/figures/render.py 06-choosing # figures whose file name contains a filter
"""

import io
import re
import sys
from pathlib import Path
from urllib.parse import urlencode

import yaml
from PIL import Image
from playwright.sync_api import sync_playwright

FIGURES = Path(__file__).resolve().parent
BLOG = FIGURES.parent / "src" / "content" / "blog"
BLOG_ASSETS = FIGURES.parent / "src" / "assets" / "blog"
SITE_IMAGES = FIGURES.parent / "public" / "img"
OG_BLOG_DIR = SITE_IMAGES / "og"
LANDING_STRINGS = FIGURES.parent / "src" / "i18n" / "landing"
LOCALES = ("en", "ru", "fa", "zh")

SITE_SUBTITLES = {
    "en": "One command deploys a stealth server, a management panel, and individual links for family and friends.",
    "ru": "Одна команда ставит защищённый сервер, панель управления и личные ссылки для семьи и друзей.",
    "fa": "با یک دستور یک سرور مخفی، پنل مدیریت و لینک‌های اختصاصی برای خانواده و دوستان راه‌اندازی کنید.",
    "zh": "一条命令部署隐蔽服务器、管理面板，以及面向家人和朋友的专属链接。",
}

BLOG_INDEX_TITLES = {
    "en": "Notes on self-hosted access, censorship resistance, and engineering",
    "ru": "Статьи о своём доступе, обходе блокировок и инженерии",
    "fa": "یادداشت‌هایی درباره دسترسی خودمیزبان، مقاومت در برابر سانسور و مهندسی",
    "zh": "关于自建访问、抗审查机制与系统工程的技术文章",
}


def main(filters: list[str]) -> None:
    sources = sorted(path for path in FIGURES.glob("*--*.html") if not filters or any(f in path.name for f in filters))
    og = not filters or any(f in "og.html" for f in filters)
    og_blog = not filters or any(f in "og-blog.html" or f == "og" for f in filters)
    if not sources and not og and not og_blog:
        sys.exit("No figures matched.")
    with sync_playwright() as playwright:
        try:
            browser = playwright.chromium.launch()
        except Exception:
            browser = playwright.chromium.launch(channel="chrome")
        if og:
            render_og(browser)
        if og_blog:
            render_og_blog(browser)
        if sources:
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
            page.close()
        browser.close()


def render_one(page, url: str, target: Path, label: str) -> None:
    page.goto(url)
    page.evaluate("document.fonts.ready")
    png = page.locator(".fig").screenshot()
    Image.open(io.BytesIO(png)).save(target, "WEBP", quality=90, method=6)
    print(f"{label} -> {target.relative_to(FIGURES.parent)} ({target.stat().st_size // 1024} KB)")


def save_og_jpeg(page, url: str, target: Path, label: str) -> None:
    page.goto(url)
    page.evaluate("document.fonts.ready")
    png = page.locator(".fig").screenshot()
    card = Image.open(io.BytesIO(png)).convert("RGB").resize((1200, 630), Image.LANCZOS)
    target.parent.mkdir(parents=True, exist_ok=True)
    card.save(target, "JPEG", quality=84, optimize=True, progressive=True)
    size_kb = target.stat().st_size // 1024
    print(f"{label} -> {target.relative_to(FIGURES.parent)} ({size_kb} KB)")


def hero_title(locale: str) -> str:
    source = (LANDING_STRINGS / f"{locale}.ts").read_text(encoding="utf-8")
    match = re.search(r"'hero\.title':\s*'((?:[^'\\]|\\.)*)'", source)
    if not match:
        sys.exit(f"{locale}.ts: no hero.title")
    return match.group(1).replace("\\'", "'")


def parse_frontmatter(md_path: Path) -> dict:
    text = md_path.read_text(encoding="utf-8")
    match = re.match(r"^---\n(.*?)\n---", text, re.DOTALL)
    if not match:
        sys.exit(f"{md_path}: missing frontmatter")
    return yaml.safe_load(match.group(1))


def render_og(browser) -> None:
    """Draw each site-wide OG card at 2x and downsample so hairlines and type stay crisp at 1200x630."""
    page = browser.new_page(viewport={"width": 1200, "height": 630}, device_scale_factor=2)
    for locale in LOCALES:
        query = urlencode({"lang": locale, "title": hero_title(locale), "sub": SITE_SUBTITLES[locale]})
        target = SITE_IMAGES / ("og.jpg" if locale == "en" else f"og-{locale}.jpg")
        save_og_jpeg(page, f"{(FIGURES / 'og.html').as_uri()}?{query}", target, f"og.html ({locale})")
    page.close()


def render_og_blog(browser) -> None:
    """Render 1200x630 editorial JPEG OG cards for every blog index and every blog post across all 4 locales."""
    page = browser.new_page(viewport={"width": 1200, "height": 630}, device_scale_factor=2)
    template = (FIGURES / "og-blog.html").as_uri()

    for locale in LOCALES:
        index_query = urlencode({
            "lang": locale,
            "title": BLOG_INDEX_TITLES[locale],
            "hero": "../src/assets/blog/07-introducing-meridian-4-hero.webp",
        })
        save_og_jpeg(page, f"{template}?{index_query}", OG_BLOG_DIR / f"blog-{locale}.jpg", f"og-blog ({locale} index)")

        for md_path in sorted((BLOG / locale).glob("*/index.md")):
            slug = md_path.parent.name
            fm = parse_frontmatter(md_path)
            params = {
                "lang": locale,
                "title": fm["title"],
                "hero": f"../src/assets/blog/{slug}-hero.webp",
            }
            save_og_jpeg(page, f"{template}?{urlencode(params)}", OG_BLOG_DIR / f"{locale}-{slug}.jpg", f"og-blog ({locale}/{slug})")

    page.close()


if __name__ == "__main__":
    main(sys.argv[1:])
