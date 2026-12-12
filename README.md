<p align="center">
  <img src="https://raw.githubusercontent.com/getmeridian/meridian/main/website/public/img/logo-512.png" width="80" alt="Meridian">
</p>

<h1 align="center">Meridian</h1>

<p align="center"><strong>Self-hosted VPN panel and CLI for Xray</strong></p>

<p align="center">
  <a href="https://github.com/getmeridian/meridian/actions/workflows/ci.yml"><img src="https://github.com/getmeridian/meridian/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <a href="https://pypi.org/project/meridian-vpn/#history"><img src="https://img.shields.io/badge/PyPI-meridian--vpn-blue" alt="meridian-vpn releases on PyPI"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-blue.svg" alt="License: MIT"></a>
  <a href="https://github.com/getmeridian/meridian/stargazers"><img src="https://img.shields.io/github/stars/getmeridian/meridian" alt="GitHub stars"></a>
</p>

Meridian 4 sets up a VPN on a fresh Debian or Ubuntu VPS without Docker or a domain. The wizard runs on your computer, connects to the server over SSH and configures VLESS Reality, XHTTP and Hysteria2. It tests the connection with real traffic before it gives you a link to share.

Manage access in the built-in **web panel**. Each person gets one private link that opens a **connection page** in a browser or adds a subscription in a VPN app. You can also enable a [Telegram WEB proxy](https://getmeridian.org/en/telegram-proxy/).

<p align="center">
  <a href="https://getmeridian.org/en/getting-started/"><strong>Get started</strong></a> |
  <a href="https://getmeridian.org/ru/getting-started/">Русский</a> |
  <a href="https://getmeridian.org/fa/getting-started/">فارسی</a> |
  <a href="https://getmeridian.org/zh/getting-started/">简体中文</a> |
  <a href="https://getmeridian.org/demo/console/">Try the panel</a> |
  <a href="https://getmeridian.org/demo/">Open a sample link</a>
</p>

<p align="center">
  <img src="https://raw.githubusercontent.com/getmeridian/meridian/main/website/public/img/overview.webp" width="760" alt="Meridian sets up firewall, SSH hardening, nginx SNI routing on port 443, Xray (Reality, XHTTP, Hysteria2), control service and web panel, and TLS certificates, then generates a connection page and subscription URL for each person">
</p>

<p align="center">
  <a href="https://getmeridian.org/#video"><img src="https://raw.githubusercontent.com/getmeridian/meridian/main/website/public/video/meridian-setup-thumbnail.jpg" width="640" alt="Video: a full meridian setup, start to finish"></a>
  <br><sub><a href="https://getmeridian.org/#video">Watch a full <code>meridian setup</code></a> (3½ min) | <a href="https://getmeridian.org/video/meridian-setup.mp4">download MP4</a> | <a href="https://getmeridian.org/ru/#video">по-русски</a></sub>
</p>

## Web panel and connection pages

Interactive browser demos with sample data:

<table>
  <tr>
    <td width="30%" valign="top"><a href="https://getmeridian.org/demo/"><img src="https://raw.githubusercontent.com/getmeridian/meridian/main/website/public/img/showcase/connection-page-phone.webp" alt="Connection page on a phone: pick a platform and app, import with one tap, and connect"></a></td>
    <td width="70%" valign="top"><a href="https://getmeridian.org/demo/console/"><img src="https://raw.githubusercontent.com/getmeridian/meridian/main/website/public/img/showcase/console-people.webp" alt="Web panel People list: status, expiry, last seen, and traffic against limits"></a></td>
  </tr>
  <tr>
    <td valign="top"><a href="https://getmeridian.org/demo/"><img src="https://raw.githubusercontent.com/getmeridian/meridian/main/website/public/img/showcase/connection-page-account.webp" alt="Account panel on a connection page: status, traffic, and days left"></a></td>
    <td valign="top"><a href="https://getmeridian.org/demo/console/#/servers"><img src="https://raw.githubusercontent.com/getmeridian/meridian/main/website/public/img/showcase/console-servers.webp" alt="Web panel Servers screen: node health, versions, and monthly allowances"></a></td>
  </tr>
</table>

<p align="center"><b><a href="https://getmeridian.org/demo/">Try the connection page</a></b> | <b><a href="https://getmeridian.org/demo/console/">Try the web panel</a></b></p>

- **Web panel (`meridian panel`):** manage people, share links and QR codes, set expiry dates, traffic quotas, and optional device limits, cut off active sessions, and monitor server health.
- **Connection page:** available in English, Russian, Persian, and Chinese. Shows recommended apps, one-tap import, QR code, account status, and an optional one-tap **Telegram only** link. The same URL works directly as a subscription in VPN apps (`Xray JSON`, `Mihomo`, `sing-box`, `Base64`).

## Install

These instructions cover **Meridian 4 (beta)**. The default [PyPI release](https://pypi.org/project/meridian-vpn/) is still 3.x. Already running 3.x? Read the [migration guide](https://getmeridian.org/en/installation/#upgrading-from-3x) first.

Run this on macOS or Linux, or in [WSL on Windows](https://getmeridian.org/en/wsl/).

```bash
curl -sSf https://getmeridian.org/install.sh | bash
```

Or select version 4 with [uv or pipx](https://getmeridian.org/en/installation/#manual-install).

```bash
uv tool install 'meridian-vpn>=4.0.0b0,<5'
```

You need SSH access as root or a user with passwordless sudo. If your provider gave you [only a password](https://getmeridian.org/en/deploy/#password-only-servers), the interactive wizard can create and install a key.

## Quick start

```bash
meridian setup
```

The interactive wizard walks through server setup, camouflage selection, optional domain or Telegram WEB proxy, and your first users, showing a plan before touching anything.

For a single server in one line:

```bash
meridian deploy 198.51.100.10 --client-name alice
```

Send each person their link. Useful day-to-day commands:

```bash
meridian panel                                      # open the web panel
meridian client add bob carol                       # add people
meridian node telegram-proxy main tg.example.com    # add Telegram WEB proxy (or --auto to test)
meridian test                                       # test traffic end to end
```

## What Meridian sets up

- **Multiple transports on port 443:** VLESS+Reality and XHTTP on TCP 443, plus Hysteria2 on UDP 443 with Salamander obfuscation. Capable apps switch automatically if one path degrades.
- **SNI camouflage:** nginx routes TCP 443 by SNI without decrypting. Probes without your key reach a real site (or your own domain with `--self-steal`) and see a valid certificate.
- **Optional Telegram WEB proxy:** runs `telemt` WEB mode on a dedicated subdomain with a stock nginx `404` decoy so official Telegram apps (iOS 13.0+, Android 13.0+, Desktop 7.1+) connect without a VPN app. [Guide](https://getmeridian.org/en/telegram-proxy/).
- **Hardening and privacy:** key-only SSH, fail2ban, BBR, UFW, automatic Let's Encrypt certificates (including IP certificates with no domain), disabled nginx request logs, and no stored client IPs.
- **Scale and recovery:** add exits, domestic relays, or routing gateways anytime, keep encrypted off-server backups (`meridian backup pull`), and rebuild on a new VPS with `meridian restore`.

## Grow and diagnose

```bash
meridian node add 198.51.100.20 --name germany      # add another exit
meridian relay add 203.0.113.10 --exit main         # add a domestic Realm relay
meridian node replace main 198.51.100.30            # move a blocked exit without breaking links
meridian test 198.51.100.10 --probe                 # inspect the server as a censor sees it
meridian check                                      # check server health over SSH
meridian doctor --ai                                # redacted diagnostic report
```

## Client apps

| App | Platforms |
|-----|-----------|
| [Happ](https://happ.su/) | iOS, Android, Windows, macOS, Linux |
| [FlClashX](https://github.com/pluralplay/FlClashX/releases/latest) | Android, Windows, macOS, Linux |
| [Clash Mi](https://clashmi.app/download) | iOS, Android, Windows, macOS, Linux |
| [Throne](https://github.com/throneproj/Throne/releases/latest) | Windows, macOS, Linux |

Each connection page recommends the right app for the visitor's device.

## Documentation

- **Guides:** [Getting started](https://getmeridian.org/en/getting-started/) | [Deploy](https://getmeridian.org/en/deploy/) | [Domain mode](https://getmeridian.org/en/domain-mode/) | [Telegram WEB proxy](https://getmeridian.org/en/telegram-proxy/) | [How blocking works](https://getmeridian.org/en/how-blocking-works/) | [Recovery](https://getmeridian.org/en/recovery/)
- **Reference:** [CLI reference](https://getmeridian.org/en/cli-reference/) | [Architecture](https://getmeridian.org/en/architecture/) | [Security](https://getmeridian.org/en/security/)
- **AI agents:** [CLI guide for agents](https://getmeridian.org/agents.md) (`meridian help agents`) | [Markdown docs index](https://getmeridian.org/llms.txt)
- **Contributing:** [CONTRIBUTING.md](CONTRIBUTING.md) | [Issues](https://github.com/getmeridian/meridian/issues)
- **License:** [MIT](LICENSE)
