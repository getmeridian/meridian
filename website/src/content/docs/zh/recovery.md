---
title: IP 封锁恢复
description: 诊断服务器封锁，并通过 CDN 备用线路、中继、替换出口或快照恢复服务。
---

## 诊断

在自己的电脑上运行（无需 SSH）：

```bash
meridian test 198.51.100.10
```

如果 TCP 443 端口在你的网络失败，但在其他网络或 VPN 下正常，多半是服务器 IP 被封锁。所有网络都失败通常意味着云厂商防火墙拦截或服务器宕机。

当出口没有任何路径响应时，`meridian test` 会在末尾给出可直接执行的 `node replace` 命令（`--json` 输出中位于 `data.recovery`）。

要区分是服务器 IP 被封还是伪装 SNI 被封，请在受限网络内运行 [`meridian test 198.51.100.10 --probe`](/zh/cli-reference/#审查者的视角meridian-test---probe)（参见[封锁如何工作](/zh/how-blocking-works/)）。没有安装 CLI 的用户可以打开自己的连接页面：若页面还能加载，说明控制服务器在该网络仍可达。

```mermaid
%% caption: 先用 meridian test 和 --probe 区分本地封锁与服务器故障，再选择对应的恢复命令。
flowchart TD
    Start(["Connection stopped"]) --> Test["meridian test IP<br>and meridian test IP --probe"]
    Test -->|"fails everywhere"| Infra["Check cloud firewall<br>and server status"]
    Test -->|"only SNI blocked"| SNI["Change SNI in place<br>node sni / relay sni"]
    Test -->|"IP blocked locally"| Relief["Immediate relief:<br>Cloudflare XHTTP/WSS<br>or domestic relay"]
    Relief -->|"control server reachable"| Move["Add or move exit:<br>node add / node replace"]
    Relief -->|"control server lost"| Restore["Rebuild from snapshot:<br>meridian restore --to NEW_IP"]
    class Start danger
    class Test accent
    class Infra muted
    class SNI ok
    class Relief warn
    class Move ok
    class Restore warn
```

## 立即缓解

- **带 Cloudflare 的域名模式**：当 `--domain` 记录开启代理时，XHTTP 和 WSS 走 Cloudflare 而非被封 IP。Xray JSON、Mihomo 和 sing-box 订阅会自动切换；其他应用可手动选择 XHTTP 或 WSS。
- **境内中继**：只要中继本身仍能连上出口，经由中继连接的客户端不受影响。
- **手动分享中继单条链接**：如果朋友打不开连接页面而你能打开网页面板，可在**成员**中打开其账户，复制经由中继的单条连接或展示二维码私下发送。该单条链接不会自动更新，页面恢复后切回订阅即可。

## 恢复方案

### 添加替代出口

只要控制服务器仍可达，这是最快的恢复方式：

```bash
# 1. 准备一台带干净 IP 的新 VPS
# 2. 将其加入集群
meridian node add 198.51.100.20 --name replacement
```

用户账户保持不变，应用在下次订阅刷新（或手动刷新）时即可获得新出口。

### 或将被封锁的出口迁移到新服务器

`node replace` 会将出口迁到新服务器，保留其 ID、密钥、协议路径与中继绑定，然后清理旧服务器：

```bash
meridian node replace exit-1 198.51.100.20
```

客户端在下次刷新订阅时切换到新地址。控制服务器不能用 `node replace` 迁移，因为其地址写在每条订阅 URL 中。

即使旧服务器在你的网络也无法 SSH 访问，`node replace` 仍会先部署新服务器让用户恢复，仅旧机清理一步失败。之后可在能访问旧机的网络运行 `meridian apply` 完成清理，或让 Meridian 忘掉旧机：

```bash
meridian apply --forget-unreachable
```

也可以直接把 `--forget-unreachable` 传给 `node replace`。请注意：在云厂商控制台删除或重装旧 VPS 之前，旧机残留服务仍会继续服务原有用户（包括之后被删除的用户）。

若被替换的出口还启用了自有子域名或 DDNS 的 [Telegram WEB 代理](/zh/telegram-proxy/)，请将其 `A` 记录更新到新 IP，原有 Telegram 链接即可继续工作；快速测试的 `sslip.io` 域名会随 IP 变化。

### 添加域名用于 CDN 回退

如果旧出口未绑定域名，可为新出口添加：

```bash
meridian node add 198.51.100.20 --domain vpn.example.com
```

Cloudflare 步骤见[域名模式](/zh/domain-mode/)。

### 添加中继

在出口前部署境内中继，让用户在境外 IP 受阻时仍有可用入口：

```bash
meridian relay add 203.0.113.10 --exit 198.51.100.20
```

如需将已有中继改指向其他出口，先用 `meridian relay remove` 移除，再带新的 `--exit` 重新添加。

### 控制服务器丢失

若控制服务器被删除、扣押或永久封锁，可用加密快照在新服务器上重建：

```bash
meridian restore --to 198.51.100.30
```

通过 CLI 做出的更改会在运行命令的电脑保存加密快照，而之后在面板中的修改可能更新。可在面板**概览**查看管理设备上次确认保存的时间以及之后发生的更改次数。请在另一台管理电脑上运行 `meridian backup pull`，或在面板下载加密备份；将备份文件保存在 VPS 之外，并与恢复密钥分开存放。浏览器下载不会更新确认保存记录。

`restore` 会先展示审阅计划，再从快照在新服务器部署控制服务并应用集群：所有出口的 agent 会向新控制服务器注册，用户账户、配额与流量记录全部保留。当本地集群文件不旧于快照内副本时使用本地文件，否则使用快照副本。在没有本地集群文件的机器上，即便在审阅阶段中止，Meridian 也会保留从快照读出的文件。

在接触新服务器之前，以下两种快照不匹配会被无条件拒绝（`--force` 也不跳过）：

- **其他集群的快照**：改选本集群快照，或使用 `--context NAME` 将另一集群恢复到新上下文。
- **访问配置不匹配**：选择匹配的快照，或恢复到新上下文后再用 `meridian apply` 审阅访问配置改动。

恢复期间的变化：

- **链接**：裸 IP 部署下，订阅 URL 包含控制服务器 IP，因此 `restore` 会打印每位用户的新链接（含面板新增用户）。使用域名时，更新 DNS 记录指向新 IP 后原有链接保持不变，审阅摘要会列出对应记录。
- **旧服务器**：旧控制服务器仍在线时 `restore` 会拒绝执行，避免集群分裂。若旧服务器已不可信（如被扣押），传入 `--force`。若可达的旧服务器未能安全卸载其 Web 配置，修复提示的问题后重跑 `restore` 即可，已恢复数据会保留在新服务器。
- **密钥**：新服务器会生成全新的集群 CA 与签名密钥，确保被扣押的旧机无法签发有效文档。恢复后的面板暂无管理员密码，会在结束时输出一次性初始化链接（过期后可用 `meridian panel` 重新生成），并列出其他管理设备的备份密钥供你撤销。
- **另一台电脑**：将快照文件拷过去运行 `meridian restore --to NEW_IP --snapshot FILE`；缺少该机设备密钥时会提示输入恢复密钥。该机器仍需对新服务器和各出口具备 SSH 访问权限。

恢复密钥只在首次部署结束时显示一次；`meridian backup recovery-key` 可生成新密钥。请将其离线保存在管理电脑之外。参见 [`meridian restore`](/zh/cli-reference/#meridian-restore)。

## 从多台机器管理

集群状态全部保存在 `~/.config/meridian/` 中。要从第二台电脑管理，请复制该目录并排除 `device.key` 和 `snapshots/`（第二台电脑首次修改时会自动注册独立备份密钥），并在其他机器修改后重新同步。使用 `meridian backup devices` 和 `meridian backup revoke` 管理备份设备。

控制服务记录最近一次应用的更改，防止多台电脑互相覆盖。`meridian plan` 会提前告警：

- **“Another machine changed this fleet”**：从最后一次应用更改的电脑复制 `~/.config/meridian/` 后重试。
- **“Another apply is running”**：等待当前操作完成（远端异常中断的租约在 30 分钟内过期；本机崩溃不会阻塞你）。
- **“This control server belongs to a different copy of the fleet”**：本地 `~/.config/meridian/` 与该控制服务器上的集群不一致。

### 管理电脑丢失时

在可信电脑上运行 `meridian backup devices` 并用 `meridian backup revoke ID` 撤销丢失设备（仅保护未来快照，不会擦除已有快照或吊销 SSH/API 权限）。

如果丢失电脑上存有完整配置目录，应视其 SSH 密钥与共享集群管理员凭证均已泄露：

1. 在所有服务器上确认有另一把独立管理员 SSH 密钥可用，并从每个账户删除丢失的 SSH 密钥。
2. 吊销保存在丢失电脑上的受限 API 令牌。
3. 将可信快照恢复到一台新的控制服务器以轮换共享集群管理员凭证，再从可信副本同步其余管理电脑。
4. 若离线恢复密钥也在丢失电脑上，运行 `meridian backup recovery-key` 轮换密钥并保存一份新快照。

## 封锁前的准备

1. 添加境内中继：`meridian relay add RELAY_IP --exit EXIT_IP`
2. 绑定域名用于 Cloudflare CDN 备用：`--domain vpn.example.com`
3. 同时启用两者，为用户提供境内中继、Cloudflare CDN 和直连三条入口
4. 离线保存恢复密钥，确保 `meridian restore` 能随时重建丢失的控制服务器
5. 备份 `~/.config/meridian/`，以便随时从另一台电脑接管管理

## 保留旧服务器

部分 IP 封锁会在几天或几周后解除。不要急于销毁被封 VPS，可不定期测试：

```bash
meridian test 198.51.100.10
```

确认不再需要时再运行 `meridian node remove` 清理。
