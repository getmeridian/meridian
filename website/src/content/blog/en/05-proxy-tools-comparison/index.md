---
title: "Self-hosted proxy tools compared: panels, apps, scripts, and Meridian"
description: "How 3x-ui, Marzban, Hiddify Manager, Remnawave, Outline, Amnezia, reality-ezpz, and Meridian 4 differ in runtime stack, server hardening, multi-server control, and how users connect."
date: 2026-03-21
updated: 2026-12-12
author: "Meridian Team"
category: comparison
tags:
  - comparison
  - 3x-ui
  - remnawave
  - outline
  - amnezia
  - self-hosted
readingTime: 6
heroAlt: "Five distinct geometric shapes representing different self-hosted proxy tools"
---

Most self-hosted proxy tools run the same underlying cores (Xray, sing-box, or WireGuard). What separates them is not the protocol list, it is who does the server work and how heavy the stack gets. Five practical questions tell them apart:

1. What runtime stack lands on the VPS (native binaries versus Docker and databases)?
2. Who configures certificates, SSH hardening, UFW, and port 443?
3. How do non-technical users actually get connected?
4. How safely does one setup grow across multiple exits and relays?
5. Can you inspect a change before it hits live servers?

## Web panels: 3x-ui, Marzban, Hiddify Manager

[3x-ui](https://github.com/MHSanaei/3x-ui) is a lightweight web panel for Xray-core installed via a script or Docker. It generates a random username, password, and panel path, and covers a huge list of protocols and transports (VLESS, VMess, Trojan, Shadowsocks, WireGuard, AmneziaWG, Hysteria2, Reality, XHTTP) along with per-client quotas, expiry, IP limits, subscriptions, bots, and multi-node support. Certificates and UFW rules live as optional items in the `x-ui` menu; choosing which ports to expose is left to you. Pick 3x-ui when you want maximum protocol variety and direct browser tweaking on a modest VPS.

[Marzban](https://github.com/Gozargah/Marzban) is a Docker-based Xray panel with a REST API, multi-server scaling through Marzban Node, and VMess, VLESS, Trojan, and Shadowsocks over TLS or Reality. Its dashboard is not served on a bare IP by default, so you bring a domain certificate or use an SSH tunnel. It remains a solid choice if you already run Docker automation built around its API.

[Hiddify Manager](https://github.com/hiddify/Hiddify-Manager) bundles more than 20 protocol configurations across Xray and sing-box, plus Telegram proxies, per-user pages, Cloudflare integration, multiple domains, and its own client app. It aims to be the widest all-in-one toolbox. Its README expects you to close unused ports yourself and manage a heavier multi-service footprint.

## Remnawave

[Remnawave](https://docs.rw/) is a full-featured Docker Compose panel backed by PostgreSQL and Valkey, with nodes on extra servers, a separate subscription service, and squads that map users to custom Xray Config Profiles. You assemble the pieces yourself: Docker Compose, a reverse proxy (Caddy, nginx, or Traefik, typically with a domain), Xray profiles, Hosts, and squads. Because it runs PostgreSQL, Valkey, and Node containers, its own docs recommend at least 2 GB of RAM and 2 cores for the panel server. If you want deep custom inbound shaping in a browser and already operate Docker and your own reverse proxy, Remnawave is built for that workflow.

## App-first: Outline and Amnezia

[Outline](https://getoutline.org/) drives setup from a desktop app (Outline Manager) and distributes access keys for the Outline client. Plain Shadowsocks is easy for modern censors to flag; for stricter networks, Outline documents Shadowsocks over WebSockets, which requires setting up `outline-ss-server` behind a TLS web server by hand.

[Amnezia](https://amnezia.org/) also runs everything from a desktop app. Give it a server IP and SSH credentials and it installs Docker containers for your chosen protocols: WireGuard, OpenVPN, IKEv2, OpenVPN over Cloak or Shadowsocks, AmneziaWG, or Xray. You share access via `vpn://` keys or native WireGuard / AmneziaWG configs for routers and other apps. If you need WireGuard-family protocols, router configs, or zero terminal work, Amnezia covers ground Meridian intentionally does not.

## Install scripts: reality-ezpz

[reality-ezpz](https://github.com/aleskxyz/reality-ezpz) installs Docker and a single-server VLESS (Reality or TLS) setup using Xray or sing-box in one command, with optional TUIC, Hysteria2, and ShadowTLS. Users are managed from a CLI, a text UI, or a Telegram bot. It is fast and practical for one server and a handful of technical users when you do not want a web panel or multi-server topology.

## Meridian 4

[Meridian 4](/en/architecture/) is a CLI on your own machine that deploys and manages its own **zero-Docker native stack** on fresh Debian or Ubuntu servers: a built-in control service (`ctld` + one WAL-mode SQLite file), a static Rust node agent (`netagent`), Xray (`netcore`), nginx SNI routing on TCP 443, optional `Realm` relays (`netfwd`), and an optional native Telegram WEB proxy (`netweb` / `telemt`).

What lands on the server automatically:

- **Tiny native footprint:** no Docker, no PostgreSQL, no Valkey. A combined control server and exit fits comfortably on 1 GB RAM and 1 vCPU; additional exits open zero inbound management ports because `netagent` dials out over mTLS HTTPS and verifies Ed25519-signed state.
- **Connection methods:** VLESS+Reality (with automatic subnet camouflage scanning or `--self-steal`), XHTTP, and Hysteria2 on UDP 443 with salamander obfuscation. Adding `--domain` routes XHTTP and WSS through Cloudflare's CDN when the VPS IP is blocked.
- **Hardening by default:** key-only SSH verified via `sshd -T`, `fail2ban` on systemd journal, deny-by-default UFW opened strictly by role, loopback-only internal services, short-lived Let's Encrypt IP certificates (no domain required), and stock `404` decoys with `access_log off`.
- **Built-in Owner Console and Connection Page PWA:** `meridian panel` opens a passkey/TOTP-protected web console (Simple and Detailed views, live 24-hour capacity charts, bulk actions with undo receipts, zero SSH keys on the server). Every relative gets one localized URL (English, Russian, Persian, Chinese) with one-tap setup for Happ, FlClashX, or Clash Mi, an optional **Telegram only** proxy card, and a built-in 96 KB self-check that catches TSPU-style throttling freezes.
- **Reviewed fleets and encrypted recovery:** `meridian node add`, `meridian relay add`, routing gateways, exit pools, access profiles, and delivery policies all compile from `cluster.yml` through `meridian plan` (with a cryptographic `plan_hash`) and checkpointed `meridian apply` guarded by `ctld`'s generation fence. `age`-encrypted snapshots let `meridian restore --to NEW_IP` rebuild a lost control server cleanly.

## Where Meridian is the wrong choice

- **You need other protocols.** Meridian does not deploy VMess, Trojan, plain Shadowsocks, WireGuard, AmneziaWG, or OpenVPN. Use 3x-ui, Hiddify, or Amnezia instead.
- **You want to hand-edit arbitrary Xray JSON inbounds in a browser.** Meridian compiles protocol paths, exits, relays, and routing gateways from `cluster.yml` so fleets stay reproducible; day-to-day people, quotas, schedules, and notices live in the Owner Console and CLI. If you want unrestricted manual inbound editing in a web UI, pick 3x-ui or Remnawave.
- **The VPS already runs other web services.** Meridian expects a clean Debian or Ubuntu server and owns TCP 443.
- **You refuse to open a terminal.** Outline and Amnezia handle installation from a desktop app.
- **You want a single custom client app.** Meridian ships no proprietary client app; users connect with established Xray and Clash apps such as Happ, FlClashX, Clash Mi, and Throne.

## How to choose

![Start from what you need: 3x-ui for many protocols in a browser, Remnawave for every Docker panel knob with your own reverse proxy and domain, Outline or Amnezia for desktop-app setup and WireGuard-family protocols, reality-ezpz for one Reality server without a panel, Meridian 4 for a zero-Docker native fleet with relays, optional Telegram WEB proxy, built-in console, and reviewed plans.](./how-to-choose.webp)

- Maximum protocol variety and browser inbound editing: **3x-ui**.
- Full custom Docker + PostgreSQL panel with your own reverse proxy and domain: **Remnawave**.
- Zero-terminal desktop setup or WireGuard / AmneziaWG router configs: **Amnezia** or **Outline**.
- One Reality server for a few people with no web panel: **reality-ezpz**.
- Hardened Reality, XHTTP, Hysteria2, CDN fallback, optional Telegram WEB proxy, relays, a built-in console, and reviewed plans on a tiny zero-Docker VPS: **Meridian 4**.

Ready to try it? Read [Introducing Meridian 4](/en/blog/07-introducing-meridian-4/) or jump straight to the [Deploy guide](/en/deploy/).
