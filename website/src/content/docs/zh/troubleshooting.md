---
title: 故障排除
description: 选择合适的诊断命令，快速排查部署、网络连通性与封锁问题。
---

## 使用哪种工具

```mermaid
%% caption: 按当前阶段选择诊断命令：SSH 服务器巡检、客户端连通性测试、审查视角探测或完整调试包。
flowchart LR
    Need(["What do you<br>need to check?"]) -->|"before install<br>(via SSH)"| Pre["meridian check IP<br>OS, disk, port 443, SNI, DNS"]
    Need -->|"fleet health<br>(via SSH)"| Health["meridian check<br>services, agents, relays, certs"]
    Need -->|"cannot connect<br>(no SSH)"| Test["meridian test IP<br>TCP, TLS, subscription, traffic"]
    Need -->|"censor exposure<br>(no SSH)"| Probe["meridian test IP --probe<br>IP vs SNI block, ports, decoys"]
    Need -->|"collect logs<br>(via SSH)"| Doc["meridian doctor IP<br>full bundle (+ --ai prompt)"]
    class Need accent
    class Pre muted
    class Health ok
    class Test ok
    class Probe warn
    class Doc danger
```

为 `meridian check` 或 `meridian doctor` 加上 `--ai` 可把现成的 AI 诊断提示词复制到剪贴板。

## 完全无法连接

### 端口 443 无法连接

**常见原因：** 云厂商防火墙/安全组拦截入站 443、运营商封锁服务器 IP、服务器或 VPN 服务未运行、或 UFW 拦截了 443。

**修复步骤：**
1. 在云厂商控制台放行入站 `443/TCP`（以及 Hysteria2 所需的 `443/UDP`）。
2. 换一个网络（手机流量或另一路 Wi-Fi）测试，排除本地运营商封锁。
3. SSH 登录检查服务与监听：`systemctl status ctld netagent netcore nginx` 与 `ss -tlnp sport = :443`。
4. 检查 UFW：`ufw status` 应包含 `443/tcp ALLOW`。

### TLS 握手失败

**常见原因：** Xray（`netcore`）未运行、443 端口被其他进程占用、或服务器无法访问 Reality 伪装目标。

**修复步骤：**
1. 查看 Xray 与 agent 日志：`meridian logs IP -c node -n 20`。
2. 确认 443 归属 nginx：`ss -tlnp sport = :443`。
3. 从服务器测试伪装目标：`meridian check IP --sni HOST`。

### 域名无法连接

**常见原因：** DNS A 记录未指向服务器 IP、nginx 未成功签发 TLS 证书、或 nginx SNI 路由配置异常。

**修复步骤：**
1. 检查 DNS：`dig +short yourdomain.com @8.8.8.8`。
2. 检查 nginx：`systemctl status nginx` 与 `nginx -t`。
3. 检查 Meridian 配置文件（`meridian-v4-*`）：`ls /etc/nginx/stream.d/ /etc/nginx/sites-enabled/`。
4. 排查 [Telegram WEB 代理](/zh/telegram-proxy/)时，确认其专用子域名保持**仅 DNS**（Cloudflare 灰色云朵，未开启代理）。

## 连接几秒后断开

通常由链路 MTU 异常或运营商重置/限速长连接 TLS 导致（参见[封锁如何工作](/zh/how-blocking-works/)）。可换网络测试、切换到 XHTTP 或 WSS（域名模式），或改走境内中继。

## 部署失败

### "No traffic passes through it"（没有流量通过它）

服务器已完成部署，但真实流量未能通过你指定的 `--sni` 伪装目标。用 `meridian scan IP` 扫描同网段可用目标，然后换新的 `--sni` 重跑部署。未传 `--sni` 时，Meridian 会依次尝试 `www.google.com`、`dl.google.com` 和 `www.cloudflare.com`。

### "The server cannot reach any Reality camouflage target"（服务器无法访问任何 Reality 伪装目标）

服务器出站 HTTPS 受限。请检查云厂商出站防火墙，或用 `--sni` 指定一个可达目标。

### 部署中断或失败

部署和 `apply` 均有检查点。修复报错原因后重跑原命令即可，已完成步骤会自动跳过。

### 端口 443 冲突

其他服务（如 Apache 或已有 nginx）占用了 443 端口。停掉冲突服务或换一台干净 VPS。`meridian check IP` 会指出占用进程。

### 从 Remnawave 迁移中止

`meridian migrate` 每步都会保存进度：修复原因后重跑即可继续（已完成迁移不会重复改动）。修改前会在控制服务器的 `/var/backups/meridian-migration/` 和本机 `~/.config/meridian/backups/` 备份面板数据库。若应用后链接校验失败，Remnawave 会停留在已停止状态并由命令提示；请附上 `meridian doctor` 输出提交 [GitHub issue](https://github.com/getmeridian/meridian/issues)。

### SSH 连接错误

先手动测试 `ssh root@SERVER_IP`（非 root 用户传 `--user`）。对于仅密码登录的服务器，在交互终端不加 `--yes` 运行 `meridian deploy` 以自动写入密钥（参见[仅密码登录的服务器](/zh/deploy/#仅密码登录的服务器)），或先执行一次 `ssh-copy-id root@SERVER_IP`。

### 节点 agent 离线或未应用配置

运行 `meridian logs IP -c node -n 50` 查看 `netagent` 和 Xray（`netcore`）日志。常见原因包括本机端口冲突（Xray 直接绑定拓扑中的端口）或出口到控制服务器的出站 TCP 443 被拦截。

先执行 `meridian check IP` 修复提示项，再运行 `meridian apply`（可重新注册丢失身份的 agent 并升级旧版本）。在 `meridian fleet status` 或面板**服务器**页面查看实时状态。

### 磁盘空间不足

至少需要 2 GB 可用空间。可执行 `journalctl --vacuum-time=1d`、`apt-get clean` 并检查 `/var/log/`。

### DNS 解析失败（域名模式）

签发证书时，域名 A 记录必须直指服务器 IP（部署阶段 Cloudflare 保持灰色云朵）。更新记录后等待 5 至 15 分钟生效，用 `meridian check IP --domain DOMAIN` 验证，再重跑部署。

## 之前正常，现在无法连接

最常见原因是服务器 IP 或伪装 SNI 被封锁。运行 `meridian test IP` 和 `meridian test IP --probe`，区分网络封锁与 TLS、订阅或隧道故障（参见[封锁如何工作](/zh/how-blocking-works/)和[IP 封锁恢复](/zh/recovery/)）。

其他常见原因与修复：

| 现象 | 修复方式 |
|------|----------|
| 服务器重启后服务未启动 | 运行 `meridian plan` 和 `meridian apply`（或手动 `systemctl restart ctld netagent nginx`） |
| 控制服务停止或损坏（`meridian apply` 无响应） | 运行 `meridian check --repair` 原版本重装并重启，数据保留（[`meridian check`](/zh/cli-reference/#meridian-check)） |
| 磁盘已满 | 运行 `df -h /` 排查并用 `journalctl --vacuum-time=1d` 清理日志 |
| 控制服务器永久丢失 | 用 `meridian restore` 从快照重建（[控制服务器丢失](/zh/recovery/#控制服务器丢失)） |
| 已连接且 IP 可访问，但域名打不开 | 出口无法访问其加密 DNS；查看 `meridian check` 中的 **Encrypted DNS** 并在云防火墙放行到这些地址的出站 TCP 443 |

## 速度慢

1. 选择地理距离更近的 VPS（面向欧洲和中东可选芬兰、荷兰、瑞典）。
2. 用 `htop` 或 `uptime` 检查服务器负载。
3. 在域名模式下尝试 XHTTP 或 WSS——部分运营商经由 Cloudflare 的线路更稳定。
4. 确认 BBR 已启用：`sysctl net.ipv4.tcp_congestion_control`。

**切勿**在同一台服务器上运行 OpenVPN 或 WireGuard，它们的流量特征容易标记该 IP（参见[封锁如何工作](/zh/how-blocking-works/)）。

## AI 辅助诊断

复制一段自带完整上下文的诊断提示词给任意 AI 助手：

```bash
meridian doctor --ai
```

或采集完整诊断报告用于提交 [GitHub issue](https://github.com/getmeridian/meridian/issues)：

```bash
meridian doctor
```

## 中继无法工作

中继专属问题（端口冲突、云防火墙、出口不可达及 `netfwd-*` 日志）见[中继节点：故障排查](/zh/relay/#故障排查)。

## 解读预检输出

| 检查项 | 测试内容 | 失败时处理 |
|--------|----------|------------|
| Camouflage target | 服务器能否访问伪装站点 | 出站受限，用 `--sni` 换一个站点 |
| Camouflage target DNS | 服务器 DNS 能否解析伪装站点 | 修复服务器 DNS 或更换 `--sni` |
| Port 443 | 443 是否空闲或由 Meridian 占用 | 停掉冲突进程或换干净 VPS |
| Port 443 from outside | 外网能否访问 443 | 在云防火墙放行入站 `443/TCP` |
| Domain DNS | 域名是否解析到服务器 IP | 更新 DNS A 记录 |
| Server OS | 是否为带 `apt` 的 Ubuntu/Debian | 重装为 Ubuntu 或 Debian（不支持 CentOS、Fedora、Alpine） |
| Disk space | 可用空间是否满 2 GB | 清理磁盘空间 |
| Clock sync | 本机与服务器时钟偏差是否小于 1 分钟 | 两端开启 NTP 与自动同步时间 |

## 解读 doctor 输出

| 部分 | 关注要点 |
|------|----------|
| Local Machine | 本机系统兼容性 |
| Server | 系统版本、运行时间（是否刚重启）、磁盘与内存占用 |
| Services | `ctld`（控制服务）、`netagent`（agent）与 `netcore`（Xray）是否处于 active |
| Exit node Logs | agent 与 Xray 启动错误、“failed to start”、证书错误 |
| Listening Ports | 443 应归属 nginx（缺失说明 nginx 未运行） |
| Firewall (UFW) | `443/tcp` 应为 `ALLOW` |
| Camouflage Target | 应显示 `CONNECTED` 及有效证书链 |
| Domain DNS | 应解析为服务器 IP |

## 解读 test 输出

| 检查项 | 通过 | 失败或跳过 |
|--------|------|------------|
| TCP reachability | 所有公网 TCP 监听端口均可连接 | 防火墙、运营商封锁、宕机或拓扑不符 |
| TLS/SNI camouflage | 目标呈现预期伪装身份 | TLS 路由、证书、DNS 或 SNI 不匹配 |
| Domain root | 返回加固后的 `403`/`404` 响应 | DNS/nginx 错误或意外公开内容 |
| Subscription | 控制服务为活跃客户端返回有效 Xray JSON | 无可用客户端或控制服务不可达 |
| Automatic fallback | 下发策略成功承载真实流量 | 均衡器、路由、凭证或节点故障 |
| Protocol checks | 每个目标出站均承载真实流量 | 协议监听、防火墙或下发配置失败 |

完整测试会轮换多个独立公网 IP 观测点并同时直接探测：如果 VPN 与直连都无法获取 IP，结果会判为结论不确定，而不是误报协议失败。仅在自建已知观测点时设置 `MERIDIAN_CONNECT_TEST_URL`。

首次完整测试可能耗时最多 120 秒，用于从 GitHub 下载并校验固定版本的 Xray 二进制。此后 `--timeout`（默认 `5`，范围 `1`–`30`）控制单项网络超时。退出码：`0` 通过、`4` 检出异常、`3` 结论不确定（必要证据被跳过）。基础模式无法验证纯 UDP 的 Hysteria2 流量。

如果所有检查均通过但客户端仍连不上，请重新扫描二维码、确认设备开启自动日期与时间，或换用另一款推荐应用（Happ、FlClashX、Clash Mi，或桌面端 Throne）。
