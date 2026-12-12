---
title: "Meridian 4：一条命令部署配置完善的零 Docker VPN 服务器"
description: "在 1 GB VPS 上一键部署安全加固的 VLESS+Reality、XHTTP、Hysteria2 与可选 Telegram WEB 代理，内置网页面板、仅主动外连的 Rust agent、SQLite 控制面与一键连接页。"
date: 2026-12-12
author: "Meridian Team"
category: release
tags:
  - meridian-4
  - release
  - architecture
  - self-hosted
  - telegram-proxy
  - rust
readingTime: 9
featured: true
heroAlt: "Meridian 4 指南针与锁孔徽标将加密流量路由至原生出口"
---

> **TL;DR：** [Meridian](/zh/) 是一个开源 CLI，只需一条命令就能把全新的 Debian 或 Ubuntu VPS 部署为安全加固的抗审查 VPN（支持 VLESS+Reality、XHTTP、Hysteria2 与可选 Telegram WEB 代理），附带内置网页面板和面向亲友的一键连接页。**Meridian 4** 彻底移除了 Docker、PostgreSQL、Valkey 和外部面板依赖，整套栈通过基于 SQLite 的控制服务（`ctld`）、仅主动外连的 Rust agent（`netagent`）、Xray 与 nginx 原生运行在 **1 GB 内存 / 1 核 vCPU 的 VPS** 上。

很多自托管代理方案起步时都很简单，却不知不觉演变成了一座微型数据中心。你本来只是想租一台便宜的 VPS 帮五位亲友连上开放互联网，结果一小时后就在照看 Docker 守护进程、PostgreSQL 容器、Valkey 缓存、独立的订阅服务、手写的反向代理规则，以及一个连第一个用户都还没接入就要吃掉 2 GB 内存的管理面板。

Meridian 4 选择了相反的路线。我们从所有服务器角色中彻底移除了 Docker、PostgreSQL、Valkey 以及外部面板依赖。如今，一套完整的 Meridian 4 控制服务器兼出口可以直接原生运行在 1 GB 内存、1 核 vCPU 的全新 Debian 或 Ubuntu VPS 上，只依赖四个精简组件：基于单个 SQLite 文件的内置控制服务、静态 Rust 节点 agent、Xray 和 nginx。

本文介绍 Meridian 4 带来了哪些变化、为什么这套架构体积更小也更安全、新增了哪些实用能力，以及它与当前主流自托管工具的客观对比。

## 单一端口、零 Docker 与原生控制平面

面对一台全新 VPS，运行 `meridian`（或 `meridian setup`）即可启动终端交互向导：通过 SSH 登录（若主机商仅提供了 root 密码，向导会自动生成并安装 `ed25519` 密钥）、扫描服务器所在子网挑选可信的 Reality 伪装邻居、加固 SSH 与 UFW，随后部署四个紧凑的原生组件：

- **`ctld`（控制服务）：** 单个 Python 进程，使用标准库 HTTP 服务器与单个 WAL 模式 SQLite 数据库，仅监听 `127.0.0.1:3000`，统一提供网页面板、个人连接页面、订阅端点以及集群 API。
- **`netagent`（Rust 节点 agent）：** 运行在每台出口和路由网关上的小型静态 Rust 程序。它通过 443 端口的 HTTPS 以 mTLS 方式**主动外连** `ctld`，在触碰 Xray 或 `telemt` 之前先校验经 Ed25519 签名的目标状态文档。出口不开放任何入站管理端口。
- **`netcore`（Xray-core）：** 承载 VLESS+Reality、XHTTP、域名模式下的可选 WSS，以及 UDP 443 上带 salamander 混淆的 Hysteria2。
- **`nginx`：** 独占公网 TCP 443，在不解密 Reality 的前提下按 SNI 转发原始 TLS 流，使用短期 Let's Encrypt IP 证书为网页面板与连接页面终止 TLS，并对所有未知路径返回普通 nginx 默认 `404` 诱饵（开启 `access_log off` 与 `server_tokens off`）。

点击下方不同流量类型，直观查看同一个 TCP 443 端口如何同时分流客户端连接、审查探测、家人连接页面与 Telegram 流量：

<!-- demo:sni-demux -->

放弃 Docker 的意义不止在于省内存。Docker 会为发布端口写入排在 UFW 之前的 `iptables` 规则，无数自托管面板正是因此不知不觉暴露在公网上。在 Meridian 4 中，所有内部监听端口都严格绑定在 `127.0.0.1`，运行在收紧权限的 systemd 单元内（`NoNewPrivileges=yes`、`ProtectSystem=strict`），UFW 成为入站流量的唯一规则来源。

## 每个服务器角色都保持极小占用

摆脱了容器运行时、PostgreSQL 与 Redis/Valkey 守护进程的内存竞争后，每个服务器角色都回到了实际所需的最小规模：

- **控制服务器兼出口：** 在 1 GB 内存、1 核 vCPU 的 VPS 上运行宽裕（部署前检查和日志需要至少 2 GB 可用磁盘）。
- **新增出口（`meridian node add`）：** 只运行 `netagent`、`netcore`、`nginx` 及可选的 `netweb`。没有控制服务，没有数据库，没有 Python 运行时，也没有入站管理端口。
- **境内中继（`meridian relay add`）：** 只运行单个静态 `Realm` 二进制文件（`netfwd`），将原始 TCP 流直接转发至出口的 Reality 监听器。没有 Docker，没有 nginx，没有 Xray，磁盘上也不存任何密钥。

切换下方角色，对比 Meridian 4 与典型容器化面板方案在 VPS 上实际运行的进程与资源占用：

<!-- demo:footprint -->

## 仅主动外连的集群控制、代次护栏与断点续传

只有一台服务器时手工操作还算轻松，但一旦拥有三台出口、两台中继、一台路由网关，外加十五位更新期间绝不能断联的亲友，情况就完全不同了。Meridian 4 有意将两类状态清晰分离：

1. **集群拓扑保存在你电脑上的 `cluster.yml` 中。** 服务器、角色、协议路径、中继、访问配置声明以及路由规则全部由零 I/O 的纯函数编译器在本地编译。`meridian plan` 观测线上服务器实际状态并计算出密码学 `plan_hash` 与 `review_hash`；`meridian apply` 严格执行该份已审核计划，并在本地为每一步记录检查点，即使笔记本断网或中途取消，重新执行也能从断点平滑继续，不会留下半成品配置。
2. **用户、限额、到期计划与实时流量保存在 `ctld` 的 SQLite 数据库中。** 新增亲友、轮换泄露链接或暂停某个账号，无论通过 CLI 还是网页面板都立即生效，既不必修改 `cluster.yml`，也不必重新执行拓扑应用。

为了保障多台管理电脑协作时的安全，`ctld` 维护着基于比较并交换（CAS）的代次护栏。如果你换了一台电脑却忘了同步本地文件，过时的 `cluster.yml` 会被直接拒绝，不会覆盖集群上较新的状态。此外，每台出口上的 `netagent` 都会在本地磁盘上持续执行用户到期策略，即便控制服务器短暂离线，已到期或被撤销的链接仍会准时失效。

逐步浏览从你的终端到家人手机的完整生命周期：

<!-- demo:outbound-fleet -->

## 内置网页面板：默认清爽，需要时足够深入

运行 `meridian panel` 即可打印网页面板地址。面板运行在一条随机秘密 HTTPS 路径上，与分发给家人的共享链接彻底隔离；同时服务器上不存放任何 SSH 密钥，即便浏览器会话受损也无法借此 SSH 侵入集群。

首次登录通过 15 分钟有效的一次性设置链接完成，支持 TOTP 动态口令验证器，也支持最多 **10 个 WebAuthn 通行密钥**（在服务器本地完成验证）。进入面板后，可以在两种视图之间自由切换：

- **简洁视图（默认）：** 仅展示概览、用户、服务器与设置，适合在手机或电脑上轻松打理亲友账号，界面干净无干扰。
- **详细视图：** 额外提供修订历史、细粒度作用域 API 令牌、30 天流量图表，以及实时 **24 小时服务器容量**曲线（包含 CPU 负载、内存占用、主机收发速率以及 Xray 内存与运行时间，按 168 小时滚动存储在 SQLite 中）。

日常运维也加入了实用的安全护栏：

- **灵活的流量限额与周期：** 支持按日、按周、按自然月或按开通日滚动（`month_rolling`）重置流量，支持首次连接后开始计时的 `--duration` 倒计时，以及自动续期。
- **带撤销凭据的批量操作：** 可对数十位用户批量延期、停用、打标签或更换访问配置，执行前提供冻结预览，执行后附带 10 分钟有效的 `meridian client bulk undo` 撤销凭据，反悔可一键回退。
- **隐私控制与零个人标识指标：** 可按需调节设备记录级别（`off`、`private`、`full`）与历史保留期（`meridian privacy set`）；也可签发专用的 `metrics.read` 令牌接入 Prometheus 0.0.4 格式的 `/metrics` 接口，在不暴露用户名或个人标识的前提下监控集群健康度。

## 连接页面 PWA：专为不懂技术的亲友设计

每位用户只拿到一条专属网址（`/<page-path>/sub/<token>`）。在浏览器中打开，它会呈现一个清爽的四语网页应用（英语、俄语、完整 RTL 排版的波斯语以及中文），自动识别当前设备并推荐合适客户端（Happ、FlClashX、Clash Mi 或 Throne），支持一键导入订阅或扫描本地生成的二维码。把同一条网址直接粘贴进 VPN 应用，服务器则会自动返回原生 Xray JSON、Mihomo、Stash、sing-box 或 Base64 配置。

在真实受限网络里，有两个细节尤为实用：

1. **内置 96 KB 连接自检：** 当家人打来电话说“连不上了”，只需让他们在自己的连接页面点击**检查我的连接**。自检会核查设备时钟偏差（超过 60 秒即给出提示）、拉取 96 KB 不可压缩测试数据以捕捉类似 TSPU 的 14 至 24 KB 限速卡死、测试订阅是否可达，并复制出一份不含任何链接的诊断报告，直接粘贴进任意聊天软件发给你即可。
2. **严格的 `no-store` 隐私保护：** 共享页面框架资源完全自托管、无外部请求；个人令牌、账户详情和配置 JSON 一律附带 `Cache-Control: no-store` 与 `noindex`，避免敏感链接残留在浏览器或 Service Worker 缓存中。

## 可选 Telegram WEB 代理：不装 VPN 应用也能直连

有时长辈只需要 Telegram 保持畅通，并不想在手机上全天挂着 VPN。Meridian 4 可以在任意出口上与 Xray 原生并行运行 `netweb`（WEB 模式的 `telemt` 3.5.17），通过 nginx SNI 路由共用 TCP 443 端口。

你可以通过三种方式绑定专用的仅 DNS 域名：

- **自己的子域名**（推荐，与 VPS 的 IP 解耦）。
- **公共后缀列表（PSL）内的免费 DDNS 子域名**，如 `dynv6.net`、`dpdns.org` 或 `duckdns.org`，每个子域名享有独立的 Let's Encrypt 证书配额。
- **零配置快速测试（`--telegram-proxy-domain auto`）**，通过短横线形式的 `sslip.io` 地址在两分钟内先验证 Telegram 连通性，合适后再买域名。

每位用户都会自动获得由 HMAC 派生的专属 16 字节密钥，当你添加、停用、轮换或移除用户时，`netagent` 会实时同步变更。未认证访问 `/` 或试探路径的请求一律落入关闭访问日志的本地回环默认 `404` 诱饵，而用户的个人连接页面上则会直接展示适配官方 iOS、Android 与桌面端应用的**仅连接 Telegram（无需 VPN 应用）**一键卡片。

## 智能分流、访问配置与加密灾备恢复

Meridian 4 还把许多部署半年后才会意识到的运维能力直接做进了核心流程：

- **分流与 AI 预设：** `ru-split` 让本地网站直连，同时屏蔽 UDP 443 上的 QUIC 让浏览器可靠回退。需要让 ChatGPT、Claude、Gemini 或 Cursor 在指定 VPS 上经由 Cloudflare WARP 出站？一条命令（`meridian route add EXIT --preset ai --via warp`）即可完成配置。
- **路由网关与带健康检查的出口池：** 在多台出口前方部署路由网关，按域名、`geosite:` 或国家规则将流量导向指定出口、健康检查出口池、直连出站或拦截。
- **访问配置与交付策略：** 通过命名访问配置（`meridian profile`）精细控制不同分组可见的出口与端点；自定义 `delivery_policies` 与按 `User-Agent` 区分的应用响应规则由统一中间表示编译输出至 Xray、Mihomo、Stash 与 sing-box，并使用固定版本地理数据库（运行期不从远端拉取规则集）。
- **经 `age` 加密的备份与一键恢复：** 每次 CLI 变更都会拉取一份由设备密钥与离线恢复密钥（`meridian backup recovery-key`）共同加密的 `age` 快照。即便控制服务器丢失或被关停，`meridian restore --to NEW_IP` 也能在新机器上使用全新 CA 和签名密钥重建整套集群，同时保持用户现有链接继续可用。

## Meridian 4 与现有自托管面板对比

没有哪款工具适合所有运维者。下表客观对比了 Meridian 4 与其他主流自托管方案的定位：

| 工具 | 运行时栈 | 典型首台服务器规格 | 多机管理模型 | 最适合的场景 |
|---|---|---|---|---|
| **Meridian 4** | 原生 `ctld` + SQLite、Rust `netagent`、Xray、nginx，可选 `telemt` + Realm | 1 GB 内存 / 1 核 vCPU（零 Docker） | 仅主动外连的签名 `netagent` 与经审核的 `plan`/`apply` | 加固的 Reality/XHTTP/Hysteria2 集群、亲友分享、中继、Telegram WEB 代理、可复现配置 |
| **3x-ui** | Go 二进制或 Docker + SQLite | 512 MB 至 1 GB 内存 | 面板 + 多节点 | 在浏览器中直接管理尽可能多的协议（VMess、Trojan、WireGuard、Shadowsocks） |
| **Remnawave** | Docker Compose、PostgreSQL、Valkey、Node 面板 + 反向代理 | 2 GB+ 内存 / 2 核 vCPU | 面板 + Docker 节点 + squad | 需要 Remnawave 全部细节开关，且已自建 Docker 与反向代理的运维者 |
| **Marzban** | Docker + SQLite/MySQL/Postgres | 1 至 2 GB 内存 | 面板 + Marzban Node | 已有配套自动化流程的成熟 Docker Xray 部署 |
| **Hiddify Manager** | 多服务安装器（Xray + sing-box + 20 多种预设） | 2 GB 内存 | 单域名或多域名 | 协议覆盖最广的一站式工具箱，附带自家客户端应用 |
| **Amnezia / Outline** | 桌面端应用通过 SSH 部署 Docker 容器 | 1 GB 内存 | 应用内逐台管理 | 零终端部署，或需要 WireGuard / AmneziaWG / 路由器配置 |

想进一步了解各项取舍以及哪些场景不适合 Meridian，请阅读[自托管代理工具横评](/zh/blog/05-proxy-tools-comparison/)。

## 在全新 VPS 上试用 Meridian 4

在 macOS、Linux 或 Windows 的 WSL 2 中安装 CLI 并启动交互式向导：

```bash
curl -sSf https://getmeridian.org/install.sh | sh
meridian
```

想在租服务器之前先逛逛网页面板和连接页面？可以打开[在线交互演示](/demo/?lang=zh)，或直接阅读[快速开始](/zh/getting-started/)与 [Telegram WEB 代理](/zh/telegram-proxy/)。
