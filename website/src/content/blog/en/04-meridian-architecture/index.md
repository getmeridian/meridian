---
title: "How Meridian fits together: SNI routing, outbound agents, and a reviewed topology"
description: "Why Meridian 4 separates topology from live user state, how nginx SNI demultiplexing and outbound-only Rust agents work, and how plan/apply keeps multi-server fleets predictable."
date: 2026-03-17
updated: 2026-12-12
author: "Meridian Team"
category: engineering
tags:
  - architecture
  - nginx
  - xray
  - control-service
  - sni-routing
  - rust
readingTime: 6
heroAlt: "Three translucent architectural layers with encrypted routing streams"
---

A Meridian 4 fleet divides its work across three clean layers. nginx owns public TCP 443 and decides where each raw TLS stream goes. Native services (`ctld` on the control server, static Rust `netagent` + Xray `netcore` on every exit, and static `Realm` on relays) carry control and traffic with zero Docker containers. And a reviewed topology file on your own machine (`cluster.yml`) makes multi-server changes repeatable instead of improvised.

This post explains the engineering rationale behind those boundaries. For the full port table, unit names, and file paths, see the [Architecture reference](/en/architecture/).

## Roles without container bloat

Every server takes one or more focused roles:

- **Control server:** runs Meridian's built-in control service (`ctld` + one WAL-mode SQLite file) on `127.0.0.1:3000`. It hosts the Owner Console, personal Connection Pages, subscription endpoints, and the fleet API. Usually it doubles as your first exit.
- **Exit:** where user traffic leaves for the open internet. Runs the static Rust agent (`netagent`) alongside Xray (`netcore`), nginx, and optional `netweb` (`telemt` 3.5.17 for Telegram WEB proxy). No database, no Python runtime, and no inbound management port.
- **Relay:** a zero-copy `Realm` TCP forwarder (`netfwd`) on an address users can reach. No nginx, no Xray, no keys on disk.
- **Gateway:** an Xray routing node in front of multiple exits or health-checked exit pools, steering destinations by domain, `geosite:`, or country rule.

`meridian deploy IP` builds the smallest fleet (one server acting as control + exit). `meridian node add` adds exits. `meridian relay add` adds relays. The guided `meridian setup` wizard can assemble any shape, including multi-hop relay chains and routing gateways.

```mermaid
%% caption: Control service, outbound-only Rust node agents, exits, and an optional domestic Realm relay.
flowchart LR
    You["Your machine<br>cluster.yml"] -->|"HTTPS API"| ControlSvc
    You -->|SSH| Exit2
    subgraph Control["Control server"]
        ControlSvc["Control service<br>ctld + SQLite"]
        Node1["netagent (Rust)<br>Xray (netcore)"]
    end
    subgraph Exit2["Exit 2"]
        Node2["netagent (Rust)<br>Xray (netcore)"]
    end
    Node1 -->|"outbound mTLS sync"| ControlSvc
    Node2 -->|"outbound mTLS sync"| ControlSvc
    App([Client app]) -->|direct| Node1
    App -->|direct| Node2
    App --> Relay["Relay<br>Realm (netfwd)"]
    Relay -->|raw TCP| Node2
    class ControlSvc accent
    class Node1,Node2 ok
```

Notice the arrow direction between `netagent` and `ctld`. Traditional multi-node panels open a management API port on every exit and let the control panel connect inbound. Meridian 4 flips that direction: each exit enrolls with a single-use token, receives an mTLS certificate from the fleet CA, and dials **out** to `ctld` over ordinary HTTPS on port 443 via long-poll. Every desired-state document is signed with Ed25519; `netagent` verifies the signature before applying changes and continues enforcing client expiry locally even if `ctld` goes offline.

## One public port, routed by SNI

Each exit runs nginx's `stream` module on TCP 443. It inspects the SNI field in the TLS Client Hello and forwards the raw TCP stream without decrypting Reality:

- **The camouflage target** goes to Xray's Reality listener on loopback.
- **Your domain**, in domain mode, goes to an internal nginx TLS server holding your domain certificate for XHTTP and WSS.
- **Your Telegram proxy hostname**, when enabled, goes to nginx HTTP for `netweb` (`telemt`), while `/` and unauthenticated probes land on a loopback stock `404` decoy with `access_log off`.
- **Bare IP or no SNI** reaches nginx HTTP on `:8443` with a short-lived Let's Encrypt IP certificate, serving the Owner Console (on its own secret path) and shared Connection Pages / subscriptions (on a separate path).
- **Any other SNI** is forwarded straight to the real camouflage site on port 443.

```mermaid
%% caption: Port 443 SNI routing splits Reality, domain transports, Telegram WEB proxy, control panel, and unknown probes without decrypting Reality.
flowchart TD
    App([Client app]) -->|TCP 443| Stream["nginx stream<br>reads SNI"]
    Stream -->|camouflage target| Reality["Xray Reality"]
    Stream -->|your domain| DomainTLS["nginx http<br>domain certificate"]
    Stream -->|Telegram hostname| TgTLS["nginx http<br>netweb or 404 decoy"]
    Stream -->|bare IP or no SNI| IPTLS["nginx http<br>IP certificate"]
    Stream -->|any other name| Site[("Real camouflage site")]
    DomainTLS -->|"/xhttp-path, /ws-path"| XrayTLS["Xray XHTTP / WSS"]
    IPTLS -->|"/xhttp-path (no domain)"| XrayTLS
    IPTLS -->|"/page-path/ (control server)"| Pages["Connection pages<br>and subscriptions"]
    IPTLS -->|"/secret-path/ (control server)"| Panel["Owner web console"]
    App -.->|"UDP 443, salamander"| Hy2["Xray Hysteria2"]
    class Stream accent
    class Reality,XrayTLS,Hy2,TgTLS ok
    class Site muted
```

Xray's internal listeners use hash-allocated loopback ports that remain stable across re-applies and stay unreachable behind UFW.

## Four connection methods, one subscription

Every subscription lists all active methods in priority order so multi-path clients (Happ, FlClashX, Clash Mi, sing-box) fail over automatically:

- **Reality** (primary, TCP 443): VLESS inside TLS 1.3 impersonating a subnet neighbor (or your own DNS-only domain via `--self-steal`), using uTLS Chrome fingerprints with Firefox backups.
- **XHTTP** (TCP 443): VLESS inside ordinary HTTPS requests on a secret path, traveling through Cloudflare's CDN in domain mode.
- **WSS** (TCP 443, domain mode only): VLESS over WebSocket behind your domain and Cloudflare.
- **Hysteria2** (UDP 443, default on): UDP last resort wrapped in salamander obfuscation so it does not look like QUIC.

![Four connection methods in subscription order: Reality on TCP 443, the only one a relay carries; XHTTP on a secret path, through Cloudflare in domain mode; WSS, which needs a domain; and Hysteria2 on UDP 443 as the last resort.](./connection-methods.webp)

In domain mode (`--domain`), Cloudflare proxies XHTTP and WSS so clients keep connecting if your VPS IP gets blocked. Reality and Hysteria2 still dial the exit's IP (Cloudflare does not carry raw Reality or UDP), while the console and connection pages stay on the IP certificate so your domain carries proxy paths only.

Relays run `Realm` (`netfwd-*` units in `/etc/netfwd/`, with no Meridian branding on disk) and forward raw TCP to an exit's Reality listener. TLS stays end to end between client and exit, so the relay never holds keys or sees plaintext.

## Two kinds of state: topology versus people

Earlier proxy deployers tried to keep everything in one place, which creates friction either way: editing servers by hand drifts out of control, while forcing a full SSH redeploy just to pause one person's phone is painfully slow. Meridian 4 splits state along its natural boundary:

- **Topology belongs to `cluster.yml` + `plan`/`apply`.** Servers, roles, protocol paths, relays, gateways, routing rules, and access profile declarations live in `cluster.yml` on your computer. Commands like `deploy`, `setup`, `node add`, `relay add`, `route add`, and `profile add` update topology. A pure compiler (no I/O, no secret generation) compiles it into dependency-ordered typed resources: UFW rules, nginx configs, certificates, systemd units, and signed desired-state bundles.
- **People belong to `ctld`'s SQLite database.** Adding a relative (`meridian client add`), rotating a leaked link (`reissue`), changing quotas or schedules, or managing memberships in the Owner Console are immediate, audited API writes to `ctld`, pushed out to exits within seconds by `netagent`.

```mermaid
%% caption: Topology edits flow through a pure compiler, review hash, checkpointed apply, and ctld's generation fence, while people and quotas write directly to ctld SQLite.
flowchart LR
    Topo["cluster.yml<br>servers, paths, relays, routes"] --> Compiler["Pure compiler<br>no I/O, typed resources"]
    Compiler --> Plan["meridian plan<br>live diff + plan_hash"]
    Plan --> Apply["meridian apply<br>checkpointed per step"]
    Apply -->|"CAS generation fence"| Ctld["ctld + SQLite<br>revisions, people, quotas"]
    People["CLI / Owner Console<br>client add, reissue, quotas"] -->|"immediate HTTPS API"| Ctld
    Ctld -->|"Ed25519-signed state"| Agent["netagent on exits<br>reloads Xray & telemt"]
    class Compiler,Plan accent
    class Apply,Ctld,Agent ok
```

Two safety mechanisms protect multi-machine and interrupted runs:

1. **Checkpointed apply and post-apply observation.** `meridian apply` binds to the exact `plan_hash` and `review_hash` you approved, records durable checkpoints per step in `cluster.yml`, re-observes any timed-out step before retrying, and retires removed resources only after the new topology converges.
2. **Control-server generation fence.** `ctld` owns a compare-and-swap fleet generation counter and lease. If you open an old laptop with a stale `cluster.yml` (or an older CLI version than `ctld`), Meridian refuses to apply instead of silently overwriting newer fleet state.

Every deploy finishes by pulling a real client's delivered config and sending live traffic through it (`meridian test` runs the same end-to-end check anytime later).

For the full list of ports, systemd units, and file paths, see the [Architecture reference](/en/architecture/).
