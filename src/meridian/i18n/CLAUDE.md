# i18n — CLI message catalog

## Design decisions
- **Bulk text matches across surfaces** — selection, before/after, irreversibility, stale people, and undo have native en/ru/fa/zh labels.
- Locale types and native language names come from core.languages; CLI detection never sets the operator's subscription language, whose fixed status catalog lives in control/formats/status_remarks.py.

**Flat JSON per locale** — `locales/<code>.json` maps dotted keys to text with `{name}` placeholders; English is the source and the fallback for a missing key. Locales match the website: en, ru, fa, zh.
**Explicit beats guessed** — `--lang` (`request_locale`) > `MERIDIAN_LANG` > `preferences.json` in the Meridian home (saved by the wizard's language step) > ask, preselected from `LC_ALL`/`LC_MESSAGES`/`LANG`.
**Reply words are catalog entries** — `word.*` values list typed answers separated by `|` (first one is shown); `words()` always accepts English too, so a wrong keyboard layout never strands anyone.
**Renderers translate, events don't** — progress events and JSON keep English (machine contract); `apply_progress` labels come from `progress.kind.<kind>` and step names from `step.<slug>` via `step_label()`. The root callback sets the language for human output only.
**No markup in catalogs** — callers escape catalog text and add Rich styles themselves, so a translator can never break rendering.

## What's done well
- **App rule explanations share native labels** — matched operators, refusals, inherited format selection, and app policy sources use the same four-language wording in CLI and console.
- **Profile declaration refusals give both routes forward** — native en/ru/fa/zh text names profile or fleet import for edits, and apply for a saved change.
- **Named routing reviews stay native** — policy choices, unknown names, and rule counts share en/ru/fa/zh text.
- **Credential rotation explains refresh and ownership** — all locales distinguish preserved subscription URLs from reissued links and label per-node blocking outcomes.
- **Cut-off previews name every boundary** — core restarts cover all Xray inbounds and bridges; resets name affected tags and the whole-core fallback in every locale.
- Fleet browser/default labels, person overrides, and JSON confirmation guidance match across all four locales; the console locale remains separate from the language given to people's pages.
- Individual connection and format headings and unavailable labels match across all four CLI locales.
- Preview rules, formats, restrictions, placeholders, and bounded-input errors have matching four-language CLI and console labels; protocol and API codes stay English.
- Notice preview, expiry, confirmation, clearing, and content-free timeline labels exist in all four CLI locales; operator text remains verbatim.
- Owner-contact reviews, clearing, validation, and read-only console guidance have matching four-locale keys; operator-supplied instructions stay verbatim.
- Private note/tag labels, bounds, clearing guidance, and scope disclosures have matching English, Russian, Persian, and Chinese catalog entries.
- **Activity labels distinguish never used from stopped using** — both reasons have native four-language text; machine reason codes remain stable English.

- `tests/test_i18n.py` enforces key order/parity, identical placeholders, no reply-word collisions, and that every literal key used in code exists.

## Pitfalls
- Check both literal callers and keys assembled at runtime before pruning a message. The owner panel reads its own catalogs under `control/ui/locales`.
- **Dynamic validation keys cover every request field** — add each `preview.invalid_<field>` to all four CLI catalogs, or invalid input crashes before the user error can render.
- **Saved-review errors never echo file contents** — describe the mismatch and recovery without exposing unexpected credential fields from untrusted JSON.
- **Ambiguous names need native recovery text** — the shared client resolver names every match and asks for the exact service username in each locale.
- **Bulk reply errors name the operation** — the same receipt recovery handles commit and undo, so text must not assume a commit.
- Server allowance text must disclose accepted upload/download coverage and excluded overhead, host downloads, and relay forwarding in every locale; unmeasured servers never display a zero usage figure.

- Never make a reply word equal a value the user types at a choice prompt (`exit`, `relay`, `gateway`, `control`); navigation words are matched first.
- Persian users may type Persian digits or the Arabic comma `،`; parsing goes through `int()` and normalizes the comma.
- Keep commands, protocol names, `local`, and device-cap `default` untranslated.
- Wrap names in right-to-left text with `isolate()`, never literal U+2068/U+2069: it marks only Persian output, and plain terminals printed the marks around node names in every language.

## Coupled changes
- **Wizard or CLI copy** — update all 4 `locales/{en,ru,fa,zh}.json` catalogs together (console UI uses `src/meridian/control/ui/locales/`), plus `src/meridian/reconciler/render_contract.py` when render-contract output changes.
- **Docs links in prompts/screens** — route through `src/meridian/core/docs_links.py` (`DocsSlug`) and verify `tests/test_docs_links.py`.
