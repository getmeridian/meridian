# AGENTS.md

Pointer for AI coding agents (Codex CLI, Cursor, Aider, OpenHands, and
others). Meridian's instructions live in `CLAUDE.md` files; this file does
not repeat them.

## Working on this repository

1. Read [`CLAUDE.md`](CLAUDE.md): vision, conventions, module rules, and the
   manifest of every folder-level `CLAUDE.md`.
2. Read the `CLAUDE.md` closest to the files you are about to change.
3. Ignore the `@path` lines at the end of `CLAUDE.md` if your tool does not
   support them; the manifest lists the same files.

## Coupled changes (update together)

| Change | Update together |
| --- | --- |
| Add/rename a docs page or `#anchor` | `website/src/lib/docs-sidebar.mjs`, all 4 locales `website/src/content/docs/{en,ru,fa,zh}/`, `src/meridian/core/docs_links.py` (`DocsSlug`), `website/scripts/ai-docs.mjs` (`AI_REFERENCE_PAGES` if operational), `tests/test_docs_links.py`, `cd website && pnpm run build` |
| Add/change a CLI command or flag | `src/meridian/cli*.py`, `src/meridian/core/command_catalog.py`, `scripts/export_contracts.py`, `website/src/content/docs/{en,ru,fa,zh}/cli-reference.md` (and `deploy.md`/feature guide), `tests/validate_cli_docs.py` |
| Change wizard prompts or console UI screens | All 4 locale catalogs (`src/meridian/i18n/locales/` or `src/meridian/control/ui/locales/`), `src/meridian/reconciler/render_contract.py`, `tests/test_showcase_routes.py` (`fleet.js`/`tokens.js`/`people-bulk.js`/`i18n.js` SHA-256 pins when edited), `tests/test_console_settings.py`, `tests/test_docs_links.py` |
| Add or edit a Mermaid diagram | Keep Mermaid body identical (English labels) across locales with localized `%% caption:`, run `cd website && node scripts/diagrams.mjs render`, commit `website/src/assets/diagrams/mmd-*.svg`, bump `RENDER_VERSION` in `website/src/lib/diagrams.mjs` if renderer output changes |
| Change admin OpenAPI routes or app versions | `scripts/export_contracts.py`, `website/src/content/docs/{en,ru,fa,zh}/client-management.md` (`scripts/validate_api_docs.py`, `tests/systemlab/test_v4_acceptance_contract.py`), `website/src/data/apps.json` (`tests/validate_apps_sync.py`) |

## Using the Meridian CLI

Run `meridian help agents` (also served at <https://getmeridian.org/agents.md>)
for how to drive the CLI safely: non-interactive flags, JSON envelopes, plan
before apply, exit codes, and which outputs are secrets.

## Tools that expect another filename

If a tool wants `GEMINI.md`, `.cursorrules`, or
`.github/copilot-instructions.md`, make that file a one-line pointer to
`AGENTS.md`. Never copy instructions into it.
