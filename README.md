<p align="center">
  <img src="https://raw.githubusercontent.com/getmeridian/meridian/main/website/public/img/logo-512.png" width="72" alt="Meridian">
</p>

<h1 align="center">Meridian</h1>

<p align="center">
  <strong>Your own VPN. Deployed right, easy to share.</strong><br>
  One command deploys a lightweight, stealth VPN server on your own VPS,<br>
  with a management panel and individual links for family and friends.
</p>

<p align="center">
  <a href="https://getmeridian.org/">Website</a> |
  <a href="https://getmeridian.org/en/getting-started/">Docs</a> |
  <a href="https://getmeridian.org/en/blog/">Blog</a> |
  <a href="https://getmeridian.org/en/blog/07-introducing-meridian-4/">What's new in v4</a>
</p>

<p align="center">
  Demo:
  <a href="https://getmeridian.org/demo/console/">Web Panel</a> |
  <a href="https://getmeridian.org/demo/">Connection Page</a>
</p>

<p align="center">
  <sub>
    Site &amp; docs:
    <a href="https://getmeridian.org/">English</a> |
    <a href="https://getmeridian.org/ru/">Русский</a> |
    <a href="https://getmeridian.org/fa/">فارسی</a> |
    <a href="https://getmeridian.org/zh/">中文</a>
  </sub>
</p>

<p align="center">
  <a href="https://github.com/getmeridian/meridian/actions/workflows/ci.yml"><img src="https://github.com/getmeridian/meridian/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <a href="https://pypi.org/project/meridian-vpn/"><img src="https://img.shields.io/pypi/v/meridian-vpn" alt="PyPI"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-blue.svg" alt="License: MIT"></a>
  <a href="https://github.com/getmeridian/meridian/stargazers"><img src="https://img.shields.io/github/stars/getmeridian/meridian" alt="GitHub stars"></a>
</p>

<br>

<table>
  <tr>
    <td width="29%" valign="top">
      <a href="https://getmeridian.org/demo/">
        <img src="https://raw.githubusercontent.com/getmeridian/meridian/main/website/public/img/showcase/connection-page-phone.webp" alt="Connection page on a phone: pick a platform and app, import with one tap, and connect">
      </a>
    </td>
    <td width="71%" valign="top">
      <a href="https://getmeridian.org/demo/console/">
        <picture>
          <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/getmeridian/meridian/main/website/public/img/showcase/console-people-dark.webp">
          <img src="https://raw.githubusercontent.com/getmeridian/meridian/main/website/public/img/showcase/console-people.webp" alt="Web panel People list: status, expiry, last seen, and traffic against limits">
        </picture>
      </a>
    </td>
  </tr>
</table>

<p align="center">
  <sub>Interactive browser demos with sample data: <strong><a href="https://getmeridian.org/demo/">Connection page</a></strong> | <strong><a href="https://getmeridian.org/demo/console/">Web panel</a></strong></sub>
</p>

---

## Quick start

Install on macOS or Linux (Windows via [WSL](https://getmeridian.org/en/wsl/)):

```bash
curl -sSf https://getmeridian.org/install.sh | bash
meridian setup
```

The quick installer selects the latest compatible 4.x release from PyPI. During a beta, the website installer defaults to that beta.
For a specific release, we recommend `uv tool install "meridian-vpn==4.0.3"` (replace `4.0.3` with your chosen version).
To verify the installer before running it, [check the release’s SHA256SUMS](https://getmeridian.org/en/installation/#verified-install). This verifies the script only. The PyPI package is not hash-pinned.

> Prefer pipx? Run `pipx install meridian-vpn`.
> You only need SSH access to a fresh Debian or Ubuntu VPS (root or passwordless `sudo`). No Docker and no domain required. Coming from Meridian 3.x? Read the [3.x upgrade guide](https://getmeridian.org/en/installation/#upgrading-from-3x) first.

`meridian setup` walks through server selection, camouflage, optional domain or Telegram WEB proxy, and your first users, showing the exact plan before changing anything on the server. To deploy a single server non-interactively:

```bash
meridian deploy 198.51.100.10 --client-name alice
```

---

## Why Meridian

- **Lightweight native stack, zero Docker:** runs comfortably on a 1 GB RAM / 1 vCPU VPS using a single SQLite-backed control service (`ctld`), a static outbound-only Rust node agent (`netagent`), Xray, and nginx. No PostgreSQL, Redis/Valkey, or container daemon.
- **Stealth and hardened by default:** nginx demultiplexes TCP 443 by SNI without decrypting, sending unauthenticated probes to a real website with a valid certificate. Every deploy sets up key-only SSH, UFW, fail2ban, BBR, automatic Let's Encrypt (including bare-IP certificates without a domain), disabled request logs, and zero stored client IPs.
- **Multiple transports on port 443:** VLESS+Reality and XHTTP over TCP 443 alongside Hysteria2 over UDP 443 with Salamander obfuscation, so apps fail over automatically when one transport degrades.
- **Optional Telegram WEB proxy:** runs `telemt` WEB mode on a dedicated subdomain behind a stock nginx `404` decoy so official Telegram apps connect without a VPN client ([guide](https://getmeridian.org/en/telegram-proxy/)).
- **Sharing without tech support:** every person gets an individual connection page in English, Russian, Persian, or Chinese with recommended apps, one-tap import, QR code, account status, and a subscription URL (`Xray JSON`, `Mihomo`, `sing-box`, `Base64`) that updates automatically when you add or replace servers.
- **Management panel included (`meridian panel`):** protected by TOTP or WebAuthn passkeys. Add or revoke people, copy links and QR codes, set expiry dates, traffic quotas, and device limits, cut off active sessions, and monitor server health.
- **Scale and recover cleanly:** add exits, domestic Realm relays, or split-routing gateways through reviewed `plan` and `apply` changes; keep encrypted off-server backups (`meridian backup pull`) and rebuild on a fresh VPS with `meridian restore`.

---

## Day-to-day commands

| Command | What it does |
|---------|--------------|
| `meridian panel` | Open the self-hosted web management panel |
| `meridian client add bob carol` | Create individual links and connection pages |
| `meridian node add 198.51.100.20 --name germany` | Add another exit node (outbound-only `netagent`) |
| `meridian relay add 203.0.113.10 --exit main` | Add a domestic Realm relay in front of an exit |
| `meridian node replace main 198.51.100.30` | Move a blocked exit to a fresh VPS without breaking links |
| `meridian node telegram-proxy main tg.example.com` | Add a Telegram WEB proxy (or `--auto` to test) |
| `meridian test --probe` | Verify end-to-end traffic and inspect the server as a censor sees it |
| `meridian backup pull` / `meridian restore` | Pull an encrypted backup or rebuild on a new server |
| `meridian check` / `meridian doctor --ai` | Check fleet health over SSH or generate a redacted diagnostic report |

---

## Supported client apps

Each connection page recommends the right client for the visitor's device automatically:

| App | Platforms |
|-----|-----------|
| [Happ](https://happ.su/) | iOS, Android, Windows, macOS, Linux |
| [FlClashX](https://github.com/pluralplay/FlClashX/releases/latest) | Android, Windows, macOS, Linux |
| [Clash Mi](https://clashmi.app/download) | iOS, Android, Windows, macOS, Linux |
| [Throne](https://github.com/throneproj/Throne/releases/latest) | Windows, macOS, Linux |

And more: any client that imports `Xray JSON`, `Mihomo`, `sing-box`, or `Base64` subscriptions works out of the box.

---

## Documentation

| Topic | Links |
|-------|-------|
| **Getting started** | [Quick guide](https://getmeridian.org/en/getting-started/), [Installation](https://getmeridian.org/en/installation/), [Windows (WSL)](https://getmeridian.org/en/wsl/), [Deploy](https://getmeridian.org/en/deploy/) |
| **Operations** | [Domain mode](https://getmeridian.org/en/domain-mode/), [Relays](https://getmeridian.org/en/relay/), [Telegram WEB proxy](https://getmeridian.org/en/telegram-proxy/), [Recovery](https://getmeridian.org/en/recovery/) |
| **Reference & blog** | [CLI reference](https://getmeridian.org/en/cli-reference/), [Architecture](https://getmeridian.org/en/architecture/), [Security](https://getmeridian.org/en/security/), [Meridian 4 blog post](https://getmeridian.org/en/blog/07-introducing-meridian-4/) |
| **AI agents** | Run `meridian help agents` or point your agent at [getmeridian.org/llms.txt](https://getmeridian.org/llms.txt) |

<br>

<p align="center">
  <a href="CONTRIBUTING.md">Contributing</a> |
  <a href="https://github.com/getmeridian/meridian/issues">Issues</a> |
  <a href="LICENSE">MIT License</a>
</p>
