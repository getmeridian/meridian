---
title: "The tech friend's guide: one proxy server for the whole family"
description: "How to deploy one Meridian 4 server, give each relative a one-tap connection page or Telegram-only proxy, handle support calls, and recover when an IP gets blocked."
date: 2026-03-10
updated: 2026-12-12
author: "Meridian Team"
category: guide
tags:
  - guide
  - family
  - sharing
  - client-management
  - self-hosted
readingTime: 5
heroAlt: "One central server connecting family phones, tablets, and laptops"
---

Someone in your family needs a working connection, and you are the one who knows computers. This guide covers the whole job: one small server, a personal link per person, an optional Telegram-only shortcut, and a calm playbook for when they call.

## Why your own server

A commercial VPN puts everyone's traffic on IP ranges that thousands of strangers share. Those ranges are well known, and they are the first to get blocked. Your own server has an address nobody else uses. It runs VLESS+Reality, which looks on the wire like an ordinary HTTPS visit to a real website. You rent one modest 1 GB VPS and decide who gets in.

## What you need

- A fresh Debian or Ubuntu VPS (1 GB RAM and 1 vCPU is plenty, with at least 2 GB of free disk), reachable over SSH as root or a user with passwordless sudo. If the provider only gave you a root password, Meridian's interactive wizard automatically creates an SSH key and installs it on the server once without saving the password.
- A terminal on your own computer: macOS, Linux, or Windows Terminal with [WSL 2](/en/wsl/).

Run Meridian on your own computer, not on the VPS. It keeps fleet topology and encrypted backups locally, and it can test the server from outside.

## Deploy with the guided wizard or one command

```bash
curl -sSf https://getmeridian.org/install.sh | sh
meridian
```

Running bare `meridian` (or `meridian setup`) opens the guided wizard and walks you through server access, display title, optional domain or Telegram proxy, and your first person. If you prefer a single non-interactive command:

```bash
meridian deploy 198.51.100.10 --display-name "Family VPN" --client-name mom
```

`--display-name` labels every connection page so your relatives recognize the link came from you. `--client-name` names the first person.

The deploy hardens SSH, configures UFW and `fail2ban`, installs Meridian's native control service (`ctld` + SQLite), the Rust node agent (`netagent`), Xray, and nginx, and scans the server's own subnet for a believable Reality camouflage site. No Docker is installed. Clients receive VLESS+Reality and XHTTP on TCP 443, plus Hysteria2 on UDP 443 as a fallback. Before printing "Done", Meridian pushes real traffic through the delivered subscription. If the run is interrupted, run the command again and it resumes from its last checkpoint.

## One person, one link

```bash
meridian client add dad alice bob
```

Give every person their own account, never a shared link. If someone loses a phone or forwards their link by mistake, you can cut off or rotate that one person without breaking everyone else. Each person gets a personal connection page URL, a local QR code, and a subscription link. To print someone's link again, run `meridian client show alice`.

You can also add or edit people right inside the built-in web console (`meridian panel`). Both the CLI and the console write straight to `ctld`, so people added in the browser immediately get the same connection pages and links.

## What your relatives see

Send the connection page link through any messenger. The page opens in their language (English, Russian, Persian, or Chinese) and:

- Detects their device and recommends an app (Happ first, plus FlClashX, Clash Mi, or Throne).
- Imports the subscription with one tap on mobile, or shows a QR code on a computer to scan from a phone.
- Includes a **Not connecting?** section with a one-tap **Check my connection** self-test.

In the app, entries are labeled by country and method (for example, `DE / Reality / Chrome`). Apps refresh the subscription automatically, so new exits you add later appear without sending a new link.

Treat every link like a house key: anyone who holds it can connect. If one leaks, run `meridian client reissue alice` to replace her link and page immediately while keeping her account and settings intact.

## Optional: Telegram without a VPN app

If a relative only cares about reaching Telegram and does not want to toggle a VPN app on and off all day, enable Meridian 4's native Telegram WEB proxy on your exit with a dedicated DNS-only subdomain (or `--auto` for a quick test):

```bash
meridian node telegram-proxy exit-1 tg.example.com
```

Once enabled, each person's Connection Page automatically displays a **Telegram only** card with a one-tap `tg://webproxy` button and QR code for official iOS, Android, and Desktop Telegram apps. Removing or disabling a person immediately revokes their Telegram proxy secret too. See [Telegram WEB proxy](/en/telegram-proxy/) for hostname options and honest mobile caveats (such as voice calls).

## When the phone rings

"It stopped working" is the call you will get most. Work through these four steps in order:

1. Ask them to open their connection page, tap **Check my connection**, and send you the report. It checks their device clock, streams a 96 KB probe to spot TSPU-style 14 to 24 KB throttling freezes, and tests subscription reachability. The copied report contains no links or keys, so it is safe to send in any chat.
2. Ask them to refresh the subscription inside their app and enable automatic date and time. Clock drift past a minute quietly breaks TLS and Reality handshakes.
3. From your own computer, run `meridian test 198.51.100.10`. It sends real traffic through the delivered subscription and tells you whether the network, TLS, subscription, or proxy layer failed.
4. Run `meridian check` to inspect server health over SSH. If something looks broken and you need a shareable report, `meridian doctor` collects a redacted bundle (`--ai` formats it for pasting into an assistant).

If `meridian test` fails from your local network but succeeds from another network, the server's IP is likely blocked where you are.

![Four troubleshooting steps in order: they tap Check my connection and send the link-free 96 KB self-check report; they refresh the subscription and fix the clock; you run meridian test; you run meridian check and meridian doctor.](./when-it-breaks.webp)

## Managing access day to day

```bash
meridian client list            # everyone, with status, traffic, last seen
meridian client reissue bob     # leaked link: issue a new one, old link stops working
meridian client disable bob     # pause now, keep the same link for later
meridian client enable bob
meridian client remove bob      # link and page are removed for good
```

Run `meridian panel` whenever you prefer a browser. The Owner Console opens in **Simple view** by default (Overview, People, Servers, Settings) and protects sign-in with TOTP or WebAuthn passkeys. You can set traffic quotas, rolling monthly resets, expiry dates, and bulk updates with undo receipts directly from the panel or the CLI.

## When the IP gets blocked

Rent a fresh VPS on a different provider and network. Then either add it as a second exit:

```bash
meridian node add 198.51.100.20 --name replacement
```

or replace the blocked exit while preserving its Reality keys and relays (find the ID with `meridian node list`):

```bash
meridian node replace EXIT_ID 198.51.100.20
```

Everyone keeps their existing accounts and connection page links. Their apps pick up the new server automatically on the next subscription refresh. Keep the old server for a few days if billing is cheap, because temporary blocks sometimes lift.

Two upgrades make future blocks much easier to survive:

- **Domain mode (`--domain`)** puts XHTTP and WSS behind Cloudflare's CDN so clients keep connecting even when the VPS IP is blocked.
- **A domestic relay (`meridian relay add`)** puts a tiny static Realm TCP forwarder on a reachable domestic address in front of your foreign exit.

Finally, keep your encrypted backups safe. Meridian automatically pulls an `age`-encrypted snapshot after CLI mutations, and `meridian backup pull` captures changes made in the web console. Print and store your offline recovery key (`meridian backup recovery-key`) in a password manager so `meridian restore --to NEW_IP` can rebuild a lost control server without breaking your family's links.

Next: [Getting started](/en/getting-started/) for the full walkthrough, and [IP blocked recovery](/en/recovery/) before you ever need it.
