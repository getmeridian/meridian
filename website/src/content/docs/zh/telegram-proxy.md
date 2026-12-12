---
title: 使用 telemt 搭建 Telegram WEB 代理
description: 在 Meridian 服务器上部署 Telegram WEB 代理，选择主机名，分享链接或二维码，并确认支持的 Telegram 客户端和功能。
sidebar:
  label: Telegram WEB 代理
---

Meridian 可以在任意出口服务器上运行可选的 Telegram WEB 代理，底层使用 `telemt`（3.5.17，WEB 模式）。用户在个人连接页面点击一条 `tg://webproxy` 链接或扫描二维码，官方 Telegram 应用就能直接通过 HTTPS 连接，无需另装 VPN 应用。

支持的官方应用版本：

- **iOS**：Telegram 13.0 及以上
- **Android**：Telegram 13.0 及以上
- **桌面端**：Telegram Desktop 7.1 及以上

## 哪些功能可用，哪些不可用

在分享给他人前，请先如实说明边界：

- **可用**：文字消息、频道、图片、视频、文件传输以及推送通知。
- **不可用**：移动端的语音和视频通话不会经过 Telegram 的 WEB 代理。
- **移动端生命周期**：在 iOS 和 Android 上，代理运行在 Telegram 内置 WebView 中，仅在应用打开时保持运行。

需要通话、访问其他应用或后台常驻流量的用户，仍应从同一连接页面导入完整的 VPN 订阅。对于不方便安装 VPN 应用的设备，Telegram WEB 代理是让 Telegram 保持在线的便捷方式。

## 为什么必须使用域名

官方 Telegram 应用拒绝在 `tg://webproxy` 链接中使用纯 IP 地址。与 Meridian 的 VLESS+Reality 或纯 IP 模式的 XHTTP 不同，Telegram WEB 代理始终需要一个带有有效 TLS 证书的域名。

而且该域名必须**专用于** Telegram WEB 代理，不能复用控制面板域名、[域名模式](/zh/domain-mode/)的 VPN 域名（`--domain`）、Reality 伪装 SNI（`--sni` 或 `--self-steal`），也不能与其他出口共用。

## 流量与诱饵路由如何工作

Meridian 会以中性系统名称安装固定版本并经 SHA-256 校验的静态 `telemt` 二进制（`/usr/local/bin/netweb` 与 `netweb.service`），并为每个出口生成一段 16 位随机秘密 `base_path`。

在 443 端口上，`nginx stream` 检查 TLS SNI，将你的 Telegram 代理域名路由到一个专用的本地 `nginx http` 服务器，并配备 Let's Encrypt 证书（开启 `server_tokens off` 和 `access_log off`）。只有匹配 `/<base_path>/` 的请求才会到达 `netweb`，由 `telemt` 校验用户经 HMAC 派生的专属密钥，再把 MTProto 流量中继至 Telegram 数据中心。

其余所有请求都会落入返回 nginx 默认 `404` 的回环诱饵：

- `/` 直接返回 nginx 内置 `404` 页面。
- `/<base_path>`（不带末尾斜杠）直接返回 `404`，而不是可能暴露路径存在的 `301` 重定向。
- `/<base_path>/` 下任何未认证请求都会被 `netweb` 交给同一个回环 `404` 上游。

这里没有可被指纹识别的自定义诱饵 HTML 页面，也不会泄露代理响应头。

```mermaid
%% caption: 已认证的 Telegram 客户端经由秘密 base_path 进入；根路径访问和外部探测均收到 nginx 默认 404。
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

## 选择域名

你有三种方式提供域名，按现有条件选择即可。

| 方案 | DNS 配置 | 证书配额 | 隐私与抗封锁能力 | 更换 VPS IP 时 | 适用场景 |
|------|----------|----------|------------------|----------------|----------|
| **自己的子域名** | 添加一条仅 DNS 的 `A` 记录 | 域名独立配额 | 最好（私有名称，域名不暴露 IP） | 更新 `A` 记录，现有链接继续有效 | 长期日常使用 |
| **免费子域名** | 在 DDNS 服务商处创建记录 | 每个子域名独立配额（PSL） | 中等（共享后缀可能被整体封锁） | 在服务商处更新 `A` 记录，链接继续有效 | 不想购买域名 |
| **快速测试（`--auto`）** | 无需配置 | 共享 `sslip.io` 每周限额 | 最低（IP 暴露在域名与证书日志中） | 域名随 IP 变化，所有人都要重新获取链接 | 立即体验测试 |

### 自己的子域名（推荐）

这是长期使用最可靠的方案。

1. 挑选一个集群内未被其他用途占用的独立子域名，例如 `tg.example.com`。
2. 在你的 DNS 服务商处添加一条 `A` 记录，将 `tg.example.com` 指向出口服务器的 IPv4 地址。
3. 保持记录为**仅 DNS**。如果使用 Cloudflare，请将云朵图标保持为**灰色**（不开启代理）。
4. 在出口上启用代理：

```bash
meridian node telegram-proxy main tg.example.com
```

**为什么 Cloudflare 橙色云朵会导致失败：** Telegram 移动端 WebView 发送载体请求时带有 `credentials: 'omit'`，无法保存或回传 Cloudflare 验证 Cookie。开启橙色云朵代理还会干扰流式请求并触发机器人校验，导致连接静默中断。请始终保持灰色云朵（仅 DNS）。

无需购买昂贵的域名。6 至 9 位纯数字的 `.xyz` 域名（在常见注册商通常每年约 1 美元）就非常适合作为 Telegram WEB 代理的专用域名。日后若更换出口 VPS，只需把 `A` 记录改指向新 IP，DNS 生效后原有的 `tg://webproxy` 链接即可继续工作。

### 免费子域名

如果你不想购买域名，可以使用免费的动态 DNS 服务商。Meridian 专门推荐 **`dynv6.net`**、**`dpdns.org`** 和 **`duckdns.org`**。

**为什么推荐这三家：** 这三个后缀均已收录在公共后缀列表（Public Suffix List，PSL）中。Let's Encrypt 按 PSL 条目独立计算每周证书签发上限，因此 `myname.dynv6.net` 这类子域名享有独立配额，不会与其他用户互相挤占。

任选其一配置并等待 1 至 5 分钟让 DNS 生效：

- **`dynv6.net`**：登录 `dynv6.net`，新建一个 zone（例如 `myname.dynv6.net`），在 IPv4（`A`）栏填入出口服务器的 IPv4 地址并保存。
- **`dpdns.org`**：通过 DigitalPlat Domain（`domain.digitalplat.org`）注册免费的 `.dpdns.org` 子域名，将其名称服务器托管到你的 DNS 服务商（例如关闭代理的 Cloudflare 灰色云朵 / 仅 DNS），再创建指向出口 IP 的 `A` 记录。
- **`duckdns.org`**：登录 `duckdns.org`，添加一个子域名（例如 `myname.duckdns.org`），在 `current ip` 中填入出口服务器的 IPv4 地址并点击 update。

随后用该域名启用 Telegram WEB 代理：

```bash
meridian node telegram-proxy main myname.dynv6.net
```

**需要了解的取舍：**

- **共享后缀被整体封锁**：审查方可能一次性封禁整个免费后缀（如 `*.duckdns.org` 或 `*.dynv6.net`）。
- **依赖第三方可用性**：DNS 解析取决于免费服务商是否稳定在线以及账号是否保持有效。
- **手动更新 IP**：将出口迁到新 VPS 时，需要登录 DDNS 服务商后台把 `A` 记录改为新 IP。

### 无域名快速测试（`--auto`）

如果想零 DNS 配置立即体验 Telegram WEB 代理，可以使用自动模式。Meridian 会将出口 IP 映射为短横线形式的 `sslip.io` 地址（例如 `198-51-100-10.sslip.io`），它会自动解析回 `198.51.100.10`。

有三种方式可以开启：

- 在现有出口上启用：

```bash
meridian node telegram-proxy main --auto
```

- 单机部署时直接启用：

```bash
meridian deploy 198.51.100.10 --telegram-proxy-domain auto
```

- 在 `meridian setup` 向导中：提示配置 Telegram WEB 代理时，选择**无域名快速测试**。

**大范围分享前需要了解的取舍：**

- **共享 Let's Encrypt 每周限额**：`sslip.io` 不在公共后缀列表中，所有 `*.sslip.io` 用户共用同一份证书签发配额。当共享配额用满时，首次签发或每 60 天一次的续期可能会被延迟。
- **IP 暴露在域名与公开日志中**：出口服务器 IP 会直接出现在域名和公开的证书透明度（Certificate Transparency）日志中，且 `*.sslip.io` 很容易按通配模式被审查方封锁。
- **绑定单一 IP**：更换 VPS 或新 IP 后，`sslip.io` 域名会随之改变，每位用户都必须重新打开连接页面并点击新的 Telegram 链接。

**之后切换到自己的域名**只需一条命令：

```bash
meridian node telegram-proxy main tg.example.com
```

Meridian 会为 `tg.example.com` 签发证书、更新 nginx 与 `netweb`、清理旧的 `sslip.io` 配置，并自动将新链接发布到每位活跃用户的连接页面。

## 命令与管理

### 在初始化或部署时启用

交互式向导（支持多服务器或单服务器）：

```bash
meridian setup
```

单服务器部署（自有域名或快速测试模式）：

```bash
meridian deploy 198.51.100.10 --telegram-proxy-domain tg.example.com
meridian deploy 198.51.100.10 --telegram-proxy-domain auto
```

向现有集群添加新的出口时：

```bash
meridian node add 198.51.100.20 --name finland --telegram-proxy-domain tg2.example.com
```

### 在现有出口上管理

```bash
meridian node telegram-proxy main tg.example.com
meridian node telegram-proxy main --auto
meridian node telegram-proxy main tg.example.com --carrier websocket
meridian node telegram-proxy main --remove
```

默认传输载体为 `https`。`--carrier` 可选值为 `https`、`https-lanes`、`websocket` 和 `websocket-lanes`。一般保持 `https` 即可；如果特定网络干扰长连接 HTTP 流，可以切换为 `websocket`。

在单服务器重新部署时，也可以向 `meridian deploy` 传入 `--no-telegram-proxy` 来移除 Telegram WEB 代理。移除操作会停止并清理 `netweb.service`，删除 `/etc/netagent/netweb.toml` 和对应的 nginx 虚拟主机，并从连接页面清除 Telegram 链接。全部参数见 [CLI 参考](/zh/cli-reference/)。

### 验证健康状态与诱饵行为

通过 SSH 检查 `netweb.service`、nginx 和 TLS 证书是否健康：

```bash
meridian check
```

从外部模拟审查方主动探测器的视角检查公开域名：

```bash
meridian test --probe
```

对于 Telegram WEB 代理，`meridian test --probe` 会验证 `/` 返回 nginx 默认 `404`、`/<base_path>` 不返回重定向、发往 `/<base_path>/` 的未认证请求与根路径 `404` 一致，且响应中不泄露任何代理头或特征标识。关于主动探测的原理，参见[封锁如何工作](/zh/how-blocking-works/)。

## 链接如何同步给用户

无需手动维护 MTProto 密钥：

- 控制服务（`ctld`）使用 HMAC-SHA256，根据每位活跃用户的 UUID、域名和 `base_path` 派生出 16 字节专属密钥，签署更新后的节点文档并同步到出口上的 `netagent`。
- 只要活跃用户的访问配置包含该出口，其个人连接页面就会自动出现 **Telegram WEB 代理**卡片，附带**在 Telegram 中打开**按钮和二维码。
- 在管理网页面板中，每位用户的**分享**弹窗也会展示同一条实时链接和二维码；也可以通过 CLI 执行 `meridian client show NAME --connections` 查看。
- 添加、禁用、到期或删除用户时，`netweb` 会热重载配置，不重启服务，也不会中断其他人的活跃 Telegram 会话。轮换或重新签发用户凭据时，其 Telegram WEB 代理密钥也会以同样方式无感更新。
- 已知的账号到期时间会由各出口上的 `netagent` 依据上次协商的服务端时钟在本地执行，即使控制服务暂时不可达，到期的 Telegram WEB 代理访问也会按时撤销。详见[客户端管理](/zh/client-management/)。
