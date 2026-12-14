---
title: Xray、nginx 和 VPN 面板如何协作
description: 了解 Meridian 4 如何在 443 端口分发流量，以及控制服务、SQLite 数据库和 Rust 节点代理如何在没有 Docker 的情况下协作。
sidebar:
  label: 架构
---

## 技术栈

- **VLESS+Reality**（Xray-core）— 主要协议。它伪装成真实的 TLS 网站：任何探测服务器的人都会看到该网站的真实证书（最好是与你的服务器托管在同一网络的网站）。只有拥有正确密钥的客户端才能进入 VPN 隧道。
- **XHTTP**（Xray-core）— 你域名上的 TLS 路径；没有域名时，则使用服务器 IP 和 Let's Encrypt IP 证书。
- **WSS**（Xray-core）— 域名模式下添加的、你自己域名上的 TLS 路径。通过 Cloudflare 代理域名后，它和 XHTTP 都经过 CDN，即使 IP 被封锁也仍然可用。
- **Hysteria2**（Xray-core）— 用于丢包网络的 UDP/443 最后手段，用 salamander 混淆包装，看起来不像 QUIC。默认开启（`--no-hysteria2` 可关闭）。
- **Telegram WEB 代理（`netweb`）** — 可选的 [`telemt`](https://github.com/telemt/telemt) 3.5.17 WEB 模式，挂载在独立域名和随机秘密 `base_path` 上（见 [Telegram WEB 代理](/zh/telegram-proxy/)）。未认证请求和 `/` 命中回环的 nginx 默认 404 诱饵；`netagent` 从 `ctld` 实时同步由用户 UUID 经 HMAC 派生的密钥。
- **控制服务与网页面板** — Meridian 自己的服务（`meridian serve`，以 `ctld` 运行），运行在控制服务器上。它把用户、流量、修订、隐私设置和备份保存在一个 SQLite 文件中，提供所有格式的订阅和连接页面，并承载内置网页面板（管理控制台）。它以 systemd 单元运行，不需要 Docker，也不需要数据库服务器。
- **节点 agent** — 每个出口和路由网关上的一个小型静态 Rust 程序。它主动通过 443 端口的 HTTPS 连接控制服务，校验收到的签名文档，并以独立服务运行 Xray（及可选的 `netweb`）。节点不开放任何管理端口。
- **nginx** — 拥有公开 TCP/443。其 stream 模块按 SNI 路由连接而不终止 TLS；其 http 模块为控制服务、连接页面、订阅、域名路径及可选的 Telegram WEB 代理虚拟主机终止 TLS。证书来自通过 [acme.sh](https://github.com/acmesh-official/acme.sh) 的 Let's Encrypt。
- **Realm** — 中继服务器上的 TCP 转发器。
- **uTLS** — 客户端连接复制浏览器的 TLS Client Hello（以 Chrome 为主，另有 Firefox 副本作为备用条目），所以看起来像普通浏览器流量。

首次应用经审阅的配置时，控制服务会从集群配置初始化订阅名称、刷新间隔、公开联系方式和服务器账单信息；此后可在面板或命令行直接修改（即使出口离线），后续拓扑应用会保留这些编辑。

## 服务拓扑

### 单服务器（`meridian deploy IP`）

```mermaid
%% caption: 单服务器在 TCP 443 与 TCP 80 端口上的流量路由。
flowchart TD
    Internet((Internet)) -->|TCP 443| Nginx["nginx stream<br>SNI router"]
    Nginx -->|"SNI = camouflage target"| XrayReal["Xray Reality<br>(netcore via netagent)"]
    Nginx -->|"no SNI / server IP"| NginxHTTP["nginx http<br>:8443"]
    NginxHTTP -->|/page-path/| Page["Connection pages"]
    NginxHTTP -->|/page-path/sub/| Sub["Subscriptions"]
    NginxHTTP -->|/secret-path/| Service["Control service (ctld)<br>console, API, agents"]
    Internet -->|TCP 80| NginxACME["nginx<br>ACME challenges"]
    class Nginx,Service accent
    class XrayReal ok
    class NginxACME muted
```

图中的公开方框表示由 `ctld` 处理的 URL 路由：页面路径根目录重定向旧 UUID 链接，`/sub/` 提供浏览器页面、应用配置和共享资源。

nginx stream **不**终止 TLS。它从 Client Hello 中读取 SNI 并转发原始 TCP 流。控制服务、连接页面和订阅使用服务器 IP 的 Let's Encrypt 证书提供（短期有效，自动续期）。

共享链接只有一个地址：`/<page-path>/sub/<token>`。浏览器获得连接页面，应用获得适合自己的配置。网页面板、API 和 agent 接入点位于共享链接永远不会暴露的独立秘密路径上。

控制服务根据当前用户、连接端点、品牌设置和出口国家生成页面、`config.json` 和清单。每个人都有页面，包括在网页面板中添加的用户。个人响应使用 `Cache-Control: no-store` 并禁止索引；安装包中的共享资源位于 `/<page-path>/sub/~pwa/` 下，以内容版本标识。nginx 提供 Referrer-Policy 和压缩，控制服务提供页面的 CSP 及其他浏览器保护头。旧的 `/<page-path>/<uuid>/` 链接会重定向到当前订阅 URL。应用升级会删除旧页面文件，并让旧 service worker 释放缓存的页面。

### 域名模式

```mermaid
%% caption: 域名模式下的 Cloudflare CDN、UDP Hysteria2 及可选 Telegram WEB 代理（netweb）。
flowchart TD
    Internet((Internet)) -->|TCP 443| Nginx["nginx stream<br>SNI router"]
    CDN["Cloudflare CDN"] -->|TCP 443| Nginx
    Nginx -->|"SNI = camouflage target"| XrayReal["Xray Reality"]
    Nginx -->|"SNI = your domain"| NginxDomain["nginx http<br>(domain cert)"]
    Nginx -->|"SNI = tg proxy domain"| NginxTG["nginx http<br>(tg proxy cert)"]
    Nginx -->|"no SNI / server IP"| NginxHTTP["nginx http :8443<br>ctld, pages, subs"]
    NginxHTTP -->|"/xhttp-path (no domain)"| XrayXHTTP
    NginxDomain -->|/xhttp-path| XrayXHTTP["Xray XHTTP"]
    NginxDomain -->|/ws-path| XrayWSS["Xray WSS"]
    NginxTG -->|"/base-path/"| NetWeb["netweb<br>(telemt WEB)"]
    NginxTG -->|"/"| Decoy["Stock 404 decoy<br>(loopback)"]
    Internet -.->|"UDP 443 (salamander)"| XrayHy2["Xray Hysteria2"]
    class Nginx,NginxDomain,NginxTG accent
    class XrayReal,XrayXHTTP,XrayWSS,XrayHy2,NetWeb ok
    class Decoy muted
```

VPN 域名只承载 XHTTP/WSS 路径，可选的 Telegram WEB 代理使用独立的仅 DNS 域名（`/` 返回 nginx 默认 404 诱饵）；控制服务、网页面板和页面留在 IP 证书上。

### 中继

```mermaid
%% caption: 经由境内 Realm 中继服务器的端到端加密 TCP 转发。
flowchart LR
    Client([Client]) -->|TCP 443| Relay["Relay<br>(Realm / netfwd)"]
    Relay -->|raw TCP| Exit["Exit server<br>(abroad)"]
    Exit --> Internet((Internet))
    class Relay accent
    class Exit ok
```

中继从国内 IP 转发原始 TCP 到出口的 Reality 监听器。端到端加密在客户端和出口之间；中继永远看不到明文。中继仅承载 Reality。`meridian setup` 还可以构建多跳中继链和路由网关，按规则选择出口（或健康检查的出口池），或让匹配的流量直接从网关发出。

### 控制服务与 agent

```mermaid
%% caption: 控制平面：每个 agent 均通过 443 端口的 HTTPS 主动连接 ctld。
flowchart LR
    CLI["meridian CLI<br>(your machine)"] -->|"HTTPS, API token"| Service["Control service (ctld)<br>(control server)"]
    Owner(["Owner's browser"]) -->|"HTTPS, password"| Service
    Agent1["netagent<br>(exit: netcore + netweb)"] -->|"HTTPS long poll"| Service
    Agent2["netagent<br>(routing gateway)"] -->|"HTTPS long poll"| Service
    Apps(["Client apps"]) -->|"subscription"| Service
    class Service accent
    class Agent1,Agent2 ok
    class CLI,Owner,Apps muted
```

所有连接都指向控制服务；没有任何东西会连接到节点。每个 agent 主动通过 443 端口的 HTTPS 连出，等待新文档，并报告它应用了什么以及统计到的流量。控制服务用你的集群自己的密钥为每份节点文档签名，agent 会拒绝签名无法验证的文档，因此伪造或重放的文档不会产生任何改变。新节点使用 Meridian 通过 SSH 交给它的一次性注册令牌加入，之后持有由集群自己的证书颁发机构签发的证书。

即使报告重发，流量也只统计一次。默认保留累计总量和最后活跃时间，不保存客户端 IP 地址。可选[隐私](/zh/privacy/)设置增加有保留上限的人员及服务器每日总量、设备指纹或完整设备详情。

## Reality 协议如何工作

1. 每个出口有一个 **x25519 密钥对**。客户端获得公钥；私钥留在服务器上。
2. 客户端在端口 443 上连接，发送命名伪装目标（例如 `www.google.com`）的 TLS Client Hello。
3. 对观察者来说，这是对该网站的普通 HTTPS 连接。
4. 没有密钥的**探针**被传递到真实网站并看到其有效证书。
5. 拥有有效认证的客户端获得 VLESS 隧道。
6. **uTLS** 使 Client Hello 与 Chrome 的相匹配，击败 TLS 指纹识别。

关于 DPI、主动探测和 SNI/ASN 核验如何作用于这些层级，参见[封锁机制原理](/zh/how-blocking-works/)。

## 状态模型

- **拓扑** — `~/.config/meridian/cluster.yml` 保存审核的服务器、角色、协议、路由、服务访问凭据及应用状态。人员存储在控制服务的 SQLite 中。
- **人员** — 控制服务在 SQLite 中管理账户、显示名称、密钥、状态、限额、到期时间和成员关系；CLI 与控制台的修改立即生效。
- **修订** — 控制服务记录每一次经过审核的应用：谁发起的、它的计划，以及是否应用成功。`meridian fleet history` 会列出它们。
- **快照**：通过 CLI 修改配置后，加密快照会保存在执行命令的那台电脑上。之后在面板中所做的修改可能还没有保存在这份快照里。 参见[恢复](/zh/recovery/#控制服务器丢失)。
- **已保存的服务器** — `~/.config/meridian/servers.json` 保存 SSH 连接详情。

## 计划与应用

Meridian 将拓扑编译为防火墙规则、nginx 路由、证书、Realm 服务、代理、节点文档、连接端点和服务设置。`plan` 观察它们，`apply` 在服务租约及检查点保护下协调审核哈希。人员通过服务直接创建和删除。

新计划收敛后，apply 退休离开拓扑的资源。所有人员都由服务管理。加载旧版本 4 时，人员会提升到交接记录：下一次审核的 apply 会披露转移，保留已有账户，并在提交后创建缺失人员。完成步骤可安全重复。控制服务器通过 `restore` 移动或通过 `teardown` 删除。

客户端的状态、限额和到期时间归你管理，可以在 CLI 或网页面板中修改；应用永远不会改动它们。

## 端口分配

| 端口 | 服务 | 范围 |
|------|------|------|
| 443/TCP | nginx stream（SNI 路由器） | 公开 |
| 443/UDP | Xray Hysteria2（默认开启） | 公开 |
| 80/TCP | nginx（ACME 验证） | 公开 |
| 8443 | nginx http（控制服务、连接页面、订阅） | 内部 |
| 8444 | nginx http，PROXY 协议监听端口 | 内部 |
| 3000 | 控制服务（网页面板、API、agent、订阅） | localhost |
| 10000+ | Xray Reality（每个出口） | host network，由防火墙拦截外部访问 |
| 18000+ | nginx http TLS 虚拟主机（域名、self-steal、Telegram WEB 代理） | localhost |
| 19000+ | `netweb`（`telemt` 3.5.17 WEB 模式，出口可选） | localhost |
| 19500+ | `netweb` 的 nginx 默认 404 诱饵上游（可选） | localhost |
| 20000+ | Xray WSS（域名模式，每个出口） | host network，由防火墙拦截外部访问 |
| 30000+ | Xray XHTTP（每个出口） | host network，由防火墙拦截外部访问 |

后端 Xray 和 `netweb` 端口仅通过 nginx 访问；UFW 防火墙会拦截来自互联网的直接连接。agent 只主动连出，因此没有节点开放管理端口。中继服务器仅开放 SSH 和其监听端口。

## 服务

单元和目录名称都是中性的，因此在主机上查看 `systemctl` 或 `/opt` 时看不到任何指向 VPN 或代理软件的名称。`meridian check` 和 `meridian doctor` 会显示每个名称背后的角色。服务器不需要 Docker。

**在控制服务器上：**
- `ctld` — 控制服务，即从 `/opt/ctld` 中固定版本的安装运行的 `meridian serve`，监听 `127.0.0.1:3000`，位于 nginx 之后

**在每个出口和路由网关上**（控制服务器同时是出口时也包括它）：
- `netagent` — 节点 agent
- `netcore` — 由 agent 启动和配置的 Xray
- `netweb` — 可选 Telegram WEB 代理（`telemt` 3.5.17 WEB 模式，仅出口），由 agent 配置并重启

**在每个中继上：**
- `netfwd-*` — 每个中继跳一个 Realm 服务

agent 是适用于 x86-64 和 ARM64 服务器的静态程序。新版本带来新构建时，Meridian 会就地升级它，并保留节点的身份。

## 与其他服务共用一台 VPS

Meridian 无需 Docker 即可原生运行；只要清楚它占用的端口、路径和系统设置，就可以安全地与机器人、API 或现有网站共用同一台 VPS。

- **在共用服务器上使用 `--no-harden`。** 默认情况下，Meridian 会加固 SSH（仅密钥登录）、安装 fail2ban 并启用默认拒绝入站的 UFW。在共用主机上传入 `--no-harden` 可保留你现有的 SSH 和防火墙规则（你需自行放行 TCP/UDP `443` 和 TCP `80`）。即使使用 `--no-harden`，主机基线仍会安装必需软件包、确保 `nginx` ≥ 1.25、将时区设为 `UTC`、开启 BBR（`fq`）并配置 APT `unattended-upgrades`。
- **在 443 和 80 端口上共存。** `nginx` 通过 `stream` 模块（`ssl_preread on`）占用公网 `443/TCP`，因此其他守护进程不能直接监听 `443/TCP`。如需并存其他 HTTPS 网站或 Webhook，请将应用监听在空闲回环端口（例如 `127.0.0.1:8080`），放在你自己的 nginx 虚拟主机后面，并在 `/etc/nginx/stream.d/` 中按 SNI 转发该域名。Meridian 不会修改你在 `/etc/nginx/sites-enabled/` 中的配置，只会停用未经修改的 Debian/Ubuntu 原厂 `default` 站点（按软件包校验和确认）。不要改动 `meridian-v4-*.conf` 文件以及 80 端口的 `meridian-v4-acme.conf` 验证处理配置，以免影响 Let's Encrypt 证书续签。
- **避开 Meridian 的内部端口与路径。** 不要占用 `127.0.0.1:3000`（`ctld`）、`8443`/`8444`（nginx 内部 TLS）、`10085`（Xray gRPC API）、`127.0.0.1:40000`（可选 WARP SOCKS5）以及上表列出的 `10000+` / `18000+` / `19000+` / `20000+` / `30000+` 端口段；也不要向 `/opt/ctld/`、`/etc/ctld/`、`/var/lib/ctld/`、`/etc/netagent/`、`/usr/local/lib/netagent/`、`/var/lib/netagent/`、`/var/lib/netweb/`、`/etc/netfwd/` 或 `/etc/ssl/meridian/` 写入其他程序的数据。
- **systemd 单元隔离。** `ctld.service` 以独立的非特权用户 `ctld:ctld` 运行，启用 `ProtectSystem=strict`、`ProtectHome=yes`、`PrivateTmp=yes`、`NoNewPrivileges=yes` 与 `MemoryMax=256M`，仅允许写入 `/var/lib/ctld`。可选的 `netweb.service` 同样启用 `ProtectSystem=strict` / `ProtectHome=yes` / `PrivateTmp=yes`（仅可写 `/var/lib/netweb`）。`netagent.service` 在代码层强制白名单，只写入 `/etc/netagent/` 与 `/usr/local/lib/netagent/`，并且只管理 `net*.service` 单元。

## 卸载

在最后一台控制服务器上，`meridian teardown IP` 会先验证异机备份，再删除正在使用的数据库。它仅删除经过验证的 Meridian 资源；共享资源归属不明时会停止，也不会删除 3.x 部署。

## 文件位置

### 在控制服务器上
- `/opt/ctld/` — 控制服务的固定版本安装
- `/etc/ctld/config.json` — 它的配置
- `/var/lib/ctld/` — 它的数据库（用户、流量、修订、备份密钥）
- `/etc/nginx/stream.d/meridian-v4-*.conf` — SNI 路由
- `/etc/nginx/sites-available/meridian-v4-*.conf` — TLS 网站和反向代理
- `/etc/ssl/meridian/` — 证书

### 在每个出口和路由网关上
- `/usr/local/bin/netagent` — agent
- `/usr/local/bin/netweb` — 可选的 `telemt` 3.5.17 静态程序（启用 Telegram WEB 代理时）
- `/etc/netagent/` — 它的注册信息、Xray 配置及可选的 `netweb.toml`（`0600`）
- `/var/lib/netagent/` — 它的密钥、证书和状态
- `/var/lib/netweb/` — 可选的 `netweb` 状态目录
- `/usr/local/lib/netagent/` — Xray

### 在每个中继上
- `/etc/netfwd/` — Realm 配置，从 `/usr/local/bin/netfwd` 由 `netfwd-*` systemd 服务运行。中继主机不带任何 Meridian 命名的单位、路径或防火墙注释（`fw-*`）。

### 在你的机器上
- `~/.config/meridian/cluster.yml` — 拓扑、控制服务访问、密钥
- `~/.config/meridian/cluster.yml.bak` — 破坏性操作前的备份
- `~/.config/meridian/servers.json` — 保存的 SSH 服务器
- `~/.config/meridian/setup.json` — `meridian setup` 进度（无秘密）
- `~/.config/meridian/snapshots/` — 控制服务的加密快照
- `~/.config/meridian/device.key` — 这台机器用于读取这些快照的密钥
- `~/.config/meridian/ssh/meridian_ed25519` — 托管 SSH 密钥，生成时
- `~/.config/meridian/cache/` — 更新检查缓存

该目录在设置了 `$XDG_CONFIG_HOME` 时跟随它，`MERIDIAN_HOME` 则会覆盖它。在 `~/.config/meridian/` 不存在期间，若 `~/.meridian-v4/` 或 `~/.meridian/` 中存有集群（含有 `servers.json`），Meridian 也会使用它们。`~/.meridian/` 中的 Meridian 3.x 状态不会被触碰。

一台电脑可以用上下文（`meridian context`）保存多组服务器。该目录就是 `default` 上下文；其他上下文在 `contexts/NAME/` 中保存自己的 `cluster.yml`、其备份、`servers.json`、`setup.json`、快照和设备密钥，而 SSH 密钥、更新检查缓存、语言选择和本地 Xray 运行时是共用的。选择顺序为 `--context`、`MERIDIAN_CONTEXT`、已保存的 `current-context`；`MERIDIAN_HOME` 固定使用单独一组。

## 访问配置

命名访问配置属于已审核拓扑，编译为稳定的认证入站引用。服务在独立表中保存成员关系，节点合成、订阅交付及预览使用同一个权威授权映射。apply 保留成员关系，default 授权整个部署。共享入站的公开连接共享认证权限。失去访问使用现有按密钥代次记录的流阻断回执，不保存连接观察数据。


## 客户端路由策略

已审阅配置管理有名称且有大小限制的目的地规则和 DNS 选项。同一中间表示编译为 Xray JSON、Mihomo、Stash 和 sing-box；Base64 无法携带这些设置。服务器默认与访问配置默认由同一函数解析，冲突的配置默认会被拒绝。局域网处理和 TLS 指纹隔离保持明确。客户端使用已安装的固定版本地理数据，不下载远程规则集。参见[客户端路由](/zh/split-routing/)。

- **应用响应规则** — 已审阅的 `delivery.response_rules` 在内置选择器之前选择格式、拒绝、类型化响应头和应用策略覆盖。服务、CLI 测试及面板预览共用一个纯决策函数和交付策略解析器，请求头仅临时使用。
