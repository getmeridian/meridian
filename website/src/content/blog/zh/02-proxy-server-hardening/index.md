---
title: "代理服务器加固：多数教程忽略了哪些细节"
description: "Meridian 4 在全新服务器上会做哪些安全加固（SSH、UFW、仅监听回环的原生服务、nginx SNI 路由、默认 404 诱饵、证书与 BBR），以及每项设置背后的原因。"
date: 2026-03-03
updated: 2026-12-12
author: "Meridian Team"
category: security
tags:
  - security
  - hardening
  - ssh
  - firewall
  - nginx
  - tls
readingTime: 5
heroAlt: "多层同心安全护盾保护服务器核心"
---

大多数代理部署教程在客户端连上的那一刻就戛然而止。但一台“能连上”的服务器仍可能处处暴露破绽：因为云镜像自带覆盖配置而依然允许 SSH 密码登录、管理面板直接暴露在独立端口上、Docker 容器发布端口绕过了 UFW 防火墙，或者 443 端口上挂着一张自签名证书。本文逐项拆解 `meridian deploy` 在全新服务器上所做的改动，以及每一项细节为何重要。

## SSH：让加固配置真正生效

Meridian 会写入 `/etc/ssh/sshd_config.d/00-hardening.conf`：

```
PasswordAuthentication no
KbdInteractiveAuthentication no
ChallengeResponseAuthentication no
DebianBanner no
```

文件名至关重要。`sshd` 对每个配置项采用最先读取到的值，且按字母顺序加载 `sshd_config.d` 目录下的片段文件。许多云厂商镜像会自带配置片段（例如 `50-cloud-init.conf`）重新打开密码认证，因此 Meridian 还会注释掉其他所有片段文件中的对应选项。随后，它会先运行 `sshd -t` 检查语法，再用 `sshd -T` 核实*最终生效*的配置值，确认无误后才重启 `sshd`。如果一个文件写着 `no`，另一个文件却让实际配置变成了 `yes`，那就算不上真正加固。

`DebianBanner no` 会移除 SSH 版本号中的发行版后缀。`fail2ban` 的 `sshd` 监控规则配置为读取 systemd journal 后端，因为新版 Debian 和 Ubuntu 镜像往往默认没有 `/var/log/auth.log`，指向缺失日志文件的 jail 启动后会立刻退出。同时，系统也会开启无人值守安全更新。

## 防火墙：默认拒绝，按角色精确放行

UFW 默认拒绝所有入站流量。Meridian 只按服务器承担的角色开放必要端口：

| 规则 | 适用场景 |
|---|---|
| SSH 端口 | 始终开放：`sshd -T` 报告的全部监听端口，加上当前会话使用的端口 |
| TCP 443 | 出口服务器与控制服务器 |
| TCP 80 | 仅在需要签发证书的服务器上开放（用于 ACME HTTP-01 验证） |
| UDP 443 | 仅在开启 Hysteria2 时开放（默认开启） |
| 中继监听端口 | 中继服务器（`Realm`，默认为 443） |

Meridian 从不盲目假设 SSH 就在 22 端口。启用 UFW 之前，它会放行 `sshd` 实际监听的每一个端口以及当前 SSH 会话连入的端口，避免因为自定义 SSH 端口或 socket 激活的 `sshd` 把你自己锁在服务器外面。每条规则都附带中性注释（`fw-*`），日后移除某个角色时，只会精确删掉该角色添加的规则。

## 移除 Docker，从根源消除一整类防火墙漏洞

Docker 会为发布端口写入独立的 `iptables` 规则，且这些规则的执行顺序在 UFW 入站链之前。只要容器配置了 `3000:3000`，无论 `ufw status` 显示什么，该端口都直接暴露在整个公网上。

Meridian 4 在所有服务器角色上彻底弃用 Docker，从根源上消除了这类隐患：

- **`ctld`（控制服务）** 严格绑定在 `127.0.0.1:3000`，使用单个 WAL 模式的本地 SQLite 数据库。没有 PostgreSQL，没有 Valkey，也没有容器网桥。
- **`netagent`（Rust 节点 agent）** 开放**零个入站端口**。在每台出口上，`netagent` 通过 443 端口的 HTTPS 以 mTLS 长轮询方式主动外连 `ctld`，在触碰本地服务之前先校验 Ed25519 签名状态。
- **`netcore`（Xray）** 监听由哈希分配的内部端口，全部藏在 nginx 与 UFW 之后。
- **`netweb`（`telemt`，可选 Telegram WEB 代理）** 运行在收紧权限的 systemd 单元中（`NoNewPrivileges=yes`、`ProtectSystem=strict`、`0600` 配置文件），藏在本地回环的 nginx 之后，所有未认证路径一律落入本地回环的 nginx 默认 `404` 诱饵。

```mermaid
%% caption: 按角色开放的公网端口与 UFW 之后仅监听回环或仅主动外连的内部服务。
flowchart LR
    Internet((Public Internet)) --> UFW["UFW deny-by-default"]
    UFW -->|SSH| SSHD["sshd (key-only + fail2ban)"]
    UFW -->|TCP 443| Stream["nginx stream SNI router"]
    UFW -->|UDP 443| Hy2["netcore Hysteria2"]
    UFW -->|TCP 80| ACME["ACME HTTP-01 only"]
    subgraph Loopback["127.0.0.1 only (blocked by UFW)"]
        Stream --> Reality["netcore Reality / XHTTP / WSS"]
        Stream --> Http["nginx http :8443 (IP cert)"]
        Http --> Ctld["ctld + SQLite :3000"]
        Stream --> Tg["netweb (telemt) + stock 404 decoy"]
    end
    Agent["netagent (Rust)"] -.->|"outbound mTLS HTTPS :443<br>zero inbound ports"| Stream
    class UFW,Stream accent
    class Reality,Hy2,Ctld,Agent ok
    class ACME muted
```

## 单一公网端口、按 SNI 分流与默认 404 诱饵

nginx 独占公网 TCP 443 端口。它的 stream 模块读取 TLS Client Hello 中的 SNI，在不解密 Reality 流量的前提下直接转发原始 TCP 流：

```mermaid
%% caption: nginx stream 在 TCP 443 上分流 Reality、域名传输、Telegram WEB 代理以及裸 IP 面板流量。
flowchart LR
    C((Internet)) -->|TCP 443| S[nginx stream]
    S -->|"SNI = camouflage target"| R[Xray Reality]
    S -->|"SNI = your domain"| D["nginx http<br>XHTTP, WSS"]
    S -->|"SNI = Telegram host"| T["nginx http<br>netweb or 404 decoy"]
    S -->|"no SNI / server IP"| H["nginx http :8443<br>panel, pages, subscriptions"]
    class S accent
    class R,D,T,H ok
```

网页面板部署在 443 端口的一条随机秘密 HTTPS 路径上，既没有可供扫描的独立管理端口，也无需维护 SSH 隧道。分发给用户的连接页面与订阅 URL 使用另一条独立路径，绝不会暴露面板地址。此外，服务器上不保存任何 SSH 密钥。

其他所有请求都会收到极其普通的响应：根路径和未知路径返回 nginx 默认 `404`，开启 `server_tokens off`，代理和诱饵虚拟主机关闭访问日志（`access_log off`），仅启用 TLS 1.2 和 1.3。Meridian 从不使用 nginx 的 `return 444` 直接无响应掐断 TCP 连接，因为这种静默断连本身就是反常特征。

## 两种 TLS 证书机制

Reality 并不使用你自己的证书。没有客户端密钥的探测器会被直接转发至真实的伪装网站，并获得该网站由权威 CA 签发的真实证书。因此，选对伪装目标远比微调加密套件重要。首次部署未指定 `--sni` 时，Meridian 会扫描服务器所在子网，寻找 DNS 指向该网段、支持 TLS 1.3 和 HTTP/2 的真实网站；若无合适目标，则回退至 `www.google.com`、`dl.google.com` 和 `www.cloudflare.com`，保留第一条跑通真实流量的目标。请避开 `apple.com` 与 `icloud.com`（网络归属不匹配），也不要使用 `www.microsoft.com`（证书链超过 Reality 的 8192 字节上限）。

凡是由 nginx 自行终止 TLS 的服务（网页面板、连接页面、订阅、XHTTP 以及 Telegram WEB 代理），全部使用由 `acme.sh` 管理的真实 Let's Encrypt 证书。没有域名时，Meridian 会为服务器裸 IP 申请短期 Let's Encrypt 证书并自动续期。nginx 仅在完成 ACME 验证前的极短时间内使用临时自签名证书；如果 Let's Encrypt 无法签发受信任证书，部署会直接失败，绝不把自签名证书留在公网上。

## BBR 拥塞控制

Meridian 会配置 `net.core.default_qdisc=fq` 与 `net.ipv4.tcp_congestion_control=bbr`，并将两项写入 `/etc/sysctl.conf` 持久化。Linux 默认的 CUBIC 算法把丢包等同于网络拥塞，一旦丢包就会大幅下调发送速率。BBR 则基于瓶颈带宽与往返时延建立模型，在跨国长链路的随机丢包下吞吐下降要小得多。这虽然属于传输性能调优而非安全控制，但理应作为服务器基线的一部分。

## 从外部检验服务器

如果服务器还与其他服务共用，`--no-harden` 可以跳过 SSH 加固、`fail2ban` 和 UFW 配置。通过 `meridian node add` 新加入集群的服务器则始终默认加固。

想以公网扫描器或审查探测器的视角检查服务器，可以运行：

```bash
meridian probe 198.51.100.10
```

它会检测公网与内部端口暴露情况、TLS 和 HTTP 响应行为、常见面板与代理路径、旧版 TLS 支持以及 SNI 一致性。`meridian plan` 会重新观测 Meridian 管理的防火墙规则、nginx 配置、systemd 单元和二进制文件，任何手工改动漂移都会在下一次 `meridian apply` 时以修复项的形式呈现出来。

关于安全默认项与下载校验的完整说明，请参阅[安全](/zh/security/)。关于如何挑选伪装目标，请参阅[部署指南](/zh/deploy/)。
