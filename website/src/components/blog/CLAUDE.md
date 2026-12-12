# blog pages — 4-locale blog index, category, post, and RSS routes

## Design decisions

**Four-locale parity (`/{en,ru,fa,zh}/blog/`)** — every post exists under `src/content/blog/<locale>/<slug>/index.md`, with canonical category keys (`release`, `deep-dive`, `security`, `guide`, `engineering`, `comparison`) so URLs, `hreflang`, and the language picker map 1-to-1 across locales. Old `/blog/*` URLs redirect to `/en/blog/*` in `astro.config.mjs`.

**Editorial field-guide layout** — shares the 1320px `landing.css` shell, specimen-mounted hero artwork (`src/assets/blog/<slug>-hero.webp`, wired into OG and JSON-LD `Article.image`), a featured lead card on the index, a collapsible inline TOC (`<details>`) on articles, and interactive localized demos (`<!-- demo:... -->` via `src/lib/blog-demos.mjs`).

**Hybrid figures** — topology and flow diagrams use build-time Mermaid SVGs (English body + localized `%% caption:`). Rich comparison/checklist infographics live in `website/figures/<slug>--<name>.html` and render to all 4 locales via `uv run website/figures/render.py`.

**Docs vs blog split** — docs hold step-by-step procedures, flag tables, and port/file references; blog posts hold essays, measurements, comparisons, architectural rationale, and product stories. Keep claims synced with current code (`4.0.0b24`+ native `ctld` + SQLite + Rust `netagent`, zero Docker).

## Pitfalls

- **`Astro.redirect()` writes nothing in a static build** — configure redirects in `astro.config.mjs` instead.
- **Hero art lives in `src/assets/blog/<slug>-hero.webp`** — do not duplicate `hero.webp` in markdown bodies; `BlogPost.astro` renders it above the TOC.
- **Mermaid blocks need rendered SVGs** — run `node scripts/diagrams.mjs render` in `website/` after editing any Mermaid block.
- **HTML figures render per locale** — update the `<script type="application/json" id="i18n">` block in `figures/<slug>--<name>.html` and re-run `uv run website/figures/render.py`.
