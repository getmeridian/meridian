---
title: 中继节点
description: 通过境内服务器转发流量，应对境外出口 IP 被封锁。
---

## 中继节点解决的问题

当境外出口服务器的 IP 被封锁时，用户会失去直连通道。中继在出口前方提供一个境内入口：

```mermaid
%% caption: Realm 将原始 TCP 从境内 IP 转发至出口的 Reality 监听端口，端到端加密始终保留在客户端与出口之间。
flowchart LR
    Client(["Client app"]) -->|"Reality TLS<br>TCP 443"| Relay["Domestic relay<br>(Realm TCP forwarder)"]
    Relay -->|"raw TCP<br>no plaintext"| Exit["Exit server<br>(abroad, Xray Reality)"]
    Exit --> Internet((Internet))
    Client -.->|"XHTTP / WSS / Hysteria2<br>stay on exit"| Exit
    class Client accent
    class Relay warn
    class Exit ok
    class Internet muted
```

审查方只看到流量发往境内 IP。中继只转发原始 TCP，不终止 TLS，加密全程保持在客户端和出口之间，中继看不到任何明文。关于何时选择中继而不是 CDN 备用，参见[封锁如何工作](/zh/how-blocking-works/)。

## 中继如何工作

中继运行 [Realm](https://github.com/zhboner/realm)（轻量级零拷贝 TCP 转发器），默认监听 443 端口并转发到出口的 Reality 监听端口。仅承担中继角色的服务器不运行节点 agent 或控制服务，Meridian 通过 SSH 直接管理它。

中继仅转发 **Reality** 流量。XHTTP、WSS 和 Hysteria2 仍留在出口自己的 IP 和域名上，作为同一订阅中的备选线路。

## 部署中继

先部署出口，再挂载中继：

```bash
meridian relay add 203.0.113.10 --exit 198.51.100.10
```

Meridian 会更新拓扑并执行四个步骤：

1. 初始化服务器（基础软件包、BBR、SSH 加固，以及只放行 SSH 和中继端口的防火墙）。
2. 安装固定版本并校验 SHA256 的 Realm systemd 服务。
3. 将中继指向出口的 Reality 监听端口。
4. 将中继入口发布到每位用户的订阅中。

### 标志

| 标志 | 默认值 | 说明 |
|------|--------|------|
| `--exit/-e EXIT` | （必填） | 出口服务器的 IP 或名称 |
| `--name NAME` | （自动） | 中继易读名称（例如 `ru-moscow`） |
| `--port/-p PORT` | 443 | 中继服务器监听端口 |
| `--sni HOST` | 出口目标 | 该中继专用的 Reality 伪装目标；省略则沿用出口设置 |
| `--user/-u USER` | root | 中继服务器的 SSH 用户 |
| `--ssh-port PORT` | 22 | 中继服务器的 SSH 端口 |
| `--yes/-y` | | 跳过交互确认 |

### 包含所有选项的示例

```bash
meridian relay add 203.0.113.10 --exit 198.51.100.10 --name ru-moscow \
  --port 443 --sni dl.google.com --user ubuntu --ssh-port 2222 --yes
```

## 客户端如何连接

已有用户在下次刷新订阅时会获得中继线路，连接页面也会立即显示。新增用户自动包含中继：

```bash
meridian client add guest
```

## 管理中继

```bash
meridian relay list                       # 查看全部中继
meridian relay list --exit 198.51.100.10  # 仅查看某出口的中继
```

通过 SSH 检查各跳状态（Realm 运行状态、跳间连通性与入口端口），再测试真实流量：

```bash
meridian check 203.0.113.10
meridian test
```

`meridian check` 还会逐段测量链路：从每一跳经下一跳下载出口的伪装站点（使用客户端相同的 SNI），并报告建连时间、首字节时间及接收字节数。若传输在约 8 至 32 KB 之间卡住，说明该段存在限速干扰（以警告显示，常见修复方式是将中继换到另一家服务商或 ASN）。若伪装站点首页小于 32 KB，该项检查会报告结论不确定。参见[封锁如何工作](/zh/how-blocking-works/)。

当 `meridian test --probe` 提示中继 SNI 被封锁时，可以就地更换。Meridian 会先确认出口能访问新站点，展示审阅结果并应用；旧域名立即失效，应用会在下次订阅刷新（每 6 小时）或手动刷新时切换。传入出口自己的 SNI 可让中继重新跟随出口：

```bash
meridian relay sni 203.0.113.10 dl.google.com
```

要下线中继，移除经过它的链路即可。Meridian 会确认待删除项，并清理 Realm 服务、防火墙规则及已发布的入口：

```bash
meridian relay remove 203.0.113.10
```

## 多个中继

可以为同一出口挂载多个不同城市或网络的中继：

```bash
meridian relay add 203.0.113.10 --exit 198.51.100.10 --name ru-moscow
meridian relay add 203.0.113.11 --exit 198.51.100.10 --name ru-spb
```

客户端会在订阅中收到全部中继。若需要两跳及以上的多跳链，请使用 `meridian setup`。

## 一个中继服务多个出口

同一台境内中继服务器可以同时转发到多个出口——为每个新增出口指定不同的 `--port` 即可：

```bash
meridian relay add 203.0.113.10 --exit 198.51.100.10 --name ru-moscow
meridian relay add 203.0.113.10 --exit 198.51.100.11 --port 8443 --name ru-moscow-nl
```

每个出口在中继上拥有独立的 Realm 服务和防火墙规则，并在客户端订阅中发布为独立节点。可通过 `--exit`（或 `meridian relay list` 中的链路 ID）单独管理其中一条链路而不影响其他出口：

```bash
meridian relay sni 203.0.113.10 dl.google.com --exit 198.51.100.11
meridian relay remove 203.0.113.10 --exit 198.51.100.11
```

### 共享中继的局限

- **新增出口无法共用 443 端口。** Realm 在传输层直接转发原始 TCP，不解析 TLS SNI，因此同一台中继主机上只有一个出口能监听 `443`；其余出口必须使用不同的 `--port`（例如 `8443`、`2053` 或 `2083`）。
- **非 443 端口更容易被拦截或限速。** 严格的移动网络、企业或酒店防火墙可能会封锁或限制非 `443` TCP，高位端口也比 `443` 更不像普通 HTTPS 流量。建议将主力出口放在 `443`；若所有出口都必须走 `443`，请使用独立的中继 VPS。
- **单点故障风险。** 一旦共享中继的 IP 被封或主机宕机，挂在该中继下的所有出口会同时失去这一入口。

## 移动网络白名单

在俄罗斯部分移动网络管控期间，运营商仅放行白名单内的域名和地址段。策略因运营商、地区和时间而异，且无官方公开清单。Meridian 不自动检测或追踪白名单；下面说明目前可手动配置的做法。

### 部署者反馈的情况

- **运营商规则不同。** 有的网络只检查 SNI，此时使用白名单域名的直连 Reality 可能通过；有的还会检查目标 IP，此时第一跳必须位于白名单地址段内。
- **境内云主机 IP 是常见第一跳。** 同一服务商的不同子网表现可能不同，服务商也可能对个人账号、重建频率或带宽设限。
- **境外 CDN 地址通常不在移动白名单内。** 请将通过 Cloudflare 的[域名模式](/zh/domain-mode/)用作家庭宽带备用，而不是移动白名单方案。
- **中继到出口的跨境链路也可能中断。** 用户能连上境内中继，不代表中继一定能连上境外出口。

### 俄罗斯 CDN 上的网站

接入部分俄罗斯 CDN 的网站会继承该 CDN 的白名单状态。2026 年 10 月的社区反馈包括 **Beeline、EdgeCenter、Beget、Timeweb 和 Yandex**。务必在管控生效期间实测候选站点，结果因运营商、地区和子网而异。

白名单 SNI 仅在运营商只检查域名时有效；若同时检查目标 IP，中继自身 IP 也必须在白名单内。借用 CDN 域名并不会把 Realm 放到该 CDN 背后。

### 公开白名单

社区在 [igareck/vpn-configs-for-russia](https://github.com/igareck/vpn-configs-for-russia) 中维护 `WHITE-SNI-RU` 和 `WHITE-CIDR-RU`。请仅将其视为测试候选，而非官方清单。Meridian 不会下载这些清单或联系任何白名单服务。

### 在白名单地址上部署中继

向国内服务商租用一台地址能通过目标移动网络的小型 VPS（参见[选择托管](/zh/hosting/)）。只有在管控期间于真实移动网络测试才能确认可用。添加中继并指定白名单 SNI：

```bash
meridian relay add 203.0.113.10 --exit 198.51.100.10 --name ru-mobile --sni allowed.example.com
```

使用 `--sni` 时，只有该中继的订阅条目声明此域名。Meridian 会在出口上创建仅允许中继最后一跳访问的专用监听端口，并用同一组密钥启动 Reality。只有该域名进入 Reality，未认证探测会被转发给真实网站并返回其真实证书，出口自身的伪装目标不受影响。出口必须能通过 TLS 1.3 和 HTTP/2 访问该站点；之后可用 `meridian relay sni RELAY NEW_SNI` 更换。

先在管理电脑检查中继，再在受限移动网络的真实手机上验证（管理电脑上的 `meridian test` 无法看到移动运营商白名单）：

```bash
meridian check 203.0.113.10
meridian test
```

### 选择出口 SNI

`meridian deploy` 和 `meridian node add` 上的 `--sni` 用于设置出口直连 Reality 的伪装目标。目标站点必须能从出口通过 TLS 1.3 访问，部署结束前会实测流量。可用 `meridian check IP --sni HOST` 预先测试候选域名。在仅检查 SNI 的网络上，白名单域名可能直接放行，请按目标运营商逐一实测。

### Meridian 不做的事

- 不检测中继 IP 是否在白名单中，也不判断管控是否开启。
- 不配置境内 CDN 前置（域名模式面向 Cloudflare）。
- 中继仅承载 Reality；XHTTP、WSS 和 Hysteria2 留在出口上。
- 不通过第三方通话或即时通讯服务建立隧道。

## 故障排查

### 端口冲突

中继监听端口已被其他进程占用。运行 `ss -tlnp sport = :443` 排查并停止冲突进程，或用 `--port 8443` 指定其他端口。

### 防火墙拦截

除 UFW 外，请确认云服务商控制台的安全组或外部防火墙已放行中继端口。

### 无法连接出口

境内中继有时自身可达，但到境外出口的线路中断，用户会看到“已连接但打不开网页”。请先从管理电脑检查两台服务器及两条路径：

```bash
meridian check 203.0.113.10  # 中继服务及到出口的链路
meridian check 198.51.100.10  # 出口服务、伪装目标和 DNS
meridian test 203.0.113.10   # 经由中继的真实流量
meridian test 198.51.100.10  # 直连出口的真实流量
```

若出口检查和直连均正常但中继跳检查失败，请排查中继服务商的跨境线路或防火墙；若出口自身服务或 DNS 异常，先修复出口。在封锁直连的网络上，应依据服务器端跳检查结果定位断点。建议在不同服务商配置第二个中继或第二个出口，避免单条跨境链路中断影响全部路线。

### 中继服务未运行

中继主机使用中性名称（systemd 单元 `netfwd-*`、配置目录 `/etc/netfwd/`），磁盘上不出现 Meridian、Realm 或 relay 字样：

```bash
systemctl list-units 'netfwd-*'
journalctl -u 'netfwd-*' --no-pager -n 20
```
