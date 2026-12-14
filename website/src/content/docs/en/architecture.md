---
title: How Xray, nginx and the VPN panel work together
description: Follow a connection through Meridian 4 on port 443. See how the control service, SQLite database and Rust node agents work without Docker.
sidebar:
  label: Architecture
---

## Technology stack

- **VLESS+Reality** (Xray-core) — the primary protocol. It impersonates a real TLS website: anyone probing the server sees that site's genuine certificate (preferably a site hosted next to your server). Only clients with the right key enter the VPN tunnel.
- **XHTTP** (Xray-core) — a TLS path on your domain, or on the server's IP with a Let's Encrypt IP certificate when there is no domain.
- **WSS** (Xray-core) — a TLS path on your own domain, added in domain mode. With Cloudflare proxying the domain, it and XHTTP travel through the CDN and survive an IP block.
- **Hysteria2** (Xray-core) — the UDP/443 last resort for lossy networks, wrapped in salamander obfuscation so it doesn't look like QUIC. On by default (`--no-hysteria2` turns it off).
- **Telegram WEB proxy (`netweb`)** — optional [`telemt`](https://github.com/telemt/telemt) 3.5.17 in WEB mode on a dedicated hostname and random secret `base_path` (see [Telegram WEB proxy](/en/telegram-proxy/)). Unauthenticated requests and `/` hit a loopback stock-404 nginx decoy; `netagent` syncs per-person HMAC-derived secrets live from `ctld`.
- **Control service and web panel** — Meridian's own service (`meridian serve`, running as `ctld`) on the control server. It keeps users, traffic, revisions, privacy settings, and backups in one SQLite file, serves every subscription format and connection page, and hosts the built-in web panel (owner console). It runs as a systemd unit, with no Docker and no database server.
- **Node agent** — a small static Rust binary on every exit and routing gateway. It dials the control service over HTTPS on 443, verifies the signed document it receives, and runs Xray (and optional `netweb`) as separate services. Nodes open no management port.
- **nginx** — owns public TCP/443. Its stream module routes connections by SNI without terminating TLS; its http module terminates TLS for the control service, connection pages, subscriptions, domain paths, and optional Telegram WEB proxy vhosts. Certificates come from Let's Encrypt via [acme.sh](https://github.com/acmesh-official/acme.sh).
- **Realm** — the TCP forwarder on relay servers.
- **uTLS** — client connections copy a browser's TLS Client Hello (Chrome, with Firefox copies as backup entries), so they look like ordinary browser traffic.

The first reviewed deployment seeds subscription title, refresh interval, public owner contact, and server billing from fleet configuration; afterwards the panel and CLI edit them directly in the control service (even if an exit is offline), and later topology applies preserve those edits.

## Service topology

### Single server (`meridian deploy IP`)

```mermaid
%% caption: Single-server routing on TCP 443 and TCP 80.
flowchart TD
    Internet((Internet)) -->|TCP 443| Nginx["nginx stream<br>SNI router"]
    Nginx -->|"SNI = camouflage target"| XrayReal["Xray Reality<br>(netcore via netagent)"]
    Nginx -->|"no SNI / server IP"| NginxHTTP["nginx http<br>:8443"]
    NginxHTTP -->|/page-path/| Page["Connection pages"]
    NginxHTTP -->|/page-path/sub/| Sub["Subscriptions"]
    NginxHTTP -->|/secret-path/| Service["Control service (ctld)<br>console, API, agents"]
    Internet -->|TCP 80| NginxACME["nginx<br>ACME challenges"]
    class Nginx,Service accent
    class XrayReal ok
    class NginxACME muted
```

The public boxes in this diagram describe URL routes handled by `ctld`: the page-path root redirects legacy UUID links, while `/sub/` serves browser pages, app configs, and shared assets.

nginx stream **does not** terminate TLS. It reads the SNI from the Client Hello and forwards the raw TCP stream. The control service, connection pages, and subscriptions are served with a Let's Encrypt certificate for the server's IP (short-lived, renewed automatically).

Shared links use one address: `/<page-path>/sub/<token>`. Browsers receive the connection page; apps receive their configurations. The control service's web panel, API, and agent endpoint sit on a separate secret path that shared links never reveal.

The service renders each page, its `config.json`, and its manifest from current users, endpoints, branding, and exit countries. Every person has a page, including those added in the web panel. Person responses use `Cache-Control: no-store` and noindex; shared package assets use a content version under `/<page-path>/sub/~pwa/`. nginx supplies Referrer-Policy and compression, and the service supplies the page's CSP and other browser protections. Legacy `/<page-path>/<uuid>/` links redirect to the current subscription URL. Applying the upgrade retires the old page files and service workers.

### Domain mode

```mermaid
%% caption: Domain mode with Cloudflare CDN, UDP Hysteria2, and optional Telegram WEB proxy (netweb).
flowchart TD
    Internet((Internet)) -->|TCP 443| Nginx["nginx stream<br>SNI router"]
    CDN["Cloudflare CDN"] -->|TCP 443| Nginx
    Nginx -->|"SNI = camouflage target"| XrayReal["Xray Reality"]
    Nginx -->|"SNI = your domain"| NginxDomain["nginx http<br>(domain cert)"]
    Nginx -->|"SNI = tg proxy domain"| NginxTG["nginx http<br>(tg proxy cert)"]
    Nginx -->|"no SNI / server IP"| NginxHTTP["nginx http :8443<br>ctld, pages, subs"]
    NginxHTTP -->|"/xhttp-path (no domain)"| XrayXHTTP
    NginxDomain -->|/xhttp-path| XrayXHTTP["Xray XHTTP"]
    NginxDomain -->|/ws-path| XrayWSS["Xray WSS"]
    NginxTG -->|"/base-path/"| NetWeb["netweb<br>(telemt WEB)"]
    NginxTG -->|"/"| Decoy["Stock 404 decoy<br>(loopback)"]
    Internet -.->|"UDP 443 (salamander)"| XrayHy2["Xray Hysteria2"]
    class Nginx,NginxDomain,NginxTG accent
    class XrayReal,XrayXHTTP,XrayWSS,XrayHy2,NetWeb ok
    class Decoy muted
```

The VPN domain carries only the XHTTP/WSS paths, and an optional Telegram WEB proxy uses its own dedicated DNS-only hostname (`/` returns nginx's stock 404 decoy); the control service, web panel, and connection pages stay on the IP certificate.

### Relays

```mermaid
%% caption: End-to-end encrypted TCP forwarding through a domestic Realm relay.
flowchart LR
    Client([Client]) -->|TCP 443| Relay["Relay<br>(Realm / netfwd)"]
    Relay -->|raw TCP| Exit["Exit server<br>(abroad)"]
    Exit --> Internet((Internet))
    class Relay accent
    class Exit ok
```

A relay forwards raw TCP from a domestic IP to the exit's Reality listener. Encryption is end to end between client and exit; the relay never sees plaintext. Relays carry Reality only. `meridian setup` can also build multi-hop relay chains and routing gateways that pick an exit (or a health-checked pool of exits) by rule, or send matching traffic directly from the gateway.

### Control service and agents

```mermaid
%% caption: Control plane: every agent dials out to ctld over HTTPS on port 443.
flowchart LR
    CLI["meridian CLI<br>(your machine)"] -->|"HTTPS, API token"| Service["Control service (ctld)<br>(control server)"]
    Owner(["Owner's browser"]) -->|"HTTPS, password"| Service
    Agent1["netagent<br>(exit: netcore + netweb)"] -->|"HTTPS long poll"| Service
    Agent2["netagent<br>(routing gateway)"] -->|"HTTPS long poll"| Service
    Apps(["Client apps"]) -->|"subscription"| Service
    class Service accent
    class Agent1,Agent2 ok
    class CLI,Owner,Apps muted
```

Every connection points at the control service; nothing connects to a node. Each agent dials out over HTTPS on 443, waits for a new document, and reports what it applied and the traffic it counted. The control service signs every node document with the fleet's own key, and the agent refuses one that doesn't verify, so a forged or replayed document changes nothing. A new node joins with a single-use enrollment token that Meridian hands it over SSH, then holds a certificate from the fleet's own authority.

Traffic is counted once per report, even when a report is resent. By default the service keeps lifetime totals and last seen, without client IP addresses. Optional [Privacy](/en/privacy/) settings add daily person/server totals with retention and device fingerprints or full device details.

## How Reality works

1. Each exit has an **x25519 keypair**. Clients get the public key; the private key stays on the server.
2. The client connects on port 443 with a TLS Client Hello naming the camouflage target (e.g. `www.google.com`).
3. To an observer, this is an ordinary HTTPS connection to that site.
4. A **prober** without the key is passed through to the real site and sees its valid certificate.
5. A client with valid authentication gets the VLESS tunnel.
6. **uTLS** makes the Client Hello match Chrome's, defeating TLS fingerprinting.

See [How blocking works](/en/how-blocking-works/) for how DPI, active probing, and SNI/ASN checks interact with these layers.

## State model

- **Topology** — `~/.config/meridian/cluster.yml` holds reviewed servers, roles, protocols, routing, the service address and credentials, and durable apply state. People live in SQLite in the control service.
- **People** — the control service owns accounts, display names, credentials, status, limits, expiry and memberships in SQLite; CLI and console changes are immediate.
- **Revisions** — the control service records every reviewed apply: who made it, its plan, and whether it applied. `meridian fleet history` lists them.
- **Snapshots**: CLI changes save an encrypted snapshot on the computer that ran the command. Changes made in the panel can be newer than that copy. See [Recovery](/en/recovery/#control-server-lost).
- **Saved servers** — `~/.config/meridian/servers.json` holds SSH connection details.

## Plan and apply

Meridian compiles topology into firewall rules, nginx routes, certificates, Realm services, agents, node documents, endpoints and service settings. `plan` observes them and `apply` reconciles the reviewed hash with checkpoints and a service lease. People are created and removed directly through the service.

After the new plan converges, apply retires resources that left topology. All people remain service-owned. Loading an older version 4 fleet lifts its people into an adoption record: the next reviewed apply discloses the move, preserves existing accounts and creates any missing seeds after committing. The finish is safe to repeat. A control server moves through `restore` or leaves with `teardown`.

Clients' status, limits, and expiry belong to you, from the CLI or the web panel; applies never change them.

## Port assignments

| Port | Service | Scope |
|------|---------|-------|
| 443/TCP | nginx stream (SNI router) | Public |
| 443/UDP | Xray Hysteria2 (on by default) | Public |
| 80/TCP | nginx (ACME challenges) | Public |
| 8443 | nginx http (control service, pages, subscriptions) | Internal |
| 8444 | nginx http, PROXY-protocol listener | Internal |
| 3000 | Control service (web panel, API, agents, subscriptions, pages) | localhost |
| 10000+ | Xray Reality (per-exit) | host network, firewalled |
| 18000+ | nginx http TLS vhosts (domain, self-steal, Telegram WEB proxy) | localhost |
| 19000+ | `netweb` (`telemt` 3.5.17 WEB mode, optional per-exit) | localhost |
| 19500+ | nginx stock-404 decoy upstream for `netweb` (optional) | localhost |
| 20000+ | Xray WSS (domain mode, per-exit) | host network, firewalled |
| 30000+ | Xray XHTTP (per-exit) | host network, firewalled |

Backend Xray and `netweb` ports are reached through nginx; UFW blocks them from the internet. Agents only dial out, so no node opens a management port. Relay servers open only SSH and their listen port.

## Services

Unit and directory names are neutral, so a host reading `systemctl` or `/opt` sees nothing that names VPN or proxy software. `meridian check` and `meridian doctor` show the role behind each name. Servers need no Docker.

**On the control server:**
- `ctld` — the control service, `meridian serve` from a pinned install in `/opt/ctld`, on `127.0.0.1:3000` behind nginx

**On every exit and routing gateway** (the control server too, when it is also an exit):
- `netagent` — the node agent
- `netcore` — Xray, started and configured by the agent
- `netweb` — optional Telegram WEB proxy (`telemt` 3.5.17 WEB mode, exits only), configured and restarted by the agent

**On every relay:**
- `netfwd-*` — one Realm service per relay hop

The agent is a static binary for x86-64 and ARM64 servers. Meridian upgrades it in place when a new release brings a new build, and keeps the node's identity.

## Sharing a VPS with other services

Meridian runs natively without Docker, and it is safe to share a VPS with bots, APIs, or existing websites once you know which ports, files, and system settings it owns.

- **Use `--no-harden` on shared servers.** By default, Meridian hardens SSH (key-only login), installs fail2ban, and enables UFW with a default-deny incoming policy. Pass `--no-harden` on a shared host to leave your SSH config and firewall alone (you remain responsible for allowing TCP/UDP `443` and TCP `80`). Even with `--no-harden`, the baseline still installs required packages, ensures `nginx` ≥ 1.25, sets timezone `UTC`, enables BBR (`fq`), and configures APT `unattended-upgrades`.
- **Coexisting on port 443 and port 80.** `nginx` owns public `443/TCP` via its `stream` module (`ssl_preread on`), so another daemon cannot bind `443/TCP` directly. Co-host another HTTPS site or webhook by running your app on a free loopback port (for example `127.0.0.1:8080`) behind your own nginx vhost and routing its hostname in `/etc/nginx/stream.d/`. Meridian leaves your own files in `/etc/nginx/sites-enabled/` untouched and only disables an unmodified stock Debian/Ubuntu `default` site (verified by package checksum). Keep `meridian-v4-*.conf` files and the port-80 `meridian-v4-acme.conf` challenge handler intact so Let's Encrypt renewals keep working.
- **Avoid Meridian's internal ports and paths.** Do not bind services to `127.0.0.1:3000` (`ctld`), `8443`/`8444` (nginx internal TLS), `10085` (Xray gRPC API), `127.0.0.1:40000` (optional WARP SOCKS5), or the `10000+` / `18000+` / `19000+` / `20000+` / `30000+` ranges listed above. Keep other software out of `/opt/ctld/`, `/etc/ctld/`, `/var/lib/ctld/`, `/etc/netagent/`, `/usr/local/lib/netagent/`, `/var/lib/netagent/`, `/var/lib/netweb/`, `/etc/netfwd/`, and `/etc/ssl/meridian/`.
- **Systemd unit isolation.** `ctld.service` runs as a dedicated unprivileged `ctld:ctld` user with `ProtectSystem=strict`, `ProtectHome=yes`, `PrivateTmp=yes`, `NoNewPrivileges=yes`, `MemoryMax=256M`, and write access restricted to `/var/lib/ctld`. Optional `netweb.service` uses the same `ProtectSystem=strict` / `ProtectHome=yes` / `PrivateTmp=yes` sandbox (writable only in `/var/lib/netweb`). `netagent.service` enforces a built-in allowlist that writes only under `/etc/netagent/` and `/usr/local/lib/netagent/` and manages only `net*.service` units.

## Teardown

On the last controller, `meridian teardown IP` checks a confirmed off-server backup before deleting the live fleet database. It only removes verified Meridian resources and refuses ambiguous shared installations; it does not remove 3.x deployments.

## File locations

### On the control server
- `/opt/ctld/` — the control service's pinned install
- `/etc/ctld/config.json` — its configuration
- `/var/lib/ctld/` — its database (users, traffic, revisions, backup keys)
- `/etc/nginx/stream.d/meridian-v4-*.conf` — SNI routing
- `/etc/nginx/sites-available/meridian-v4-*.conf` — TLS sites and reverse proxy
- `/etc/ssl/meridian/` — certificates

### On each exit and routing gateway
- `/usr/local/bin/netagent` — the agent
- `/usr/local/bin/netweb` — optional `telemt` 3.5.17 static binary (when Telegram WEB proxy is enabled)
- `/etc/netagent/` — its enrollment, rendered Xray config, and optional `netweb.toml` (`0600`)
- `/var/lib/netagent/` — its keys, certificate, and state
- `/var/lib/netweb/` — optional `netweb` state directory
- `/usr/local/lib/netagent/` — Xray

### On each relay
- `/etc/netfwd/` — Realm configuration, run from `/usr/local/bin/netfwd` by `netfwd-*` systemd services. Relay hosts carry no Meridian-named units, paths, or firewall comments (`fw-*`)

### On your machine
- `~/.config/meridian/cluster.yml` — topology, control service access, keys
- `~/.config/meridian/cluster.yml.bak` — backup taken before destructive operations
- `~/.config/meridian/servers.json` — saved SSH servers
- `~/.config/meridian/setup.json` — `meridian setup` progress (no secrets)
- `~/.config/meridian/snapshots/` — encrypted snapshots of the control service
- `~/.config/meridian/device.key` — this machine's key for those snapshots
- `~/.config/meridian/ssh/meridian_ed25519` — managed SSH key, when generated
- `~/.config/meridian/cache/` — update-check cache

The directory follows `$XDG_CONFIG_HOME` when it is set, and `MERIDIAN_HOME` overrides it. While `~/.config/meridian/` doesn't exist, Meridian also uses `~/.meridian-v4/` or `~/.meridian/` when either holds a fleet (it has a `servers.json`). Meridian 3.x state in `~/.meridian/` is never touched.

Several fleets can share one machine as contexts (`meridian context`). That directory is the `default` context; another context keeps its own `cluster.yml`, backup, `servers.json`, `setup.json`, snapshots, and device key in `contexts/NAME/`, while the SSH key, the update-check cache, the language choice, and the local Xray runtime stay shared. `--context`, then `MERIDIAN_CONTEXT`, then the saved `current-context` choose one; `MERIDIAN_HOME` pins a single fleet.

## Access profiles

Named access profiles are part of reviewed topology and compile to stable authentication-inbound references. The service owns membership in a separate table and activates one canonical grant map for node composition, delivery, and previews. Applies preserve membership; the default profile grants the whole fleet. Public aliases sharing an inbound share enforcement. Losing access uses the existing generation-bound flow-block receipts, without storing connection observations.


## Delivery policies

Reviewed delivery intent owns named, bounded destination rules and DNS choices. One client representation compiles Xray JSON, Mihomo, Stash, and sing-box; Base64 cannot carry those settings. Fleet and access-profile defaults use the same resolver, with conflicting profile defaults refused. LAN handling and fingerprint isolation remain explicit. Clients use their already-installed pinned geodata, without remote rule-set fetching. See [Client routing](/en/split-routing/).

- **App response rules** — reviewed `delivery.response_rules` select formats, refusals, typed headers, and app policy overrides before the built-in selector. The service, CLI tester, and console preview share one pure decision and the delivery-policy resolver; request headers stay transient.
