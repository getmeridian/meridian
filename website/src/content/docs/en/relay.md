---
title: Relay Nodes
description: Route traffic through a domestic server for IP-blocking resilience.
---

## What relays solve

When an exit server's IP gets blocked, users lose direct access. A relay places a domestic entry point in front of the exit:

```mermaid
%% caption: Realm forwards raw TCP from a domestic IP to the exit's Reality listener; end-to-end encryption stays between client and exit.
flowchart LR
    Client(["Client app"]) -->|"Reality TLS<br>TCP 443"| Relay["Domestic relay<br>(Realm TCP forwarder)"]
    Relay -->|"raw TCP<br>no plaintext"| Exit["Exit server<br>(abroad, Xray Reality)"]
    Exit --> Internet((Internet))
    Client -.->|"XHTTP / WSS / Hysteria2<br>stay on exit"| Exit
    class Client accent
    class Relay warn
    class Exit ok
    class Internet muted
```

Observers see traffic going to a domestic IP. The relay forwards raw TCP without terminating TLS, so encryption remains end to end between client and exit and the relay never sees plaintext. See [How Blocking Works](/en/how-blocking-works/) for when relays help over CDN fallback.

## How relays work

A relay runs [Realm](https://github.com/zhboner/realm), a small zero-copy TCP forwarder, listening on port 443 (configurable) and forwarding to the exit's Reality listener. A relay-only host runs no node agent or control service; Meridian manages it over SSH.

Relays carry **Reality** traffic only. XHTTP, WSS, and Hysteria2 stay on the exit's own IP and domain in the same subscription.

## Deploy a relay

Deploy the exit first, then attach a relay:

```bash
meridian relay add 203.0.113.10 --exit 198.51.100.10
```

Meridian updates your topology and applies four steps:

1. Prepares the relay (packages, BBR, SSH hardening, and a firewall opening only SSH and the relay port).
2. Installs version-pinned, SHA256-verified Realm as a systemd service.
3. Points the relay at the exit's Reality listener.
4. Publishes the relay in every client's subscription.

### Flags

| Flag | Default | Description |
|------|---------|-------------|
| `--exit/-e EXIT` | (required) | Exit server IP or name |
| `--name NAME` | (auto) | Friendly name for the relay (for example `ru-moscow`) |
| `--port/-p PORT` | 443 | Listen port on the relay server |
| `--sni HOST` | exit's target | Reality camouflage target for this relay; omit to inherit the exit's |
| `--user/-u USER` | root | SSH user on the relay |
| `--ssh-port PORT` | 22 | SSH port on the relay server |
| `--yes/-y` | | Skip confirmation prompts |

### Example with all options

```bash
meridian relay add 203.0.113.10 --exit 198.51.100.10 --name ru-moscow \
  --port 443 --sni dl.google.com --user ubuntu --ssh-port 2222 --yes
```

## How clients connect

Existing clients receive the relay on their next subscription refresh, and connection pages list it immediately. New clients get it automatically:

```bash
meridian client add guest
```

## Manage relays

```bash
meridian relay list                       # all relays
meridian relay list --exit 198.51.100.10  # relays for one exit
```

Verify each hop over SSH (Realm running, hop-to-hop reachability, public port open), then test real traffic end to end:

```bash
meridian check 203.0.113.10
meridian test
```

`meridian check` also measures each leg by downloading the exit's camouflage site through the next hop with the client SNI, reporting connect time, time to first byte, and bytes transferred. A transfer that freezes between roughly 8 and 32 KB signals throttling on that leg (reported as a warning; move the relay to a host on another provider or ASN). If the camouflage site's home page is smaller than 32 KB, the leg check reports inconclusive rather than passing. See [How Blocking Works](/en/how-blocking-works/).

To replace a relay's camouflage SNI (for example after `meridian test --probe` flags it as blocked), change it in place. Meridian verifies exit reachability, shows the review, and applies it; the old name stops immediately, and apps switch on their next subscription refresh (every 6 hours) or manual refresh. Pass the exit's own SNI to make the relay follow the exit again:

```bash
meridian relay sni 203.0.113.10 dl.google.com
```

To retire a relay, remove the chains through it. Meridian confirms what will be deleted, removes the Realm service, firewall rules, and published endpoints, and clients drop it on their next subscription refresh:

```bash
meridian relay remove 203.0.113.10
```

## Multiple relays

Attach several relays in different cities or networks to the same exit:

```bash
meridian relay add 203.0.113.10 --exit 198.51.100.10 --name ru-moscow
meridian relay add 203.0.113.11 --exit 198.51.100.10 --name ru-spb
```

Clients receive every relay in their subscription. For multi-hop relay chains, use `meridian setup`.

## One relay for multiple exits

A single domestic relay server can forward to several exits by assigning each additional exit its own `--port`:

```bash
meridian relay add 203.0.113.10 --exit 198.51.100.10 --name ru-moscow
meridian relay add 203.0.113.10 --exit 198.51.100.11 --port 8443 --name ru-moscow-nl
```

Each exit gets an isolated Realm service and firewall rule on the relay and a separate endpoint in client subscriptions. Manage one exit's chain without affecting the others by passing `--exit` (or the chain ID from `meridian relay list`):

```bash
meridian relay sni 203.0.113.10 dl.google.com --exit 198.51.100.11
meridian relay remove 203.0.113.10 --exit 198.51.100.11
```

### Trade-offs of sharing a relay

- **Extra exits cannot use port 443.** Realm forwards raw TCP without inspecting TLS SNI, so only one exit can listen on port `443` per relay server; every additional exit needs a different `--port` (such as `8443`, `2053`, or `2083`).
- **Non-443 ports are easier to filter.** Strict mobile, corporate, or hotel firewalls may block or throttle non-443 TCP, and traffic to high ports blends in less with normal HTTPS than port `443`. Put your primary exit on `443`, and use separate relay VPSes if every exit must listen on `443`.
- **Single point of failure.** If the shared relay's IP is blocked or the VPS goes down, every exit routed through it loses that entry point at the same time.

## Mobile whitelists

During strict mobile internet restrictions in Russia, operators sometimes allow only an approved list of sites and addresses. Rules vary by operator, region, and week, and no list is published. Meridian does not detect or track whitelists; this section covers what you can configure manually.

### What deployers report

- **Checks vary by operator.** Some networks filter only by announced SNI, where a direct Reality path with an allowed name can pass. Others check destination IP as well, requiring an allowed first-hop address.
- **Domestic cloud IPs are the usual first hop.** Allowlisting varies by subnet even within one provider, and providers may restrict private accounts, server recreation rates, or bandwidth.
- **Foreign CDN IPs are rarely allowed on mobile.** Use [Domain Mode](/en/domain-mode/) through Cloudflare for home broadband fallback, not mobile whitelists.
- **The relay-to-exit link can also break.** A reachable domestic relay can still lose its foreign route to the exit.

### Sites on Russian CDNs

Sites behind some Russian CDNs inherit the CDN's whitelist status. October 2026 reports include **Beeline, EdgeCenter, Beget, Timeweb, and Yandex**. Test any candidate while restrictions are active; results vary by operator, region, and subnet.

An allowed SNI helps where the operator checks names only. Where destination IPs are also checked, the relay's IP must be allowed too: borrowing a CDN site's name does not place Realm behind that CDN.

### Public whitelist lists

The community tracks candidates as `WHITE-SNI-RU` and `WHITE-CIDR-RU` in [igareck/vpn-configs-for-russia](https://github.com/igareck/vpn-configs-for-russia). Treat them as test candidates, not official lists. Meridian never fetches these lists or contacts any whitelist service.

### A relay on an allowed address

Rent a small domestic VPS on an address that passes your users' mobile networks (see [Choosing Hosting](/en/hosting/)). Only a live test from that mobile network during restrictions proves reachability. Add it with an allowed SNI:

```bash
meridian relay add 203.0.113.10 --exit 198.51.100.10 --name ru-mobile --sni allowed.example.com
```

With `--sni`, only this relay's subscription entry announces that name. Meridian creates a dedicated listener on the exit (reachable only from the relay's last hop) with a Reality listener using the same keys. Only that name enters Reality; unauthenticated probers are passed through to the real site and see its genuine certificate. The exit's own camouflage target is unchanged. The exit must reach the site over TLS 1.3 and HTTP/2. Change it later with `meridian relay sni RELAY NEW_SNI`.

Verify the relay from your machine, then test on a real device on the restricted mobile network (`meridian test` from your laptop cannot observe a mobile operator's whitelist):

```bash
meridian check 203.0.113.10
meridian test
```

### Pick an exit SNI

`--sni` on `meridian deploy` and `meridian node add` sets the exit's direct Reality camouflage target. The site must support TLS 1.3 from the exit, and deploy verifies real traffic through it before finishing. Pre-check candidates with `meridian check IP --sni HOST`. On SNI-only mobile filters, an allowed name may pass directly; test each candidate on the target operator.

### What Meridian doesn't do

- Does not detect whether a relay IP is whitelisted or whether restrictions are active.
- Does not configure domestic CDN fronting (domain mode targets Cloudflare).
- Relays carry Reality only; XHTTP, WSS, and Hysteria2 remain on the exit.
- Does not tunnel through third-party calling or messaging platforms.

## Troubleshooting

### Port conflict

Another process holds the relay's listen port. Inspect with `ss -tlnp sport = :443` and stop it, or choose another port with `--port 8443`.

### Firewall blocking

Open the relay port in your cloud provider's firewall or security group in addition to UFW.

### Exit unreachable

A domestic relay can stay reachable while its foreign route to the exit fails, leaving users "connected, nothing loads." Check both hosts from your managing machine, then test both routes:

```bash
meridian check 203.0.113.10  # relay services and link toward exit
meridian check 198.51.100.10  # exit services, camouflage target, and DNS
meridian test 203.0.113.10   # real traffic through the relay
meridian test 198.51.100.10  # real traffic directly to the exit
```

If the exit passes and direct traffic works while the relay hop check fails, investigate the relay provider's foreign route or firewall. If the exit's services or DNS fail, fix the exit first. On networks that block direct tests, rely on the server-side hop checks to pinpoint the break. Keep a second relay on another provider, or a second exit, so one broken foreign route does not take down every path.

### Relay service not running

Relay hosts use neutral names (`netfwd-*` systemd units, `/etc/netfwd/` configs) with no Meridian, Realm, or relay labels on disk:

```bash
systemctl list-units 'netfwd-*'
journalctl -u 'netfwd-*' --no-pager -n 20
```
