---
title: 域名模式
description: 添加 Cloudflare CDN 备用线路、self-steal 伪装以及各域名角色的区分。
---

## 域名模式带来了什么

```bash
meridian deploy 198.51.100.10 --domain vpn.example.com
```

没有域名时，出口默认已经在服务器 IP 上提供 Reality、XHTTP 和 Hysteria2（使用 Let's Encrypt IP 证书）。加上 `--domain` 会带来两项变化：

- **XHTTP** 迁到你的域名上，并新增 **WSS**，由 acme.sh 自动申请和续期 Let's Encrypt 证书。
- 开启 Cloudflare 代理后，这两条路径都经由 Cloudflare CDN 传输，即使服务器 IP 被封锁也能保持可达。

控制服务、网页面板和连接页面仍保留在服务器的 IP 证书上；VPN 域名只承载 VPN 路径。

UDP/443 上的 Hysteria2 也会改用域名证书（参见 [Hysteria2 和 Cloudflare](#hysteria2-和-cloudflare)）。使用 `--no-hysteria2` 可关闭它。

```mermaid
%% caption: 四种 DNS 角色对比：纯 IP 默认部署、Cloudflare 代理 CDN 备用、仅 DNS 的 self-steal 伪装，以及独立的仅 DNS Telegram WEB 代理子域名。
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

### Self-steal 与 Telegram WEB 代理

同一台出口上的域名还可以承担另外两个角色，两者都必须使用**仅 DNS** 记录（Cloudflare 灰色云朵，不开启代理）：

- **Self-steal（`--self-steal`）** 让 Reality 伪装成你自己的域名，而不是借用第三方网站：运行 `meridian deploy 198.51.100.10 --sni www.example.com --self-steal`（或 `--domain vpn.example.com --self-steal`）。Meridian 会申请 Let's Encrypt 证书，并用 nginx 默认 `404` 回应未认证探测。由于开启 Cloudflare 代理的域名解析到 Cloudflare 而不是出口，要同时使用 self-steal 和 Cloudflare CDN 需要两个域名：一个仅 DNS 的域名给 `--sni`，另一个开启代理的域名给 `--domain`。
- **Telegram WEB 代理**需要单独的仅 DNS 子域名（例如 `tg.example.com`），不能与 `--domain`、`--sni` 或面板域名共用，也不要开启 Cloudflare 代理。参见 [Telegram WEB 代理](/zh/telegram-proxy/)。

## Cloudflare 设置

按此顺序操作，可确保首次证书签发顺利通过：

1. 在 Cloudflare 中添加域名，创建指向服务器 IP 的 **A 记录**。
2. 将云朵图标保持为**灰色**（DNS only）。
3. 运行 `meridian deploy 198.51.100.10 --domain vpn.example.com`，由 Meridian 完成证书签发。
4. 将记录切换为**橙色云朵**（Proxied）。
5. 将 SSL/TLS 设为 **Full (Strict)**，并在 Network 设置中开启 **WebSockets**。

部署结束时终端会再次打印这些步骤。

> **重要：** 证书通过端口 80 的 HTTP-01 验证签发和续期。Cloudflare 的 **Always Use HTTPS** 会打断该验证，请关闭它，或为 `/.well-known/acme-challenge/*` 添加豁免规则。

在俄罗斯等地区，经由 Cloudflare 的连接经常在 16–24 KB 后卡住，且境外 CDN IP 通常不在移动网络白名单内。请把 CDN 路径作为 Reality 和中继之外的备用方案。参见[封锁如何工作](/zh/how-blocking-works/)。

## 连接链接

每位用户的订阅和连接页面都会列出全部路径：

| 路径 | 走向 | 适用场景 |
|------|------|----------|
| Reality | 直连服务器 IP | 主路径，延迟最低 |
| XHTTP | 你的域名（开启代理时经由 Cloudflare） | Reality 被封锁或限速 |
| WSS | 你的域名（开启代理时经由 Cloudflare） | 服务器 IP 被封锁 |
| Hysteria2 | 通过 UDP/443 直连服务器 IP，使用域名证书 | 丢包严重的网络或所有 TCP 路径受阻 |

支持 Xray JSON、Mihomo 或 sing-box 订阅的应用会在某条路径失效时自动切换。其他应用会将各条路径显示为独立节点。

## Hysteria2 和 Cloudflare

Hysteria2 通过 UDP 直连服务器 IP，域名仅用于校验 TLS 证书。因此即使 A 记录开启了 Cloudflare 代理（Cloudflare 不转发任意 UDP 流量），Hysteria2 依然可以工作。Salamander 混淆可隐藏 QUIC 特征。在屏蔽 UDP 的网络中，应用会回退到排在前面的 TCP 路径。

## 稍后添加域名

加上 `--domain` 重新运行部署命令即可，原有 Reality 链接保持可用。若以后要移除域名，不带 `--domain` 重新部署：WSS 会被移除，XHTTP 和 Hysteria2 切回服务器 IP 证书，订阅会自动更新。
