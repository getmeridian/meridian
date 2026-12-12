---
title: "自托管代理工具横评：网页面板、桌面应用、脚本与 Meridian"
description: "对比 3x-ui、Marzban、Hiddify Manager、Remnawave、Outline、Amnezia、reality-ezpz 与 Meridian 4 在运行时栈、服务器加固、多机管理及用户连接方式上的差异。"
date: 2026-03-21
updated: 2026-12-12
author: "Meridian Team"
category: comparison
tags:
  - comparison
  - 3x-ui
  - remnawave
  - outline
  - amnezia
  - self-hosted
readingTime: 6
heroAlt: "五个各具特征的几何图形代表不同的自托管代理工具"
---

大多数自托管代理工具底层跑的都是同一批内核（Xray、sing-box 或 WireGuard）。真正把它们拉开差距的，不是支持了多少协议，而是服务器运维工作由谁承担，以及整套技术栈有多重。下面五个实际问题就能把它们分清楚：

1. VPS 上究竟会安装什么运行时栈（原生二进制，还是 Docker 加数据库）？
2. 谁来配置证书、SSH 加固、UFW 防火墙和 443 端口？
3. 不懂技术的亲友实际怎么连上服务器？
4. 单机方案扩展到多台出口和中继时有多稳妥？
5. 变更落到线上服务器之前，能不能先审核预览？

## 网页面板：3x-ui、Marzban、Hiddify Manager

[3x-ui](https://github.com/MHSanaei/3x-ui) 是一款轻量的 Xray-core 网页面板，可通过脚本或 Docker 安装。它会自动生成随机用户名、密码和面板路径，协议与传输方式覆盖极广（VLESS、VMess、Trojan、Shadowsocks、WireGuard、AmneziaWG、Hysteria2、Reality、XHTTP），同时支持单用户限额、到期时间、IP 数量限制、订阅、机器人与多节点。证书和 UFW 规则作为可选项放在 `x-ui` 菜单里，开放哪些端口仍由你自己决定。如果你想在一台小规格 VPS 上用浏览器自由折腾尽可能多的协议，3x-ui 很合适。

[Marzban](https://github.com/Gozargah/Marzban) 是基于 Docker 的 Xray 面板，提供 REST API，通过 Marzban Node 支持多机扩展，协议涵盖基于 TLS 或 Reality 的 VMess、VLESS、Trojan 与 Shadowsocks。它的控制台默认不直接暴露在裸 IP 上，需要自备域名证书或通过 SSH 隧道访问。如果你已经有围绕其 API 构建的 Docker 自动化流程，它依然是可靠的选择。

[Hiddify Manager](https://github.com/hiddify/Hiddify-Manager) 打包了横跨 Xray 与 sing-box 的 20 多种协议配置，外加 Telegram 代理、单用户页面、Cloudflare 集成、多域名以及自家客户端应用。它的定位是覆盖面最广的全能工具箱。其 README 明确要求你自行关闭未使用的端口，并维护一套相对较重的多服务运行环境。

## Remnawave

[Remnawave](https://docs.rw/) 是一套功能完整的 Docker Compose 面板，后端依赖 PostgreSQL 和 Valkey，支持在其他服务器上挂载节点、独立订阅服务以及通过 squad 将用户映射到自定义 Xray Config Profile。各个组件需要你自行组装：Docker Compose、反向代理（Caddy、nginx 或 Traefik，通常配合域名）、Xray 配置模板、Host 与 squad。由于要同时运行 PostgreSQL、Valkey 和 Node 容器，其官方文档建议面板服务器至少配备 2 GB 内存和 2 核 CPU。如果你需要在浏览器里深度定制入站配置，且本身就熟悉 Docker 与反向代理运维，Remnawave 正是面向这一工作流设计的。

## 应用优先：Outline 与 Amnezia

[Outline](https://getoutline.org/) 通过桌面端应用（Outline Manager）驱动部署，并向 Outline 客户端分发访问密钥。原生 Shadowsocks 如今很容易被现代审查系统识别；针对更严苛的网络，Outline 文档提供了 Shadowsocks over WebSockets 方案，但需要手工在 TLS 网页服务器之后配置 `outline-ss-server`。

[Amnezia](https://amnezia.org/) 同样把全部流程集中在桌面端应用里。填入服务器 IP 和 SSH 凭据后，它会在服务器上安装对应协议的 Docker 容器，可选 WireGuard、OpenVPN、IKEv2、基于 Cloak 或 Shadowsocks 的 OpenVPN、AmneziaWG 或 Xray。你可以通过 `vpn://` 密钥分享访问权限，也能导出原生 WireGuard / AmneziaWG 配置文件供路由器和其他客户端使用。如果你需要 WireGuard 系列协议、路由器配置或完全不碰终端，Amnezia 覆盖的正是 Meridian 有意不涉足的领域。

## 安装脚本：reality-ezpz

[reality-ezpz](https://github.com/aleskxyz/reality-ezpz) 用一条命令安装 Docker 并搭建基于 Xray 或 sing-box 的单机 VLESS（Reality 或 TLS）服务，可选配 TUIC、Hysteria2 和 ShadowTLS。用户管理通过 CLI、文本界面或 Telegram 机器人完成。如果只有一台服务器和少数懂技术的朋友，又不需要网页面板或多机拓扑，它既快捷又实用。

## Meridian 4

[Meridian 4](/zh/architecture/) 运行在你自己的电脑上，通过 CLI 在全新的 Debian 或 Ubuntu 服务器上部署并管理一套**零 Docker 原生技术栈**：内置控制服务（`ctld` 加一个 WAL 模式 SQLite 文件）、静态 Rust 节点 agent（`netagent`）、Xray（`netcore`）、TCP 443 上的 nginx SNI 路由、可选的 `Realm` 中继（`netfwd`），以及可选的原生 Telegram WEB 代理（`netweb` / `telemt`）。

服务器会自动完成以下部署：

- **极小的原生占用：** 没有 Docker，没有 PostgreSQL，没有 Valkey。控制服务器兼出口在 1 GB 内存、1 核 vCPU 上运行轻松；新增出口不开放任何入站管理端口，因为 `netagent` 通过 mTLS HTTPS 主动外连并校验 Ed25519 签名状态。
- **多种连接方式：** VLESS+Reality（自动扫描子网伪装目标，或用 `--self-steal`）、XHTTP，以及 UDP 443 上带 salamander 混淆的 Hysteria2。加上 `--domain` 后，在 VPS IP 被封时还能经由 Cloudflare CDN 走 XHTTP 与 WSS。
- **开箱即用的安全加固：** 通过 `sshd -T` 验证生效的纯密钥 SSH 登录、基于 systemd journal 的 `fail2ban`、默认拒绝并按角色放行的 UFW、仅监听回环的内部服务、短期 Let's Encrypt IP 证书（无需域名），以及关闭访问日志（`access_log off`）的 nginx 默认 `404` 诱饵。
- **内置网页面板与连接页面 PWA：** 运行 `meridian panel` 打开受通行密钥或 TOTP 保护的网页面板（提供简洁视图与详细视图、24 小时实时容量图表、带撤销凭据的批量操作，且服务器上不留 SSH 密钥）。每位家人获得一条本地化链接（支持英语、俄语、波斯语、中文），一键配置 Happ、FlClashX 或 Clash Mi，附带可选的**仅连接 Telegram（无需 VPN 应用）**代理卡片，以及用于捕捉类似 TSPU 限速卡死的 96 KB 内置自检。
- **经审核的集群与加密灾备：** `meridian node add`、`meridian relay add`、路由网关、出口池、访问配置和交付策略全部由 `cluster.yml` 经 `meridian plan`（生成密码学 `plan_hash`）与受 `ctld` 代次护栏保护的断点续传 `meridian apply` 编译落地。凭借经 `age` 加密的快照，即使控制服务器丢失，也能用 `meridian restore --to NEW_IP` 干净重建。

## 哪些场景不适合 Meridian

- **你需要其他协议。** Meridian 不部署 VMess、Trojan、原生 Shadowsocks、WireGuard、AmneziaWG 或 OpenVPN。这类需求请选择 3x-ui、Hiddify 或 Amnezia。
- **你想在浏览器里手改任意 Xray JSON 入站配置。** Meridian 从 `cluster.yml` 统一编译协议路径、出口、中继和路由网关，以保证多机集群可重复构建；日常用户、限额、周期与公告则在网页面板和 CLI 中管理。如果你想要在网页界面里无限制手改入站，请选 3x-ui 或 Remnawave。
- **VPS 上已经跑着其他 Web 服务。** Meridian 面向干净的 Debian 或 Ubuntu 服务器，并会接管 TCP 443 端口。
- **你完全不想打开终端。** Outline 和 Amnezia 提供了纯桌面端应用的部署体验。
- **你需要一款专属定制客户端。** Meridian 不发行私有客户端，而是直接配合 Happ、FlClashX、Clash Mi 和 Throne 等成熟的 Xray 与 Clash 应用使用。

## 如何选择

![从实际需求出发做选择：想在浏览器里管理大量协议选 3x-ui；想要自建反向代理与域名的完整 Docker 面板选 Remnawave；需要桌面端部署或 WireGuard 系列协议选 Outline 或 Amnezia；只需一台无面板的 Reality 服务器选 reality-ezpz；想要零 Docker 原生集群、中继、可选 Telegram WEB 代理、内置网页面板与审核计划选 Meridian 4。](./how-to-choose.webp)

- 需要最多的协议种类与浏览器入站编辑：选 **3x-ui**。
- 需要完整可定制的 Docker + PostgreSQL 面板，并自行维护反向代理和域名：选 **Remnawave**。
- 需要零终端桌面端部署，或 WireGuard / AmneziaWG 路由器配置：选 **Amnezia** 或 **Outline**。
- 只需为少数人搭一台不带面板的 Reality 服务器：选 **reality-ezpz**。
- 想在小规格零 Docker VPS 上运行加固过的 Reality、XHTTP、Hysteria2、CDN 备用线路、可选 Telegram WEB 代理、中继、内置面板与可审核变更计划：选 **Meridian 4**。

准备上手体验？可以继续阅读 [Meridian 4 正式发布](/zh/blog/07-introducing-meridian-4/)，或直接前往[部署指南](/zh/deploy/)。
