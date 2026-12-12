---
title: "Hardening a proxy server: what most guides get wrong"
description: "What Meridian 4 changes on a fresh server (SSH, UFW, loopback-only native services, nginx SNI routing, stock-404 decoys, certificates, and BBR) and why each setting matters."
date: 2026-03-03
updated: 2026-12-12
author: "Meridian Team"
category: security
tags:
  - security
  - hardening
  - ssh
  - firewall
  - nginx
  - tls
readingTime: 5
heroAlt: "Concentric security shield rings protecting a server core"
---

Most proxy guides stop the moment a client connects. A working server can still give itself away: SSH that still accepts passwords because of a cloud-image drop-in, an admin panel listening on its own port, a Docker container port that quietly skips UFW, or a self-signed certificate sitting on port 443. This post walks through what `meridian deploy` changes on a fresh server and why each detail matters.

## SSH: one drop-in that actually wins

Meridian writes `/etc/ssh/sshd_config.d/00-hardening.conf`:

```
PasswordAuthentication no
KbdInteractiveAuthentication no
ChallengeResponseAuthentication no
DebianBanner no
```

The file name matters. `sshd` uses the first value it reads for each keyword, and drop-ins are read in alphabetical order. Cloud images often ship their own drop-in (such as `50-cloud-init.conf`) that turns passwords back on, so Meridian also comments out those keywords in every other drop-in. Then it runs `sshd -t` to validate the config, and inspects `sshd -T` to confirm the *effective* values before restarting `sshd`. A file that says "no" while another drop-in says "yes" does not count as hardened.

`DebianBanner no` strips the distribution suffix from the SSH version string. `fail2ban` runs an `sshd` jail on the systemd journal backend, because modern Debian and Ubuntu images often ship without `/var/log/auth.log` and a jail pointing at a missing log file exits immediately after starting. Unattended security upgrades are enabled as well.

## Firewall: deny by default, open per role

UFW denies all inbound traffic by default. Meridian opens only what the server's role needs:

| Rule | When |
|---|---|
| SSH port(s) | Always: the ports `sshd -T` reports plus the port of the current session |
| TCP 443 | Exits and the control server |
| TCP 80 | Only where a certificate is issued (ACME HTTP-01 challenges) |
| UDP 443 | Only when Hysteria2 is on (the default) |
| Relay listen port | Relay servers (`Realm`, 443 by default) |

Meridian never assumes SSH is on port 22. Before it enables UFW, it allows every port `sshd` actually listens on, plus the port the current session arrived on, so a custom SSH port or socket-activated `sshd` cannot lock you out. Each rule carries a neutral comment (`fw-*`), so removing a role later deletes only the rules that role added.

## Why dropping Docker removes an entire class of firewall bugs

Docker writes its own `iptables` rules for published ports, and those rules match before UFW's input chain. A container published as `3000:3000` is reachable from the entire internet regardless of what `ufw status` prints.

Meridian 4 eliminates that hazard at the root by running zero Docker containers on every server role:

- **`ctld` (control service)** binds strictly to `127.0.0.1:3000` with a single local SQLite database in WAL mode. There is no PostgreSQL, no Valkey, and no container bridge network.
- **`netagent` (Rust node agent)** opens **zero inbound ports**. On every exit, `netagent` dials out to `ctld` over HTTPS on port 443 via mTLS long-poll and verifies Ed25519-signed state before touching local services.
- **`netcore` (Xray)** listens on hash-allocated internal ports behind nginx and UFW.
- **`netweb` (`telemt`, optional Telegram WEB proxy)** runs inside a locked-down systemd unit (`NoNewPrivileges=yes`, `ProtectSystem=strict`, `0600` config) behind nginx on loopback, with unauthenticated paths routed to a loopback stock `404` decoy.

```mermaid
%% caption: Public ports opened by role versus internal services kept on loopback or outbound-only behind UFW.
flowchart LR
    Internet((Public Internet)) --> UFW["UFW deny-by-default"]
    UFW -->|SSH| SSHD["sshd (key-only + fail2ban)"]
    UFW -->|TCP 443| Stream["nginx stream SNI router"]
    UFW -->|UDP 443| Hy2["netcore Hysteria2"]
    UFW -->|TCP 80| ACME["ACME HTTP-01 only"]
    subgraph Loopback["127.0.0.1 only (blocked by UFW)"]
        Stream --> Reality["netcore Reality / XHTTP / WSS"]
        Stream --> Http["nginx http :8443 (IP cert)"]
        Http --> Ctld["ctld + SQLite :3000"]
        Stream --> Tg["netweb (telemt) + stock 404 decoy"]
    end
    Agent["netagent (Rust)"] -.->|"outbound mTLS HTTPS :443<br>zero inbound ports"| Stream
    class UFW,Stream accent
    class Reality,Hy2,Ctld,Agent ok
    class ACME muted
```

## One public port, routed by SNI, with a stock-404 decoy

nginx owns TCP 443. Its stream module reads the SNI from the TLS Client Hello and forwards the raw TCP stream without decrypting Reality:

```mermaid
%% caption: nginx stream demultiplexes Reality, domain transports, Telegram WEB proxy, and bare-IP panel traffic on TCP 443.
flowchart LR
    C((Internet)) -->|TCP 443| S[nginx stream]
    S -->|"SNI = camouflage target"| R[Xray Reality]
    S -->|"SNI = your domain"| D["nginx http<br>XHTTP, WSS"]
    S -->|"SNI = Telegram host"| T["nginx http<br>netweb or 404 decoy"]
    S -->|"no SNI / server IP"| H["nginx http :8443<br>panel, pages, subscriptions"]
    class S accent
    class R,D,T,H ok
```

The owner web panel sits on a random secret HTTPS path on port 443, so there is no separate admin port to discover and no SSH tunnel to maintain. Shared connection pages and subscription URLs use a separate path and never disclose the panel path. The server also holds zero SSH keys.

Everything else gets a plain, ordinary answer: a stock nginx `404` at the root and unknown paths, `server_tokens off`, `access_log off` on proxy and decoy vhosts, and TLS 1.2 and 1.3 only. Meridian never uses nginx's `return 444`, which drops the TCP connection without a response. That silent hangup is an unusual signature of its own.

## Two kinds of TLS

Reality does not use a certificate of yours. A prober connecting without the client key is passed straight through to the real camouflage site and receives that site's genuine CA certificate. Choosing the right camouflage target therefore matters more than tweaking ciphers. Without `--sni`, a first deploy scans the server's own subnet for TLS 1.3 sites with HTTP/2 whose DNS points into that network. If none passes, it falls back to `www.google.com`, `dl.google.com`, and `www.cloudflare.com`, and keeps the first target that real traffic passes through. Avoid `apple.com` and `icloud.com` (wrong network) and `www.microsoft.com` (certificate chain exceeds Reality's 8192-byte limit).

Everything nginx terminates itself (the panel, connection pages, subscriptions, XHTTP, and Telegram WEB proxy) uses a real Let's Encrypt certificate managed by `acme.sh`. Without a domain, Meridian requests a short-lived Let's Encrypt certificate for the server's bare IP and renews it automatically. nginx starts on a temporary self-signed certificate only long enough to complete the ACME challenge. If Let's Encrypt cannot issue a trusted certificate, the deploy fails rather than leaving a self-signed certificate in place.

## BBR congestion control

Meridian sets `net.core.default_qdisc=fq` and `net.ipv4.tcp_congestion_control=bbr` and persists both in `/etc/sysctl.conf`. Linux's default CUBIC treats packet loss as congestion and cuts throughput sharply. BBR models bottleneck bandwidth and round-trip time instead, so random packet loss on long international routes hurts far less. It is a throughput setting rather than a security control, but it belongs in the same server baseline.

## Checking the server from outside

`--no-harden` skips the SSH changes, `fail2ban`, and UFW for machines shared with other services. Fleet servers added with `meridian node add` are always hardened by default.

To inspect the server the way an outside scanner or censor prober sees it, run:

```bash
meridian probe 198.51.100.10
```

It checks public and internal port exposure, TLS and HTTP behavior, common panel and proxy paths, legacy TLS versions, and SNI consistency. `meridian plan` re-observes the firewall rules, nginx configs, systemd units, and binaries Meridian owns, so any manual drift shows up as repair work on the next `meridian apply`.

Full reference of security defaults and download verification: [Security](/en/security/). How to pick a camouflage target: [Choosing a camouflage target](/en/deploy/#choosing-a-camouflage-target).
