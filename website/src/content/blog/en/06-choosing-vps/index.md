---
title: "Choosing a VPS for a proxy: the address matters more than the specs"
description: "What to check when renting a VPS for a Meridian 4 exit or relay, why IP reputation beats raw hardware specs, how to test an address before committing, and how to recover when it gets blocked."
date: 2026-03-25
updated: 2026-12-12
author: "Meridian Team"
category: guide
tags:
  - vps
  - hosting
  - ip-blocking
  - relay
  - guide
readingTime: 5
heroAlt: "Global network globe with golden routing arcs across regions"
---

Meridian configures the server cleanly, but it cannot change where the server lives. A textbook VLESS+Reality deployment sitting on an IP range that your users' mobile carrier blocks still fails to connect.

![VPS checklist for Meridian 4: control server + exit fits comfortably on 1 GB RAM and 1 vCPU with zero Docker, extra exits fit on 512 MB to 1 GB and 1 vCPU, and relays run on the smallest plan. Before deploying: public IPv4, TCP and UDP 443 open, fresh Debian or Ubuntu LTS, 2 GB free disk, accurate clock, hourly billing, no exit inside the censored country. Then test from inside users' networks.](./checklist.webp)

## Two kinds of servers

- **Exit:** carries traffic to the open internet. Always place exits outside the censored country.
- **Relay:** a tiny TCP forwarder (`Realm`) placed in front of an exit, usually on a domestic address users can still reach. It needs a clean route to the exit and almost zero CPU or memory.

## Size: light enough for modest plans

Containerized panels backed by PostgreSQL and Valkey often demand 2 GB of RAM and 2 cores before a single person connects. Meridian 4 runs natively with zero Docker, zero PostgreSQL, and zero Valkey:

- **Control server + exit (your first server):** runs `ctld` with one WAL-mode SQLite file, static Rust `netagent`, Xray, and nginx (plus optional `telemt` for Telegram WEB proxy). A **1 GB RAM / 1 vCPU** VPS handles a family or small-group fleet comfortably.
- **Additional exits (`meridian node add`):** run only `netagent`, Xray, and nginx (no control service, no database, no Python). **512 MB to 1 GB RAM and 1 vCPU** is enough.
- **Domestic relays (`meridian relay add`):** run a single static `Realm` binary (`netfwd`). The smallest plan at your provider works; focus on bandwidth and route quality instead of RAM.

Pre-flight checks require at least **2 GB of free disk** so packages, certificates, and logs never run out of space.

## The address: reputation is the real risk

Censors block a single IP, a `/24` subnet, or an entire hosting ASN. The biggest, most famous bargain providers are the first to get caught in wholesale subnet blocks, taking down neighboring customers who never ran a proxy at all. A smaller regional host often stays cleaner longer, though any provider everyone recommends publicly stops being obscure.

You cannot read IP reputation off a pricing page; you have to test it from the real network. Two surprises catch people often:

- **Mobile networks are stricter than home broadband.** The exact same IP can work smoothly on home Wi-Fi and fail on every mobile operator.
- **Blocks can arrive days later.** An address that connects on day one can get throttled to a 14 to 24 KB freeze a week later.

## Location: routing beats map distance

Choose a country with clean routing and low latency to your users' ISPs. Always measure from inside their networks, not from a laptop abroad: a nearby country with congested peering can feel slower than a farther datacenter with direct transit.

The host's network also shapes your Reality camouflage. Reality impersonates a real TLS 1.3 website, and a censor sees that site's SNI next to your server's IP. A site whose DNS points into the same hosting subnet looks ordinary; a giant foreign site paired with a tiny VPS address stands out. On a first deploy, Meridian scans your server's own subnet for real HTTPS neighbors, so a network hosting real websites gives stronger candidates. Avoid `apple.com` and `icloud.com` (wrong network) and never use `www.microsoft.com` (its certificate chain exceeds Reality's 8192-byte limit, so deploy succeeds but traffic stalls). If you own a DNS-only domain pointed at your exit, `--self-steal` lets nginx serve a clean local target instead.

## IPv4, ports, and a clean OS

- **Public IPv4 address:** confirm one is included (some budget hosts are IPv6-only unless you pay extra). Many mobile networks still lack reliable IPv6, and `meridian scan` is IPv4-only.
- **Port 443 open end to end:** Meridian serves Reality, XHTTP, optional Telegram WEB proxy, and the panel on TCP 443, and Hysteria2 on UDP 443. Open both TCP and UDP 443 in the provider's cloud firewall or security group, not just inside the OS.
- **Fresh Debian or Ubuntu LTS:** start from a clean OS image with root or passwordless sudo over SSH. Skip hosts that preinstall control panels, web servers, or custom firewalls you cannot turn off.
- **Accurate clock:** the server clock should stay within a minute of real time, or TLS certificates and Reality handshakes break.

## Bandwidth: check fair-use clauses

"Unlimited traffic" usually hides a fair-use cap or port throttling after a few terabytes. Check real port speed and monthly transfer allowance. Remember that a relay carries every byte its users send through it, so match the relay's traffic allowance to the exit's.

## Payment and hourly billing

Choose payment methods and account verification rules you are comfortable with, and keep hosting accounts separate from personal accounts if privacy matters to you. Prefer **hourly billing** over an annual discount: if an IP turns out to be blocked during testing, discarding it costs a few cents instead of a month.

## Never place an exit inside the censored country

Exits must sit outside the censored jurisdiction. Domestic hosts operate under local law, can inspect or demand identity verification, and routinely suspend proxy servers.

## When to add a domestic relay

If foreign VPS IPs are blocked or heavily throttled, a domestic relay gives users a reachable entry point. It forwards raw TCP straight to your foreign exit's Reality listener. TLS runs end to end between the user's device and the exit, so the relay host sees connections and byte counts to your exit, never the contents.

Keep three limits in mind before renting a relay:

- Relays carry **Reality only**. XHTTP, WSS, and Hysteria2 remain on the exit's own address inside the same subscription.
- Whoever rents the domestic server carries local legal and account risk under local rules.
- The relay-to-exit link itself can be throttled. `meridian check RELAY_IP` tests each leg; a transfer freezing around 14 to 24 KB is the classic throttling signature, and the fix is usually trying a relay on a different domestic provider.

## Test before you commit

1. Rent a 1 GB hourly VPS (or one with a refund window).
2. Run `meridian check 198.51.100.10`. It verifies OS, free disk, clock, port 443, reachability, and camouflage candidates before installing anything.
3. Deploy, then run `meridian test` and `meridian probe` from inside your users' network on both home broadband and mobile data. Testing from abroad proves very little.
4. Re-test after a few days. If the address is throttled or blocked, delete the VPS and try another provider.

## Preparing for the next IP block

Every Meridian subscription carries all paths in your fleet, and multi-path apps (Happ, FlClashX, Clash Mi) fail over automatically. Three habits make a sudden block a minor annoyance instead of an outage:

- Keep a second exit on a **different provider and ASN** so one blocked range never disconnects everyone.
- Enable [domain mode](/en/domain-mode/) so XHTTP and WSS can travel through Cloudflare's CDN when the VPS IP is blocked.
- Back up your offline recovery key (`meridian backup recovery-key`) so even if the control server's IP is lost, `meridian restore --to NEW_IP` rebuilds it cleanly without breaking your users' links.

When a secondary exit gets blocked while the control server stays reachable, rent a fresh server and run `meridian node add 198.51.100.20` or `meridian node replace exit-1 198.51.100.20`. Clients keep their links and pick up the replacement automatically on their next refresh.

Operational checklist and recovery steps: [Choosing hosting](/en/hosting/) and [IP blocked recovery](/en/recovery/).
