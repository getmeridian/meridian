# CLAUDE.md

Project-wide context for any AI coding assistant working on Meridian.
Also see [AGENTS.md](AGENTS.md) for cross-tool discovery rules.

## Vision

**Deploy it right. Share it easily.** A strong protocol means nothing if the deployment leaks — an open port, a TLS mismatch, a fingerprint that gives the server away. Meridian ships the strongest available protocol (today: VLESS+Reality) AND configures every layer correctly: firewall, certificates, SNI routing, fingerprinting. One command. Done right.

**Audience:** deployers (self-hosters who want correctness out of the box) + their users (people who scan a QR code and connect).

**Design principles:**
- **Strongest protocol, always** — chase depth, not breadth. No open ports, no TLS leaks, no fingerprinting mistakes.
- **It just works** — every deployment hardened by default. Deployer doesn't need to understand firewall rules, TLS, or SNI.
- **Two-sided UX** — deployer (CLI wizard, smart defaults) AND end-user (PWA connection pages, QR codes, subscription auto-update).
- **Aesthetics are trust** — every surface is UI. CLI output, pages, error messages. In censored regions, polished = safe.

## Architecture (summary)
- **CLI:** a Python package on PyPI (`meridian-vpn`) over a growing meridian-core contract layer.
- **Server stack:** nginx (stream SNI routing, HTTP TLS, reverse proxy), acme.sh, Xray (VLESS+Reality, XHTTP, Hysteria2 over UDP), Meridian's control service, and its node agent, all pinned; no Docker.
- **Domain mode:** XHTTP moves onto the domain and WSS is added, both able to ride Cloudflare's CDN.
- **Roles:** relays are L4 TCP forwarders (Realm); one server can hold several roles, such as relay and exit.
- **Contexts:** one machine keeps several fleets (`meridian context`); the home is the `default` one, others live in `contexts/NAME/`, and the SSH key is shared.
- **Plan and apply:** every fleet is a reviewed `topology_intent` in `cluster.yml`; `meridian plan` / `apply` compile it and reconcile resource drivers.
- **Access profiles:** topology owns named grants to stable inbounds; the service owns membership, and one eligibility rule serves node users, subscriptions, links, pages, and reviews. The built-in default grants the whole fleet.
- **Delivery policies** — reviewed named rules and DNS compile through one client representation; person, profile, and fleet choices share one resolver, and unsupported features stay explicit.
- **App response rules** — reviewed literal User-Agent/Accept rules precede built-in delivery; live responses and API/CLI/console tests share one decision, with private person policy choices above app overrides.
- **Control service (#95):** `meridian serve` (`ctld`) owns every person; CLI and console account changes are immediate service writes. It keeps people, traffic, revisions, and operator-owned privacy in SQLite (device limits and daily history default off), serves subscriptions and the owner's web console, and signs documents that each server's Rust agent (`netagent`) pulls over HTTPS; the deploying CLI saves encrypted snapshots, and the owner panel distinguishes an encrypted download from a managing device’s confirmed save (`meridian backup`, `restore`). `meridian migrate` moves a Remnawave fleet from an earlier beta onto it in place, keeping every link.
- **Website:** Astro, with docs on Starlight (every page also served as Markdown for agents).
- **Connection pages:** `ctld` serves every person's subscription URL as browser HTML or app configs, including console invitees; branding and exit countries travel through its settings, and shared PWA assets come from the installed package.
- **Page language:** the service owns an automatic browser default or an explicit en/ru/fa/zh default, with nullable person overrides; a person's saved page choice wins, and automatic native status remarks stay English.
- **Real-VM harness:** optional, local-only, in `tests/realvm/`.

Full detail: [website/src/content/docs/en/architecture.md](website/src/content/docs/en/architecture.md).

## Per-folder CLAUDE.md — the knowledge system

Every folder with distinct architectural concerns has a `CLAUDE.md`. AI assistants load the nearest one before writing code. A pitfall documented here is a bug that never recurs.

**Format (applies to every file, root excepted):**
- Section order: **Design decisions → What's done well → Pitfalls → (optional) Links**
- ≤ 40 lines and roughly 700 words (leaf files); the largest modules may reach about 1,000. Root is the spine; longer is acceptable but resist bloat.
- Cut incident stories, counts, and lists the code already states; never cut a pitfall's cause to fit.
- Pitfalls are one-line, concrete, actionable.
- No duplication across files. Root has the big picture; folders have the details. Cross-reference by path.
- No line numbers or function signatures (they drift with code).

**Manifest** — every CLAUDE.md in the tree (`AGENTS.md` points other tools here):

```
CLAUDE.md                               — this file (vision, manifest, conventions)
contracts/CLAUDE.md                     — generated meridian-core contract artifacts
scripts/CLAUDE.md                       — repository automation and contract export
.github/workflows/CLAUDE.md             — two-stage pipeline, VERSION-driven releases
agent/CLAUDE.md                         — Rust node agent (netagent): contract, musl builds, upgrades, tests
└── src/CLAUDE.md                       — agent runtime: identity, sessions, apply, Xray users, traffic, commands

src/meridian/CLAUDE.md                  — Python CLI package overview
├── core/CLAUDE.md                      — transport-neutral API contracts
├── commands/CLAUDE.md                  — per-subcommand pattern
├── setup/CLAUDE.md                     — resumable setup draft + server shelf
├── compiler/CLAUDE.md                  — pure finite topology compiler
├── reconciler/CLAUDE.md                — checkpointed compiled-resource drivers
├── provision/CLAUDE.md                 — step pipeline + idempotency
├── remnawave/CLAUDE.md                 — migrate's read-only panel reader and shared user/node shapes
├── diagnostics/CLAUDE.md               — reusable health, blocking, and probe checks
├── control/CLAUDE.md                   — `meridian serve`: signed node documents, users, subscriptions
│   ├── formats/CLAUDE.md               — subscription documents: golden corpus, Xray JSON, Mihomo, Stash, sing-box
│   └── ui/CLAUDE.md                    — owner's web console: vanilla JS, strict CSP, owner sign-in
├── migrate/CLAUDE.md                   — hidden `meridian migrate`: Remnawave fleet onto the control service
├── backup/CLAUDE.md                    — device keys, confirmed snapshot pulls, restore
├── i18n/CLAUDE.md                      — CLI message catalog, language detection
└── templates/pwa/CLAUDE.md             — PWA security model, vanilla JS rationale

tests/CLAUDE.md                         — testing philosophy, MockConnection
├── provision/CLAUDE.md                 — mock boundary, idempotency dual-path
├── e2e/CLAUDE.md                        — opt-in real-browser journeys against a seeded service
├── systemlab/CLAUDE.md                 — Docker lab topology, CI boundary
└── realvm/CLAUDE.md                    — real-VM harness, never in CI
    └── providers/CLAUDE.md             — CloudProvider abstract + Hetzner impl

website/CLAUDE.md                       — Astro + Starlight docs, agent endpoints
├── demo/CLAUDE.md                      — public console adapter: owner rules, reviews, recordings
├── src/components/CLAUDE.md            — composition pattern
├── src/content/docs/CLAUDE.md          — locale parity, frontmatter schema
├── src/i18n/CLAUDE.md                  — asymmetric i18n, detection cascade
├── src/layouts/CLAUDE.md               — Base/BlogPost shells, early theme + locale
├── src/pages/CLAUDE.md                 — docs entry, Markdown twins, machine-readable endpoints
├── src/pages/blog/CLAUDE.md            — blog index, post route
└── src/styles/CLAUDE.md                — token system, warm light-first palette

video/CLAUDE.md                         — Remotion setup walkthrough from recorded, sanitized footage
```

## How to update CLAUDE.md

Updating is part of the change, not a separate task. In the SAME commit:

- **Bug fix** → add a one-line pitfall under the relevant folder's `Pitfalls` section.
- **Design change** → update `Design decisions` of the closest folder. If it changes the big picture, update root Architecture summary + website `architecture.md`.
- **New invariant worth preserving** → add under `What's done well`.
- **Reverted / deprecated** → remove the stale entry. Don't leave historical notes.
- **New folder with distinct concerns** → create a new CLAUDE.md, add it to the Manifest above.

When in doubt: shorter is better. A 30-line CLAUDE.md that's current beats a 100-line one that's half-stale.

## Coupled changes (update together)

Update these co-maintained surfaces in the same change so CI drift guards stay green:

| Change | Update together |
| --- | --- |
| Add/rename a docs page or `#anchor` | `website/src/lib/docs-sidebar.mjs`, all 4 locales `website/src/content/docs/{en,ru,fa,zh}/`, `src/meridian/core/docs_links.py` (`DocsSlug`), `website/scripts/ai-docs.mjs` (`AI_REFERENCE_PAGES` if operational), `tests/test_docs_links.py`, `cd website && pnpm run build` |
| Add/change a CLI command or flag | `src/meridian/cli*.py`, `src/meridian/core/command_catalog.py`, `scripts/export_contracts.py`, `website/src/content/docs/{en,ru,fa,zh}/cli-reference.md` (and `deploy.md`/feature guide), `tests/validate_cli_docs.py` |
| Change wizard prompts or console UI screens | All 4 locale catalogs (`src/meridian/i18n/locales/` or `src/meridian/control/ui/locales/`), `src/meridian/reconciler/render_contract.py`, `tests/test_showcase_routes.py` (`fleet.js`/`tokens.js`/`people-bulk.js`/`i18n.js` SHA-256 pins when edited), `tests/test_console_settings.py`, `tests/test_docs_links.py` |
| Add or edit a Mermaid diagram | Keep Mermaid body identical (English labels) across locales with localized `%% caption:`, run `cd website && node scripts/diagrams.mjs render`, commit `website/src/assets/diagrams/mmd-*.svg`, bump `RENDER_VERSION` in `website/src/lib/diagrams.mjs` if renderer output changes |
| Change admin OpenAPI routes or app versions | `scripts/export_contracts.py`, `website/src/content/docs/{en,ru,fa,zh}/client-management.md` (`scripts/validate_api_docs.py`, `tests/systemlab/test_v4_acceptance_contract.py`), `website/src/data/apps.json` (`tests/validate_apps_sync.py`) |

## Conventions
- **Owner contact**: public; seeded from reviewed intent, then owned by the control service. A panel edit requires a recent identity check. Page and app links open only on user action
- **Private notes and tags**: operator-owned service data; scoped reads blank them below people/admin, and delivery, events, and logs never carry their contents
- **Shell injection**: `shlex.quote()` on ALL `conn.run()` interpolated values
- **Demo data**: RFC 5737 IPs (`198.51.100.x`), never real server IPs
- **Privacy**: never reference real people's names, server IPs, or domains in commits, code, or docs unless asked
- **Self-hosted everything**: zero external requests (fonts, JS, CSS). Target regions block CDNs
- **CHANGELOG**: user-visible changes go in the newest `### Since <last beta>` section; a fix to something not yet released edits that feature's line instead of adding a Fixed entry, since no release ever had the bug
- **Commit per change**: each logical change gets its own commit; include `Refs: getmeridian/meridian#NN` footer when resolving an issue
- **ctx7 CLI**: check library docs before writing code that depends on external packages

## Module discipline

Rules enforced by `tests/test_architecture.py` — violations fail CI.

- **800-line budget** — files above 800 lines require an entry in `FILE_SIZE_ALLOWLIST` in `test_architecture.py` with a justification. When a change pushes a file past the budget, split first.
- **No private cross-module imports** — if `_foo()` is imported outside its own file, it's public. Drop the underscore and move it to the right module, or add it to the allowlist with a justification.
- **Layer boundaries** — `core/` never imports commands, console, config, Typer, or Rich. `compiler/` never does I/O or randomness.
- **One concept, one place** — before adding a new type, helper, or constant, search for an existing one. Duplicate port computations, result types, error hierarchies, and field sets were the top source of drift.
- **Typed contracts at boundaries** — new result types must reference or compose existing core types. Don't reinvent `returncode, stdout, stderr`; use `CommandResult`. Don't hand-build dicts that match a Pydantic model; construct the model.

## Community & public communication

**Always ask before posting.** Show the exact text to the user and get approval before any `gh issue`, `gh pr create`, or GitHub comment. This covers issue bodies, PR descriptions, discussion replies, and any `gh` command that creates or modifies public content.

## Development

```bash
make install     # uv sync --extra dev --reinstall-package meridian-vpn
uv run meridian  # always use uv run (not system-wide meridian)
make ci          # what CI runs: lint, format, tests, mypy, templates, validators, contracts, dead-code report
make dead-code   # dead / test-only code and unused params (warnings only)
make system-lab  # multi-node Docker lab (~10-15 min)
make real-lab    # optional real-VM on Hetzner (local-only, ~€0.01)
```

## Where things live

- Planned work and direction → **[GitHub issues](https://github.com/getmeridian/meridian/issues)**, the only inbox (no roadmap file; long-horizon ideas live in umbrella issues)
- Shipped history → **[CHANGELOG.md](CHANGELOG.md)**
- Cross-tool agent rules → **[AGENTS.md](AGENTS.md)**
- Public landing and policies → **[README.md](README.md)**, **[SECURITY.md](SECURITY.md)**, **[CONTRIBUTING.md](CONTRIBUTING.md)**

## Agent-context imports

The `@path` directives below are a Claude Code convention for pulling in extra files during indexing. Agents that don't support them still find the same content by walking the Manifest above.

@src/meridian/CLAUDE.md
@src/meridian/commands/CLAUDE.md
@src/meridian/provision/CLAUDE.md
@src/meridian/reconciler/CLAUDE.md
@tests/CLAUDE.md
@tests/realvm/CLAUDE.md
@tests/realvm/providers/CLAUDE.md
