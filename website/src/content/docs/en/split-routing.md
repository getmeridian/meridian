---
title: Client Routing
description: Choose ru-split or full routing, define named delivery policies and DNS, and set per-app response rules.
---

## The problem

Meridian enables **server-side geo-blocking** by default: exits drop traffic to Russian domains (`geosite:category-ru`) and Russian IP ranges (`geoip:ru`). This keeps your VPS IP out of domestic service logs where it can be flagged and blocked (see [How Blocking Works](/en/how-blocking-works/)).

Without client-side split routing, Russian sites such as banks, Yandex, VK, and Gosuslugi fail to open while the VPN is connected.

## The solution: split routing on the device

Under the default split policy, the app sends local networks and matched Russian sites **directly** through the user's ISP, while all other public sites use the VPN:

```mermaid
%% caption: Under ru-split, matched Russian sites and LAN go direct from the device while other traffic uses the VPN; the exit geo-block stays on as a safety net.
flowchart LR
    App(["Device app<br>ru-split policy"]) -->|"LAN + matched<br>Russian sites/IPs"| Direct["Local ISP<br>(direct)"]
    App -->|"other public sites<br>(VPN tunnel)"| Exit["Exit server<br>(geo-block safety net)"]
    Exit -->|"allowed"| Internet((Internet))
    Exit -.->|"unmatched RU"| Drop["Dropped at exit"]
    class App accent
    class Direct ok
    class Exit ok
    class Drop danger
    class Internet muted
```

You keep both the server-side geo-block safety net and working domestic sites without unnecessary VPN load.

## How it works in Meridian

The default client policy is **`ru-split`**. Xray JSON, Mihomo, and Stash subscriptions send these destinations directly:

- Local and private ranges (`geosite:private`, `geoip:private`)
- `.ru`, `.su`, and `.рф` domains, plus `geosite:category-ru`
- Russian IP ranges (`geoip:ru`)

`sing-box` applies the same preset using inline rules for private IPs and the three Russian suffixes; it does not download geosite or geoip databases, so other Russian domains and IP ranges may still traverse the tunnel.

Both presets block QUIC (UDP 443) after direct rules so apps fall back to TCP. Under `ru-split`, Xray JSON sends recognized BitTorrent connections directly (peers see the device's public IP; encrypted peers and UDP DHT/uTP may still use the VPN). Under `full`, public peers use the VPN. Mihomo, Stash, and sing-box have no BitTorrent matcher.

### Choose a policy

| Policy | Routing on the device |
|--------|-----------------------|
| `ru-split` (default) | Private/LAN ranges and matched Russian destinations go directly; all other traffic uses the tunnel |
| `full` | All internet traffic, including Russian destinations, uses the tunnel; private/LAN ranges stay direct |

```bash
meridian fleet routing
meridian fleet routing set full --dry-run
meridian fleet routing set full --yes
meridian fleet routing set ru-split --yes
```

Running `meridian fleet routing` without arguments shows the active policy. Changing it edits topology, displays the review, and applies that exact review after confirmation. Pass `--yes` without a TTY or with `--json`; `--dry-run --json` returns the review without applying. Apps pick up the change at their next subscription refresh (6 hours by default via `delivery.update_interval_hours`) or a manual refresh. The setup wizard defaults to `ru-split`.

`fleet export` and `fleet import` store `delivery.client_routing: full` and omit the `ru-split` default (removing the field restores `ru-split`). The web panel shows the policy read-only under **Settings / General** along with the CLI command.

Plain Base64 link lists carry no routing rules; configure routing in those apps manually or import a structured subscription. Hiddify imports the sing-box document and follows its inline rules.

### Where the rules come from

The control service builds every structured subscription from one shared client representation. Client routing changes via [`meridian fleet routing`](/en/cli-reference/#meridian-fleet), exit egress overrides via [`meridian route`](/en/cli-reference/#meridian-route), and gateway rules via [Through a routing gateway](#through-a-routing-gateway).

## How the layers work together

| Layer | What it does | Protects against |
|-------|-------------|------------------|
| **Server-side geo-block** | Drops Russia-bound traffic at the exit | Foreign VPS IP appearing in Russian app and service logs |
| **Device split routing (`ru-split`)** | Sends matched Russian traffic directly from the device | Broken domestic apps, needless relay bandwidth, and RU-app IP reporting |
| **Domestic Realm relay (multihop)** | Enters through a Russian relay IP and forwards encrypted TCP to the exit abroad | Local ISP/TSPU seeing direct connections to the foreign exit IP or ASN |

Together, **`ru-split` + exit `--geo-block` + a domestic [Relay](/en/relay/)** protect your foreign exit IP from both directions: domestic apps and banks never see the foreign VPS IP in their logs (avoiding correlation and IP bans), while the local ISP only sees traffic to the domestic relay rather than direct dials to the foreign exit.

`full` changes client routing only. To open Russian sites through an exit, deploy that exit with `--no-geo-block` or update an existing exit with `meridian node set EXIT --no-geo-block`. To also reject recognized BitTorrent handshakes on the exit itself, see [Server-side BitTorrent blocking](/en/deploy/#server-side-bittorrent-blocking).

## Through a routing gateway

A routing gateway (configured via `meridian setup`) runs Xray in front of your exits and routes each request to an exit, an exit pool, **directly from the gateway**, or block. On a gateway inside Russia, direct rules open Russian sites from the gateway's Russian IP even for Base64 apps. Use `full` client routing so Russian traffic reaches the gateway instead of leaving directly from the device:

```mermaid
%% caption: With full client routing, a domestic routing gateway opens Russian sites directly from its own IP and forwards everything else to foreign exits.
flowchart LR
    Device(["Device app<br>full policy"]) -->|"all traffic"| GW["Routing gateway<br>(Xray in Russia)"]
    GW -->|"Russian zones,<br>category-ru, RU IPs"| Direct["Direct from gateway<br>(gateway RU IP)"]
    GW -->|"everything else"| Exit["Foreign exit<br>(or exit pool)"]
    Exit --> Internet((Internet))
    class Device accent
    class GW warn
    class Direct ok
    class Exit ok
    class Internet muted
```

In the wizard's routing step, match zones `ru, su, рф`, site list `category-ru`, and country `RU`, choosing **directly from the gateway** for each. Zone (`"match": "domain"`) and list (`"match": "geosite"`) rules match hostnames directly; a country rule makes the gateway resolve DNS first. In topology files, a direct rule uses `"action": "direct"` with no `target_ref`. First match wins.

Because this traffic leaves from the gateway, the exit's geo-block stays intact. Unlike a relay, the gateway is the egress host: Russian services see its IP and abuse reports go to its provider (see [Choosing Hosting](/en/hosting/)).

## DNS considerations

Xray JSON resolves unmatched hostnames through the VPN tunnel so foreign lookups do not leak to the local ISP. Under `ru-split`, Mihomo checks Russian IP ranges only for IP-addressed connections and avoids local DNS lookups for other domains. Enable DNS leak protection in your app if it exposes a separate toggle.

## Named policies and DNS

Define custom policies under `delivery.delivery_policies` in an exported fleet file and apply them with `meridian fleet import`. Set `delivery.default_policy` or run `meridian fleet routing set work --dry-run` and `meridian fleet routing set work --yes`. Built-in preset names (`ru-split`, `full`) cannot be replaced.

```json
{
  "delivery_policies": [{
    "id": "work",
    "preset": "full",
    "rules": [{
      "match": {"kind": "domain_suffix", "values": ["example.test"]},
      "action": {"kind": "block"}
    }],
    "dns": {
      "resolvers": [{"transport": "doh", "address": "198.51.100.53", "path": "/dns-query"}],
      "fake_ip": false
    }
  }],
  "default_policy": "work"
}
```

Replace the RFC 5737 documentation IP with your own resolver.

- **Access-profile defaults (`profile_policies`)**: maps profile names (including `default`) to policies; unmapped profiles inherit the fleet default. Multiple mapped profiles on one person must agree on the same policy. Single/bulk previews, `--dry-run`, undo dry runs, and `access.creation_settings` validation refuse conflicting profile defaults unless a saved person override resolves them. Picking a built-in preset via `fleet routing` clears a named fleet default; removing optional fields restores preset behavior.
- **Matchers (`match.kind`)**: `domain_suffix`, `domain_full`, `domain_keyword` (ASCII), pinned `geosite`, pinned `geoip`, `cidr`, `port` (`{"start": 8443, "end": 8445}`; omit `end` for one port), and `network` (`tcp` or `udp`). Values inside a match are alternatives; optional `network` and `ports` narrow the rule. Evaluation order is LAN bypasses, custom rules in written order, then the preset tail (first match wins). Stash encodes private ranges as `LAN` with `no-resolve`. Geosite attributes select literal keys in pinned data (for example `@!cn`).
- **Actions**: `{"kind":"proxy"}`, `{"kind":"direct"}`, `{"kind":"block"}`, or `{"kind":"exit","exit":"west"}`. Exit groups include eligible connections only; if a delivered profile lacks that exit, matching traffic is blocked and never falls back to another exit. Xray individual and fingerprint profiles retain their isolation.
- **DNS**: `transport: doh | dot | plain`, unicast IP `address`, and optional `port` (defaults 443, 853, 53). DoH takes a bounded `path`; plain DNS takes `protocol: udp | tcp`. Encrypted resolvers need a certificate valid for their IP. Hostname bootstrap, credentials, raw templates, and regexes are refused. Unsupported transports are omitted rather than downgraded to plain DNS.
- **Limits and geodata**: up to 128 rules per policy, 64 values per domain/IP match, 4 resolvers per policy, 64 policies per catalog; 64 KB (65,536 bytes) per policy and 256 KB (262,144 bytes) total catalog. Geodata names must exist in clients' pinned files; Meridian never adds remote rule-set fetching. Refresh subscriptions after applying changes.

**Published connections**: edit `delivery.connection_choices` in a fleet export, then review and apply with `meridian fleet import`. The fleet default caps protocols; named profile choices narrow this set for their members. A selected fingerprint replaces the primary on TLS connections and omits alternate copies. Omitting fingerprint retains existing variants. Multiple memberships intersect their explicit protocol choices; if explicit fingerprints conflict, TLS connections are omitted (UDP Hysteria2 is unaffected). Without this field, subscriptions stay unchanged. These choices do not change access grants or stop infrastructure listeners.

```yaml
delivery:
  connection_choices:
    profiles:
      foreign:
        protocols: [xhttp]
        fingerprint: edge
```


### Private person routing

Inspect or override one person's effective delivery policy without editing their account or node access:

```bash
meridian client routing person
meridian client routing person work --dry-run --json
meridian client routing person work --yes --json
meridian client routing person --inherit --yes
```

The console's person card uses the same reviewed flow and keeps drafts in memory. Effective policy precedence (highest to lowest):

1. Private person override
2. Matched app response rule
3. Agreeing access-profile defaults
4. Named fleet default
5. Fleet preset

Overrides survive applies, credential reissues, and encrypted snapshots; deleting the person removes them. Changes take effect on the app's next subscription refresh.

**Permissions and privacy:** reading requires `people.read` and `people.private`; assigning adds `people.delivery`; reading the catalog requires `delivery.read`. Existing API tokens keep their frozen grants, so issue a new token when adding a scope. Overrides are hidden without private permission and never appear in subscriptions, events, or reviewed intent. Previews write nothing; confirmation requires `review_hash` and must be re-run if the override, membership, or catalog changes.

| Operation | Meaning |
| --- | --- |
| `GET /api/delivery-policies` | Reviewed catalog and profile defaults (`delivery.read`) |
| `GET /api/users/{username}/delivery-policy` | Private override and effective policy (`people.read`, `people.private`) |
| `PUT /api/users/{username}/delivery-policy` | `{"policy": "work", "confirm": false}` previews; confirm with `review_hash`; `policy: null` inherits (`people.delivery`, `people.read`, `people.private`) |

## Preview and explain delivery

Preview compiled output per format or explain a specific destination offline:

```bash
meridian client preview person --suffix singbox --json
meridian fleet routing set work --dry-run --json
meridian fleet routing explain chat.example.test:443 --client person --format singbox --json
meridian fleet routing explain 198.51.100.10 --format xray-json --port 443 --network tcp --protocol other --json
```

`client preview` and the console's subscription preview show the effective policy, its source, ordered rules and DNS for every format, omitted features with reasons, and an optional Destination check. Xray previews distinguish individual and fingerprint profiles missing a requested exit. Shared rule numbers run across LAN bypasses, custom rules, and preset tail even when one policy rule serializes into multiple client entries.

`fleet routing explain` evaluates currently applied service settings and any optional private person override, returning the first matched rule and action (omit `--client` for the fleet default). It defaults to TCP and ordinary traffic (`--protocol bittorrent` provides synthetic evidence) and makes no DNS, reachability, or network calls. Geodata is read only from already-cached Xray archives matching Meridian's pinned hash; if an earlier rule needs a missing port or uncached geodata, the result is reported as unknown. Xray checks domains with `IPIfNonMatch` and sends unmatched names via the tunnel without local DNS routing; IP rules match IP-addressed connections. Live app reachability can still change which connection an automatic group selects.

| Format / apps | Destination rules | DNS | fake-IP | Via exit | BitTorrent |
| --- | --- | --- | --- | --- | --- |
| Xray JSON apps | All eight matchers | DoH, plain (public via auto group; LAN direct) | Omitted | Within delivered profile | Best-effort detection |
| Mihomo / Clash Meta | All eight | DoH, DoT, plain | Yes | Primary connections only | Omitted |
| Stash | All eight | DoH, DoT, plain | Native mode; custom omitted | Primary connections only | Omitted |
| sing-box / Hiddify | Inline domains, CIDR, ports, TCP/UDP, private IPs | DoH, DoT, plain | Yes | Supported connections only | Omitted |
| Base64 link apps | None | None | No | No | No |

`POST /api/delivery-policies/explain` takes `destination` plus optional `person`, `format`, `port`, `network`, and `protocol` (`delivery.explain`, plus `people.read` and `people.private` when `person` is set). Policy details and destination explanations in subscription previews also require private permission. Connection-page `/info` may expose `user.deliveryCapabilities` (format names, support flags, and omission codes only, kept in memory) without policy names, assignments, memberships, destinations, or endpoints.

## Response rules by app


Edit `delivery.response_rules` in a fleet export and apply via `meridian fleet import`. Rules run in written order and the first match supplies one action (actions do not accumulate). An empty list leaves existing subscription bytes unchanged. Rules travel in encrypted snapshots and appear read-only under **Settings / Advanced** in the console.

Each `match` requires `user_agent` and allows one optional `accept` condition (both must match). Conditions use `operator: equals | prefix | contains` with a nonempty case-insensitive literal `value` (1 to 256 characters). Forwarded IPs, device headers, authorization, regexes, and version comparisons are not supported. `User-Agent` and `Accept` are evaluated transiently and never stored or logged at any privacy level.

```yaml
delivery_policies:
  - id: mobile
    preset: full
response_rules:
  - name: legacy-desktop
    match:
      user_agent: {operator: prefix, value: "NekoRay/"}
    action: {kind: block}
  - name: mobile
    match:
      user_agent: {operator: prefix, value: "Hiddify/"}
      accept: {operator: contains, value: "*/*"}
    action:
      kind: format
      format: singbox
      policy: mobile
      headers:
        profile_title: "Meridian mobile"
        update_interval_hours: 12
        support_url: "https://support.example.test/help"
```

**Supported actions:**

- `format`: `browser`, `base64`, `xray-json`, `mihomo`, `stash`, or `singbox` (overrides suffix, `Accept`, and built-in detection; `browser` serves HTML at the base URL and account JSON with a nonempty suffix). May also include `policy` and `headers`.
- `policy`: selects a named policy and may include `headers` while keeping the built-in format.
- `headers`: overrides typed headers only while keeping the built-in format. Accepted fields: `profile_title` (1 to 100 chars), `update_interval_hours` (whole hours, 1 to 168), `support_url` (up to 2048 chars, absolute `https:`, `tg:`, or `mailto:` without credentials), and `announce` (up to 500 chars). Values must be single plain lines; title and announce are UTF-8 Base64-encoded. An empty `support_url` or `announce` clears the inherited header; omitted or `null` inherits. Other header names and control characters are refused.
- `block`: takes no other fields. Returns the exact unknown-token 404 (body and headers) for app documents and personal page files and registers no device. This is a delivery rule, not a substitute for account or access-profile enforcement.

App rules sit second in the [policy precedence](#private-person-routing) order, below private person overrides and above agreeing profile defaults. Membership reviews still refuse conflicting profile defaults unless a saved person override resolves them.

**Limits:** up to 64 rules and 64 KB (65,536 bytes) total; rule names up to 48 lowercase ASCII letters, digits, hyphens, or underscores. Duplicate names, equivalent conditions, and rules wholly shadowed by an earlier rule are refused (place narrow exceptions before broader prefixes).

### Test a request

```bash
meridian fleet response-rules test --user-agent "Hiddify/2" --accept "*/*" --json
meridian fleet response-rules test --user-agent "Hiddify/2" --accept "*/*" --client person --suffix json --json
```

This command evaluates applied service settings without fetching subscriptions, querying DNS, or writing state. It reports the matched custom or built-in rule, matched operators, format or refusal, effective policy and source, redacted header changes (empty string means removal), and reason. Pass `--client` to include private person and profile choices. Single-line input limits are 512 characters for `User-Agent` and 256 for `Accept`.

`POST /api/response-rules/test` accepts `user_agent`, `accept`, `suffix`, and optional `person` (`delivery.test`, plus `people.read` and `people.private` with `person`). The subscription preview under **Settings / Advanced** uses the same engine: leave Person blank to test fleet defaults, or enter a person to inspect entries, omissions, routing, and destination checks (drafts stay in memory).
