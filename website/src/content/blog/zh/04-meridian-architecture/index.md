---
title: "Meridian 架构拆解：SNI 路由、主动外连 agent 与经审核的拓扑"
description: "Meridian 4 为何将拓扑状态与实时用户状态分离，nginx SNI 分流与仅主动外连的 Rust agent 如何协作，以及 plan/apply 如何让多机集群保持可预测。"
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
heroAlt: "三层半透明架构平面与穿行其间的加密路由流"
---

Meridian 4 集群把职责清楚地划分为三层。nginx 独占公网 TCP 443 端口，负责决定每条原始 TLS 流的去向。各类原生服务（控制服务器上的 `ctld`、每台出口上的静态 Rust 程序 `netagent` 与 Xray `netcore`，以及中继上的静态 `Realm`）在零 Docker 容器的前提下承载控制平面与数据平面。保存在你本机的已审核拓扑文件（`cluster.yml`）则让多机变更有据可查、可重复执行，而非临场手工拼凑。

本文解释这些架构边界背后的工程考量。完整的端口分配、systemd 单元名称与文件路径请参阅[架构参考](/zh/architecture/)。

## 不背容器包袱的清晰角色分工

每台服务器只承担一个或多个单一职责的角色：

- **控制服务器：** 在 `127.0.0.1:3000` 上运行 Meridian 内置控制服务（`ctld` 加一个 WAL 模式的 SQLite 文件），承载网页面板、个人连接页面、订阅端点以及集群 API。通常它会兼任第一台出口。
- **出口：** 用户流量通往开放互联网的出口点。运行静态 Rust agent（`netagent`）、Xray（`netcore`）、nginx 以及可选的 `netweb`（用于 Telegram WEB 代理的 `telemt` 3.5.17）。没有数据库，没有 Python 运行时，也没有任何入站管理端口。
- **中继：** 运行在用户可达地址上的零拷贝 `Realm` TCP 转发器（`netfwd`）。没有 nginx，没有 Xray，磁盘上也不存任何密钥。
- **路由网关：** 位于多台出口或带健康检查的出口池前方的 Xray 路由节点，按域名、`geosite:` 或国家规则将目标流量分发至对应出口。

`meridian deploy IP` 构建的是最小集群（一台服务器同时作为控制服务器与出口）。`meridian node add` 扩展出口，`meridian relay add` 添加中继。交互式向导 `meridian setup` 则能搭建任意拓扑，包括多跳中继链和路由网关。

```mermaid
%% caption: 控制服务、仅主动外连的 Rust 节点 agent、出口以及可选的境内 Realm 中继。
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

请注意 `netagent` 与 `ctld` 之间的连接方向。传统多节点面板会在每台出口上打开管理 API 端口，由控制面板主动连入。Meridian 4 把这个方向反了过来：每台出口通过一次性注册令牌加入集群，获取由集群 CA 签发的 mTLS 证书，然后经由 443 端口的普通 HTTPS 以长轮询方式**主动外连** `ctld`。每份目标状态文档都经过 Ed25519 签名；`netagent` 在应用任何变更前都会先验证签名，并且即便 `ctld` 暂时离线，节点也会继续在本地执行用户到期限制。

## 单一公网端口，按 SNI 分流

每台出口在 TCP 443 上运行 nginx 的 `stream` 模块。它读取 TLS Client Hello 中的 SNI 字段，并在不解密 Reality 的情况下转发原始 TCP 流：

- **伪装目标域名** 送往本地回环上的 Xray Reality 监听器。
- **你的 VPN 域名**（域名模式下）送往持有域名证书的内部 nginx TLS 服务，承载 XHTTP 与 WSS。
- **你的 Telegram 代理域名**（启用时）送往承载 `netweb`（`telemt`）的 nginx HTTP 服务；根路径 `/` 和未认证探测全部落入关闭访问日志（`access_log off`）的回环默认 `404` 诱饵。
- **裸 IP 或无 SNI 请求** 送往 `:8443` 上使用短期 Let's Encrypt IP 证书的 nginx HTTP 服务，分别在独立秘密路径上提供网页面板，并在另一条路径上提供连接页面与订阅。
- **其他任何 SNI** 直接转发至 443 端口上的真实伪装网站。

```mermaid
%% caption: 443 端口的 SNI 路由在不解密 Reality 的前提下，将 Reality、域名传输、Telegram WEB 代理、控制面板和未知探测分别导向对应后端。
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

Xray 的内部监听端口按哈希稳定分配在本地回环上，多次重新应用不会变动，且由 UFW 隔绝外部直连。

## 四种连接方式，合入同一份订阅

每份订阅都会按优先级列出全部启用的连接方式，支持多路径的客户端（Happ、FlClashX、Clash Mi、sing-box）可自动故障切换：

- **Reality**（主路径，TCP 443）：嵌套在 TLS 1.3 中的 VLESS，模仿同子网邻近网站（或通过 `--self-steal` 使用你自己的仅 DNS 域名），默认采用 Chrome uTLS 指纹并提供 Firefox 备用条目。
- **XHTTP**（TCP 443）：承载在秘密路径普通 HTTPS 请求中的 VLESS，在域名模式下经由 Cloudflare CDN 传输。
- **WSS**（TCP 443，仅域名模式）：运行在自有域名与 Cloudflare 之后的 WebSocket VLESS 路径。
- **Hysteria2**（UDP 443，默认开启）：外层套用 salamander 混淆的 UDP 兜底路径，避免呈现 QUIC 特征。

![按订阅优先级排列的四种连接方式：TCP 443 上的 Reality，也是中继唯一转发的协议；秘密路径上的 XHTTP，域名模式下经由 Cloudflare 传输；需要域名的 WSS；以及 UDP 443 上作为兜底的 Hysteria2。](./connection-methods.webp)

开启域名模式（`--domain`）后，Cloudflare 会代理 XHTTP 与 WSS，即便 VPS 的 IP 被封锁，客户端仍能继续连接。Reality 与 Hysteria2 依然直连出口 IP（Cloudflare 不代理原始 Reality 或 UDP 流量），而网页面板与连接页面则保留在 IP 证书上，确保你的域名只承载代理路径。

中继运行 `Realm`（位于 `/etc/netfwd/` 的 `netfwd-*` 单元，磁盘上不含任何 Meridian 标识），将原始 TCP 流直接转发至出口的 Reality 监听器。TLS 加密始终在客户端与出口之间端到端完成，中继既不持有密钥，也看不到任何明文。

## 两类状态分离：拓扑归拓扑，用户归用户

早期的代理部署工具往往试图把所有状态塞在同一个地方，结果两头受掣：手工修改服务器很快造成配置漂移，而为了暂停某人手机访问就跑一遍完整的 SSH 重新部署又慢得令人抓狂。Meridian 4 按状态的天然边界将其一分为二：

- **拓扑归 `cluster.yml` 与 `plan`/`apply` 管理。** 服务器、角色、协议路径、中继、网关、路由规则和访问配置声明保存在你电脑的 `cluster.yml` 中。`deploy`、`setup`、`node add`、`relay add`、`route add` 和 `profile add` 等命令都会更新这份拓扑。一个纯函数编译器（零 I/O、不生成密钥）将其编译为按依赖排序的强类型资源：UFW 规则、nginx 配置、证书、systemd 单元以及带签名的目标状态包。
- **用户归 `ctld` 的 SQLite 数据库管理。** 添加家人（`meridian client add`）、轮换泄露链接（`reissue`）、调整限额或周期，以及在网页面板中管理成员关系，全都是直接写入 `ctld` 的即时可审计 API 操作，并在数秒内由 `netagent` 同步至各台出口。

```mermaid
%% caption: 拓扑编辑经由纯函数编译器、审核哈希、带检查点的应用以及 ctld 的代次护栏落地；用户与限额变更则直接写入 ctld 的 SQLite。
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

两道安全机制专门保护多设备协作和中途中断的执行过程：

1. **带检查点的应用与事后重观测。** `meridian apply` 严格绑定你审核确认过的 `plan_hash` 与 `review_hash`，每一步都会在 `cluster.yml` 中写入持久化检查点；遇到超时步骤会在重试前重新观测现场状态，并且只有在新拓扑完全收敛后才会退役被移除的旧资源。
2. **控制服务器代次护栏。** `ctld` 维护着一个基于比较并交换（CAS）的集群代次计数器与租约。如果你换了一台旧笔记本且本地 `cluster.yml` 已经过时（或者 CLI 版本低于 `ctld`），Meridian 会直接拒绝执行，绝不静默覆盖集群上的较新状态。

每次部署结束前，系统都会拉取真实客户端收到的配置并跑通真实流量（日后随时可用 `meridian test` 执行同样的端到端验证）。

完整的端口表、systemd 单元清单与文件路径请参阅[架构参考](/zh/architecture/)。
