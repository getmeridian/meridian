---
title: 封锁如何工作
description: DPI 与 TSPU 系统如何识别 VPN、旧协议为何容易失效，以及 Meridian 每一层的应对机制。
---

现代国家级审查系统（如俄罗斯的 TSPU 及类似的国家级深度包检测系统 DPI）早已远远超出简单的 IP 黑名单封锁。流量经过串联部署的检测设备时，会被读取 TLS 握手、统计传输字节数、从外部主动回探 443 端口，并对可疑子网实施限速。

了解这些检测手段在找什么，就能理解 Meridian 为什么如此设计，也能在网络环境变化时迅速选对方案。

## TSPU 与 DPI 如何检测连接

在用户设备与境外服务器之间，一条连接会在多个环节受到检查：

1. **DNS 篡改与丢弃。** 明文 UDP 53 端口的域名查询极易被拦截。过滤设备可以在应用真正连接服务器之前直接丢弃查询、返回 `NXDOMAIN`，或回复伪造 IP。
2. **TLS ClientHello 检查。** 即使使用 TLS 1.3，第一条握手报文（`ClientHello`）仍然以明文发送。DPI 会从中读取三项信号：**SNI**（客户端请求的域名）、**ALPN**（协商协议列表，如 `h2` 或 `http/1.1`）以及 **JA3 / JA4 TLS 指纹**（加密套件、扩展项及其精确顺序，很容易将 Go 或 Python 编写的 VPN 客户端与 Chrome 或 Safari 区分开）。
3. **对 443 端口的主动探测。** 当某台服务器引起注意（例如普通托管商 IP 上出现长时间 TLS 会话，或 SNI 与服务器所在网络不匹配）时，审查方的扫描器会主动连接你服务器的 443 端口。它们会发送不带 SNI、随机 SNI、明文 HTTP 或畸形 TLS 请求，寻找代理报错、不匹配的证书或自定义错误页。
4. **有状态字节计数限速（16–24 KB 卡死）。** TSPU 往往不会在第一个数据包就断连，而是放行 TCP 与 TLS 握手，让大约 16 至 24 KB 数据通过，随后静默丢弃后续所有数据包。VPN 应用仍然显示“已连接”，但网页永远卡在加载中。从俄罗斯发往被标记境外主机商网段及经由 Cloudflare 代理的路由经常遇到这种现象。
5. **IP、CIDR 与 ASN 封锁。** 过滤系统可以封锁单个服务器 IP、整个 `/24` 子网，或某家主机商的全部自治系统号（ASN）。在移动网络收紧管控期间，策略有时还会反转为“白名单”模式，仅放行选定的境内地址与域名。
6. **UDP 与 QUIC 封锁或限速。** 许多运营商会丢弃 443 端口上的 UDP 数据包、屏蔽带有可识别 QUIC 头部的流量，或将 UDP 吞吐量压低到隧道无法正常使用的程度。

```mermaid
%% caption: 连接在受限网络与境外服务器之间需要经过的各阶段检测。
flowchart TD
    Client["Client device"] --> DNS["1. DNS lookup<br>tampering or drop"]
    DNS --> Net["2. IP, CIDR, ASN<br>and UDP/QUIC filter"]
    Net --> Hello["3. TLS ClientHello<br>SNI, ALPN, JA3 / JA4"]
    Hello --> Flow["4. Stateful byte counter<br>16-24 KB freeze check"]
    Hello -.->|"suspicious server"| Probe["5. Active prober<br>dials server :443"]
    DNS -->|"blocked name"| Drop["Blocked or frozen<br>drop, RST, stall"]
    Net -->|"blocked IP or UDP"| Drop
    Hello -->|"flagged SNI / JA4"| Drop
    Flow -->|"throttled"| Drop
    Probe -->|"proxy reply"| Drop
    Flow -->|"passes checks"| Server["Exit server"]
    class Client accent
    class DNS,Net,Hello,Flow,Probe warn
    class Drop danger
    class Server ok
```

## 为什么老旧 VPN 协议会迅速暴露

为企业内网或常规隐私设计的协议，默认没有人会试图识别协议本身：

- **WireGuard。** 每次 WireGuard 握手都以固定 148 字节的 UDP 初始化数据包开头，并带有易识别的类型字节。作者明确表示不做流量混淆，DPI 在第一个数据包就能匹配命中。
- **OpenVPN。** 即使运行在 TCP 443 端口上，OpenVPN 依然有独特的控制信道分帧、操作码序列和 TLS 协商特征。公开的运营商实测表明，被动分类器可以准确识别明文 OpenVPN 以及大多数简单混淆外壳。
- **IPsec、IKEv2 与 L2TP。** 依赖固定端口（UDP 500 与 4500）及固定协议头，国家级防火墙会直接整体封禁。
- **原生 Shadowsocks。** 把每个字节加密成完全随机的数据流，过去可以绕过简单特征过滤；但现代 DPI 反转了这一逻辑：它放行符合 TLS、HTTP 等已知协议结构的流量，反而拦截无协议特征的高熵随机流。“像纯噪声一样”本身就成了指纹。

## Meridian 的每一层如何应对各项检测

没有任何单一传输协议能在所有运营商、移动网络和地区同时畅通。Meridian 在 443 端口后部署多种传输方式，并打包放入每位用户的订阅中，让兼容应用在一条路径受阻时自动切换。

```mermaid
%% caption: 每项 DPI 检测手段都对应 Meridian 的一层具体防御。
flowchart LR
    subgraph Checks["What censors check"]
        C1["TLS fingerprint and SNI"]
        C2["Active probing on :443"]
        C3["Server IP or ASN block"]
        C4["TCP throttling or loss"]
        C5["Telegram protocol block"]
    end
    subgraph Defenses["How Meridian responds"]
        D1["uTLS + Reality<br>borrowed or self-steal SNI"]
        D2["Real target forward<br>or stock nginx 404"]
        D3["Domestic Realm relay<br>or Cloudflare Domain Mode"]
        D4["Hysteria2 UDP/443<br>with Salamander"]
        D5["Telegram WEB proxy<br>HTTPS + stock 404 decoy"]
    end
    C1 --> D1
    C2 --> D2
    C3 --> D3
    C4 --> D4
    C5 --> D5
    class C1,C2,C3,C4,C5 danger
    class D1,D2,D3,D4,D5 ok
```

### VLESS + Reality

Reality 是每台出口上最核心的 TCP/443 路径。它不自创混淆算法，而是采用标准 TLS 1.3，将服务器伪装成真实网站：

- **浏览器 TLS 指纹。** 客户端订阅会配置 **uTLS** 模仿 Chrome（附带 Firefox 备用项），完整匹配真实浏览器的加密套件、扩展和 ALPN。
- **借用 SNI 或 `--self-steal`。** 默认情况下，Meridian 会扫描服务器自身托管子网（`meridian scan`），寻找 DNS 原本就指向邻近地址、支持 TLS 1.3 和 HTTP/2 的真实网站，使 SNI 与服务器 IP 组合显得自然。你也可以对自己的仅 DNS 域名使用 `--self-steal`，由出口自行申请 Let's Encrypt 证书并直接回应探测。
- **抵御主动探测。** 身份认证隐藏在 TLS 1.3 的 Session ID 字段中。任何未携带 Reality 密钥的连接（包括审查方的主动探测器）都会被透明转发到真实目标网站，并拿到对方由 CA 签发的真实证书。在 `--self-steal` 模式下，未认证探测则会收到你自己的证书以及 nginx 默认 `404` 响应。

Reality 隐藏的是连接的*内容与性质*，无法隐藏你正在连接的*目标 IP*。一旦服务器 IP 或 ASN 被直接封锁，就需要中继或域名模式。

### 域名模式下的 XHTTP 与 WSS

- **XHTTP** 在 nginx 后的 TCP/443 上把 VLESS 封装在普通 HTTPS 请求中。没有域名时，它使用短周期 Let's Encrypt IP 证书运行在服务器 IP 上；启用[域名模式](/zh/domain-mode/)（`--domain`）后，XHTTP 会迁移至你的域名。
- **WSS**（WebSocket over TLS）在域名模式中与 XHTTP 一同启用。当域名开启 Cloudflare 代理后，客户端连接的是 Cloudflare 边缘节点而非你的 VPS 地址，因此两条路径都能绕开针对服务器 IP 的直接封锁。
- **俄罗斯地区特别提示：** 从俄罗斯经 Cloudflare 代理的连接常因 TSPU 对 Cloudflare 网段限速而在约 16 至 24 KB 后卡死，请将 WSS 视为备用路径而非主力线路。

### Hysteria2（UDP/443 + Salamander）

Hysteria2 默认在 UDP/443 上开启（传入 `--no-hysteria2` 可关闭），适合高丢包、高延迟链路，或仅对 TCP 限速而放行 UDP 的网络。Meridian 使用 **Salamander** 混淆包裹 Hysteria2，使数据包不暴露标准 QUIC 头部。在封锁或限速 UDP 的运营商网络下，客户端应用会自动回退到排在前面的 TCP 路径。

### Telegram WEB 代理（`telemt` WEB 模式）

官方 Telegram 应用无需 VPN 应用，即可通过 Meridian 可选的 [Telegram WEB 代理](/zh/telegram-proxy/)（`telemt` WEB 模式）直连。它运行在独立仅 DNS 子域名和 16 位随机 `base_path` 的标准 HTTPS 或 WebSocket 之上，关闭 `access_log` 和 `server_tokens`。对 `/`、不带末尾斜杠的 `/<base_path>` 以及所有未认证探测的请求，都会由回环诱饵上游返回 nginx 默认 `404`，不留下自定义诱饵页指纹。

### 境内中继（`Realm`）

当境外 IP、境外 ASN 或移动网络白名单阻断直连海外时，可以在出口前部署一台境内 VPS 作为[中继节点](/zh/relay/)。中继以中性 systemd 服务（`netfwd-*`）运行 Realm，将原始 TCP 字节流从境内 IP 转发至境外出口的 Reality 监听端口。加密全程端到端保持在用户应用与境外出口之间，中继从不解密流量。如果移动运营商校验域名，还可以为中继指定专属的伪装 SNI（`--sni`）。

## 根据你的网络选择合适的配置

```mermaid
%% caption: 依据网络封锁类型选择实用起步方案的决策路径。
flowchart TD
    Start["Foreign VPS"] --> Q1{"Direct TCP/443<br>works?"}
    Q1 -->|"Yes"| Base["Single-server deploy<br>Reality + XHTTP + Hysteria2"]
    Q1 -->|"Blocked / throttled"| Q2{"ASN block or<br>allowlist?"}
    Q2 -->|"Yes"| Relay["Add domestic relay<br>Realm TCP forwarder"]
    Q2 -->|"Home IP block"| Domain["Add Domain Mode<br>Cloudflare fallback"]
    Base --> Q3{"Telegram without<br>VPN app?"}
    Relay --> Q3
    Domain --> Q3
    Q3 -->|"Yes"| TG["Add Telegram WEB proxy<br>dedicated hostname"]
    Q3 -->|"No"| Done["Run meridian test --probe<br>from inside the network"]
    TG --> Done
    class Start accent
    class Q1,Q2,Q3 warn
    class Base,Relay,Domain,TG,Done ok
```

按决策结果进入对应指南：

- **境外出口可直连：** 从[部署指南](/zh/deploy/)开始。
- **家庭宽带封锁了服务器直连 IP：** 用[域名模式](/zh/domain-mode/)添加 Cloudflare 备用路径，或按 [IP 封锁恢复](/zh/recovery/)更换出口。
- **境外 IP / ASN 被封，或移动网络启用白名单：** 用[中继节点](/zh/relay/)在前方部署境内入口。
- **用户希望不装 VPN 应用直接上官方 Telegram：** 启用 [Telegram WEB 代理](/zh/telegram-proxy/)。

## 从受限网络内部进行测试

Meridian 将服务器端健康检查与客户端侧审查诊断分开：

- **`meridian check`** 通过 SSH 连接服务器，检查运行中的服务（`ctld`、`netagent`、`netcore`、`netweb`、`netfwd-*`）、防火墙规则、TLS 证书、出口 DNS 以及中继到出口的各段链路（包括检测每一跳是否在 8 至 32 KB 之间卡死）。
- **`meridian test`** 在你本机无需 SSH 运行，通过用户订阅发送真实 VPN 流量。
- **`meridian test --probe`**（简写：`meridian probe`）像审查方的主动探测器一样从外部检查服务器，并运行封锁诊断：
  1. **服务器 IP 与伪装 SNI 对比：** 对比携带伪装 SNI 连服务器、不带 SNI 连服务器，以及直连真实伪装网站的 TLS 结果，从而判断被封的是服务器 IP 本身还是仅伪装 SNI 被过滤。
  2. **超过 16–24 KB 的数据流测试：** 通过 TLS 获取大于 32 KB 的 Meridian 页面资源（启用代理的域名模式时同时测直连和 CDN 边缘），以识别 TSPU 风格的字节计数卡死。
  3. **主动探测暴露面检查：** 验证开放端口、证书以及 Telegram WEB 代理的 `404` 诱饵一致性。

```bash
meridian check
meridian test --probe
```

> **在哪里运行 `meridian test --probe` 至关重要。** SNI 对比与 16–24 KB 数据流检查测量的是*执行命令的这台机器*与服务器之间的网络路径。从无审查的海外 VPS 或开启着其他 VPN 时运行，只能检查服务器自身配置卫生。要测出真实的封锁或限速，请关闭电脑上所有活跃 VPN，在受限网络内部运行 `meridian test --probe`。

根据输出采取对应处理：

- **伪装 SNI 疑似被封：** 运行 `meridian scan SERVER` 在服务器同网段寻找新站点，再用 `meridian node sni EXIT NEW_SNI` 切换（或使用自有域名加 `--self-steal`；中继则用 `meridian relay sni RELAY NEW_SNI`）。
- **服务器 IP 疑似被封或在 16–24 KB 卡死：** 将出口换到新 IP（`meridian node replace EXIT NEW_IP`）、在前方加一台[境内中继](/zh/relay/)，或按 [IP 封锁恢复](/zh/recovery/)处理。
- **Cloudflare CDN 路径在 16–24 KB 卡死：** 对该网络的用户优先使用直连 Reality、直连 XHTTP 或境内中继，仅将 WSS 留作备用。
