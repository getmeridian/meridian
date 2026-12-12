---
title: How Blocking Works
description: How DPI and TSPU systems detect VPNs, why older protocols fail, and how each Meridian layer responds.
---

Modern state censorship (such as Russia's TSPU and similar national Deep Packet Inspection systems) goes far beyond blocking a list of IP addresses. Traffic passes through inline inspection gear that reads handshakes, tracks packet counts, probes servers back on port 443, and throttles suspicious subnets.

Understanding what those checks look for explains why Meridian is built the way it is, and helps you pick the right setup when a network changes.

## How TSPU and DPI inspect connections

Between a user's device and a foreign server, a connection can be checked at several points:

1. **DNS tampering.** Plain UDP port 53 lookups are easy to intercept. A filter can drop the query, return `NXDOMAIN`, or reply with a fake IP address before the app ever dials the server.
2. **TLS ClientHello inspection.** Even in TLS 1.3, the first handshake packet (`ClientHello`) travels in plaintext. DPI reads three signals from it: the **SNI** (the domain name the client asks for), **ALPN** (the requested protocol list, such as `h2` or `http/1.1`), and the **JA3 / JA4 TLS fingerprint** (cipher suites, extensions, and their exact order, which tell a Go or Python VPN client apart from Chrome or Safari).
3. **Active probing back to port 443.** When a server draws attention (for example, an unfamiliar hosting IP receiving long TLS sessions, or an SNI that does not fit the server's network), the censor's scanners connect to your server on port 443. They send requests with no SNI, random SNIs, plain HTTP, or malformed TLS, looking for proxy errors, mismatched certificates, or custom error pages.
4. **Stateful byte-count throttling (the 16–24 KB freeze).** Instead of dropping the connection at packet one, TSPU frequently allows TCP and the TLS handshake to succeed, lets roughly 16 to 24 KB pass, and silently drops every packet after that. The VPN app still shows "connected" while websites hang forever. This commonly hits flagged foreign hosting ranges and Cloudflare-proxied routes from Russia.
5. **IP, CIDR, and ASN blocking.** A filter can drop a single server IP, an entire `/24` subnet, or a whole hosting provider's Autonomous System Number (ASN). During mobile network restrictions, this sometimes flips into an allowlist ("whitelist") where only chosen domestic addresses and domains pass.
6. **UDP and QUIC blocking or rate-limiting.** Many ISPs drop UDP on port 443, block packets with recognizable QUIC headers, or cap UDP throughput so tightly that UDP tunnels become unusable.

```mermaid
%% caption: Inspection stages a connection faces between a restricted network and a foreign server.
flowchart TD
    Client["Client device"] --> DNS["1. DNS lookup<br>tampering or drop"]
    DNS --> Net["2. IP, CIDR, ASN<br>and UDP/QUIC filter"]
    Net --> Hello["3. TLS ClientHello<br>SNI, ALPN, JA3 / JA4"]
    Hello --> Flow["4. Stateful byte counter<br>16-24 KB freeze check"]
    Hello -.->|"suspicious server"| Probe["5. Active prober<br>dials server :443"]
    DNS -->|"blocked name"| Drop["Blocked or frozen<br>drop, RST, stall"]
    Net -->|"blocked IP or UDP"| Drop
    Hello -->|"flagged SNI / JA4"| Drop
    Flow -->|"throttled"| Drop
    Probe -->|"proxy reply"| Drop
    Flow -->|"passes checks"| Server["Exit server"]
    class Client accent
    class DNS,Net,Hello,Flow,Probe warn
    class Drop danger
    class Server ok
```

## Why older VPN protocols get caught quickly

Protocols designed for corporate networks or ordinary privacy assume no one is trying to identify the protocol itself:

- **WireGuard.** Every WireGuard handshake begins with a fixed 148-byte UDP initiation packet carrying recognizable type bytes. Its authors explicitly state it does not attempt obfuscation. DPI matches it on the first packet.
- **OpenVPN.** Even over TCP port 443, OpenVPN has a distinctive control-channel framing, opcode sequence, and TLS negotiation pattern. Published ISP measurements show passive classifiers flag both plain OpenVPN and most simple obfuscated wrappers.
- **IPsec, IKEv2, and L2TP.** These rely on dedicated ports (UDP 500 and 4500) and fixed protocol headers that national firewalls block outright.
- **Plain Shadowsocks.** Encrypting every byte so the stream looks completely random used to work against simple signature filters. Modern DPI turned that around: it exempts traffic that resembles known protocols like TLS or HTTP and blocks high-entropy random streams. Looking like pure noise is itself a fingerprint.

## How Meridian's layers counter each check

No single transport works on every ISP, mobile carrier, and region at once. Meridian places multiple transports behind port 443 and delivers them together in each person's subscription, so compatible apps fail over when one path stops working.

```mermaid
%% caption: Each DPI check maps to a concrete Meridian defense layer.
flowchart LR
    subgraph Checks["What censors check"]
        C1["TLS fingerprint and SNI"]
        C2["Active probing on :443"]
        C3["Server IP or ASN block"]
        C4["TCP throttling or loss"]
        C5["Telegram protocol block"]
    end
    subgraph Defenses["How Meridian responds"]
        D1["uTLS + Reality<br>borrowed or self-steal SNI"]
        D2["Real target forward<br>or stock nginx 404"]
        D3["Domestic Realm relay<br>or Cloudflare Domain Mode"]
        D4["Hysteria2 UDP/443<br>with Salamander"]
        D5["Telegram WEB proxy<br>HTTPS + stock 404 decoy"]
    end
    C1 --> D1
    C2 --> D2
    C3 --> D3
    C4 --> D4
    C5 --> D5
    class C1,C2,C3,C4,C5 danger
    class D1,D2,D3,D4,D5 ok
```

### VLESS + Reality

Reality is Meridian's primary TCP/443 path on every exit. Instead of inventing a custom obfuscator, it uses standard TLS 1.3 and disguises the server as a real website:

- **Browser TLS fingerprint.** Client subscriptions configure **uTLS** to imitate Chrome (with Firefox backup entries), matching browser cipher suites, extensions, and ALPN.
- **Borrowed SNI or `--self-steal`.** By default, Meridian scans your server's own hosting subnet (`meridian scan`) to find a real TLS 1.3 and HTTP/2 website whose DNS already points nearby, so the SNI and server IP look natural together. You can also use `--self-steal` with your own DNS-only domain so the exit issues its own Let's Encrypt certificate and answers probes directly.
- **Defeating active probing.** Authentication is hidden inside the TLS 1.3 Session ID field. Anyone connecting without your Reality key (including a censor's active prober) is forwarded transparently to the real target website and receives its genuine CA-signed certificate. With `--self-steal`, unauthenticated probes receive your own certificate and nginx's stock `404` response.

Reality hides *what* the connection is. It does not hide *which IP address* you are dialing. If a censor blocks your server's IP or ASN outright, you need a relay or Domain Mode.

### XHTTP and WSS with Domain Mode

- **XHTTP** carries VLESS inside ordinary HTTPS requests behind nginx on TCP/443. Without a domain, it runs on the server's IP with a short-lived Let's Encrypt IP certificate. With [Domain Mode](/en/domain-mode/) (`--domain`), XHTTP moves onto your domain.
- **WSS** (WebSocket over TLS) is added alongside XHTTP in Domain Mode. When your domain is proxied through Cloudflare, clients dial Cloudflare's edge IPs rather than your server's address, so both paths survive a direct block on your VPS IP.
- **Important note for Russia:** connections proxied through Cloudflare from Russia often stall after roughly 16 to 24 KB due to TSPU throttling on Cloudflare ranges. Treat WSS as a fallback rather than your primary transport.

### Hysteria2 (UDP/443 + Salamander)

Enabled by default on UDP/443 (`--no-hysteria2` turns it off), Hysteria2 gives clients a UDP transport for lossy, high-latency links or networks that throttle TCP while leaving UDP open. Meridian wraps Hysteria2 in **Salamander** obfuscation so packets do not expose standard QUIC headers. On ISPs that block or shape UDP, client apps automatically fall back to the TCP paths listed ahead of it.

### Telegram WEB proxy (`telemt` WEB mode)

Official Telegram apps can connect without a VPN app through Meridian's optional [Telegram WEB Proxy](/en/telegram-proxy/) (`telemt` WEB mode). It runs over standard HTTPS or WebSocket on a dedicated DNS-only subdomain and a random 16-character `base_path`, with `access_log off` and `server_tokens off`. Requests to `/`, to `/<base_path>` without a trailing slash, and any unauthenticated probe receive stock nginx `404` from a loopback decoy upstream, leaving no custom decoy page fingerprint.

### Domestic Relay (`Realm`)

When foreign IPs, foreign ASNs, or mobile allowlists block direct connections abroad, add a domestic VPS running [Relay Nodes](/en/relay/). The relay runs Realm (under neutral `netfwd-*` systemd units) and forwards raw TCP bytes from a domestic IP to your foreign exit's Reality listener. Encryption remains end to end between the user's app and the foreign exit; the relay never decrypts traffic. You can also assign a relay its own camouflage SNI (`--sni`) when a mobile carrier checks hostnames.

## Choosing the right setup for your network

```mermaid
%% caption: Practical starting path based on what your network blocks.
flowchart TD
    Start["Foreign VPS"] --> Q1{"Direct TCP/443<br>works?"}
    Q1 -->|"Yes"| Base["Single-server deploy<br>Reality + XHTTP + Hysteria2"]
    Q1 -->|"Blocked / throttled"| Q2{"ASN block or<br>allowlist?"}
    Q2 -->|"Yes"| Relay["Add domestic relay<br>Realm TCP forwarder"]
    Q2 -->|"Home IP block"| Domain["Add Domain Mode<br>Cloudflare fallback"]
    Base --> Q3{"Telegram without<br>VPN app?"}
    Relay --> Q3
    Domain --> Q3
    Q3 -->|"Yes"| TG["Add Telegram WEB proxy<br>dedicated hostname"]
    Q3 -->|"No"| Done["Run meridian test --probe<br>from inside the network"]
    TG --> Done
    class Start accent
    class Q1,Q2,Q3 warn
    class Base,Relay,Domain,TG,Done ok
```

Follow the guide that matches where you land:

- **Direct foreign exit works:** start with the [Deploy Guide](/en/deploy/).
- **Direct server IP is blocked on a home ISP:** add Cloudflare fallback with [Domain Mode](/en/domain-mode/) or move the exit using [IP Blocked Recovery](/en/recovery/).
- **Foreign IPs or ASNs are blocked, or mobile networks enforce allowlists:** put a domestic entry in front with [Relay Nodes](/en/relay/).
- **People need official Telegram without a VPN app:** enable [Telegram WEB Proxy](/en/telegram-proxy/).

## Testing from inside the restricted network

Meridian separates server-side health checks from client-side censorship checks:

- **`meridian check`** connects over SSH to inspect your servers: running services (`ctld`, `netagent`, `netcore`, `netweb`, `netfwd-*`), firewall rules, TLS certificates, exit DNS, and relay-to-exit legs (including checking whether each relay hop stalls between 8 and 32 KB).
- **`meridian test`** runs from your own machine without SSH and sends real VPN traffic through the subscription.
- **`meridian test --probe`** (short form: `meridian probe`) checks the server from the outside the way a censor's active prober does, and runs two blocking diagnostics:
  1. **Server IP vs camouflage SNI:** compares TLS connections to your server with its camouflage SNI, with no SNI, and directly to the real camouflage site. That tells you whether the server IP itself is blocked or only the camouflage SNI is being filtered.
  2. **Data flow past 16–24 KB:** fetches a Meridian-served file larger than 32 KB over TLS (both directly and through the CDN edge when Domain Mode is proxied) to detect TSPU-style byte-count freezes.
  3. **Active-probe exposure:** checks ports, certificates, and Telegram WEB proxy `404` decoy parity.

```bash
meridian check
meridian test --probe
```

> **Where you run `meridian test --probe` matters.** The SNI differential and the 16–24 KB data-flow check measure the network path between *the machine running the command* and your server. Running them from an uncensored foreign VPS or while another VPN is turned on only checks server hygiene. To see real blocking or throttling, turn off any active VPN on your computer and run `meridian test --probe` from inside the restricted network.

What to do based on the output:

- **Camouflage SNI looks blocked:** run `meridian scan SERVER` to find a site in the server's network and switch with `meridian node sni EXIT NEW_SNI` (or `--self-steal` with your own domain, or `meridian relay sni RELAY NEW_SNI`).
- **Server IP looks blocked or stalls at 16–24 KB:** replace the exit on a new IP (`meridian node replace EXIT NEW_IP`), put a [domestic relay](/en/relay/) in front of it, or follow [IP Blocked Recovery](/en/recovery/).
- **Cloudflare CDN path stalls at 16–24 KB:** prefer direct Reality, direct XHTTP, or a domestic relay for users in that network, and keep WSS as fallback only.
