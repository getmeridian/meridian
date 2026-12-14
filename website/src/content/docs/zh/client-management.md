---
title: 管理 VPN 用户、订阅和流量限额
description: 通过 Meridian 网页面板或命令行添加用户、分享二维码或订阅链接、设置有效期以及撤销访问权限。
sidebar:
  label: 客户端管理
---

你可以在任意浏览器中通过内置[网页面板](#网页面板)（`meridian panel`）或在终端中用 `meridian client` 管理人员。两者直接操作控制服务 SQLite 中的同一套账户，无需 `apply` 或 SSH。

名称可使用任意文字。查找优先精确匹配 `username`，否则按不区分大小写的用户名或显示名称唯一匹配；有歧义或已存在的名称会被拒绝。批量添加会在写入前校验所有名称。

## 添加客户端

在网页面板打开**人员 → 添加人员**创建账户，可同时设置流量限额、到期时间、设备上限、语言、备注和标签，然后复制连接页面链接或二维码。

在终端中：

```bash
meridian client add alice
meridian client add alice bob charlie
```

每个人都会获得独立密钥和一个个人 URL（附二维码）：在浏览器中打开即为连接页面，导入 VPN 应用即为订阅地址。人员属于整个集群，所有已授权的出口和中继都会出现在其订阅中。

### 收件人看到的内容

连接页面根据个人真实订阅实时渲染，包含：

- 三个步骤：安装平台推荐应用（首选 Happ，其次 FlClashX 和 Clash Mi，桌面端另有 Throne）、一键添加连接、开启连接
- 步骤旁的二维码，方便从电脑为手机配置
- 启用 [Telegram WEB 代理](/zh/telegram-proxy/)后显示的可选**仅连接 Telegram（无需 VPN 应用）**卡片（含 `tg://webproxy` 链接和二维码）
- 默认折叠的单个连接（打开、复制、二维码）及**无法连接？**帮助区（内置不含密钥的连接检查，可一键复制报告）

应用中的条目按国家和方式命名（如 `🇩🇪 DE · Reality · Chrome`、`🇩🇪 DE · XHTTP · Chrome`、`🇩🇪 DE · WebSocket · CDN`、`🇩🇪 DE · Hysteria2 · UDP`，中继条目附 `via relay`）。同一国家有多个出口时会在国旗后附加节点名称。Reality 和 XHTTP 另附 `· Firefox` 指纹副本；Xray JSON、Mihomo 和 sing-box 的自动组会自动选择可用线路且不混用指纹。分享链接时建议一并附上[连接指南](/zh/connecting/)。

## 显示连接详情

```bash
meridian client show alice
meridian client show alice --connections
```

打印个人连接/订阅 URL、状态、流量、到期时间和最后活跃时间。`--connections` 还会打印单个连接 URI 以及显式 Xray JSON、Mihomo 和 sing-box 地址（请按机密妥善保管）。

## 列出客户端

```bash
meridian client list
meridian client list --profile limited
meridian client list --attention
```

面板的**人员**页面、`client list` 与批量选择共用同一服务端查询，支持按用户名/显示名称搜索（从不搜索备注）、状态、标签、**访问配置**（`default` 匹配全集群访问）、1–365 天内到期、额度占比 ≥ 1–100%、从未使用、关注原因及生命周期（`pending`、`renewing`、`fixed`、`unlimited`）筛选，并可按名称、周期用量、到期时间或最后活跃时间排序。

- 每行显示名称、标签、状态、周期用量、到期时间、最后活跃、备注指示及关注原因；手机端为卡片与横向滚动筛选栏。
- 分类计数跟随当前筛选（跨多个配置的人员在各配置中各计一次，总数只计一次）。游标分页每页 100 行（API 最多 500），15 分钟后过期，筛选状态保留在 URL 片段中，不记录查询历史。
- 关注原因区分**从未使用**（`unused`，默认 3 天）与**已停止使用**（`stopped`，曾有流量但超 3 天无新增；API 阈值 `unused_days` / `stopped_days` 为 1–365）。周期重置不抹去该证据，关闭每日历史也同样生效；无日期的导入流量不会误判为停止使用。

## 私人备注和标签

为每个人保存仅管理者可见的备注和一个标签：

```bash
meridian client set sample --note "Temporary invitation" --tag TRIAL_7
meridian client show sample
meridian client list --tag TRIAL_7
meridian client set sample --note "" --tag none
```

- **备注：**最多 500 个纯文本字符（支持换行）；`--note ""` 清空。
- **标签：**1–16 个拉丁字母、数字或下划线，保存为大写（`family` → `FAMILY`）；`--tag none` 清空（`client list --tag none` 筛选无标签人员）。

省略的选项保持原值。网页面板和 API（`PATCH /api/users` 或 `PATCH /api/users/NAME`）编辑相同字段，需 `people` 或 `admin` 权限（较低权限返回空字符串）。备注和标签随加密快照保存、经 `apply` 保留，绝不出现在订阅、连接页面、事件或日志中。

## 流量限额和到期时间

```bash
meridian client set alice --limit 50GB --reset month --expires 2026-12-31
meridian client set alice --limit none --expires never
meridian client reset-traffic alice
```

`client add` 支持相同参数，省略参数保持不变：

- `--limit` — 二进制容量（`500MB`、`50GB`、`1.5TB`；1 GB = 1024³ 字节）；`none` 取消限额。
- `--reset` — 周期流量重置方式：`day`、`week`、`month`、`month_rolling` 或 `never`。
- `--expires` — `YYYY-MM-DD`（当日 UTC 结束）、ISO 时间或 `never`。

超出限额变为 `limited`，过期变为 `expired`。`client reset-traffic` 立即恢复周期额度且保留累计总量。应用的 `Subscription-Userinfo` 响应头、`/info`、`period_traffic` 与面板共用同一周期上传/下载计数（未区分方向的导入流量计入下载并以 `unattributed_bytes` 披露至下次重置）。`apply` 从不覆盖限额和到期时间。

## 账户有效期与自动续期

- **自然月与滚动月重置：**`--reset month` 在每个 UTC 月初重置；`--reset month_rolling` 按月度周年日重置（`--reset-day 1–31`，`default` 为创建日；31 日在短月夹紧至月末）。续期和周年重置会清零周期上传/下载，同时保留累计流量。
- **首次使用起算有效期：**`--duration N`（1–3650 个 UTC 天）仅在 agent 首次报告有效流量时激活——打开连接页面或刷新订阅不会开始计时。`--duration` 与 `--expires` 二选一；`--duration none` 清除期限并保留已激活的到期时间。延长未激活账户只增加待激活天数，不提前激活。
- **自动续期：**`--renew-days N`（1–3650 个 UTC 天）或 `--renew-months N`（1–120 个日历月）沿原始锚点推进，由 `--renewals N`（1–10000）或 `unlimited` 设上限；`--no-renew` 关闭续期。停机期间错过的周期会在单次事务中补齐。停用账户保持停用；修改到期时间、有效期或续期间隔会开启新系列，仅修改次数上限则保留已完成计数。

```bash
meridian client add example --duration 30 --limit 50GB --reset month_rolling --reset-day 31
meridian client set example --renew-months 1 --renewals 3 --dry-run --json
meridian client set example --renew-months 1 --renewals 3 --yes --json
meridian client set example --no-renew --yes
```

`client set --dry-run` 返回服务端计算的 `schedule_preview` 而不写入；JSON 模式下修改计划需要 `--yes`。API 可通过 `POST /api/users/preview` 预览（`traffic_reset_anchor_day`、`activation_duration_days`、`renewal_interval_days`、`renewal_interval_months`、`renewal_limit`、`expire_at`、`traffic_limit_strategy`）。计划字段在 `apply`、导入和加密快照中均会保留。

## 限制设备数量

设备限制**默认关闭**：Meridian 不读取也不保存任何设备信息。需要上限时请在**设置 → 隐私**（或 `meridian privacy set`）启用：

- **私密（`private`）：**用不可读的带密钥指纹计数（不存设备名、系统、型号、应用或拉取时间）。指纹密钥不随快照保存，恢复后设备会在下次刷新订阅时重新登记。
- **完整（`full`）：**保存设备 ID、系统、型号、应用及拉取时间（绝不存客户端 IP）。从 `full` 降到 `private` 会重算指纹并删除元数据；关闭（`off`）则删除所有登记。

按人设置 `1`–`100` 上限、继承集群上限（`default`，初始为 3）或豁免（`unlimited` / `0`；API 中 `0` 为无限制、`null` 为继承）：

```bash
meridian client add alice --devices 2
meridian client set alice --devices default
meridian client set alice --devices unlimited
meridian client devices alice [--json | --remove ID | --clear]
```

启用后，连接页面仅显示已用 / 允许名额（不保存在浏览器中）。计数需要应用发送有效的 `x-hwid` 请求头，浏览器和不支持 HWID 的应用始终正常获取且不计数。调低上限不影响已登记设备；超限的新设备在刷新订阅时收到说明占位项。移除单条登记可在不撤销密钥的情况下释放名额；`client reissue` 会清除登记并保留上限。限制仅作用于订阅刷新，不撤销应用内已导入的配置。

## 暂停和恢复客户端

```bash
meridian client disable alice
meridian client enable alice
```

停用后，各节点应用更新文档即会拦截新的 TCP 流和 UDP 关联（包括已建立的 Hysteria2 QUIC 或 VLESS mux 连接上的新流）；`enable` 用原链接恢复访问。`apply` 会保留停用状态。

- 动态阻断规则只隔离被撤销凭证所在入站（单次 Xray 运行最多 4096 条；超出时仍会移除凭证并标记待重启 Xray）。
- `netagent` 先将新凭证写入 `core.json` 再变更运行中账户，确保重启后加载最新密钥。
- 各节点依据绑定到已应用修订和集群纪元的实时核心检查确认阻断（过期报告保持 `pending_node`，重启核心会自动清除临时规则）。

## 更换密钥并保留链接

使用 `meridian client rotate-credentials`（或网页面板的**更换连接密钥**）更换 VLESS UUID 与 Hysteria2 密码，同时保留订阅 URL、连接页面、设备登记、限额、到期时间、备注、标签和语言：

```bash
meridian client rotate-credentials alice --yes
```

应用在下次刷新订阅时获取新密钥；旧密钥在各节点应用更新后无法开启新流。加 `--cut-off` 可同时断开已建立会话。JSON 模式需 `--yes` 并返回新的 `credential_generation` 与按节点的 `flow_blocks`。若订阅 URL 本身泄露，请改用 `client reissue`。

## 替换泄露的链接

如果个人链接或连接页面泄露，请彻底替换：

```bash
meridian client reissue alice
```

控制服务会签发新的订阅 ID 和全新密钥：旧 URL 返回 404，服务器拒绝旧密钥，设备登记被清空，而状态、流量限额、到期时间和设备上限保持不变。对方需重新导入一次新链接。JSON 模式需 `--yes`，新链接仅在该命令输出中显示。网页面板中重新签发与删除共用带可选断开会话勾选框的审查弹窗。

## 删除客户端

```bash
meridian client remove alice
```

永久删除该人员：其订阅 URL 和连接页面返回 404，密钥失效。**允许零人员**——你可以删除最后一位人员（无活跃人员时 `meridian test` 以退出码 `3` 报告证据不可用）。

### 撤销生效、离线出口与 `--cut-off`

停用、到期、超额、删除和轮换密钥都会阻断新流而不影响他人会话。人员视图和 `GET /api/users/{username}/flow-blocks` 按节点报告 `blocked`、`pending_node` 或 `agent_too_old`。已更新的出口即使在控制服务离线时也会本地执行最后收到的到期时间。

由于固定版本的 Xray 内核不支持按用户关闭连接，已分发的 TCP 流或 UDP/XUDP 关联可能会继续直到结束；如需立刻断开，请在单人 `client remove`、`client reissue` 或 `client rotate-credentials` 中添加 **`--cut-off`**（或在面板勾选断开会话）：

- 含 VLESS 的节点会重启核心（重新连接该节点所有 Xray 入站与桥接上的用户）。
- 仅含 Hysteria2 的节点仅重置受影响入站，失败时回退至重启核心。
- `--cut-off` 最多等待 5 分钟（`data.cut_off` 为 `done`、`core_restart`、`failed` 或 `timed_out`；失败退出码 `4`，超时 `3`）。

## 订阅链接

订阅 URL 格式为 `https://198.51.100.10/<page-path>/sub/<id>`，与网页面板的秘密路径隔离。所有订阅均通过 `profile-update-interval` 请求每 6 小时自动刷新，新增出口或中继无需重新分享链接；应用的支持按钮会打开该用户的连接页面（或你设置的联系链接）。Xray JSON 将 **Automatic** 排在首位，其次为每个主连接的独立命名配置（保留路由规则），备用 TLS 指纹则放在独立自动组中。

### 已测试的应用和引擎

同一订阅 URL 为各应用提供其原生格式（包含 Stash 方言）。CI 会用对应引擎实测所有格式：

| 格式 | 应用 | 测试引擎 | 实验环境验证内容 |
|--------|------|---------------|---------------------|
| Xray JSON | Happ、v2rayNG、v2rayN、Streisand、V2Box | Xray 26.7.28 | 流量通过每个入口以及自动故障转移；错误的密钥会被拒绝 |
| Mihomo | FlClashX, Clash Mi | Mihomo 1.19.34 | `mihomo -t` 加载配置文件、其规则及其回退组 |
| sing-box | sing-box (SFA, SFI), Karing | sing-box 1.14.4 | `sing-box check` 加载配置文件，其自动组是默认路由 |
| Base64 链接 | 其他 Xray/V2Ray 应用（v2RayTun、Shadowrocket） | — | 每个链接都能解析，并指向与其他格式相同的服务器和密钥 |

各应用自行发布引擎更新，实际版本可能略有差异。

### Xray 应用中的 BitTorrent

在默认 `ru-split` 策略下，Xray JSON 订阅会尽力将识别到的 BitTorrent 节点连接从设备直连发出（加密对等方及 UDP DHT/uTP 仍可能经过 VPN）；在 `full` 策略下，公共对等方会经由 VPN 传输。Mihomo、sing-box 和 Base64 不添加此规则。如需在出口服务器端拦截识别到的 BitTorrent 握手，请运行 `meridian node set EXIT --block-bittorrent`（见[服务器端 BitTorrent 拦截](/zh/deploy/#服务器端-bittorrent-拦截)）。

## 客户端数据存放在哪里

所有人员数据——账户、显示名称、密钥、状态、限额、到期时间、配置成员关系、私人备注和标签——均保存在控制服务器上控制服务的 SQLite 数据库中，**而不在** `~/.config/meridian/cluster.yml` 中。（`cluster.yml` 仅保存已审核的拓扑：服务器、角色、协议、路由和访问配置授权定义。）CLI 命令与网页面板直接写入控制服务，连接页面也由服务直接从数据库生成。在管理电脑上运行 `meridian backup pull` 可将最新面板更改收入加密快照（见[备份](/zh/deploy/#备份)）。

## 网页面板

控制服务内置单所有者网页面板（管理控制台），适配电脑与手机。运行 `meridian panel` 查看其秘密地址和 15 分钟一次性设置链接；之后可在**设置 → 安全**启用 TOTP 和通行密钥（Passkeys）。

### 视图与导航

- **简洁视图**（新浏览器默认）：**概览**、**人员**、**服务器**和**设置**，容量/账单及额外人员字段收起在**更多**下。
- **详细视图**（顶栏切换，按浏览器记住）：增加**修订**、**令牌**、30 天流量图、完整服务器指标，以及人员页标签（**访问与限额**、**用量**、**设备**、**路由与配置**、**密钥与删除**）。直接访问详细视图专属链接时会提供一键切换。
- **概览**汇总即将到期/接近额度/超额/停用人员、离线或漂移服务器，以及临近/逾期账单，并提供快捷的**添加人员**与**分享链接**操作（手机端固定在底栏）。每 30 秒被动刷新保留未保存输入、选择与焦点，不延长空闲超时。

### 编辑人员与分享

- 人员详情页顶部摘要固定可见（名称、状态、标签、用量条、重置/到期、**分享**、**延期**、**停用/启用**）。**延期**提供 `+1 个月`、`+3 个月` 或自定义日期（浏览器本地时区附精确 UTC；未激活的首次使用期限延长后不提前激活）。
- **访问与限额**采用行内编辑器，仅发送改动字段，保存前核验服务端日期预览，离开未保存草稿（仅在内存中）时询问**离开 / 留下**。
- **分享**弹窗本地生成订阅与单连接二维码，支持**下载 PNG**、**下载 SVG** 和**复制二维码**（无外部请求），并折叠提供**单个连接**与显式格式链接（`meridian client show NAME --connections` / `GET /api/users/{username}/connections`）。
- **设置**管理订阅标题、刷新间隔、公开联系信息（需近期身份确认）、通知、语言、隐私和登录安全；**高级**（详细视图）提供格式预览及只读响应规则列表。

### 安全与通行密钥（Passkeys）

面板不持有任何 SSH 密钥。会话闲置 30 分钟或满 12 小时过期；创建令牌、更改隐私和编辑联系信息均需近期身份确认。

在已审核的 HTTPS 域名上（浏览器禁止在纯 IP 上使用），可在**设置 → 安全 → 通行密钥**保存最多 10 个密钥（需设备端用户验证，可用于登录与敏感操作确认，服务只保存凭据 ID、公钥、计数器、名称和时间戳）。删除通行密钥会登出其他所有会话。若丢失所有登录方式，在管理电脑运行 `meridian panel --setup-link` 可重置密码、关闭 TOTP、清除全部通行密钥并结束所有会话（所有者凭证从不进入快照）。

| 在网页面板中修改 | 只读显示（用 `meridian` 修改） |
|---|---|
| **人员**：添加、分享链接/二维码、启用/停用、到期与计划、流量限额与重置、设备上限、语言、备注与标签、轮换/重发、删除（可选断开会话） | **服务器**：出口、中继、网关、agent 健康、版本、容量及**重启 Xray** |
| **设置与账单**：标题、刷新间隔、公开联系、通知、语言、隐私、登录安全；服务器供应商、月度额度、重置日、付款日期 | **修订与拓扑**：已应用修订、公开地址、客户端路由与响应规则 |
| **令牌**：预览、签发和撤销限定权限的 API 令牌 | |

### 服务器资源

**服务器**页展示逻辑 CPU、每核负载、内存、主机收发速率、Xray 内存与运行时间，以及可展开的 24 小时**过去一天资源**图表（持久化 168 个小时桶，内存保留 1 小时样本；阴影区间表示未采集而非零；主机流量与**已计入人员流量**分开显示）。报告在 180 秒内有效，超时标记为**过期**（旧 agent 显示**未报告**，采集失败显示**不可用**）。

可通过 `GET /api/nodes/{node_id}/capacity?hours=24`（`fleet.read`，`hours=1..168`）、`GET /api/nodes/{node_id}` 或 `meridian fleet status --json` 查询（`meridian api schema node-capacity`）。保留策略见[隐私](/zh/privacy/)。

### API 令牌

在**令牌**页面（选择单项权限或预设、核验有效权限与精确到期时间后创建——密钥仅显示一次且不存入浏览器）或通过 CLI 为每个脚本或集成签发独立可撤销令牌：

```bash
meridian token capabilities
meridian token create "Account reader" --capability people.read --expires-days 30 --dry-run --json
meridian token create "Account reader" --capability people.read --expires-days 30 --yes --json
meridian token list --json
meridian token revoke TOKEN_ID --yes --json
```

- **独立权限：**`people.read`（状态及隐私允许的设备记录，不含密钥或备注）、`people.private`（备注/标签/成员关系/个人路由）、`people.credentials`（密钥与链接）、`people.edit`、`people.reset`、`people.reissue`、`people.remove`、`people.devices`、`people.query`（+ `people.private`）、`people.batch`（+ `people.private`）、`people.bulk`（凭证导入）、`commands.restart`、`commands.run` 及 `commands.cut_off`（`cut_off: true` 所需）。
- **委派与有效期：**新令牌默认 **90 天**（`1–3650` 天、未来 UTC `expires_at`，或显式 `--never-expires` / `never_expires: true`）。兼容预设（`read`、`propose`、`approve`、`people`、`admin`）在签发时一次性展开为固定授权；令牌只能委派自身持有的权限且不能晚于签发者过期。集群管理与备份权限需通过 CLI 或已授权令牌签发；过期或撤销后返回 `401 unauthenticated`。

#### Prometheus 指标

签发专用 **`metrics.read`** 令牌（任何预设包括 `admin` 都不包含该权限），即可通过现有 HTTPS 443 端口的 `/<CONTROL_PATH>/metrics` 抓取 Prometheus 0.0.4 文本指标（`Cache-Control: no-store`，支持 GET/HEAD，零个人数据——仅含拓扑 ID、节点 CPU/负载/内存/主机速率/Xray 运行时间、节点人员流量总计、`meridian_node_capacity_status`、服务延迟直方图和 `meridian_control_sqlite_bytes`）：

```bash
meridian token create "Metrics scraper" --capability metrics.read --expires-days 90 --dry-run --json
meridian token create "Metrics scraper" --capability metrics.read --expires-days 90 --yes --json
```

将 `data.issued.token` 保存至 `/etc/prometheus/meridian.token`，并使用 `meridian panel` 中的私有路径配置 Prometheus（保持 TLS 校验开启）：

```yaml
scrape_configs:
  - job_name: meridian
    scheme: https
    metrics_path: /CONTROL_PATH/metrics
    scrape_interval: 30s
    scrape_timeout: 10s
    authorization:
      type: Bearer
      credentials_file: /etc/prometheus/meridian.token
    static_configs:
      - targets: ["198.51.100.10:443"]
```

#### OpenAPI 契约

从 `GET /api/openapi.json` 或仓库中的 `contracts/meridian/v1/admin/openapi.json` 读取 **OpenAPI 3.1** 规范，并使用 `Authorization: Bearer <token>` 认证。必需权限在 `x-meridian-capabilities` 中声明，请求体条件权限在 `x-meridian-conditional-capabilities`，凭证/私有字段门控在 `x-meridian-extra-capabilities`，兼容预设在 `x-meridian-scopes` 与 `x-meridian-capability-grants` 中说明。标有 `x-meridian-credentials: true` 的响应可能含机密信息，请勿写入日志。节点协议、订阅、页面和控制台认证属于独立接口面。

| 操作 | 用途 |
|---|---|
| `GET /api/backup/status` | 读取当前更改计数以及管理设备上次确认保存的记录。 |
| `POST /api/backup/download` | 为已注册的密钥生成加密副本。面板要求所有者近期确认过身份。 |
| `POST /api/backup/receipts` | 确认管理设备已验证并保存快照；需要注册的设备和快照内的凭证。 |
| `GET /api/users/{username}/flow-blocks` | 按节点返回阻止新数据流的结果；不含连接地址或设备数据 |
| `GET /api/users` | 所有用户 |
| `GET /api/traffic` | 每个用户的流量总计 |
| `GET /api/nodes/{node_id}/capacity` | 当前服务器资源及有限的近期/小时历史；`fleet.read`，`hours=1..168` |
| `GET /api/health` | 服务的版本 |
| `GET /api/openapi.json` | 管理 API 契约 |
| `GET /api/events` | 有数量上限的本地事件分页 |
| `GET /api/attention` | 根据当前状态计算的账户、节点和服务器警告 |
| `GET /api/token-capabilities` | 操作、兼容预设及四种语言的权限说明 |
| `POST /api/tokens/preview` | 实际权限及到期时间，不创建令牌、事件或拉取备份 |
| `POST /api/tokens` | 使用 `name` 和一个 `scope` 或非空 `capabilities` 数组签发 |
| `GET /api/tokens` | 无秘密的元数据；`tokens.read` |
| `DELETE /api/tokens/{token_id}` | 撤销；`tokens.revoke` |
| `GET /api/users/{username}` | 账户状态；`people.read`，私人/凭证字段需单独授权 |
| `PATCH /api/users/{username}` | 修改账户字段；`people.edit` |
| `POST /api/users/{username}/reset-traffic` | 重置周期流量；`people.reset` |
| `POST /api/users/{username}/reissue` | 轮换凭证；`people.reissue` |
| `DELETE /api/users/{username}` | 删除；`people.remove` |

令牌模式（`token-create`、`token-record`、`token-issued`、`token-list`、`token-preview`、`token-capabilities`）可通过 `meridian api schema NAME` 查看。

| 人员端点 | 操作 |
|---|---|
| `GET /api/people` | 查找人员并返回带分类计数的游标页面 |
| `POST /api/people/bulk/preview` | 冻结用户名或查询，不写入更改或回执 |
| `POST /api/people/bulk/commit` | 原子提交 preview_id 与 preview_hash，列出变化人员 |
| `GET /api/people/bulk/receipts/{receipt_id}` | 读取不含备注或凭据的回执 |
| `POST /api/people/bulk/undo` | 十分钟内撤销一次未发生后续变化的字段 |
| `POST /api/users/preview` | 预览创建或修改账户的 UTC 日期，不保存；需要 people/admin 或所有者会话 |
| `POST /api/users` | 在一个事务中创建用户，同时设置 `username`, `display_name`、`status`、`expire_at`、`traffic_limit_bytes`、`traffic_limit_strategy` 和 `device_limit` |
| `PATCH /api/users/{username}` | 修改状态、到期时间、流量限额或重置策略、设备上限；未发送的字段保持原值 |
| `POST /api/users/{username}/reset-traffic` | 重置已用流量 |
| `POST /api/users/{username}/extend` | 发送 `{"days": N}`（1–3650），从当前时间和原到期时间中较晚者起增加天数；未设到期时间则从现在起算 |
| `POST /api/users/{username}/reissue` | 更换连接凭据并清除设备注册 |
| `POST /api/users/{username}/rotate-credentials` | 更换 VLESS UUID 和 Hysteria2 密码，保留订阅 URL 和登记；发送当前用户记录的 `expected_generation` |
| `DELETE /api/users/{username}` | 删除用户 |
| `GET /api/users/{username}/devices` | 按所有者选择的隐私级别读取设备注册 |
| `DELETE /api/users/{username}/devices` | 清除全部注册 |
| `DELETE /api/users/{username}/devices/{device_key}` | 删除一项注册 |

`display_name` 为任意文字的公开名称（`username` 保持为稳定标识；Unicode 忽略大小写冲突返回 `409 name_conflict`）。轮换密钥需携带 `GET /api/users/{username}` 中的 `expected_generation`；重发、轮换或删除时可附 `{"cut_off": true}`（需 `commands.cut_off`）断开现有流量。

## 连接页面上的所有者联系信息

```bash
meridian fleet contact --text "Ask for help" --link mailto:help@example.com --dry-run --json
meridian fleet contact --text "Ask for help" --link mailto:help@example.com --yes
meridian fleet contact --text "" --link none --yes
```

设置一行纯文本说明（最多 120 字符）及 `https:`、`tg:` 或 `mailto:` 链接，显示在连接页面帮助区、本地支持页面和应用 `support-url` 响应头中（停用/到期提示在 100 字符以内时也会附带说明）。链接仅在点击时打开；面板修改需近期登录确认，CLI 省略的标志保持原值。

## 管理者通知

```bash
meridian fleet notice set "Hello {name}: maintenance tonight" --until 2027-01-01T00:00:00Z --client person --yes
meridian fleet notice show --client person --json
meridian fleet notice clear --yes
```

在连接页面和支持 `announce` 响应头的应用中展示一条纯文本横幅（最多 500 字符；渲染后最多 1,024 字符），支持 `{name}`、`{expires}`、`{days_left}`、`{used}`、`{quota}` 占位符及可选 UTC `--until` 到期时间。可通过 CLI、**设置 → 通知**或 `GET`/`PUT /api/notice` 管理，随 `apply` 和快照保留，不发送推送通知。

## 默认语言

```bash
meridian fleet language ru --yes --json
meridian fleet language auto --yes --json
meridian client set person --language fa --json
meridian client set person --language default --json
```

优先级：浏览器已保存选择 → 个人覆盖（`--language`）→ 集群默认（`auto`、`en`、`ru`、`fa`、`zh`）。`auto` 模式下页面跟随浏览器，应用内状态提示保持英语。可通过 CLI、**设置 → 语言**或 `GET`/`PUT /api/language`、`PATCH /api/users/NAME` 管理，随 `apply` 和快照保留。

## 预览应用收到的订阅格式

```bash
meridian client preview person --user-agent "Hiddify/2" --accept application/json --json
meridian client preview person --user-agent "Hiddify/2" --suffix json --json
```

说明选定格式、首个匹配规则、包含协议、省略端点（含面向 v2rayNG < 1.9.17 与停更 NekoRay 的 `stale_client` 更新提示）及脱敏响应头——不泄露密钥、URI 或备注，不保存输入也不登记设备。可通过 CLI、**设置 → 高级**或 `POST /api/subscription/preview` 调用。自定义 `delivery.response_rules` 详见[分流路由](/zh/split-routing/#按应用选择订阅响应)。

## 审核批量更改

在**人员**页勾选行（简洁视图点击**选择**，详细视图直接显示复选框；键盘支持 Tab/Space、Shift+Space 与**全选所有匹配项**），或运行 `meridian client bulk ACTION` / 多名 `meridian client remove NAME...`：

- 预览将精确人员和行版本冻结 **10 分钟**而不写入任何数据；期间若有并发改动或超出入站容量（每个托管入站最多 10,000 名活跃人员），整批提交会被拒绝并列出过期人员。
- 支持操作：延期（天或日历月；待激活期限延长时不提前激活）、设置/清除到期时间（须在未来且早于 2099 年，除非选**无结束日期**）、流量额度/重置、标签、设备上限、自动续期、启用、停用、重置周期流量、设置访问配置及删除。
- 提交在单个事务内原子完成，并返回不含备注或密钥的持久回执。可逆操作可在 10 分钟内撤销一次（`client bulk undo ID [--dry-run]`）；删除与流量重置不可逆。批量停用、到期和删除同样记录按节点的流阻断回执。
- `GET /api/people` 支持 `q`、`status`、`tag`、`profile`、`expires`、`quota`、`never`、`attention`、`lifecycle`、`sort`、`order`、`limit`（1–500）、`cursor`，并返回布尔值 `has_notes` 而不返回备注内容或密钥。

## 访问配置

命名访问配置定义在已审核拓扑中（`meridian profile add|set|remove|list`），成员关系保存在控制服务中。内置 `default` 配置授权整个集群（含未来新增出口）。一个人可同时属于多个配置（权限合并）；共用同一认证入站的公开端点共享访问执行。

```bash
meridian profile add limited --grant exit:main --yes
meridian client set alice --profile limited --yes
```

- **授权引用：**`exit:ID`、`gateway:ID`、`inbound:...`、`endpoint:...` 或 `--empty`（不可分配网关桥接入站）。
- **审核与安全护栏：**`client set --profile`、批量**设置配置**、`plan`、`apply`、`fleet import` 与 `restore` 都会在写入前对照在线服务核验配置声明和成员关系（`access_profile_declarations_hash` / `expected_access_hash`），检查多配置间路由策略冲突，并拒绝删除仍有成员的配置。集群一旦使用命名配置，Meridian 会记住该历史（`access_profiles_used`），防止服务不可达时绕过审核。
- **失去授权：**会从所有订阅和连接页面移除该连接，并从节点入站移除该用户；按人流阻断回执拦截新流，同时保留密钥、URL 和设备登记。尚未确认的失去入站会持续包含在 `GET /api/users/{username}/cut-off` 与 `--cut-off` 审核中，直至确认阻断或恢复授权。
- **隐私：**成员关系属管理者私有数据（需 `people.private` 配合 `people.read` / `fleet.apply` / `people.batch`）。快照保留成员关系，`fleet export` 只包含拓扑授权。

| 操作 | 含义 |
| --- | --- |
| `GET /api/access-profiles` | 已审核授权与私有成员数量；`people.read` 与 `people.private` |
| `GET /api/users/{username}/access` | 含 `granted_by` 的实际入站与连接；`people.read` 与 `people.private`，不含密钥 |
| `POST /api/access-profiles/preview` | 预览 `access_profiles` 映射及未来 `inbound_refs`；`fleet.apply` 与 `people.private`，不写入数据 |
| `PATCH /api/users/{username}` | 使用 `people.edit` 设置非空 `profiles` 列表；省略字段会保留成员关系 |

### 私有个人路由

要为单人覆盖集群或访问配置的客户端路由策略，请使用 `meridian client routing PERSON POLICY --yes`（`--inherit` 恢复继承）或在网页面板的**路由与配置**标签页修改。个人覆盖优先级高于匹配的应用响应规则、访问配置默认和集群默认，随 `apply` 和快照保留，不出现在订阅或日志中。

完整的策略编写、格式能力表以及离线目的地路由解释（`meridian fleet routing explain`），请见[分流路由](/zh/split-routing/)。

| 操作 | 含义 |
| --- | --- |
| `GET /api/delivery-policies` | 已审阅目录与访问配置默认；`delivery.read` |
| `GET /api/users/{username}/delivery-policy` | 私有覆盖及有效策略；`people.read` 与 `people.private` |
| `PUT /api/users/{username}/delivery-policy` | `{ "policy": "work", "confirm": false }` 返回预览；确认时提交 `review_hash`；需要 `people.delivery`、`people.read`、`people.private`。显式 `policy: null` 表示继承。 |
| `POST /api/response-rules/test` | 临时应用匹配测试；`delivery.test`，指定用户时还需 `people.read` 和 `people.private` |
| `POST /api/delivery-policies/explain` | 离线首次匹配解释；`delivery.explain`，指定用户时还需 `people.read` 与 `people.private` |
