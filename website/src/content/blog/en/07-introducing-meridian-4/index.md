---
title: "Meridian 4: a well-configured VPN server in one command, without Docker"
description: "Deploy a hardened VLESS+Reality, XHTTP, Hysteria2, and Telegram WEB proxy server with a built-in web console, outbound-only Rust agent, SQLite control plane, and one-tap links on a 1 GB VPS."
date: 2026-12-12
author: "Meridian Team"
category: release
tags:
  - meridian-4
  - release
  - architecture
  - self-hosted
  - telegram-proxy
  - rust
readingTime: 9
featured: true
heroAlt: "Meridian 4 compass-keyhole emblem routing traffic streams across native exits"
---

> **TL;DR:** [Meridian](/) is an open-source CLI that turns a fresh Debian or Ubuntu VPS into a hardened, censorship-resistant VPN (VLESS+Reality, XHTTP, Hysteria2, plus optional Telegram WEB proxy) with a built-in web console and one-tap personal connection pages for family and friends. **Meridian 4** drops Docker, PostgreSQL, Valkey, and external panels completely: the whole stack runs natively on a **1 GB RAM / 1 vCPU VPS** via one SQLite-backed control service (`ctld`), an outbound-only Rust node agent (`netagent`), Xray, and nginx.

Most self-hosted proxy stacks start simple and quietly turn into a small datacenter. You rent a cheap VPS to help five people reach the open internet, and an hour later you are babysitting a Docker daemon, a PostgreSQL container, a Valkey cache, a separate subscription service, hand-written reverse-proxy rules, and an admin panel that wants 2 GB of RAM before a single client connects.

Meridian 4 takes the opposite path. We removed Docker, PostgreSQL, Valkey, and external panel dependencies from every server role. A complete Meridian 4 control server and exit now runs natively on a fresh Debian or Ubuntu VPS with 1 GB of RAM and 1 vCPU, using one built-in control service backed by a single SQLite file, a static Rust node agent, Xray, and nginx.

This post walks through what changed, why the architecture is dramatically smaller and safer, what new capabilities come with it, and how Meridian 4 compares honestly with the other self-hosted tools you can run today.

## One port, zero Docker, and a native control plane

On a fresh VPS, `meridian` (or `meridian setup`) opens a guided terminal wizard, connects over SSH (automatically generating and installing an `ed25519` key if the provider only gave you a root password), scans the server's own subnet for a believable Reality camouflage neighbor, hardens SSH and UFW, and deploys four tight native components:

- **`ctld` (the control service):** a single Python process using the standard library HTTP server and one SQLite database in WAL mode. It serves the owner web console, the personal connection pages, the subscription endpoints, and the fleet API on `127.0.0.1:3000`.
- **`netagent` (the Rust node agent):** a small static Rust binary running on every exit and routing gateway. It dials **out** to `ctld` over HTTPS on port 443 using mTLS and verifies Ed25519-signed desired-state documents before touching Xray or `telemt`. Exits open zero inbound management ports.
- **`netcore` (Xray-core):** carries VLESS+Reality, XHTTP, optional WSS in domain mode, and Hysteria2 on UDP 443 with salamander obfuscation.
- **`nginx`:** owns public TCP 443, routes raw TLS streams by SNI without decrypting Reality, terminates short-lived Let's Encrypt IP certificates for the console and connection pages, and answers every unknown path with a plain stock `404` decoy (`access_log off`, `server_tokens off`).

Click through the traffic types below to see how one TCP 443 port handles clients, censor probes, family links, and Telegram traffic at the same time:

<!-- demo:sni-demux -->

Dropping Docker does more than cut memory usage. Docker writes its own `iptables` rules for published ports that execute ahead of UFW, which is how countless self-hosted panels end up accidentally exposed to the public internet. In Meridian 4, every internal listener binds to `127.0.0.1` inside hardened systemd units (`NoNewPrivileges=yes`, `ProtectSystem=strict`), and UFW is the single source of truth for inbound traffic.

## Tiny footprint across every server role

Because there is no container runtime, no PostgreSQL server, and no Redis or Valkey daemon competing for memory, every server role shrinks to the bare minimum it actually needs:

- **Control server + exit:** runs comfortably on a 1 GB RAM / 1 vCPU VPS (with at least 2 GB of free disk for pre-flight checks and logs).
- **Additional exits (`meridian node add`):** run only `netagent`, `netcore`, `nginx`, and optional `netweb`. No control service, no database, no Python runtime, and no inbound management port.
- **Domestic relays (`meridian relay add`):** run a single static `Realm` binary (`netfwd`) that forwards raw TCP straight to an exit's Reality listener. No Docker, no nginx, no Xray, and zero keys on disk.

Switch roles below to compare what actually runs on your VPS under Meridian 4 against a typical containerized panel stack:

<!-- demo:footprint -->

## Outbound-only fleet control, fences, and safe resumes

Managing one server by hand is easy until you have three exits, two relays, a routing gateway, and fifteen relatives whose links must never break during an update. Meridian 4 separates two kinds of state on purpose:

1. **Fleet topology lives in `cluster.yml` on your computer.** Servers, roles, protocol paths, relays, access profile declarations, and routing rules are compiled locally by a pure compiler with zero I/O. `meridian plan` observes live servers and computes a cryptographic `plan_hash` and `review_hash`. `meridian apply` executes that exact plan and checkpoints every action locally, so a dropped laptop connection or cancelled run resumes cleanly instead of leaving half-built configs behind.
2. **People, quotas, expiry schedules, and live traffic live in `ctld`'s SQLite database.** Adding a relative, rotating a leaked link, or pausing an account takes effect immediately from either the CLI or the web console without touching `cluster.yml` or running a topology apply.

To keep multi-machine setups safe, `ctld` maintains a compare-and-swap generation fence. If you switch laptops and forget to sync, a stale copy of `cluster.yml` refuses to apply over newer fleet state. Even better, every exit's `netagent` enforces client expiry locally on disk, so an expired or revoked link stops working even if the control server is temporarily unreachable.

Step through the full lifecycle from your terminal to a relative's phone:

<!-- demo:outbound-fleet -->

## Built-in Owner Console: calm by default, deep when needed

Run `meridian panel` to print your web console address. The console lives on a random secret HTTPS path completely separate from shared family links, and the server holds zero SSH keys, so even a compromised browser session cannot SSH into your fleet.

Sign-in starts with a 15-minute one-time setup link and supports both TOTP authenticator apps and up to **10 WebAuthn passkeys** verified locally on the server. Once inside, you choose between two modes:

- **Simple view (default):** Overview, People, Servers, and Settings, designed for managing family and friends from a phone or laptop without noise.
- **Detailed view:** adds Revisions history, Scoped API tokens, 30-day traffic charts, and live **24-hour Server Capacity** graphs (CPU load, RAM usage, host RX/TX rates, and Xray memory/uptime stored in 168-hour SQLite rollups).

Day-to-day administration also gained practical guardrails:

- **Flexible quotas and schedules:** daily, weekly, calendar-monthly, or rolling anniversary (`month_rolling`) traffic resets, first-use `--duration` countdowns, and automatic renewals.
- **Bulk operations with undo receipts:** extend, pause, tag, or update profiles across dozens of people with a frozen preview and a 10-minute `meridian client bulk undo` receipt if you change your mind.
- **Privacy controls and zero-PII metrics:** tune device tracking (`off`, `private`, `full`) and history retention (`meridian privacy set`), and mint a dedicated `metrics.read` token for a Prometheus 0.0.4 `/metrics` endpoint that exposes fleet health without leaking usernames or personal identifiers.

## Connection Page PWA: built for non-technical relatives

Every person gets one personal URL (`/<page-path>/sub/<token>`). Open it in a browser and it renders a clean four-language web app (English, Russian, Persian with full RTL, and Chinese) that detects their device, recommends the right client (Happ, FlClashX, Clash Mi, or Throne), and imports the subscription with one tap or a local QR code. Paste that same URL into a VPN app and it serves native Xray JSON, Mihomo, Stash, sing-box, or Base64 configs automatically.

Two details matter in real censored networks:

1. **Built-in 96 KB self-check:** when someone calls saying "it stopped working," they tap **Check my connection** right on their page. It checks device clock skew (warning above 60 seconds), streams a 96 KB incompressible probe to detect TSPU-style 14 to 24 KB throttling freezes, tests subscription reachability, and copies a link-free diagnostic report they can paste into any messenger.
2. **Strict `no-store` privacy:** shared shell assets load cleanly without external requests, while personal tokens, account details, and config JSON are sent with `Cache-Control: no-store` and `noindex` so sensitive links are never persisted in browser or service-worker caches.

## Optional Telegram WEB proxy without installing a VPN app

Sometimes a relative only needs Telegram to stay reachable and does not want to run a full VPN on their phone all day. Meridian 4 can run `netweb` (`telemt` 3.5.17 in WEB mode) natively alongside Xray on any exit, sharing TCP 443 through nginx SNI routing.

You can attach a dedicated DNS-only hostname in three ways:

- **Your own subdomain** (recommended, independent of your VPS IP).
- **A free Public Suffix List DDNS hostname** such as `dynv6.net`, `dpdns.org`, or `duckdns.org`, which gets its own Let's Encrypt certificate quota.
- **Zero-setup quick test (`--telegram-proxy-domain auto`)** via hyphenated `sslip.io` when you want to verify Telegram reachability in two minutes before buying a domain.

Each person automatically gets a unique HMAC-derived 16-byte secret synced live by `netagent` whenever you add, pause, rotate, or remove them. Unauthenticated visitors hitting `/` or guessing paths land on a loopback stock `404` decoy with access logs turned off, and their personal Connection Page shows a **Telegram only** one-tap card for official iOS, Android, and Desktop apps.

## Smart routing, access profiles, and encrypted disaster recovery

Meridian 4 also ships the operational features you usually only discover you need six months after deploying:

- **Split-routing and AI presets:** `ru-split` keeps local sites direct while blocking QUIC on UDP 443 so browsers fall back reliably. Need ChatGPT, Claude, Gemini, or Cursor to exit through Cloudflare WARP on a specific VPS? One command (`meridian route add EXIT --preset ai --via warp`) sets it up.
- **Routing gateways and health-checked exit pools:** put a gateway in front of multiple exits and steer traffic by domain, `geosite:`, or country rule to a single exit, a health-checked pool, direct egress, or block.
- **Access profiles and delivery policies:** declare named access profiles (`meridian profile`) to control which exits or endpoints each group sees, and compile custom `delivery_policies` and `User-Agent` app response rules from a single intermediate representation into Xray, Mihomo, Stash, and sing-box using pinned geodata (no remote rule-set fetches at runtime).
- **`age`-encrypted backups and one-command restore:** every CLI change pulls an `age`-encrypted snapshot sealed to your device key plus an offline recovery key (`meridian backup recovery-key`). If a control server is lost or seized, `meridian restore --to NEW_IP` rebuilds the entire fleet with fresh CA and signing keys while keeping your users' links intact.

## How Meridian 4 compares to existing self-hosted panels

No tool fits every operator. Here is how Meridian 4 stacks up honestly against the other widely used self-hosted options:

| Tool | Runtime stack | Typical first-server size | Multi-server model | Best fit |
|---|---|---|---|---|
| **Meridian 4** | Native `ctld` + SQLite, Rust `netagent`, Xray, nginx, optional `telemt` + Realm | 1 GB RAM / 1 vCPU (zero Docker) | Outbound-only signed `netagent` + reviewed `plan`/`apply` | Hardened Reality/XHTTP/Hysteria2 fleets, family sharing, relays, Telegram WEB proxy, reproducible config |
| **3x-ui** | Go binary or Docker + SQLite | 512 MB - 1 GB RAM | Panel + multi-node | Maximum protocol variety (VMess, Trojan, WireGuard, Shadowsocks) managed directly in a browser |
| **Remnawave** | Docker Compose, PostgreSQL, Valkey, Node panel + reverse proxy | 2 GB+ RAM / 2 vCPU | Panel + Docker nodes + squads | Operators who want every Remnawave knob and already maintain their own Docker and reverse proxy |
| **Marzban** | Docker + SQLite/MySQL/Postgres | 1 - 2 GB RAM | Panel + Marzban Node | Established Docker Xray deployments with existing automation |
| **Hiddify Manager** | Multi-service installer (Xray + sing-box + 20+ presets) | 2 GB RAM | Single or multi-domain | Widest all-in-one protocol toolbox with its own client app |
| **Amnezia / Outline** | Desktop app -> Docker containers over SSH | 1 GB RAM | Per-server in app | Zero-terminal setup or WireGuard / AmneziaWG / router configs |

For a deeper side-by-side breakdown of tradeoffs and where Meridian is the wrong choice, read [Self-hosted proxy tools compared](/en/blog/05-proxy-tools-comparison/).

## Try Meridian 4 on a clean VPS

Install the CLI on macOS, Linux, or Windows under WSL 2, and launch the guided wizard:

```bash
curl -sSf https://getmeridian.org/install.sh | sh
meridian
```

Want to inspect the Owner Console and Connection Page before renting a server? Open the [interactive demo](/demo/), or jump straight into [Getting started](/en/getting-started/) and [Telegram WEB proxy](/en/telegram-proxy/).
