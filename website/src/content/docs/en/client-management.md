---
title: Manage VPN users, subscriptions and traffic limits
description: Use the Meridian web panel or CLI to add people, share a QR code or subscription URL, set expiry dates and revoke access.
sidebar:
  label: Client Management
---

Manage people from any browser in the built-in [web panel](#web-panel) (`meridian panel`) or from the terminal with `meridian client`. Both operate directly on the same service-owned accounts in SQLite — no `apply` or SSH is required.

Names may use any script. Lookups match an exact username first, then a unique case-folded username or display name; ambiguous or duplicate names are refused. Batch adds validate every name before writing.

## Add a client

In the web panel, open **People → Add person** to create an account with optional limits, expiry, device cap, language, note, and tag, then copy the connection page link or QR code.

From the terminal:

```bash
meridian client add alice
meridian client add alice bob charlie
```

Each person gets their own keys and a single personal URL (with a QR code) that opens their connection page in a browser and serves app subscriptions when imported. People belong to the whole fleet — every granted exit and relay appears in their subscription.

### What the recipient sees

The connection page is rendered live from the person's subscription and includes:

- Three setup steps: install a recommended app (Happ first, then FlClashX and Clash Mi, plus Throne on desktop), add the connection in one tap, and connect
- A QR code beside the steps for setting up a phone from a computer
- An optional **Telegram only (no VPN app)** card with `tg://webproxy` links and QR code when [Telegram WEB proxy](/en/telegram-proxy/) is enabled
- Folded individual connection links (Open, Copy, QR) and a **Not connecting?** section with tips and a link-free connection check they can copy and send you

App entries are named by country and method (for example `"🇩🇪 DE · Reality · Chrome"`, `"🇩🇪 DE · XHTTP · Chrome"`, `"🇩🇪 DE · WebSocket · CDN"`, `"🇩🇪 DE · Hysteria2 · UDP"`, with `"via relay"` on relay entries). Multiple exits in one country include their names after the flag. Reality and XHTTP also ship `"· Firefox"` TLS-fingerprint copies; automatic groups in Xray JSON, Mihomo, and sing-box pick working routes without mixing fingerprints. Share [Connecting](/en/connecting/) alongside their link.

## Show connection details

```bash
meridian client show alice
meridian client show alice --connections
```

Prints the personal connection/subscription URL, status, traffic, expiry, and last activity. `--connections` also prints individual connection URIs and explicit Xray JSON, Mihomo, and sing-box URLs (treat these as secrets).

## List clients

```bash
meridian client list
meridian client list --profile limited
meridian client list --attention
```

**People** in the web panel, `client list`, and bulk selection share one server-side query supporting search (username/display name; notes are never searched), status, tag, **Access profile** (`default` matches full-fleet access), expiry within 1–365 days, quota ≥ 1–100%, never used, attention reason, and lifecycle (`pending`, `renewing`, `fixed`, `unlimited`), sorted by name, period usage, expiry, or last activity.

- Rows show name, tag, status, period usage, expiry, last activity, note indicator, and attention reasons. Clicking or pressing Enter opens the person; phones use cards with a scrollable filter bar.
- Contextual counts respect active filters (a multi-profile person counts once per profile and once in the total). Cursor pages hold 100 rows (up to 500 via API), expire after 15 minutes, and keep filters in the URL fragment without storing query history.
- Attention distinguishes **Never used** (`unused`, default 3 days) from **Stopped using** (`stopped`, previously active with no accepted traffic for > 3 days; API thresholds `unused_days` / `stopped_days` accept 1–365). Period resets preserve this evidence even with daily history off; undated imported traffic is never guessed to have stopped.

## Private notes and tags

Keep an operator-only note and one tag per person:

```bash
meridian client set sample --note "Temporary invitation" --tag TRIAL_7
meridian client show sample
meridian client list --tag TRIAL_7
meridian client set sample --note "" --tag none
```

- **Notes:** plain text up to 500 characters (newlines allowed); `--note ""` clears.
- **Tags:** 1–16 Latin letters, digits, or underscores, saved in uppercase (`family` → `FAMILY`); `--tag none` clears (`client list --tag none` lists untagged people).

Omitted flags preserve existing values. The web panel and API (`PATCH /api/users` or `PATCH /api/users/NAME`) edit the same fields, requiring `people` or `admin` scope (lower scopes receive empty strings). Notes and tags travel in encrypted snapshots, survive applies, and never appear in subscriptions, connection pages, events, or logs.

## Limit traffic and set an expiry

```bash
meridian client set alice --limit 50GB --reset month --expires 2026-12-31
meridian client set alice --limit none --expires never
meridian client reset-traffic alice
```

The same options work on `client add`, and omitted options stay unchanged:

- `--limit` — binary size (`500MB`, `50GB`, `1.5TB`; 1 GB = 1024³ bytes); `none` clears.
- `--reset` — resets period traffic every `day`, `week`, `month`, `month_rolling`, or `never`.
- `--expires` — `YYYY-MM-DD` (end of day UTC), an ISO timestamp, or `never`.

Exceeding the limit sets status to `limited`; passing the date sets `expired`. `client reset-traffic` restores period allowance immediately while keeping lifetime totals untouched. The app `Subscription-Userinfo` header, `/info`, `period_traffic`, and the web panel share the same upload/download period counters (imported traffic without a direction split stays in download and is disclosed as `unattributed_bytes` until the next reset). Applies never overwrite limits or expiry.

## Account schedules

- **Calendar vs. rolling monthly reset:** `--reset month` resets on the 1st of each UTC month; `--reset month_rolling` resets on the account's monthly anniversary (`--reset-day 1–31`, or `default` for the creation day; day 31 clamps in short months). Renewals and anniversary resets clear period upload/download while preserving lifetime totals.
- **First-use duration:** `--duration N` (1–3650 UTC days) starts only when an agent first reports accepted traffic — opening the page or refreshing a subscription never activates it. Choose `--duration` or `--expires`, not both; `--duration none` clears a pending or attached duration while keeping an already activated expiry. Extending a pending account adds days without activating it.
- **Automatic renewal:** `--renew-days N` (1–3650 UTC days) or `--renew-months N` (1–120 calendar months) advances from the original expiry anchor, capped by `--renewals N` (1–10000) or `unlimited`; `--no-renew` disables it. Missed boundaries during downtime catch up in one transaction. Disabled accounts stay disabled; changing expiry, duration, or interval starts a new series, whereas changing only the cap keeps the completed count.

```bash
meridian client add example --duration 30 --limit 50GB --reset month_rolling --reset-day 31
meridian client set example --renew-months 1 --renewals 3 --dry-run --json
meridian client set example --renew-months 1 --renewals 3 --yes --json
meridian client set example --no-renew --yes
```

`client set --dry-run` returns a service-computed `schedule_preview` without saving; JSON schedule edits require `--yes`. `POST /api/users/preview` offers the same preview for API callers (typed `traffic_reset_anchor_day`, `activation_duration_days`, `renewal_interval_days`, `renewal_interval_months`, `renewal_limit`, `expire_at`, `traffic_limit_strategy`). Schedule fields survive applies, imports, and encrypted backups.

## Limit devices

Device limits are **off by default**: Meridian reads and stores no device information. Opt in under **Settings → Privacy** (or `meridian privacy set`):

- **Private:** counts devices with a keyed, unreadable fingerprint (no names, OS, models, apps, or fetch timestamps). The fingerprint key stays off snapshots, so after a restore devices register again on refresh.
- **Full:** stores device ID, OS, model, app, and fetch timestamps (never client IP addresses). Lowering from `full` to `private` re-keys IDs and strips metadata; switching `off` deletes all registrations.

Set per-person caps from `1` to `100`, inherit the fleet cap (`default`, initially 3), or exempt someone (`unlimited` / `0`; API uses `0` for unlimited and `null` for inherit):

```bash
meridian client add alice --devices 2
meridian client set alice --devices default
meridian client set alice --devices unlimited
meridian client devices alice [--json | --remove ID | --clear]
```

When enabled, the connection page shows only the used / allowed count (never saved in browser storage). Counting requires a valid `x-hwid` header from the app — browsers and apps without HWID are always served and never counted. Already-registered devices stay allowed if you lower a cap; a new device over the cap receives an explanatory placeholder on refresh. Removing a registration frees a slot without revoking keys; `client reissue` clears registrations while keeping the cap. Limits govern subscription refreshes and do not revoke already-imported configs.

## Suspend and resume a client

```bash
meridian client disable alice
meridian client enable alice
```

Disabling blocks new TCP streams and UDP associations (including new streams on an already authenticated Hysteria2 QUIC or VLESS mux session) as each node applies the updated document; `enable` restores access with the same links. Reviewed applies preserve disabled state.

- Live per-credential block rules isolate only the revoked credential (up to 4096 rules per Xray run; beyond that, the node removes the credential and stays pending until Xray restarts).
- `netagent` writes updated credentials to `core.json` before mutating live accounts so restarts always load current keys.
- Each node confirms revocation from fresh checks of its running core bound to the applied revision and fleet epoch (stale reports stay `pending_node`; core restarts clear temporary rules automatically).

## Rotate connection keys keeping the link

Use `meridian client rotate-credentials` (or **Rotate connection keys** in the web panel) to replace VLESS UUID and Hysteria2 credentials while keeping the person's subscription URL, connection page, device registrations, limits, expiry, notes, tags, and language:

```bash
meridian client rotate-credentials alice --yes
```

Apps pick up the new keys on their next subscription refresh; old keys lose new streams as each node applies the update. Pass `--cut-off` to end already-open sessions as well. JSON requires `--yes` and returns the new `credential_generation` and per-node `flow_blocks`. For a leaked subscription URL, use `client reissue` instead.

## Replacing a leaked link

If a person's personal link or connection page leaked, replace it completely:

```bash
meridian client reissue alice
```

The control service issues a new subscription ID and fresh connection keys: the old URL returns 404, servers refuse the old keys, and registered devices are cleared while status, traffic limits, expiry, and device cap stay intact. The person must import the new link once. JSON requires `--yes`, and the new links appear only in that command's output. In the web panel, reissue and removal share the same review dialog with an opt-in session cut-off checkbox.

## Removing a client

```bash
meridian client remove alice
```

Permanently deletes the person: their subscription URL and connection page return 404 and their keys stop working. **Zero people is allowed** — you can remove the last person (`meridian test` without an active person exits `3` with unavailable evidence).

### Revocation, offline exits, and `--cut-off`

Disable, expiry, quota limit, removal, and credential rotation block new streams while keeping other people's sessions unaffected. The person view and `GET /api/users/{username}/flow-blocks` report each node as `blocked`, `pending_node`, or `agent_too_old`. Updated exits enforce the last received expiry locally even if the control service is offline (renewals and fleet-wide quota totals catch up once reconnected).

Because the pinned Xray core has no per-user close call, an already-dispatched TCP stream or UDP/XUDP association can finish unless you pass **`--cut-off`** on single-person `client remove`, `client reissue`, or `client rotate-credentials` (or tick the cut-off box in the panel):

- VLESS nodes perform a core restart (reconnecting everyone on that node's Xray inbounds and bridges).
- Hysteria2-only nodes reset only the affected inbounds, falling back to a core restart on failure.
- `--cut-off` waits up to 5 minutes (`data.cut_off`: `done`, `core_restart`, `failed`, or `timed_out`; failures exit `4`, timeouts `3`).

## Subscription links

Subscription URLs look like `https://198.51.100.10/<page-path>/sub/<id>`, separate from the web panel's secret path. Every subscription sends `profile-update-interval` for 6-hour automatic refreshes so new exits and relays appear without re-sharing links; an app's support button opens the person's connection page (or your configured owner contact). Xray JSON lists **Automatic** first, followed by one named profile per primary connection (keeping routing rules) and separate automatic groups for alternate TLS fingerprints.

### Tested apps and engines

One subscription URL serves each app its native format (including Stash's dialect). CI validates every served format against the underlying engine:

| Format | Apps | Engine tested | What the lab checks |
|--------|------|---------------|---------------------|
| Xray JSON | Happ, v2rayNG, v2rayN, Streisand, V2Box | Xray 26.7.28 | Traffic passes through every entry and through automatic failover; a wrong key is refused |
| Mihomo | FlClashX, Clash Mi | Mihomo 1.19.34 | `mihomo -t` loads the profile, its rules, and its fallback group |
| sing-box | sing-box (SFA, SFI), Karing | sing-box 1.14.4 | `sing-box check` loads the profile, and its automatic group is the default route |
| Base64 links | other Xray/V2Ray apps (v2RayTun, Shadowrocket) | — | Every link parses and names the same servers and key as the other formats |

Apps ship their own engine updates, so a given release may run a slightly different version.

### BitTorrent in Xray apps

Under `ru-split` (the default policy), Xray JSON subscriptions send recognized BitTorrent peer traffic directly from the device (best effort; encrypted peers and UDP DHT/uTP may still traverse the VPN). Under `full`, public peers use the VPN. Mihomo, sing-box, and Base64 formats do not add this rule. To block recognized BitTorrent handshakes on an exit itself, run `meridian node set EXIT --block-bittorrent` (see [Server-side BitTorrent blocking](/en/deploy/#server-side-bittorrent-blocking)).

## Where client data lives

All people — accounts, display names, keys, status, limits, expiry, memberships, private notes, and tags — live in the control service's SQLite database on your control server, **not** in `~/.config/meridian/cluster.yml`. (`cluster.yml` stores reviewed topology: servers, roles, protocols, routing, and access-profile grants.) CLI commands and the web panel write directly to the control service, which renders connection pages from its database. Run `meridian backup pull` on a managing computer to capture recent panel edits in an encrypted snapshot (see [Backups](/en/deploy/#backups)).

## Web panel

The control service includes a single-owner web panel (owner console) usable from desktop or phone. Run `meridian panel` for its secret URL and initial 15-minute setup link; add TOTP or passkeys afterwards under **Settings → Security**.

### Views and navigation

- **Simple view** (default on a fresh browser): **Overview**, **People**, **Servers**, and **Settings**, with capacity/billing disclosures and extra person fields tucked under **More**.
- **Detailed view** (toggle in the header, remembered per browser): adds **Revisions**, **Tokens**, a 30-day traffic chart, full server fact lists, and person tabs (**Access & limits**, **Usage**, **Devices**, **Routing & profiles**, **Keys & removal**). Direct links to Detailed-only screens offer a one-click switch.
- **Overview** highlights expiring/near-quota/limited/disabled people, offline or drifted servers, and upcoming/overdue server payments, plus quick **Add person** and **Share a link** actions (pinned in a bottom bar on phones). Passive 30-second refreshes keep edits, selection, and focus intact without extending idle timeout.

### Editing people and sharing

- Each person page keeps a sticky summary (name, status, tag, usage meter, reset/expiry, **Share**, **Extend**, **Disable/Enable**). **Extend** offers `+1 month`, `+3 months`, or a custom date (native browser time zone with exact UTC shown; pending first-use durations extend without activating).
- **Access & limits** uses inline editors that send only changed fields, validate schedule previews before saving, and prompt **Leave / Stay** on unsaved drafts (kept in memory only).
- **Share** renders subscription and per-connection QR codes locally with **Download PNG**, **Download SVG**, and **Copy QR image** (zero external requests), plus folded **Individual connections** and explicit format URLs (`meridian client show NAME --connections` / `GET /api/users/{username}/connections`).
- **Settings** manages subscription title, refresh interval, public contact (recent identity check required), notices, language, privacy, and sign-in security; **Advanced** (Detailed) provides the format preview and read-only response rules.

### Security and passkeys

The panel holds no SSH keys. Sessions expire after 30 minutes idle / 12 hours max; token creation, privacy changes, and contact edits require recent identity confirmation.

On a reviewed HTTPS domain (browsers disallow passkeys on bare IPs), add up to 10 **Passkeys** under **Settings → Security → Passkeys** (requires device user verification; works for sign-in and sensitive confirmations, storing only credential ID, public key, counter, name, and timestamps). Removing a passkey signs out all other sessions. If you lose all sign-in methods, run `meridian panel --setup-link` on the managing machine to reset password, clear TOTP and passkeys, and sign out every session (owner credentials are never stored in snapshots).

| Change in the web panel | Shown read-only (change with `meridian`) |
|---|---|
| **People**: add, share links/QR, enable/disable, expiry/schedules, traffic limits & resets, device caps, language, notes & tags, rotate/reissue, remove (with optional cut-off) | **Servers**: exits, relays, gateways, agent health, versions, capacity, and **Restart Xray** |
| **Settings & billing**: title, refresh interval, public contact, notices, language, privacy, sign-in security; server provider, monthly allowance, reset day, payment dates | **Revisions & topology**: applied revisions, public address, client routing & response rules |
| **Tokens**: preview, issue, and revoke scoped API tokens | |

### Server capacity

**Servers** shows logical CPUs, load per CPU, memory, host receive/send rates, Xray memory/uptime, and an expandable 24-hour **Capacity over the last day** chart (168 hourly buckets persisted; 1 hour of samples in memory; shaded gaps mean unmeasured, never zero; host traffic is separate from **Counted people traffic**). Reports stay current for 180 seconds before marking **Stale** (older agents show **Not reported**, failures **Unavailable**).

Query via `GET /api/nodes/{node_id}/capacity?hours=24` (`fleet.read`, `hours=1..168`), `GET /api/nodes/{node_id}`, or `meridian fleet status --json` (`meridian api schema node-capacity`). See [Privacy](/en/privacy/) for retention details.

### API tokens

Give each script or integration its own revocable token in **Tokens** (select capabilities or a preset, review exact permissions and expiry, then create — secret is shown once, never stored in the browser) or from the CLI:

```bash
meridian token capabilities
meridian token create "Account reader" --capability people.read --expires-days 30 --dry-run --json
meridian token create "Account reader" --capability people.read --expires-days 30 --yes --json
meridian token list --json
meridian token revoke TOKEN_ID --yes --json
```

- **Independent capabilities:** `people.read` (state + privacy-allowed devices, no credentials/notes), `people.private` (notes/tags/memberships/overrides), `people.credentials` (keys & links), `people.edit`, `people.reset`, `people.reissue`, `people.remove`, `people.devices`, `people.query` (+ `people.private`), `people.batch` (+ `people.private`), `people.bulk` (credential import), `commands.restart`, `commands.run`, and `commands.cut_off` (required for `cut_off: true`).
- **Delegation & expiry:** new tokens default to **90 days** (`1–3650` days, future UTC `expires_at`, or explicit `--never-expires` / `never_expires: true`). Compatible presets (`read`, `propose`, `approve`, `people`, `admin`) expand once into frozen grants at creation; a token can delegate only permissions it holds and cannot outlive its issuer. Fleet administration/backup scopes require the CLI or an authorized token; expired/revoked tokens receive `401 unauthenticated`.

#### Prometheus metrics

Issue a dedicated **`metrics.read`** token (never bundled into presets, including `admin`) to scrape Prometheus 0.0.4 text at `/<CONTROL_PATH>/metrics` over the existing HTTPS port 443 (`Cache-Control: no-store`, GET/HEAD, zero PII — only topology IDs, node CPU/load/memory/host rates/Xray uptime, counted-people traffic totals, `meridian_node_capacity_status`, service histograms, and `meridian_control_sqlite_bytes`):

```bash
meridian token create "Metrics scraper" --capability metrics.read --expires-days 90 --dry-run --json
meridian token create "Metrics scraper" --capability metrics.read --expires-days 90 --yes --json
```

Save `data.issued.token` to `/etc/prometheus/meridian.token` and point Prometheus at your private control path from `meridian panel` (keep TLS verification on):

```yaml
scrape_configs:
  - job_name: meridian
    scheme: https
    metrics_path: /CONTROL_PATH/metrics
    scrape_interval: 30s
    scrape_timeout: 10s
    authorization:
      type: Bearer
      credentials_file: /etc/prometheus/meridian.token
    static_configs:
      - targets: ["198.51.100.10:443"]
```

#### OpenAPI contract

Read **OpenAPI 3.1** from `GET /api/openapi.json` or the committed `contracts/meridian/v1/admin/openapi.json`. Authenticate with `Authorization: Bearer <token>`. Required grants appear in `x-meridian-capabilities`, body-dependent grants in `x-meridian-conditional-capabilities`, credential/private gates in `x-meridian-extra-capabilities`, and preset expansions in `x-meridian-scopes` and `x-meridian-capability-grants`. Responses marked `x-meridian-credentials: true` may carry secrets — keep them private and never log them. Agent protocol, subscriptions, pages, and console auth are separate surfaces.

| Operation | Purpose |
|---|---|
| `GET /api/backup/status` | Read the current change count and last confirmed managing-device save. |
| `POST /api/backup/download` | Prepare an encrypted copy for existing keys. The owner panel asks for recent identity confirmation. |
| `POST /api/backup/receipts` | Confirm a verified local save; requires a registered device and the proof from its snapshot. |
| `GET /api/users/{username}/flow-blocks` | Per-node evidence for blocking new flows; no connection addresses or device data |
| `GET /api/users` | Every person |
| `GET /api/traffic` | Traffic totals per person |
| `GET /api/nodes/{node_id}/capacity` | Current server capacity and bounded recent/hourly history; `fleet.read`, `hours=1..168` |
| `GET /api/health` | The service's version |
| `GET /api/openapi.json` | The admin API contract |
| `GET /api/events` | A bounded page of local lifecycle events |
| `GET /api/attention` | Derived account, node, and server warnings |
| `GET /api/token-capabilities` | Actions, compatible presets, and permission labels in all four languages |
| `POST /api/tokens/preview` | Effective permissions and expiry; creates no token, event, or backup pull |
| `POST /api/tokens` | Issue with `name` and either `scope` or a nonempty `capabilities` array |
| `GET /api/tokens` | Metadata without secrets; `tokens.read` |
| `DELETE /api/tokens/{token_id}` | Revoke; `tokens.revoke` |
| `GET /api/users/{username}` | Account state; `people.read`, with separately granted private/credential fields |
| `PATCH /api/users/{username}` | Edited account fields; `people.edit` |
| `POST /api/users/{username}/reset-traffic` | Reset period use; `people.reset` |
| `POST /api/users/{username}/reissue` | Rotate credentials; `people.reissue` |
| `DELETE /api/users/{username}` | Remove; `people.remove` |

Token schemas (`token-create`, `token-record`, `token-issued`, `token-list`, `token-preview`, `token-capabilities`) are available via `meridian api schema NAME`.

| People endpoint | Action |
|---|---|
| `GET /api/people` | Find people and return cursor pages and contextual counts |
| `POST /api/people/bulk/preview` | Freeze exact usernames or a query without account or receipt writes |
| `POST /api/people/bulk/commit` | Commit preview_id and preview_hash atomically; name stale people |
| `GET /api/people/bulk/receipts/{receipt_id}` | Read a receipt without notes or credentials |
| `POST /api/people/bulk/undo` | Undo unchanged reversible fields once within ten minutes |
| `POST /api/users/preview` | Preview creation or an edit’s UTC schedule dates without saving; people/admin or owner session |
| `POST /api/users` | Create a person with `username`, `display_name`, `status`, `expire_at`, `traffic_limit_bytes`, `traffic_limit_strategy`, and `device_limit` in one transaction |
| `PATCH /api/users/{username}` | Change the status, expiry, traffic limit or reset strategy, or device cap; omitted fields keep their values |
| `POST /api/users/{username}/reset-traffic` | Reset used traffic |
| `POST /api/users/{username}/extend` | Send `{"days": N}` (1–3650) to add days after the later of now and the current expiry; no expiry starts from now |
| `POST /api/users/{username}/reissue` | Replace connection credentials and clear device registrations |
| `POST /api/users/{username}/rotate-credentials` | Rotate the VLESS UUID and Hysteria2 auth while preserving the subscription URL and registrations; send `expected_generation` from the current user record |
| `DELETE /api/users/{username}` | Remove a person |
| `GET /api/users/{username}/devices` | Read registrations allowed by the owner's privacy level |
| `DELETE /api/users/{username}/devices` | Clear all registrations |
| `DELETE /api/users/{username}/devices/{device_key}` | Remove one registration |

`display_name` holds a public name in any script (`username` remains the stable identifier; Unicode casefold collisions return `409 name_conflict`). Send `expected_generation` (from `GET /api/users/{username}`) when rotating credentials; add `{"cut_off": true}` (requiring `commands.cut_off`) on reissue, rotation, or deletion to end open flows.

## Owner contact on connection pages

```bash
meridian fleet contact --text "Ask for help" --link mailto:help@example.com --dry-run --json
meridian fleet contact --text "Ask for help" --link mailto:help@example.com --yes
meridian fleet contact --text "" --link none --yes
```

Sets a one-line plain-text instruction (up to 120 characters) and an `https:`, `tg:`, or `mailto:` link shown in the connection page's help section, on the local support page, and in app `support-url` headers (inactive subscription remarks append it when within 100 characters). Links open only on click. Panel edits require a recent sign-in; omitted CLI flags keep existing values.

## Notices from the owner

```bash
meridian fleet notice set "Hello {name}: maintenance tonight" --until 2027-01-01T00:00:00Z --client person --yes
meridian fleet notice show --client person --json
meridian fleet notice clear --yes
```

Publishes one plain-text banner (up to 500 characters; up to 1,024 rendered) on connection pages and in apps supporting the `announce` header, with optional `{name}`, `{expires}`, `{days_left}`, `{used}`, and `{quota}` substitutions and optional UTC `--until` expiry. Managed in CLI, **Settings → Notice**, or `GET`/`PUT /api/notice`. Survives applies and snapshots; no push notification is sent.

## Default language

```bash
meridian fleet language ru --yes --json
meridian fleet language auto --yes --json
meridian client set person --language fa --json
meridian client set person --language default --json
```

Precedence: saved browser choice → person override (`--language`) → fleet default (`auto`, `en`, `ru`, `fa`, or `zh`). Under `auto`, pages follow the browser while app status remarks stay English. Managed in CLI, **Settings → Language**, or `GET`/`PUT /api/language` and `PATCH /api/users/NAME`; survives applies and snapshots.

## Preview an app's subscription format

```bash
meridian client preview person --user-agent "Hiddify/2" --accept application/json --json
meridian client preview person --user-agent "Hiddify/2" --suffix json --json
```

Explains the chosen format, first matched rule, included protocols, omitted endpoints (including `stale_client` update prompts for v2rayNG < 1.9.17 and abandoned NekoRay), and redacted headers — without exposing keys, URIs, or notes and without storing inputs or registering devices. Available via CLI, **Settings → Advanced**, or `POST /api/subscription/preview`. For custom `delivery.response_rules`, see [Response rules by app](/en/split-routing/#response-rules-by-app).

## Review changes for many people

In **People**, select rows (click **Select** in Simple view; checkboxes show directly in Detailed view; Tab/Space and Shift+Space work on keyboard; **Select all matching** spans pages) or run `meridian client bulk ACTION` / multi-name `meridian client remove NAME...`:

- A preview freezes exact people and row versions for **10 minutes** without writing anything; any concurrent change or inbound-capacity breach (> 10,000 active people per managed inbound) refuses the entire commit and names stale rows.
- Supported bulk actions: extend (days or calendar months; pending first-use durations extend without activating), set/clear expiry (must be future and before 2099 unless **No end date**), quota/reset, tag, device cap, renewal, enable, disable, reset period traffic, set access profiles, and delete.
- Commits apply atomically in one transaction and return a durable receipt (no notes or credentials). Reversible edits can be undone once within 10 minutes (`client bulk undo ID [--dry-run]`); deletion and traffic reset are irreversible. Bulk disabling, expiry, and deletion record the same per-node flow-block receipts as individual edits.
- `GET /api/people` supports `q`, `status`, `tag`, `profile`, `expires`, `quota`, `never`, `attention`, `lifecycle`, `sort`, `order`, `limit` (1–500), `cursor`, and returns `has_notes` (boolean) without returning note text or credentials.

## Access profiles

Named access profiles live in reviewed topology (`meridian profile add|set|remove|list`) while membership lives in the control service. The built-in `default` profile grants the whole fleet, including future exits. A person may belong to several profiles (grants combine); public endpoints sharing an authentication inbound share enforcement.

```bash
meridian profile add limited --grant exit:main --yes
meridian client set alice --profile limited --yes
```

- **Grant references:** `exit:ID`, `gateway:ID`, `inbound:...`, `endpoint:...`, or `--empty` (gateway bridge inbounds cannot be assigned).
- **Reviews & safety fences:** `client set --profile`, bulk **Set profiles**, `plan`, `apply`, `fleet import`, and `restore` all verify profile declarations and memberships against live service state (`access_profile_declarations_hash` / `expected_access_hash`) before writing, check delivery-policy compatibility across profiles, and refuse removing any profile still assigned to people. Once a fleet uses named profiles, Meridian remembers that fact (`access_profiles_used`) so an outage cannot silently bypass profile review.
- **Losing a grant:** removes the connection from subscriptions/pages and removes the person from that inbound; per-person flow-block receipts block new streams while keeping keys, URLs, and device registrations intact. Unresolved lost inbounds remain included in `GET /api/users/{username}/cut-off` and `--cut-off` reviews until confirmed blocked or restored.
- **Privacy:** membership is operator-private data (`people.private` required alongside `people.read` / `fleet.apply` / `people.batch`). Snapshots preserve memberships; `fleet export` carries only topology grants.

| Operation | Meaning |
| --- | --- |
| `GET /api/access-profiles` | Reviewed grants and private membership counts; `people.read` and `people.private` |
| `GET /api/users/{username}/access` | Effective inbounds and connections with `granted_by`; `people.read` and `people.private`, no credentials |
| `POST /api/access-profiles/preview` | Review a compiled `access_profiles` map and future `inbound_refs`; `fleet.apply` and `people.private`, no writes |
| `PATCH /api/users/{username}` | Set a nonempty `profiles` list with `people.edit`; omitted membership is preserved |

### Private person routing

To override the fleet or profile client-routing policy for one person, use `meridian client routing PERSON POLICY --yes` (`--inherit` clears it) or the **Routing & profiles** tab in the web panel. Person overrides beat matched app response rules, profile defaults, and the fleet default, survive applies and snapshots, and never appear in subscriptions or logs.

For full policy authoring, format capability tables, and offline destination explanations (`meridian fleet routing explain`), see [Split routing](/en/split-routing/).

| Operation | Meaning |
| --- | --- |
| `GET /api/delivery-policies` | Reviewed catalog and profile defaults; `delivery.read` |
| `GET /api/users/{username}/delivery-policy` | Private override and effective policy; `people.read` and `people.private` |
| `PUT /api/users/{username}/delivery-policy` | `{ "policy": "work", "confirm": false }` previews; confirm with its `review_hash`; `people.delivery`, `people.read`, `people.private`. Explicit `policy: null` inherits. |
| `POST /api/response-rules/test` | Transient app matcher; `delivery.test`, plus `people.read` and `people.private` with a person |
| `POST /api/delivery-policies/explain` | Offline first-match explanation; `delivery.explain`, plus `people.read` and `people.private` with a person |
