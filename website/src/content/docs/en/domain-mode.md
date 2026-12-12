---
title: Domain Mode
description: Add Cloudflare CDN fallback, self-steal camouflage, and separate DNS roles.
---

## What domain mode adds

```bash
meridian deploy 198.51.100.10 --domain vpn.example.com
```

Without a domain, an exit already runs Reality, XHTTP, and Hysteria2 on its IP address with a Let's Encrypt IP certificate. Adding `--domain` changes two things:

- **XHTTP** moves to your domain and **WSS** is added there, using a Let's Encrypt certificate issued and renewed by acme.sh.
- Once proxied through Cloudflare, both paths travel over Cloudflare's CDN and stay reachable if your server IP gets blocked.

The control service, web panel, and connection pages remain on the server's IP certificate. Your VPN domain carries VPN paths only.

Hysteria2 on UDP/443 also switches to the domain certificate (see [Hysteria2 and Cloudflare](#hysteria2-and-cloudflare)). Pass `--no-hysteria2` to turn it off.

```mermaid
%% caption: Compare the four DNS roles: bare-IP defaults, Cloudflare-proxied CDN fallback, DNS-only self-steal, and a separate DNS-only subdomain for Telegram WEB proxy.
flowchart LR
    IP["IP-only deploy<br>no domain"] -->|"direct IP cert"| Base["Reality + XHTTP<br>+ Hysteria2 UDP/443"]
    CF["VPN domain<br>--domain (proxied)"] -->|"Cloudflare CDN<br>orange cloud"| CDN["XHTTP + WSS via CDN<br>Hysteria2 direct UDP"]
    SS["Self-steal domain<br>--self-steal (DNS-only)"] -->|"direct TLS :443<br>grey cloud"| Own["Reality imitates your site<br>stock nginx 404 to probes"]
    TG["Telegram subdomain<br>separate DNS-only"] -->|"direct HTTPS :443<br>no CDN proxy"| Web["Telegram WEB proxy<br>secret base path"]
    class IP muted
    class CF accent
    class CDN ok
    class SS accent
    class Own ok
    class TG warn
    class Web ok
```

### Self-steal and Telegram WEB proxy

Domains can also fill two other roles on the same exit, each requiring a **DNS-only** record (grey cloud in Cloudflare, not proxied):

- **Self-steal (`--self-steal`)** lets Reality imitate a domain you own instead of borrowing a third-party site: run `meridian deploy 198.51.100.10 --sni www.example.com --self-steal` (or `--domain vpn.example.com --self-steal`). Meridian issues a Let's Encrypt certificate and answers unauthenticated probes locally with nginx's stock `404`. Because a Cloudflare-proxied name resolves to Cloudflare rather than your exit, combining self-steal with Cloudflare CDN requires two hostnames: a DNS-only name for `--sni` and a proxied name for `--domain`.
- **Telegram WEB proxy** requires its own dedicated DNS-only subdomain (such as `tg.example.com`), separate from `--domain`, `--sni`, and the panel domain. Do not proxy it through Cloudflare. See [Telegram WEB Proxy](/en/telegram-proxy/).

## Cloudflare setup

Follow this order so certificate issuance succeeds on the first try:

1. Add your domain in Cloudflare and create an **A record** pointing to your server IP.
2. Keep the cloud icon **grey** (DNS only).
3. Run `meridian deploy 198.51.100.10 --domain vpn.example.com` so Meridian can issue the certificate.
4. Switch the record to **orange cloud** (Proxied).
5. Set SSL/TLS to **Full (Strict)** and enable **WebSockets** under Network settings.

Deploy prints this checklist again when it finishes.

> **Important:** Let's Encrypt validates the domain with an HTTP-01 challenge on port 80. Cloudflare's **Always Use HTTPS** breaks renewals; turn it off, or add a rule exempting `/.well-known/acme-challenge/*`.

From Russia, Cloudflare connections often stall after 16 to 24 KB, and foreign CDN IPs are usually excluded from mobile whitelists. Keep CDN paths as a fallback alongside Reality and relays. See [How Blocking Works](/en/how-blocking-works/).

## Connection links

Each person's subscription and connection page list every configured path:

| Path | Route | When it helps |
|------|-------|---------------|
| Reality | Direct to server IP | Primary path, lowest latency |
| XHTTP | Your domain (via Cloudflare when proxied) | Reality is blocked or throttled |
| WSS | Your domain (via Cloudflare when proxied) | Server IP is blocked |
| Hysteria2 | Server IP over UDP/443 with domain certificate | Lossy links, or when TCP paths are blocked |

Apps using Xray JSON, Mihomo, or sing-box subscriptions switch paths automatically when one fails. Other apps list each path as a separate entry.

## Hysteria2 and Cloudflare

Hysteria2 dials your server IP directly over UDP and uses the domain only for TLS verification. It keeps working even when the A record is proxied through Cloudflare (which does not carry arbitrary UDP). Salamander obfuscation disguises packet headers so they do not look like QUIC. Where UDP is blocked, apps fall back to the TCP paths listed ahead of it.

## Adding a domain later

Re-run your deploy command with `--domain` added; existing Reality links keep working. To remove the domain later, redeploy without `--domain`: WSS is retired, XHTTP and Hysteria2 return to the server's IP certificate, and subscriptions update automatically.
