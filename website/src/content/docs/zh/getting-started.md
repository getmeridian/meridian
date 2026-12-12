---
title: 在 VPS 上搭建自己的 VPN
description: 跟随 Meridian 向导在 Debian 或 Ubuntu 上搭建 VPN，无需 Docker 或域名。验证连接后，为每个人生成专属链接。
sidebar:
  label: 快速开始
---

Meridian 4 会在全新安装 Debian 或 Ubuntu 的 VPS 上安装 Xray 和网页面板。无需 Docker 或域名。向导会用实际流量验证连接，然后为每个人生成专属链接和二维码。

有人给你发了链接？这些你都不需要：请看[连接指南](/zh/connecting/)。

## 前置要求

你需要：
- 一台全新安装 Debian 或 Ubuntu 的 **VPS**，可通过 SSH 以 `root` 或免密 `sudo` 用户身份登录。如果[只有密码](/zh/deploy/#仅密码登录的服务器)，向导可以创建并安装 SSH 密钥。
- 你自己电脑上的**终端**（macOS、Linux 或 [Windows 上的 WSL](/zh/wsl/)）

## 安装 CLI

```
curl -sSf https://getmeridian.org/install.sh | bash
```

该脚本会通过 [uv](https://docs.astral.sh/uv/)（或以 pipx 作为备选）安装 `meridian` 命令。其他安装方式见[安装](/zh/installation/)。

请在自己的电脑上运行 Meridian，而不是在 VPS 上运行：它会通过 SSH 连接服务器，把凭据保存在你的设备上，并让 `meridian test` 能从外部测试服务器。

> 从 Meridian 3.x 升级？Meridian 4 不是就地升级。请先阅读[从 3.x 升级](/zh/installation/#从-3x-升级)。

## 设置服务器

```
meridian setup
```

交互式向导会询问服务器地址、伪装网站（它会推荐从服务器所在网络能访问到的网站）、可选的域名，以及要连接的人的名字。在做任何更改之前，它会先显示一份审核摘要。进度会被保存：如果中途中断，再次运行 `meridian setup` 即可继续。如果你已经以 `root` 身份登录在 VPS 本机上，地址填写 `local` 即可跳过 SSH。

只有一台服务器且不想回答问题时，`meridian deploy` 一行命令即可完成同样的工作：

```
meridian deploy 198.51.100.10
```

不指定 IP 直接运行 `meridian deploy` 时，命令会提示输入；`meridian deploy local` 直接在 VPS 本机上运行。

## 设置过程会做什么

1. **加固服务器** — 仅允许 SSH 密钥登录、启用 fail2ban、配置只开放必要端口的 UFW 防火墙，并启用 BBR 拥塞控制
2. **安装控制服务与网页面板** — Meridian 的控制服务（保存你的用户、提供他们的订阅并承载网页面板）以及运行 Xray 的节点 agent。无需 Docker 或第三方面板
3. **选择伪装目标** — 先在服务器自身所在网络中寻找合适的 TLS 1.3 网站，找不到时回退到 `www.google.com`、`dl.google.com` 和 `www.cloudflare.com`。`setup` 让你从中选择或填写自己的网站；`deploy` 会自动选择一个（也可用 `--sni` 手动指定）
4. **配置连接方式** — 在 nginx 后的 TCP 443 端口上配置 VLESS+Reality 和 XHTTP（使用为服务器 IP 签发的 Let's Encrypt 证书），并在 UDP 443 上配置 Hysteria2
5. **验证真实流量** — 在交付链接之前，Meridian 会通过交付的订阅发送真实流量；若流量不通，`deploy` 会自动尝试下一个伪装目标
6. **发布连接页面** — 为每个人生成专属连接页面，并准备好你的网页面板
7. **显示一次恢复密钥** — 请离线保存；有了它，丢失的控制服务器可以重建（见[备份](/zh/deploy/#备份)）

两条命令都带有检查点。如果中途中断，重新运行同一条命令即可从中断处继续。

## 连接

完成后会输出：

- **连接页面链接**（带二维码）— 发给需要连接的人即可。页面上有应用下载链接、二维码和一键导入按钮。
- **订阅 URL** — 可直接粘贴到任何 Xray/V2Ray 应用中。应用会自动刷新订阅，因此后续添加的服务器和中继会自动出现。

推荐应用：

| 应用 | 平台 |
|-----|-----|
| [Happ](https://happ.su/) | iOS、Android、Windows、macOS、Linux |
| [FlClashX](https://github.com/pluralplay/FlClashX/releases/latest) | Android、Windows、macOS、Linux |
| [Clash Mi](https://clashmi.app/download) | iOS、Android、Windows、macOS、Linux |
| [Throne](https://github.com/throneproj/Throne/releases/latest) | Windows、macOS、Linux |

连接页面会优先列出这些应用，并为每个平台提供更多应用的链接。

随时从你的电脑测试服务器：

```
meridian test 198.51.100.10
```

## 管理用户：网页面板或 CLI

在浏览器中打开内置网页面板（管理控制台）：

```
meridian panel
```

首次运行时，命令会打印面板地址和一次性设置链接，打开后即可设置密码。在网页面板中，你可以添加用户、分享他们的连接页面和二维码、设置到期时间、流量限额与设备上限、记录私有备注与标签、发布全员通知，以及查看服务器健康状况和每月流量额度。

也可以在终端中管理用户：

```
meridian client add alice
```

每个人都会获得独立的密钥、连接页面和订阅 URL。`meridian client list` 列出所有客户端，`meridian client disable alice` 可立即暂停某人的访问权限。详见[客户端管理](/zh/client-management/)。

## 文件与服务位置

| 内容 | 位置 |
|------|------|
| 拓扑、控制服务访问凭据和密钥 | 你电脑上的 `~/.config/meridian/cluster.yml` |
| 已保存的 SSH 服务器 | 你电脑上的 `~/.config/meridian/servers.json` |
| 控制服务的加密快照 | 你电脑上的 `~/.config/meridian/snapshots/` |
| 用户、限额、流量和网页面板 | VPS 上的控制服务 |
| VPN 服务 | VPS 上的 Xray、nginx 和节点 agent |

客户端管理命令直接调用 `cluster.yml` 中记录的控制服务 API，不需要 SSH。`meridian panel` 可以在网页面板中打开同样的用户和设置。请备份 `~/.config/meridian/`——Meridian 依靠它管理你的服务器。

## 多台服务器

同一个向导 `meridian setup` 也能搭建包含多个出口、境内中继服务器或路由网关的集群：在第一步添加更多服务器，然后指定每台服务器的角色。应用之前，它会先显示审核摘要。

你也可以用 `meridian node add` 和 `meridian relay add` 逐步扩展集群。每次变更都会经过同一套已审核拓扑：`meridian plan` 显示将要发生的变更，`meridian apply` 执行变更。

## 分开管理多组服务器

如果要把服务器分开管理（例如一组给家人、一组用于工作），就为每组建立一个上下文。第一次向新上下文部署时会自动创建它；`context use` 把它设为当前上下文，`--context` 让单条命令作用于另一组：

```
meridian deploy 203.0.113.5 --context work
meridian context list
meridian context use work
meridian --context default client list
```

你的第一组服务器就是 `default` 上下文，仍保存在 `~/.config/meridian/`；其他每个上下文都在 `~/.config/meridian/contexts/NAME/` 中保存自己的 `cluster.yml` 和已保存服务器。Meridian 的 SSH 密钥是共用的，同一台服务器同一时间只属于一组。`MERIDIAN_CONTEXT=NAME` 为当前 shell 选择上下文；`MERIDIAN_HOME` 固定使用单独一组并关闭上下文功能。详见 [meridian context](/zh/cli-reference/#meridian-context)。

## 后续步骤

- [部署指南](/zh/deploy/) — 所有部署选项、伪装目标、重新部署
- [域名模式](/zh/domain-mode/) — 使用你自己的域名添加 Cloudflare CDN 备用线路
- [Telegram WEB 代理](/zh/telegram-proxy/) — 无需 VPN 应用直接连接官方 Telegram
- [中继节点](/zh/relay/) — 为用户提供境内入口
- [封锁如何工作](/zh/how-blocking-works/) — DPI、主动探测原理以及 Meridian 的应对机制
- [IP 被封锁？](/zh/recovery/) — 服务器 IP 被封锁时的应对方法
- [故障排除](/zh/troubleshooting/) — 常见问题与排查方法
