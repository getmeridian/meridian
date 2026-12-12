---
title: "为什么选择 VLESS+Reality：用别人的真实网站回应主动探测"
description: "VLESS+Reality 如何抵御协议指纹识别与主动探测、它的能力边界在哪里，以及 Meridian 的具体部署方式。"
date: 2026-02-24
updated: 2026-12-12
author: "Meridian Team"
category: deep-dive
tags:
  - vless
  - reality
  - censorship-resistance
  - tls
  - active-probing
readingTime: 5
heroAlt: "抽象的 TLS 数据流引导加密数据包绕过网络检测"
---

Meridian 在每台出口服务器上都将 VLESS+Reality 作为首选协议。本文说明背后的原因：审查系统实际在检测什么、Reality 如何逐一应对，以及它的能力边界在哪里。若想了解不同网络下更完整的封锁手段，请参阅[封锁如何工作](/zh/how-blocking-works/)。

## 审查系统如何识别代理

公开的网络测量研究总结了三种主要检测手段。

**协议指纹识别。** 只要协议包含固定字节或固定数据包长度，就能在线路上直接匹配。WireGuard 的握手初始化数据包长度永远是 148 字节，且以固定的消息类型开头；其作者也明确声明不以流量混淆为目标。USENIX Security 2022 的论文《OpenVPN is Open to VPN Fingerprinting》在一家百万用户级运营商网络中识别出了超过 85% 的 OpenVPN 流量，误报率极低，同时还标记出了 41 种“混淆”VPN 配置中的 34 种。

**看起来像纯随机噪声，本身也是指纹。** Shadowsocks、VMess 等把每个字节完全加密的协议，试图让流量呈现随机特征。但自 2021 年 11 月起，中国防火长城（GFW）正是因为流量*看起来完全随机*而将其拦截：它放行符合已知协议结构的流量，并拦截剩余高熵随机流中的相当一部分（见 USENIX Security 2023 论文《How the Great Firewall of China Detects and Blocks Fully Encrypted Traffic》）。

**主动探测。** 可疑服务器会收到来自审查系统的测试连接。IMC 2020 的研究《How China Detects and Blocks Shadowsocks》发现，GFW 会根据首包长度和信息熵筛选可疑目标，随后发送七类探测请求，一旦服务器表现出代理特征就立即封锁。

要在上述三种检测下长期存活，协议必须满足三个条件：外观与常见协议一致、使用常见客户端的协议栈实现，并且在面对陌生连接时给出可信的回应。

## Reality 的工作原理

Reality 是 Xray-core 的一部分，直接使用 443 端口上最常见的 TLS 1.3 协议，而且不需要服务器自备证书。服务器只需配置一个**伪装目标**，即它要模仿的真实 HTTPS 网站。

1. 每台出口服务器拥有一对 x25519 密钥。客户端持有公钥，私钥始终留在服务器上。
2. 客户端发送 TLS Client Hello，并在 SNI 中填写伪装目标的域名。它利用临时的 TLS 密钥共享数据与服务器公钥派生出共享密钥，再将包含 short ID 的加密认证令牌隐藏在 session ID 字段中。
3. 令牌校验通过后，服务器亲自完成握手，并返回一张临时证书，由客户端通过共享密钥而非传统 CA 证书链进行验证。随后 VLESS 在这条 TLS 会话中承载代理流量。
4. 如果令牌缺失、错误，或者 SNI 不在服务器允许列表中，服务器会把整条连接原封不动地转发给真正的目标网站。探测器会与真实网站完成握手，收到该网站由权威 CA 签发的真实证书。

第 4 步直接化解了主动探测。探测器无法诱发出任何“代理错误”响应，因为它实际在和真实网站对话。第 2 步则把身份认证隐藏在每个 TLS 1.3 Client Hello 本来就有的字段之中。

![一次 Client Hello，两种结果：无论哪种情况，审查方看到的都是相同的 TLS 1.3 Client Hello。持有出口公钥的客户端获得 VLESS 隧道；没有有效令牌的探测器会被转发至真实网站，并收到该网站的真实证书。](./two-outcomes.webp)

客户端实现同样关键。Go 语言默认 TLS 协议栈的 Client Hello 带有独特指纹，因此 Xray 客户端通过 **uTLS** 逐字节模仿真实浏览器的 Client Hello。Meridian 默认使用 Chrome 指纹，并在每份订阅中添加 Firefox 副本作为备用线路。如果某个地区开始针对当前指纹限流，可以使用 `meridian deploy --fingerprint` 切换为 `safari`、`ios`、`android`、`edge` 或 `random`。

## 伪装目标必须与服务器匹配

审查方看到的不是孤立的 SNI，而是 SNI 与服务器 IP 的组合。如果 SNI 写着某个境外大型网站，而服务器 IP 却属于小型 VPS 托管商，即便每个字节都符合规范，这种搭配依然显眼。最理想的伪装目标是托管在服务器同一网络中的真实网站，其 DNS 记录本就指向该网段。

首次部署且未指定 `--sni` 时，Meridian 会花约一分钟扫描服务器所在子网，保留 DNS 指向该子网且通过 Reality 的 TLS 1.3 与 HTTP/2 检查的网站。如果未找到合格目标，则依次回退到 `www.google.com`、`dl.google.com` 和 `www.cloudflare.com`，并采用第一条能够跑通真实流量的目标。你手动指定的目标永远不会被自动替换：

```bash
meridian deploy 198.51.100.10 --sni dl.google.com
```

使用 `meridian scan` 可以列出服务器所在网段的候选网站。应避免使用 `apple.com` 和 `icloud.com`，因为它们的网络归属与普通 VPS 提供商明显不符。`www.microsoft.com` 则是另一种失败情形：它的证书链超过了 Reality 的 8192 字节上限，导致部署看似完成，但实际无法通行流量。如果你拥有一个指向该出口的仅 DNS 域名，可以使用 `--self-steal`，让 nginx 在你自己的服务器上提供干净的本地 HTTPS 目标，而不必借用同网段邻居。

## Meridian 的接线方式

Reality 本身并不直接监听公网端口。TCP 443 端口由 nginx 统一接管，由其按 SNI 路由每条连接，且不终止 TLS：

```mermaid
%% caption: 443 端口的 SNI 路由将 Reality 握手送往本地回环上的 Xray，将裸 IP 流量送往 nginx http。
flowchart LR
    C((Client or prober)) -->|TCP 443| N[nginx stream<br>SNI router]
    N -->|SNI = camouflage target| X[Xray Reality<br>127.0.0.1]
    X -->|valid token| V[VLESS tunnel]
    X -->|no or bad token| T[Real target site]
    N -->|no SNI / server IP| H[nginx http<br>panel, pages, subscriptions]
    class N accent
    class X,V ok
    class T muted
```

不携带 SNI 的连接会进入 nginx 自身的 TLS 服务，后者使用为服务器 IP 签发的短期 Let's Encrypt 证书，提供 Meridian 内置网页面板、连接页面和订阅服务。Reality 监听器始终绑定在本地回环地址上，并由 UFW 阻断外部直接访问。

还有两个细节保证了升级期间客户端不会断联。第一，Meridian 将 Reality 的 `minClientVer` 设为 `1.8.0`：较新版本的 Xray 默认提高最低版本号，会静默拒绝通告 1.8.x 版本的 Mihomo 和 sing-box 客户端。第二，密钥材料按原子状态管理：重新部署会保留原有密钥对和 short ID，遇到不完整的密钥状态会拒绝继续而不是擅自轮换；执行 `meridian node replace` 时也会将原密钥完整迁往新服务器，让现有用户链接继续有效。

## Reality 的能力边界

Reality 隐藏的是“这条连接是什么”，并不能隐藏“它连向哪里”。

- **IP 封锁。** 无论协议伪装得多好，审查方都可以直接封锁服务器 IP。Meridian 对此提供两种手段：中继（在境内可达 IP 上运行 Realm TCP 转发器，将 Reality 端到端转发至出口）和域名模式（让 XHTTP 和 WSS 经由 Cloudflare CDN 传输）。
- **适合 UDP 的网络环境。** 在高丢包链路上，UDP 443 端口的 Hysteria2 默认开启作为兜底路径，外层套用 salamander 混淆，避免呈现 QUIC 特征。
- **SNI 封锁或白名单。** 一旦伪装目标域名本身被封，伪装反而会成为障碍。在受限网络内运行 `meridian probe`（或 `meridian test --probe`），即可判断受阻的是服务器 IP 还是伪装 SNI。

每份订阅都会打包所有可用路径。导入 Xray JSON、Mihomo 或 sing-box 格式的应用（例如 Happ、FlClashX、Clash Mi）会在一条路径受阻时自动切换；其他应用则会将各条路径列为独立节点。

延伸阅读：[封锁如何工作](/zh/how-blocking-works/)、[系统架构与 Reality 原理](/zh/architecture/)，以及[部署指南与伪装目标选择](/zh/deploy/)。
