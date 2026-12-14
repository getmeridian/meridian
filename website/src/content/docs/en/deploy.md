---
title: Deploy VLESS Reality, XHTTP and Hysteria2 with Xray
description: Configure one VPS with meridian deploy. Set up SSH keys, choose IP or domain mode, verify traffic and back up your server.
sidebar:
  label: Deploy Guide
---

This guide covers every option of `meridian deploy`. If this is your first deployment, start with [Getting Started](/en/getting-started/).

## Basic deployment

```
meridian deploy 198.51.100.10
```

One server becomes both the control server (running Meridian's control service) and the exit that carries traffic. Meridian builds the same reviewed topology that [`meridian setup`](/en/cli-reference/#meridian-setup) produces and applies it with checkpoints. Before it prints "Done", it pushes real traffic through the delivered subscription.

Run `meridian deploy` without an IP and it asks for one. Add `--yes` to skip confirmations:

```
meridian deploy 198.51.100.10 --client-name alice --yes
```

## Password-only servers

Meridian logs in with SSH keys. Many VPS providers hand you only a root password, so when the server refuses your keys but accepts a password, an interactive `meridian deploy` asks:

```
→ This server accepts only a password. Create a key for Meridian and install it now? [y/N]
```

Answer `y` and type the password (hidden). Meridian creates its own key in `~/.config/meridian/ssh/meridian_ed25519`, adds it to the server's `authorized_keys`, checks that it logs in, saves it in the server profile, and carries on. The password is used for that one command and is never saved or logged. The host key is verified first, so the password only goes to the server whose fingerprint you accepted. `meridian setup` offers the same when you add a server.

Without a terminal, with `--yes`, or with `--json`, Meridian never prompts: it stops with the manual command instead. Install your own key once, then rerun:

```
ssh-copy-id root@198.51.100.10
```

Hardening turns password login off after deploy, so keep the key: later commands use it automatically.

## All flags

| Flag | Default | Description |
|------|---------|-------------|
| `--sni HOST` | (auto) | Camouflage target. Without it, deploy prefers a site in the server's own subnet, then `www.google.com`, `dl.google.com`, `www.cloudflare.com` |
| `--domain DOMAIN` | (none) | Your domain: XHTTP moves onto it and WSS is added, both through Cloudflare's CDN |
| `--self-steal` | off | Camouflage with your own domain (`--sni`, else `--domain`) instead of someone else's site (see [Your own domain](#your-own-domain-self-steal)) |
| `--hysteria2/--no-hysteria2` | on | Offer Hysteria2 on UDP/443 as the last fallback |
| `--fingerprint NAME` | chrome | TLS fingerprint clients present on Reality, XHTTP, and WSS (`chrome`, `firefox`, `safari`, `ios`, `android`, `edge`, `random`, `randomized`) |
| `--client-name NAME` | default | Name of the first client |
| `--display-name NAME` | (none) | Label for connection pages (e.g. "Alice's VPN") |
| `--icon EMOJI_OR_URL` | (none) | Page icon — emoji or image URL |
| `--color PALETTE` | ocean | Page color theme (ocean/sunset/forest/lavender/rose/slate) |
| `--user USER` | root | SSH user (non-root users need passwordless sudo) |
| `--ssh-port PORT` | 22 | SSH port, if not 22 |
| `--harden / --no-harden` | on | SSH key-only login, fail2ban, and UFW firewall. Use `--no-harden` on a server shared with other services |
| `--warp / --no-warp` | off | Send outgoing traffic through Cloudflare WARP |
| `--geo-block / --no-geo-block` | on | Block Russian domains and IPs on the server |
| `--telegram-proxy-domain DOMAIN` | (none) | Dedicated DNS-only domain for an optional [Telegram WEB proxy](/en/telegram-proxy/), or `auto` for a quick-test `sslip.io` address without a domain |
| `--telegram-proxy-carrier MODE` | https | Transport carrier for the Telegram WEB proxy: `https`, `https-lanes`, `websocket`, or `websocket-lanes` |
| `--no-telegram-proxy` | off | Disable and remove an existing Telegram WEB proxy on this exit |
| `--country CC` | looked up | Country shown in connection names, such as `DE`. Meridian looks it up from the address registry; set it if that is wrong |
| `--yes` | | Skip confirmation prompts |

Flags for scripts and UIs (`--json`, `--events`, `--request`, `--dry-run`) are described in the [CLI reference](/en/cli-reference/#meridian-deploy).

## Choosing a camouflage target

The camouflage target (SNI) is the website your server impersonates under Reality — normally a real TLS 1.3 site you **don't** own, so probes see that site's genuine certificate. For why SNI and ASN matching matter against DPI, see [How blocking works](/en/how-blocking-works/). To imitate a domain you own instead, see [Your own domain](#your-own-domain-self-steal).

The best target lives next to your server. A censor sees the SNI together with your server's IP; when the site's DNS really points into the same network, the pair looks like ordinary traffic, while a famous foreign site on a VPS address stands out.

Without `--sni`, a first deploy scans the server's own subnet for such sites (about a minute) and keeps those whose DNS points into the subnet and that pass Reality's TLS 1.3 and HTTP/2 check. Then it falls back to `www.google.com`, `dl.google.com`, and `www.cloudflare.com`. It uses the first target that real traffic passes through. `meridian node add` picks a neighbor the same way. A target you pass with `--sni` is never swapped; if traffic fails, deploy stops and tells you. A redeploy keeps the saved target.

To see the candidates yourself, scan the server's IPv4 neighborhood:

```
meridian scan 198.51.100.10
```

The scan runs a pinned, checksum-verified build of RealiTLScanner on the server and lists certificate domains it found nearby. Then deploy with your pick:

```
meridian deploy 198.51.100.10 --sni dl.google.com
```

To check one target by hand, run `meridian check 198.51.100.10 --sni HOST`. Avoid `apple.com` and `icloud.com` — their networks don't match VPS providers.

### Changing the target later

When `meridian test --probe` reports the camouflage SNI blocked, switch the exit to another target without redeploying. Meridian refuses `apple.com`, `icloud.com`, and `www.microsoft.com` (its certificate is too large for Reality), checks that the exit reaches the new site with TLS 1.3 and HTTP/2, shows the review, and applies it. The old name is replaced at once rather than kept alongside, because a Reality listener imitates exactly one site. Apps switch at their next subscription refresh (every 6 hours) or when the user refreshes the subscription. For a relay, use `meridian relay sni RELAY NEW_SNI`.

```
meridian node sni 198.51.100.10 www.cloudflare.com
```

### Your own domain (self-steal)

Instead of borrowing someone else's site, the server can imitate a domain you own. Point a DNS-only A record (grey cloud in Cloudflare, not proxied) at the server, then deploy with `--self-steal`:

```
meridian deploy 198.51.100.10 --sni www.example.com --self-steal
```

Meridian issues a Let's Encrypt certificate for the name and serves it from the server itself. A probe without the Reality key, or with any unknown SNI, gets that certificate and nginx's stock 404 page, the same as any nginx server with nothing published yet. The name resolves to this server and its certificate is genuine, so there's no mismatch to spot, and no outside site that can go down, change its certificate, or get blocked on its own.

Before changing anything, Meridian checks where the name points from the server. It stops when the name doesn't resolve (Let's Encrypt couldn't issue the certificate), and warns when it points somewhere else, such as Cloudflare's proxy.

With `--domain` and no `--sni`, the domain does both jobs: Reality imitates it, and XHTTP and WSS keep working behind it. A domain proxied through Cloudflare resolves to Cloudflare, though, so for self-steal plus the CDN use two names: a DNS-only one for `--sni` and a proxied one for `--domain`. `meridian node add` and `meridian node sni` take `--self-steal` too. Relays with their own SNI keep borrowing theirs.

### Camouflage target vs. domain

- **Camouflage target** (`--sni`) — a site Reality impersonates (borrowed by default, or your own DNS-only name with `--self-steal`).
- **Domain** (`--domain`) — your own domain pointed at the server for CDN-capable XHTTP and WSS paths. See [Domain mode](/en/domain-mode/) for DNS and Cloudflare setup.

## Telegram WEB proxy

Add a built-in Telegram proxy (`telemt` WEB mode) so people can connect Telegram without turning on a VPN app:

```bash
meridian deploy 198.51.100.10 --telegram-proxy-domain tg.example.com
# Quick test without a domain (uses an automatic sslip.io hostname):
meridian deploy 198.51.100.10 --telegram-proxy-domain auto
```

Meridian mounts the proxy behind a random secret `base_path`, keeps `/` as nginx's stock 404, and publishes live per-person `tg://webproxy` links on each connection page. Use `--telegram-proxy-carrier` to switch carriers, `--no-telegram-proxy` to remove it during redeploy, or `meridian node telegram-proxy` to manage it later. See the [Telegram WEB proxy guide](/en/telegram-proxy/) for trade-offs of `auto` vs. your own subdomain.

## Hysteria2

```
meridian deploy 198.51.100.10 --no-hysteria2
```

Every deploy offers Hysteria2 on UDP/443 with your domain's certificate, or the server's IP certificate without a domain. Its traffic is wrapped in salamander obfuscation, so censors see random UDP rather than QUIC. It helps on lossy or high-latency networks; where UDP is blocked, apps fall back to the TCP methods listed before it. `--no-hysteria2` turns it off. Hysteria2 doesn't pass through relays.

## Branding

Personalize connection pages so recipients know who set up their VPN:

```
meridian deploy 198.51.100.10 --display-name "Alice's VPN" --icon 🚀 --color sunset
```

- **`--display-name`** — shown in the page header and title
- **`--icon`** — an emoji or image URL shown at the top of the page
- **`--color`** — accent palette: `ocean` (default), `sunset`, `forest`, `lavender`, `rose`, `slate`

Branding is saved in `cluster.yml` and applies to every client's connection page.

## Redeploying

To redeploy, run the same command again. Meridian keeps the saved paths, keys, and users, so existing links keep working. A redeploy without `--sni` keeps the saved camouflage target.

At the end of every deploy, Meridian prints the exact redeploy command with your current settings. Running it again with different flags changes the server to match: adding or dropping `--domain` or `--no-hysteria2` adds or removes those paths.

`meridian deploy` only redeploys a server that is already an exit in your fleet. To add another server, use `meridian node add NEW_IP`. On a fleet that still runs the Remnawave panel, deploy offers to move it to the control service first (see [Moving from Remnawave](#moving-from-remnawave)).

## Edit the fleet as a file

To change several things at once, or to keep your fleet's layout in version control, export it, edit it, and import it back:

```bash
meridian fleet export > fleet.yml
$EDITOR fleet.yml
meridian fleet import fleet.yml
```

Import shows each change before anything happens:

```
  ~ exit-2 sni www.example.com -> www.example.org
  → Apply? [y/N]
```

The file uses saved server names and omits private keys, credentials, personal connection links, and transport paths. Servers it names must be saved first (`meridian server add`). See [`fleet import`](/en/cli-reference/#meridian-fleet) for what it refuses.

## Pre-flight check

Not sure a server is suitable?

```
meridian check 198.51.100.10
```

Checks the camouflage target, whether port 443 is free and reachable from outside, optional domain DNS, OS, disk space, and clock skew, without installing anything.

## Non-root deployment

```
meridian deploy 198.51.100.10 --user ubuntu
```

Commands run through `sudo`, so the user needs passwordless sudo.

## Local deployment

If you are logged into the server as root:

```
meridian deploy local
```

This skips SSH. `check local`, `scan local`, and `doctor local` work the same way, and once deployed, later commands on the server run locally too. Running Meridian from your own machine is still recommended, because `meridian test` needs an outside vantage point.

## Cloudflare WARP

WARP sends your server's outgoing traffic through Cloudflare, so websites see a Cloudflare address instead of your VPS IP.

```
meridian deploy 198.51.100.10 --warp
```

**When WARP helps:** sites that block datacenter IP ranges, or when you want to hide the VPS address from destination sites.

**When you don't need it:** most sites work fine without it, and it adds one hop (VPS → Cloudflare → destination).

Meridian installs the `cloudflare-warp` client in proxy mode (SOCKS5 on `127.0.0.1:40000`) and makes it Xray's outbound. Incoming connections are not affected. WARP is free and needs no Cloudflare account.

### WARP for some sites only

To send only chosen sites through WARP and keep everything else direct, add a route on the exit instead of turning WARP on for all traffic. Meridian sets up WARP on the exit the first time a route needs it:

```
meridian route add exit-1 --via warp chatgpt.com netflix.com
meridian route add exit-1 --via block geosite:category-ads-all
meridian route list
meridian route remove exit-1 warp
```

Values are domains (subdomains included), `geosite:NAME` lists, or `geoip:NAME` lists from the stock v2fly data files; one route holds one kind. `--via direct` does the opposite on a WARP exit: those destinations skip WARP. Routes apply in the order you added them, before the exit's default egress and before geo-blocking. These routes live on the server; they are separate from the client-side rules that send Russian sites direct on the user's device, and from routing-gateway rules, which can send traffic directly from a domestic gateway ([Split routing](/en/split-routing/#through-a-routing-gateway)).

### AI services

AI services (ChatGPT, Claude, Gemini, Cursor, and others) refuse some hosting addresses, and a session whose address jumps between countries, or briefly shows a home connection in Russia, can end in a logout or a suspended account. One route sends them all through WARP:

```
meridian route add exit-1 --preset ai
```

The preset is a single route named `ai` covering `geosite:category-ai-!cn`, `anthropic`, `openai`, `cursor`, and `google-gemini`; add `--via direct` to keep it on the exit's own address. WARP leaves in the exit's region, so keep AI users on exits in one country. A server route cannot catch traffic the device sends outside the VPN: on macOS, Happ may send traffic directly for a moment after the lid opens. If Google services still treat you as being in Russia, the "change the country associated with your account" request in Google Account help usually fixes it within hours.

## Geo-blocking

By default, the server blocks Russian domains (`geosite:category-ru`) and Russian IP ranges (`geoip:ru`) through the VPN so your VPS IP stays out of domestic service logs (see [How blocking works](/en/how-blocking-works/)). Turn it off with `--no-geo-block` (or later with `meridian node set EXIT --no-geo-block`), or keep the block and let devices reach local sites directly via [Split routing](/en/split-routing/).

## Server-side BitTorrent blocking

To reduce DMCA abuse complaints on exits hosted with strict providers (such as Hetzner in the EU), turn on Xray's native BitTorrent block per exit:

```bash
meridian node set exit-1 --block-bittorrent --yes
```

Turn it back off with `--no-block-bittorrent`. Meridian compiles this to a single Xray routing rule (`protocol: ["bittorrent"]` → `block`) evaluated before egress overrides using Xray's built-in route-only sniffing, with no extra blocker daemon.

**Limits:** Xray matches standard plaintext BitTorrent protocol handshakes. Protocol-encrypted peers (MSE/PE), UDP DHT/uTP traffic, and HTTPS trackers can still slip through. Combine it with the default `ru-split` client policy (which sends recognized BitTorrent peer traffic directly from Xray apps) and remind users not to torrent over the VPN.

## Custom egress address

When an exit server has a secondary IPv4 or IPv6 address assigned to one of its network interfaces (for example, a floating IP or separate outbound address), you can bind Xray's `direct` outbound to it so destination sites see that address instead of the server's ingress IP:

```bash
meridian node set exit-1 --egress-address 198.51.100.20 --yes
# Return to the host default:
meridian node set exit-1 --no-egress-address --yes
```

Meridian renders the address as `sendThrough` on the exit's `direct` outbound (locking DNS `domainStrategy` to `ForceIPv4` or `ForceIPv6` to match the address family), checks during preflight and server-baseline reconciliation that the IP is assigned to a host interface (`ip -o addr show`), and expects that IP in `meridian test`. If `--warp` is the exit's default egress, `sendThrough` only affects traffic taking the `direct` outbound (such as `--via direct` overrides).

## Client addresses

The control service never stores client IP addresses or connection logs. By default it keeps only lifetime traffic totals and last seen; see [Privacy](/en/privacy/) for opt-in daily history and device limits.

## Adding a relay

Add a domestic relay so users keep a way in if the exit IP is blocked (see the [Relay guide](/en/relay/)):

```
meridian relay add 203.0.113.10 --exit 198.51.100.10
```

## Web panel

The control service ships a single-owner web panel on a random secret path separate from shared connection pages. Run `meridian panel` to print its URL and initial 15-minute setup link (or `meridian panel --setup-link` to reset a lost password/authenticator). See [Web panel](/en/client-management/#web-panel) for everything you can manage from the browser.

## Backups

Your first deploy prints a one-time `AGE-SECRET-KEY-1…` recovery key — write it down and keep it offline away from managing computers. CLI changes save an encrypted snapshot on the machine that ran them; run `meridian backup pull` to capture newer web-panel edits. If the control server is lost, [`meridian restore`](/en/recovery/#control-server-lost) rebuilds it on a new server (see [Recovery](/en/recovery/)).

## Upgrades

Meridian manages every server binary without Docker or Watchtower. Updates are split into three clear layers:

1. **Local CLI (`meridian update`)** — upgrades only the `meridian` command on your computer. It never touches running servers.
2. **Fleet components (`meridian fleet upgrade`)** — updates your servers in one reviewed pass while keeping Reality keys, node identities, and user subscription links intact:
   - **`ctld`** is reinstalled in `/opt/ctld` from the CLI's pinned constraints.
   - **`netagent`** is staged over SSH and swapped atomically with automatic rollback if it fails to come back healthy.
   - **Xray (`netcore`) and `geoip.dat` / `geosite.dat`** roll out through signed desired-state documents (`binary_pin`), verified by SHA-256 (with `ctld` acting as a blob mirror if an exit cannot reach GitHub directly).
   - **Realm (`netfwd`) and `telemt` (`netweb`)** stay on their tested/selected versions by default; pass `--latest` to fetch the newest GitHub release and verify its SHA-256 before applying.
3. **OS security patches** — Debian/Ubuntu `unattended-upgrades` handles base system packages automatically.

Meridian intentionally avoids server-side auto-update daemons: every fleet upgrade is operator-initiated, shows a plan before touching servers, refuses accidental downgrades (version-skew guard), and verifies every downloaded archive against SHA-256. For co-hosting Meridian with other services on the same VPS, see [Sharing a VPS with other services](/en/architecture/#sharing-a-vps-with-other-services).

## Moving from Remnawave

Fleets deployed with earlier Meridian 4 betas run Remnawave and move to the control service in place without changing any user links:

```
meridian migrate
```

It backs up the panel database, migrates every client's keys, limits, expiry, and traffic, replaces node containers with `netagent`, verifies every subscription URL matches, and then removes Remnawave. Panel-only data (HWID lists, daily history, plugins) is omitted and disclosed in the review; interrupted runs resume safely. See [`meridian migrate`](/en/cli-reference/#meridian-migrate).
