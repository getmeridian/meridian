---
title: Set up a Telegram WEB proxy with telemt
description: Run a Telegram WEB proxy on a Meridian server. Choose a hostname, share a link or QR code and check which Telegram apps and features work.
sidebar:
  label: Telegram WEB Proxy
---

Meridian can run an optional Telegram WEB proxy on any exit server using `telemt` (3.5.17, WEB mode). People tap one `tg://webproxy` link or scan one QR code from their personal connection page, and official Telegram connects over HTTPS without installing a separate VPN app.

Supported official apps:

- **iOS**: Telegram 13.0 or newer
- **Android**: Telegram 13.0 or newer
- **Desktop**: Telegram Desktop 7.1 or newer

## What works and what does not

Be upfront with the people you share this with:

- **Works**: messages, channels, photos, videos, file transfers, and push notifications.
- **Does not work**: voice and video calls on mobile do not go through Telegram's WEB proxy.
- **Mobile lifecycle**: on iOS and Android, the proxy runs inside Telegram's built-in WebView only while the app is open.

People who need calls, other apps, or background traffic should still import the full VPN subscription on their connection page. The Telegram WEB proxy is a convenient way to keep Telegram reachable on devices where installing a VPN app is difficult.

## Why a hostname is required

Official Telegram apps reject bare IP addresses inside `tg://webproxy` links. Unlike Meridian's VLESS+Reality or IP-mode XHTTP paths, a Telegram WEB proxy always requires a domain name with a valid TLS certificate.

That hostname must also be **dedicated** to the Telegram WEB proxy. Do not reuse your control panel domain, your [Domain Mode](/en/domain-mode/) VPN domain (`--domain`), your Reality camouflage SNI (`--sni` or `--self-steal`), or a hostname already attached to another exit.

## How traffic and decoy routing work

Meridian installs a pinned, SHA-256-verified static build of `telemt` under a neutral host name (`/usr/local/bin/netweb` and `netweb.service`) and generates a random 16-character secret `base_path` for each exit.

On port 443, `nginx stream` inspects the TLS SNI and routes your Telegram proxy hostname to a dedicated local `nginx http` server with a Let's Encrypt certificate (`server_tokens off`, `access_log off`). Only requests under `/<base_path>/` reach `netweb`, where `telemt` checks the person's HMAC-derived secret and relays MTProto traffic to Telegram's data centers.

Every other request goes to a loopback stock nginx `404` decoy:

- `/` returns nginx's built-in `404` page.
- `/<base_path>` (without a trailing slash) returns `404` directly instead of a `301` redirect that would confirm the path exists.
- Any unauthenticated request under `/<base_path>/` is sent by `netweb` to the same loopback `404` upstream.

There is no custom decoy HTML page to fingerprint and no proxy response headers to leak.

```mermaid
%% caption: Authenticated Telegram clients enter through the secret base path; root requests and probes receive stock nginx 404.
flowchart LR
    TG["Telegram app<br>iOS / Android / Desktop"] -->|"TLS :443"| Nginx["nginx :443<br>dedicated host"]
    Nginx -->|"/{base_path}/"| Netweb["netweb (telemt)<br>WEB mode"]
    Netweb -->|"MTProto"| DCs["Telegram DCs"]
    Nginx -->|"/ or no-slash"| Decoy["Loopback decoy<br>stock nginx 404"]
    Netweb -->|"unauth probe"| Decoy
    class TG accent
    class DCs ok
    class Decoy muted
```

## Choosing a hostname

You have three ways to supply the hostname. Pick the one that fits what you already own.

| Option | DNS setup | Certificate quota | Privacy and blocking | Moving to a new VPS IP | Best for |
|--------|-----------|-------------------|----------------------|------------------------|----------|
| **Your own subdomain** | Add one DNS-only `A` record | Dedicated per domain | Best (private name, IP stays out of hostname) | Update `A` record; links keep working | Long-term daily use |
| **Free subdomain** | Create record at a DDNS provider | Dedicated per subdomain (PSL) | Moderate (shared suffix can be blocked together) | Update `A` record at provider; links keep working | No domain purchase |
| **Quick test (`--auto`)** | None | Shared weekly `sslip.io` cap | Lowest (IP visible in hostname and cert logs) | Hostname changes; everyone needs new link | Trying it out today |

### Your own subdomain (recommended)

This is the most reliable option for ongoing use.

1. Pick a dedicated subdomain that is not used anywhere else in your fleet, such as `tg.example.com`.
2. In your DNS provider, create an `A` record pointing `tg.example.com` to your exit server's IPv4 address.
3. Keep the record **DNS-only**. If you use Cloudflare, leave the cloud icon **grey** (not proxied).
4. Enable the proxy on the exit:

```bash
meridian node telegram-proxy main tg.example.com
```

**Why Cloudflare orange cloud breaks it:** Telegram's mobile WebView sends carrier requests with `credentials: 'omit'`, so it cannot keep or replay Cloudflare challenge cookies. Orange-cloud proxying also interferes with streaming requests and bot checks, causing silent connection failures. Always keep the record grey-cloud (DNS-only).

You do not need an expensive domain. A 6-to-9-digit numeric `.xyz` domain (often around $1 per year at standard registrars) works well as a dedicated name for Telegram WEB proxy. If you ever replace your exit VPS, point the `A` record at the new IP and existing `tg://webproxy` links keep working after DNS updates.

### Free subdomain

If you do not want to buy a domain, you can use a free Dynamic DNS provider. Meridian specifically recommends **`dynv6.net`**, **`dpdns.org`**, and **`duckdns.org`**.

**Why these three:** all three suffixes are listed on the Public Suffix List (PSL). Let's Encrypt counts weekly certificate limits per entry on that list, so a subdomain like `myname.dynv6.net` receives its own certificate quota instead of colliding with everyone else using the same provider.

Set up one of them and wait 1 to 5 minutes for DNS to resolve:

- **`dynv6.net`**: sign in at `dynv6.net`, create a new zone (for example `myname.dynv6.net`), put your exit server's IPv4 address in the IPv4 (`A`) field, and save.
- **`dpdns.org`**: register a free `.dpdns.org` subdomain through DigitalPlat Domain (`domain.digitalplat.org`), delegate its nameservers to your DNS host (for example Cloudflare with grey cloud / DNS-only), and create an `A` record pointing to your exit server IP.
- **`duckdns.org`**: sign in at `duckdns.org`, add a subdomain (for example `myname.duckdns.org`), paste your exit server's IPv4 address into `current ip`, and click update.

Then enable Telegram WEB proxy with that hostname:

```bash
meridian node telegram-proxy main myname.dynv6.net
```

**Honest trade-offs to know:**

- **Shared suffix blocking**: censors can block an entire free suffix (such as `*.duckdns.org` or `*.dynv6.net`) at once.
- **Third-party uptime**: DNS resolution depends on the free provider staying online and keeping your account active.
- **Manual IP updates**: if you move your exit to a new VPS, log in to the DDNS provider and update the `A` record to the new IP.

### Quick test without a domain (`--auto`)

If you want to test Telegram WEB proxy immediately with zero DNS setup, use automatic mode. Meridian maps your exit's IP onto a hyphenated `sslip.io` address (for example `198-51-100-10.sslip.io`), which resolves directly back to `198.51.100.10`.

You can turn it on in three places:

- On an existing exit:

```bash
meridian node telegram-proxy main --auto
```

- During a single-server deploy:

```bash
meridian deploy 198.51.100.10 --telegram-proxy-domain auto
```

- In `meridian setup`: pick the **Quick test without a domain** option when prompted for Telegram WEB proxy.

**Honest trade-offs to know before sharing widely:**

- **Shared Let's Encrypt weekly rate limit**: `sslip.io` is not on the Public Suffix List, so every `*.sslip.io` user shares one Let's Encrypt certificate quota. Issuing a first certificate or renewing it every 60 days can be delayed when that shared cap is full.
- **IP visible in the hostname and logs**: your exit server's IP address appears directly in the hostname and in public Certificate Transparency logs, and `*.sslip.io` is easy for a censor to block as a pattern.
- **Tied to one IP**: if you move to a new VPS or get a new IP address, the `sslip.io` hostname changes too. Every person will need to open their connection page again and tap the new Telegram link.

**Upgrading to your own domain later** takes one command:

```bash
meridian node telegram-proxy main tg.example.com
```

Meridian issues the certificate for `tg.example.com`, updates nginx and `netweb`, retires the old `sslip.io` configuration, and publishes the new link to every active person's connection page automatically.

## Commands and management

### Enable during setup or deploy

Interactive wizard (multi-server or single-server):

```bash
meridian setup
```

Single-server deploy with your own domain or quick-test mode:

```bash
meridian deploy 198.51.100.10 --telegram-proxy-domain tg.example.com
meridian deploy 198.51.100.10 --telegram-proxy-domain auto
```

When adding another exit to an existing fleet:

```bash
meridian node add 198.51.100.20 --name finland --telegram-proxy-domain tg2.example.com
```

### Manage on an existing exit

```bash
meridian node telegram-proxy main tg.example.com
meridian node telegram-proxy main --auto
meridian node telegram-proxy main tg.example.com --carrier websocket
meridian node telegram-proxy main --remove
```

The default carrier is `https`. Available `--carrier` values are `https`, `https-lanes`, `websocket`, and `websocket-lanes`. Stick with `https` unless a specific network interferes with long-lived HTTP streams, in which case `websocket` is a useful alternative.

To remove a Telegram WEB proxy on a single-server redeploy, you can also pass `--no-telegram-proxy` to `meridian deploy`. Removing it stops and retires `netweb.service`, deletes `/etc/netagent/netweb.toml` and the nginx vhost, and clears the Telegram link from connection pages. See the [CLI Reference](/en/cli-reference/) for every flag.

### Verify health and decoy behavior

Check that `netweb.service`, nginx, and the TLS certificate are healthy over SSH:

```bash
meridian check
```

Check the public hostname from the outside the way a censor's active prober does:

```bash
meridian test --probe
```

For a Telegram WEB proxy, `meridian test --probe` confirms that `/` returns stock `404`, `/<base_path>` does not return a redirect, unauthenticated requests to `/<base_path>/` match the root `404`, and no proxy headers or identifiers leak. For more on how active probing works, see [How Blocking Works](/en/how-blocking-works/).

## How links sync to users

You do not need to manage MTProto secrets by hand:

- The control service (`ctld`) derives each active person's 16-byte secret from their UUID, hostname, and `base_path` using HMAC-SHA256, signs the updated node document, and pushes it to the exit's `netagent`.
- Every active person whose access profile includes that exit sees a **Telegram WEB proxy** card with an **Open in Telegram** button and a QR code on their personal connection page.
- In the owner web panel, the **Share** dialog for each person includes the same live link and QR code. You can also view it from the CLI with `meridian client show NAME --connections`.
- Adding, disabling, expiring, or removing a person hot-reloads `netweb` in place without restarting the service or dropping other people's active Telegram sessions. Rotating or reissuing a person's credentials updates their Telegram WEB proxy secret the same way.
- Known account expiry deadlines are enforced locally on each exit by `netagent` using the last negotiated service clock, so expired Telegram WEB proxy access is revoked on time even if the control service is temporarily unreachable. See [Client Management](/en/client-management/).
