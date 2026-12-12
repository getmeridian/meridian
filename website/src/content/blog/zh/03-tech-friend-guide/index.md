---
title: "懂技术亲友的实操指南：一台代理服务器服务全家人"
description: "如何部署一台 Meridian 4 服务器，为每位家人提供一键连接页面或仅限 Telegram 的代理，从容应对求助电话，并在 IP 被封后快速恢复。"
date: 2026-03-10
updated: 2026-12-12
author: "Meridian Team"
category: guide
tags:
  - guide
  - family
  - sharing
  - client-management
  - self-hosted
readingTime: 5
heroAlt: "一台中心服务器连接全家人的手机、平板与笔记本电脑"
---

家里有人需要稳定可用的网络，而全家最懂电脑的人正好是你。这篇指南涵盖从头到尾的完整流程：租一台小规格服务器、给每个人发专属链接、按需加上只连 Telegram 的快捷入口，再备好一份他们打电话求助时的排查手册。

## 为什么要自建服务器

商业 VPN 把所有用户的流量都集中在成千上万陌生人共用的 IP 段上。这些网段尽人皆知，往往最先遭到封锁。自己租的服务器拥有无人共享的独立地址，运行 VLESS+Reality，在线路上看起来就像普通用户通过 HTTPS 访问一家真实网站。只需要一台 1 GB 内存的入门级 VPS，谁能连接完全由你决定。

## 准备工作

- 一台全新的 Debian 或 Ubuntu VPS（1 GB 内存、1 核 vCPU 绰绰有余，可用磁盘至少 2 GB），可通过 SSH 以 `root` 或免密 `sudo` 用户登录。如果主机商只给了 root 密码，Meridian 的交互式向导会自动生成 SSH 密钥并一次性安装到服务器，且不会保存密码。
- 你自己电脑上的终端：macOS、Linux，或配合 [WSL 2](/zh/wsl/) 的 Windows Terminal。

请在自己的电脑上运行 Meridian，不要装在 VPS 里。它会把集群拓扑和加密备份保存在本地，也能从外部真实测试服务器连通性。

## 用向导或一行命令完成部署

```bash
curl -sSf https://getmeridian.org/install.sh | sh
meridian
```

直接输入 `meridian`（或 `meridian setup`）即可启动交互式向导，一步步带你配置服务器登录、页面显示名称、可选域名或 Telegram 代理，以及第一位用户。如果更喜欢一条非交互式命令：

```bash
meridian deploy 198.51.100.10 --display-name "Family VPN" --client-name mom
```

`--display-name` 会显示在每个连接页面上，让家人一眼认出这是你发来的链接。`--client-name` 用来指定第一位用户的名字。

部署过程会自动加固 SSH、配置 UFW 与 `fail2ban`，安装 Meridian 原生控制服务（`ctld` + SQLite）、Rust 节点 agent（`netagent`）、Xray 与 nginx，并扫描服务器所在子网挑选可信的 Reality 伪装网站。整个过程不安装 Docker。客户端将同时获得 TCP 443 上的 VLESS+Reality 与 XHTTP，以及 UDP 443 上的 Hysteria2 备用线路。在打印“Done”之前，Meridian 会通过实际交付的订阅发送真实流量完成验证。如果中途断网或中断，重新运行同一条命令即可从上一个检查点继续。

## 一人一链

```bash
meridian client add dad alice bob
```

务必为每个人创建独立账号，不要把同一条链接发给所有人。万一有人丢了手机或误把链接转给了外人，你可以单独停用或重发那一个人的链接，不影响家里其他人。每人都会拿到专属连接页面地址、本地生成的二维码以及订阅链接。想再次查看某人的链接，运行 `meridian client show alice` 即可。

你也可以直接在内置网页面板（`meridian panel`）中添加或修改用户。CLI 与网页面板都直接写入 `ctld`，因此在浏览器里新建的用户会立刻拥有同样的连接页面和订阅链接。

## 家人看到的界面

通过任意聊天软件把连接页面链接发给他们。页面会按设备语言自动显示（支持英语、俄语、波斯语和中文），并且：

- 自动识别手机或电脑系统并推荐合适的应用（首选 Happ，同时提供 FlClashX、Clash Mi 和 Throne）。
- 在手机端支持一键导入订阅；在电脑端展示二维码，方便手机扫码导入。
- 内置**无法连接？**区域，提供一键式**检查我的连接**自检功能。

在应用里，每条线路都清晰标明了国家与协议（例如 `DE / Reality / Chrome`）。应用会自动刷新订阅，日后你新增出口服务器时，不需要重新发链接。

把每条链接都当成家门钥匙看待：拿到链接的人就能连接。一旦链接泄露，运行 `meridian client reissue alice`，即可立刻作废旧链接并签发新链接与新页面，同时保留她原有的账号和配置。

## 可选项：不装 VPN 应用直连 Telegram

如果某位长辈只需要正常收发 Telegram，不想整天开关 VPN 应用，可以在出口上为 Meridian 4 启用原生 Telegram WEB 代理，只需绑定一个专用的仅 DNS 子域名（或使用 `--auto` 快速测试）：

```bash
meridian node telegram-proxy exit-1 tg.example.com
```

开启后，每位用户的连接页面会自动出现**仅连接 Telegram（无需 VPN 应用）**卡片，附带一键打开官方 iOS、Android 和桌面端 Telegram 的 `tg://webproxy` 按钮和二维码。当你停用或删除某位用户时，其专属 Telegram 代理密钥也会立即失效。域名选择与移动端注意事项（例如语音通话不走 WEB 代理）详见 [Telegram WEB 代理](/zh/telegram-proxy/)。

## 接到求助电话怎么办

“突然连不上了”是你最常接到的电话。按以下四步依次排查即可：

1. 让他们打开自己的连接页面，点击**检查我的连接**并把结果发给你。自检会检查设备时钟、拉取 96 KB 探测数据以识别类似 TSPU 的 14 至 24 KB 限速卡死，并测试订阅地址是否可达。复制出来的诊断报告不含任何链接或密钥，可以放心发在任何聊天群里。
2. 让他们在应用内手动刷新订阅，并确认手机开启了“自动设置日期与时间”。系统时间偏差超过一分钟，就会让 TLS 和 Reality 握手悄无声息地失败。
3. 在你自己的电脑上运行 `meridian test 198.51.100.10`。它会通过真实订阅发送流量，直接指出故障出在网络层、TLS、订阅服务还是代理本身。
4. 运行 `meridian check` 通过 SSH 检查服务器健康状态。如果确实存在异常且需要一份脱敏报告，运行 `meridian doctor` 生成隐藏敏感信息的诊断包（加 `--ai` 可格式化为便于粘贴给助手排查的文本）。

如果 `meridian test` 在你本地网络失败，换一个网络却正常，那大概率是服务器 IP 在当地被封锁了。

![按顺序执行的四个排障步骤：对方点击“检查我的连接”并发送不含链接的 96 KB 自检报告；对方刷新订阅并校准系统时钟；你在本机运行 meridian test；你运行 meridian check 与 meridian doctor。](./when-it-breaks.webp)

## 日常访问管理

```bash
meridian client list            # 查看所有用户、状态、流量与最后活跃时间
meridian client reissue bob     # 链接泄露时重新签发，旧链接立即失效
meridian client disable bob     # 暂时停用，保留原链接以便日后恢复
meridian client enable bob
meridian client remove bob      # 永久删除该用户的链接与页面
```

习惯图形界面时随时运行 `meridian panel`。网页面板默认打开**简洁视图**（概览、用户、服务器、设置），登录支持 TOTP 动态口令或 WebAuthn 通行密钥。你可以直接在面板或 CLI 中配置流量限额、按月滚动重置、到期时间，以及带撤销凭据的批量操作。

## 服务器 IP 被封锁怎么办

换一家不同的主机商和网络，租一台新的 VPS。然后你可以选择将其添加为第二台出口：

```bash
meridian node add 198.51.100.20 --name replacement
```

或者直接替换被封的出口，同时保留原有的 Reality 密钥和中继绑定（用 `meridian node list` 查看出口 ID）：

```bash
meridian node replace EXIT_ID 198.51.100.20
```

所有人的账号和连接页面链接都保持不变。应用会在下次刷新订阅时自动拉取新服务器。如果旧机器费用便宜，可以先保留几天，因为临时封锁有时会自动解除。

有两项升级能让日后面对封锁轻松得多：

- **域名模式（`--domain`）** 将 XHTTP 和 WSS 放在 Cloudflare CDN 之后，即使 VPS 的 IP 被封，客户端依然可以连通。
- **境内中继（`meridian relay add`）** 在可达的境内地址上部署轻量的静态 Realm TCP 转发器，挡在境外出口前面。

最后，妥善保管加密备份。每次通过 CLI 修改配置后，Meridian 都会自动拉取一份经 `age` 加密的快照；在网页面板中做了改动后，可运行 `meridian backup pull` 同步备份。请把离线恢复密钥（`meridian backup recovery-key`）打印或存入密码管理器，这样即使控制服务器丢失，也能用 `meridian restore --to NEW_IP` 在新服务器上完整重建，而不影响家人的链接。

下一步：阅读[快速开始](/zh/getting-started/)走完完整流程，并提前看一遍[IP 封锁恢复](/zh/recovery/)以备不时之需。
