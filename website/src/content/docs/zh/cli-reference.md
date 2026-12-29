---
title: CLI 参考
description: Meridian CLI 所有命令和标志的完整参考。
---

## 命令

### meridian deploy

部署一台服务器并获得可分享的连接链接。服务器既是控制服务器（运行 Meridian 的控制服务）又是出口。部署会构建与 `meridian setup` 相同的已审核拓扑，带检查点应用它，通过交付的订阅验证真实流量，并输出连接页面和订阅 URL。重新运行相同命令可继续中断的部署或重新部署，并保留路径、密钥和用户。集群的首次部署结束时会显示一次恢复密钥（见 [meridian backup](#meridian-backup)）。

```
meridian deploy [SERVER] [flags]
```

| 标志 | 默认值 | 说明 |
|------|---------|-------------|
| `--sni HOST` | (自动) | 伪装目标。不指定时，首次部署会先尝试服务器所在子网内的网站，再尝试 `www.google.com`、`dl.google.com`、`www.cloudflare.com`，并使用第一个能承载流量的；重新部署保持保存的目标。显式 `--sni` 永远不会被替换 |
| `--domain DOMAIN` | (无) | 你的域名：XHTTP 迁移到该域名上并新增 WSS，二者都经由 Cloudflare CDN（没有域名时 XHTTP 也能在 IP 上工作）。控制服务和连接页面保持在 IP 证书上 |
| `--self-steal` | 关 | 用你自己的域名（`--sni`，否则 `--domain`）伪装，该域名通过仅 DNS 的记录指向服务器：Meridian 为它签发 Let's Encrypt 证书，服务器自己用 nginx 自带的 404 页面回应探测。部署会先检查域名解析到哪里：无法解析时停止，指向别处时警告。重新部署会保留该设置；不带此标志的新 `--sni` 会恢复借用的网站 |
| `--hysteria2/--no-hysteria2` | 启 | 在 UDP/443 上提供 Hysteria2，用 salamander 伪装，作为最后的回退。使用域名的证书或没有域名的 IP 证书 |
| `--fingerprint NAME` | chrome | 客户端在 Reality、XHTTP 和 WSS 上呈现的 TLS 指纹（`chrome`、`firefox`、`safari`、`ios`、`android`、`edge`、`random`、`randomized`）。如果你的地区开始标记当前指纹，请更改它；重新部署保留已保存的值 |
| `--client-name NAME` | default | 第一个客户端的名称 |
| `--display-name NAME` | (无) | 连接页面的标签 |
| `--icon EMOJI_OR_URL` | (无) | 页面图标 — 表情符号或图片 URL |
| `--color PALETTE` | ocean | 页面色彩主题 (ocean/sunset/forest/lavender/rose/slate) |
| `--user USER` | 已保存或 root | SSH 用户（非 root 需无密码 sudo） |
| `--ssh-port PORT` | 已保存或 22 | SSH 端口 |
| `--harden / --no-harden` | 启 | 仅 SSH 密钥登录、fail2ban 和 UFW 防火墙。`--no-harden` 用于与其他服务共享的服务器 |
| `--warp / --no-warp` | 关 | 通过 Cloudflare WARP 发送出站流量 |
| `--geo-block` / `--no-geo-block` | 启 | 在出口拒绝俄罗斯域名和 IP（`geosite:category-ru` + `geoip:ru`）。Xray JSON 和 Mihomo 订阅已经从设备直接发送它们 |
| `--telegram-proxy-domain DOMAIN` | (无) | 指向此服务器的专用仅 DNS 域名，用于可选的 [Telegram WEB 代理](/zh/telegram-proxy/)（`telemt` WEB 模式，随机 `base_path`，`/` 返回标准 404），或填 `auto` 使用无需域名的快速测试 `sslip.io` 地址 |
| `--telegram-proxy-carrier MODE` | https | Telegram WEB 代理传输载体：`https`、`https-lanes`、`websocket` 或 `websocket-lanes` |
| `--no-telegram-proxy` | 关闭 | 禁用并移除此出口上现有的 Telegram WEB 代理 |
| `--country CC` | 地址注册机构 | 显示在连接名称中和网页面板服务器列表中的两字母国家代码。不指定时，首次部署会向服务器地址所属的区域互联网注册机构查询（通过 IANA 的 RDAP 引导服务，不使用 geo-IP 服务）；重新部署则沿用已保存的国家 |
| `--yes` | | 跳过确认提示 |
| `--json` | | 将最终部署结果作为 `meridian.output/v1` 信封发出 |
| `--events=jsonl` | | 在 stderr 上以 JSONL 形式流式传输类型化进度事件 |
| `--request FILE` | | 从文件读取 `deploy-request` JSON 有效负载；用 `-` 表示 stdin |
| `--dry-run` | | 编译和预览部署无需 SSH 或本地变更 |

不指定 IP 时，`deploy` 会提示输入。`local` 在当前运行的机器上直接部署。`deploy` 仅重新部署已经是集群中出口的服务器；其他服务器请用 `meridian node add` 添加。如果集群仍在运行 Remnawave 面板，`deploy` 会先提议运行 [`meridian migrate`](#meridian-migrate)。使用不同标志重新运行会更新该出口以匹配新设置（例如添加或移除 `--domain` 或 `--no-hysteria2`），同时保留其他出口、中继、网关和客户端。

**机器/UI 流程**：`meridian api workflow deploy --json` 返回可渲染的向导契约。UI 收集这些字段，针对 `deploy-request` 验证它们，然后运行 `meridian deploy --request deploy.json --json --events=jsonl`。机器部署非交互式：请求必须在用户确认后包含 `yes: true`。`--dry-run --json` 返回 `data` 下的 `deploy-plan`，所以 UI 可以在打开 SSH 之前预览模式、端口和生成的路径。

### meridian setup

用可恢复的引导向导为一个或多个服务器配置：出口、Realm 中继、带故障转移池的路由网关和用户。它是为从未设置过 VPN 的人编写的：每个问题都使用真实术语（出口、中继、SNI）并用一个简单句子解释它，并附带一个可以通过按 Enter 接受的安全默认值。

```
meridian setup [--intent FILE|-] [--restart] [--yes]
```

| 标志 | 默认值 | 说明 |
|------|---------|-------------|
| `--intent FILE` | (无) | 从完整的拓扑 JSON 文档开始审核；用 `-` 表示 stdin |
| `--restart` | | 启动前放弃保存的设置进度 |
| `--yes`, `-y` | | 批准审核并应用无需询问 |

第一个问题是语言（English, Русский, فارسی, 中文），从你的终端预选并记住在 `~/.config/meridian/preferences.json`；`--lang` 或 `MERIDIAN_LANG` 跳过它。然后向导走过服务器（一个 IP、`user@IP:port` 或 `local` 用于此机器）、每个服务器做什么、连接方法、路由（仅当你有路由网关时才被提问：每条规则把匹配的流量发往出口或出口池、直接从网关发出，或不发送）、用户、平实语言摘要和应用。选项以列表形式呈现：用方向键移动（或按选项的编号），用空格键切换复选项，按 `?` 查看详情，按 Enter 确认，按 Esc 返回，按 Ctrl+C 退出。凡是列表提供“其他”的地方，你都可以输入自己的值。在文本字段中，你还可以输入 `back`、`details`、`save` 或 `quit`（或你的语言中的相同单词）。对于伪装网站，向导会先扫描出口所在的网络（约一分钟），并把这些网站排在知名网站之前。设置 `MERIDIAN_PLAIN_PROMPTS=1` 可使用编号提示（当终端无法绘制列表时会自动使用）。在终端中不带命令运行 `meridian`，在任何 VPN 存在之前，提供启动向导。进度在每个阶段后保存在 `~/.config/meridian/setup.json` 中，所以再次运行 `meridian setup` 继续；密码和私钥永不存储在那里。`--intent` 不会替换现有草稿除非也给出 `--restart`。当应用成功时，设置验证每个节点和订阅并打印每个用户的连接页面。

### meridian plan

显示 `meridian apply` 会变更什么，比较 `~/.config/meridian/cluster.yml` 中的拓扑与实时服务器和控制服务。没有变更任何东西。

```
meridian plan [--json]
```

| 标志 | 默认值 | 说明 |
|------|---------|-------------|
| `--json` | | 将计划作为 `meridian.output/v1` 信封为 CI 和 UI 客户端发出 |

输出显示计划哈希、按类型的资源计数和任何需要修复或无法观察的资源。JSON `data` 包含 `plan_hash`、`converged`、`resources[]`、`drifted_resources[]`、`observation_errors[]` 和 `state_changes[]`。

**退出码**：
- `0` — 已收敛，无需更改
- `1` — 无可规划内容（尚未部署集群，或本地状态不可用）
- `2` — 有待应用的变更（请运行 `meridian apply`）
- `3` — 所需证据（控制服务、SSH 或本地状态）不可用

不要手工编辑 `cluster.yml` 中的拓扑。用 `meridian setup`、`deploy`、`node add` 或 `relay add` 变更它。

如果无法读取访问配置设置，`plan` 会保留已编译的计划，在 `observation_errors` 中列出不可用的证据，并以代码 `3` 和错误 `MERIDIAN_PLAN_EVIDENCE_UNAVAILABLE` 退出。只有集群从未向服务发送命名访问配置时，应用和导入才可跳过不可用的访问审核。部署应用校验通过后，Meridian 会在首次发送包含命名访问配置的设置请求之前，立即保存 `access_profiles_used: true`。请求失败、响应丢失或删除最后一个访问配置都不会清除记录。仅将访问配置保存到拓扑中不算使用过；没有该标志的旧文件，只要已保存的拓扑包含命名访问配置，仍视为使用过。旧副本被拒绝时，不会保存提议或已忘记服务器的记录。一旦发送过访问配置，无法获取审核证据时，应用和导入会以可重试的代码 `3` 退出；请恢复控制服务访问后重试。导入预览始终需要服务的实时证据。

设置命令（包括 `--restart` 和 `--intent`）及所有应用命令，都会在保存拓扑或写入服务器前，将访问配置 ID 和授权声明与服务核对。存在差异时，请使用 `meridian profile` 或 `meridian fleet import` 修改，或通过 `meridian apply` 审核已保存的修改。协议或中继伪装名称变化可以改变同一个 `exit:`、`gateway:` 授权所涵盖的连接，由相应拓扑命令审核。初始化要求服务尚无声明指纹、命名访问配置和非 `default` 成员关系。在访问配置设置请求之前中断的初始化，可以通过 `meridian setup --yes` 继续，即使控制服务凭据已经保存。如果声明可能已发送到服务，重试前必须先恢复服务访问。

### meridian apply

应用 `cluster.yml` 中已审核的拓扑到你的服务器。应用显示计划哈希和资源计数，要求确认，然后应用它显示的确切计划，带检查点。中断的应用从停止的地方恢复。

```
meridian apply [--yes] [--forget-unreachable] [--json]
```

| 标志 | 默认值 | 说明 |
|------|---------|-------------|
| `--yes`, `-y` | | 跳过确认 |
| `--forget-unreachable` | | 被移除的服务器无法通过 SSH 连接（被封锁或已删除）时，忘记其上部署的内容，而不是让清理失败；在你删除它之前，它会继续为原有用户提供服务 |
| `--json` | | 将最终应用结果作为 `meridian.output/v1` 信封发出 |

JSON `data` 包含 `plan_hash`、`generation` 和 `actions[]` 带 `status: "converged" | "applied" | "failed" | "unknown" | "skipped"`。JSON 模式永不提示：没有 `--yes` 它返回 `MERIDIAN_CONFIRMATION_REQUIRED` 带计划哈希并退出 `2`。失败的资源退出 `3`；修复原因并再次运行应用。如果远程变更后本地状态无法保存，应用退出 `3` 并说明；修复 `~/.config/meridian` 权限，然后再次运行 `plan` 和 `apply`。

删除同样会被应用：离开拓扑的所有内容（协议路径、出口、中继、路由网关）在计划中剩下的所有内容收敛后被删除，`plan` 首先列出它们。控制服务器只能通过 `meridian teardown` 删除，或通过 `meridian restore` 迁移。

每次应用都会在控制服务中记录为一个修订（见 `meridian fleet history`），并在运行期间在那里持有租约，因此两台机器永远不会同时应用。

### meridian client

`client set NAME --profile PROFILE` 在服务预览后替换配置成员关系；为每个需保留的配置重复 `--profile`。`--dry-run` 只预览，JSON 写入需要 `--yes`。限额、备注或语言请单独修改。`client bulk profiles --set-profile PROFILE` 使用其他批量操作相同的筛选及固定提交机制，包括可重复的 `--client`、`--search`、`--tag` 和 `--profile`。


以下时间安排选项适用于 `client add` 和 `client set`。初始设置仅在创建时应用，后续 apply 会保留管理员修改。`client show` 的 JSON 包含类型明确的字段和服务计算的 `schedule`。`client set --dry-run` 返回 `data.schedule_preview` 与 `applied: false`；JSON 模式保存时间安排需添加 `--yes`。`client extend --days N` 对待激活账户只增加有效天数，不开始计时；激活后延长到期时间，并开始新一轮续期。

| 选项 | 含义 |
| --- | --- |
| `--reset-day N\|default` | 每月指定日 1–31；default 使用创建日 |
| `--duration DAYS\|none` | 首次产生流量后 1–3650 天；none 清除有效期 |
| `--renew-days DAYS` | 每 1–3650 个 UTC 天续期 |
| `--renew-months MONTHS` | 每 1–120 个日历月续期 |
| `--renewals N\|unlimited` | 1–10000 次续期；unlimited 移除上限 |
| `--no-renew` | 关闭自动续期 |
| `--dry-run` | 预览日期，不保存 |
| `--yes` | 确认时间安排修改 |

使用 `--devices unlimited`（或 `0`）可让此人不受默认设备上限约束。`--devices default` 则恢复服务器默认上限；面板中提供两个独立选项。API 中 `device_limit: 0` 表示不限，`null` 表示继承默认值。隐私级别仍然生效。Remnawave 迁移会保留每人的设备上限，包括零，但不会导入设备登记记录。

管理连接的人。

```
meridian client add NAME [NAME...] [--limit SIZE] [--reset PERIOD] [--expires DATE] [--devices N|unlimited|default] [--reset-day N|default] [--duration DAYS|none] [--renew-days DAYS] [--renew-months MONTHS] [--renewals N|unlimited] [--no-renew] [--json]
meridian client show NAME [--connections] [--json]
meridian client preview NAME [--user-agent UA] [--accept TYPE] [--suffix SUFFIX] [--json]
meridian client usage NAME [--days N] [--json]
meridian client list [--profile PROFILE] [--attention] [--tag TAG|none] [--json]
meridian client set NAME [--profile PROFILE] [--limit SIZE] [--reset PERIOD] [--expires DATE] [--devices N|unlimited|default] [--reset-day N|default] [--duration DAYS|none] [--renew-days DAYS] [--renew-months MONTHS] [--renewals N|unlimited] [--no-renew] [--note TEXT] [--tag TAG|none] [--language en|ru|fa|zh|default] [--dry-run] [--yes] [--json]
meridian client reset-traffic NAME [--json]
meridian client extend NAME --days N [--json]
meridian client devices NAME [--remove ID | --clear] [--json]
meridian client enable NAME [--json]
meridian client disable NAME [--json]
meridian client reissue NAME [--cut-off] [--yes] [--json]
meridian client rotate-credentials NAME [--cut-off] [--yes] [--json]
meridian client remove NAME [--cut-off] [--yes] [--json]
meridian client remove NAME... [--dry-run] [--yes] [--json]
```

| 标志 | 默认值 | 说明 |
|------|---------|-------------|
| `--days N` | 30 | `client usage` 或 `fleet usage` 的 UTC 天数，1–730，受已保存保留时间限制 |
| `--json` | | 将结果作为 `meridian.output/v1` 信封发出（所有客户端命令） |
| `--attention` | 关闭 | `client list`：仅显示需要关注的用户，并列出原因 |
| `--limit SIZE` | 无 | 流量限额（`client add`、`client set`）：`500MB`、`50GB`、`1.5TB`；`none` 或 `0` 取消限额。单位按二进制计算（1 GB = 1024³ 字节），与控制服务一致 |
| `--reset PERIOD` | never | 已用流量何时从零重新计算：`day`、`week`、`month`（自然月）、`month_rolling`（按月指定日）或 `never` |
| `--expires DATE` | never | 访问何时结束：`YYYY-MM-DD`（当天结束时，UTC）、ISO 时间如 `2026-12-31T18:00:00+03:00`（不带时区偏移的时间按 UTC 计），或 `never`。必须是将来的时间 |
| `--yes`, `-y` | | 确认 `client reissue` 或 `client remove`；`--json` 需要 |

**`client add`** — 通过控制服务立即创建人员及其初始设置，并输出连接页面和订阅 URL。无需 apply 或 SSH。名称可使用任何文字；服务在需要时分配拉丁用户名。批次中任何人员创建前都会拒绝已有名称。

**`client show`** — 打印连接页面、订阅 URL、状态、相对限额的流量及其重置周期、到期时间和最后在线时间。**每个人的订阅 URL 同时也是连接页面的地址。**

`--connections` 还会按订阅顺序打印每个连接的名称、协议和含有凭据的 URI，然后列出 Xray JSON、Mihomo 和 sing-box 的指定格式链接。JSON 将此视图放在 `data.connections` 中；凭据字段仅在本次命令的最终输出中显示。请勿将这些链接或二维码放入日志或共享报告。

首次记录的流量时间和最近报告流量的节点来自已接受的计数增长（JSON 中的 `first_traffic_at` 和 `last_traffic_node`）。升级前的首次使用时间可能未知；这些仅是汇总数据，不包含会话或客户端地址。

**`client list`** — 列出服务中的所有人员及其状态、流量、到期和活动。JSON 返回 `data.summary` 和 `data.clients[]`；不再包含所有权标志。

`client list --attention` 仅显示七天内到期（包含当前时刻）、已用流量达到限额的 80%，或创建超过三天且从未记录过流量的用户。原因列说明每行；JSON 包含 `clients[].attention_reasons`，汇总数量仅统计筛选后的用户。导入的历史流量即使日期未知，以及重置过的流量周期，都不会被误判为从未使用。 另一个原因 **已停止使用**（`stopped`）会标记曾使用服务、但超过三天没有新流量的用户。**尚未使用**（`unused`）仍是独立原因。API 参数 `stopped_days` 可独立设置为 1–365 天，默认 3 天；`unused_days` 的范围和默认值保持不变。周期重置不会抹去这些证据，且无需启用每日历史。导入用量缺少最后活动时间时，不会猜测用户已停止使用。

`GET /api/attention` 需要 `read` 权限，也允许已登录的所有者访问。返回 `observed_at`、`thresholds`、含用户名和原因的 `people[]`，以及含节点 ID 和原因的 `nodes[]`。节点问题包括离线或尚未联系服务的 agent、配置应用失败，以及报告为 `degraded` 或 `unhealthy` 的健康状态。可选参数为 `expiry_days`（1–30，默认 7）、`quota_percent`（1–100，默认 80）和 `unused_days`（1–365，默认 3）。关注列表直接计算，不保存警告标记、会话、地址或设备数据。

**`client set`** — 修改客户端的流量限额、重置周期或到期时间；只修改你传入的选项，至少需要一个。因限额或到期被停用的客户端（状态 `limited` 或 `expired`），只要新的值允许，就能重新连接。修改立即生效，应用永远不会改动它们。无效的值会在 Meridian 连接任何地方之前以 `2` 退出。带 `--json` 时，在 `data.client` 中返回控制服务当前的客户端信息，包括 `traffic_limit_bytes`、`traffic_reset` 和 `expires_at`（为空表示永不到期）。

**`client reset-traffic`** — 让客户端的已用流量从零开始计算，与进入新周期相同；因限额被停用的客户端可以重新连接。

**`client extend`** — 从当前时间和原到期时间中较晚者起增加 1–3650 个完整日；未设到期时间则从现在起算。必须提供 `--days N`。计算和限制检查在同一个服务事务中完成，因此并发的延长操作都会累加。已到期用户可以恢复访问，但管理者的禁用设置和流量限额仍然有效。JSON 在 `data.client` 中返回实际状态和到期时间。

**`client enable` / `client disable`** — 恢复或暂停访问。每个节点应用变更后会阻止新连接。禁用持续到执行 `client enable`；应用配置不会撤销禁用。

**`client rotate-credentials`** — 需要更换连接凭据并保留链接时，执行 `meridian client rotate-credentials NAME --yes`。它生成新的 VLESS UUID 和 Hysteria2 密码，保留订阅令牌、页面 URL、设备登记、状态、限额、到期时间、流量、备注、标签和语言。应用下次刷新订阅时获取新密钥；请用户立即刷新。各节点应用变更后会阻止旧身份的新数据流。若订阅 URL 本身泄露，请使用 `client reissue`；该命令签发新 URL 并清除设备登记。

网页面板为每位用户提供**更换连接密钥**，使用与 CLI 相同的服务操作。 JSON 模式需要 `--yes`，结果 `client-rotate-credentials` 包含凭据代次和每个节点的 `flow_blocks`。可选 `--cut-off` 也结束现有数据流；确认前会说明重置入站或重启整个节点核心的影响。

**`client reissue`** — 在链接泄露后替换客户端的链接。控制服务生成新的订阅 ID 和新的密钥，因此旧的订阅 URL、连接页面和链接全部失效。Meridian 打印新的订阅 URL，它同时打开新的连接页面。状态、限额和到期时间保持不变。除非 `--yes`，否则要求确认；不属于你的客户端的名称会被拒绝。

**`client remove`** — 确认后通过服务立即删除人员（JSON 使用 `--yes`）。允许删除最后一人。多个名称使用一次冻结批量预览和原子提交；`--dry-run` 不写入。`--cut-off` 仅限单人。`--proposal` 已退役；请指定名称。

**`client usage`** — 显示控制服务中任何人员（含网页面板添加者）的每日上传、下载及总字节数。须在[隐私](/zh/privacy/)中开启每日历史；否则退出码为 `2`，并提示启用命令。历史开启时，`client show` 附最近七个 UTC 天（JSON 的 `data.usage`，关闭时为 `null`）。空白日期表示无记录的流量，不会补算过去用量。

**`client devices`** — private 显示数量，full 显示设备详情；off 不读取设备。`--json` 返回 `username`、`level`、`count`、有效 `limit`、`devices` 和 `removed`。`--remove ID` 或 `--clear` 清除登记而不撤销凭证；重复操作报告零条删除。也可通过 CLI 查看和清除网页面板添加的用户的设备登记。`client set --devices N` 设置上限，`--devices default` 使用集群上限。参见[设备限制](/zh/client-management/#限制设备数量)。重新签发链接会清除全部设备登记并保留上限。

人员在控制服务中立即添加或删除，无需 apply 或 SSH。名称可使用任何文字。精确用户名优先；否则用户名或显示名称的不区分大小写匹配必须唯一。歧义会被拒绝。批量添加在首次写入前检查所有名称，然后逐人报告服务请求结果。已有名称会被拒绝。

禁用、到期、达到流量上限、删除用户及更换连接凭据，会阻止已撤销身份的新 TCP 数据流和 UDP 会话，包括已认证的 Hysteria2 QUIC 连接或 VLESS mux 连接上的新数据流。其他用户的会话保持连接。用户详情页和 `GET /api/users/{username}/flow-blocks` 按节点返回 `blocked`、`pending_node` 或 `agent_too_old`。尚未确认的节点在收到并应用变更前可能继续使用旧配置；控制服务不可用时也如此。使用 `meridian apply` 更新旧节点 agent。事件只记录节点和结果，不记录连接地址或设备数据。

撤销前开始的 TCP 流、Hysteria2 UDP 会话或 VLESS XUDP 会话，可能继续直到结束。固定版本的核心没有关闭单个用户会话的接口。`client remove`、`client reissue` 和 `client rotate-credentials` 的 **`--cut-off`** 会等待凭据变更应用。确认时会逐个节点说明范围：核心重启会让使用该节点任意 Xray 入站或桥接连接的所有用户重连；入站重置只影响列出的入站。如果重置失败，回退的核心重启会影响该节点所有入站与桥接连接。VLESS 节点使用核心重启；仅使用 Hysteria2 的节点重置相关入站。JSON 在 `data.cut_off` 下返回 `done`、`core_restart`、`failed` 或 `timed_out`。最多等待五分钟；失败退出码为 `4`，超时为 `3`。网页面板为在面板中添加的用户提供相同的删除、重新签发与凭据轮换选择。

私人字段：`client set NAME --note TEXT --tag TAG` 只更改指定的字段。备注最多 500 个纯文本字符，支持换行；`--note ""` 清除备注。标签使用 1–16 个拉丁字母、数字或下划线，保存为大写；`--tag none` 清除标签。`client show` 显示这两个字段，`client list --tag TAG` 筛选标签列（`none` 选择没有标签的人）。读取和编辑需要 people/admin 权限。网页面板编辑相同字段；应用配置保留它们，加密快照保存它们。参见[私人备注和标签](/zh/client-management/#私人备注和标签)。

`client preview NAME [--user-agent UA] [--accept TYPE] [--suffix SUFFIX]` 解释格式选择及省略原因，不泄露凭据。User-Agent 最多 512 个 Unicode 字符，Accept 最多 256 个字符，均为单行临时输入。`--suffix` 提供现有格式 URL 后缀；匹配的自定义格式或拒绝规则优先。JSON 返回 `subscription-preview`；API 为需要 read 权限的 `POST /api/subscription/preview`。

#### 经审核的批量更改

`client list` 返回前 100 个匹配人员。`--limit 1–500` 设置页面大小，`--cursor VALUE` 继续同一查询。JSON 新增 `total`、`facets` 与可选的 `next_cursor`，摘要针对返回页面。`client bulk ACTION` 使用相同查询，随后冻结预览、显示表格、确认并原子提交。`--dry-run` 仅预览，JSON 提交和撤销需要 `--yes`。精确 `--client USERNAME` 不能与筛选合用。使用 `client bulk receipt ID` 读回执，使用 `client bulk undo ID` 撤销。提交回复丢失时读取回执确认结果。

`client list --profile PROFILE` 与 `client bulk ACTION --profile PROFILE` 按已分配的访问配置筛选，包括 `default`；`client bulk profiles --set-profile PROFILE` 指定要分配的配置（与 `--tag` / `--set-tag` 一致）。JSON 包含考虑其他筛选的 `facets.profile` 计数和每行已保存的 `profiles`。属于多个配置的人员在每个配置中各计一次，在列表中只出现一次。空计数键表示不受当前配置筛选影响的所有匹配人数。格式有效但未知的配置 ID 没有匹配结果；格式无效的 ID 在访问服务前被拒绝。

提交或撤销回复丢失时，会读取回执核实结果；只有回执记录已撤销时，才会报告撤销成功。控制台保留更新后的回执，并在重新打开时再次读取。`client bulk undo ID --dry-run` 不发送写入请求，只检查操作是否可撤销、尚未撤销且仍在撤销期限内；最终撤销还会检查人员当前状态和入站容量。

JSON 筛选计数对所有有效标签均保持整数，包括 `TOKEN` 和 `API_KEY`。

批量预览以已执行到期和流量重置规则后的状态为更改前状态。操作未改变任何字段时计为未更改。提交时会重新检查所有选定人员，包括删除目标；限制或计划发生变化时，拒绝消息会列出需要重新预览的人员。流量重置使用提交时间，撤销会保留预览前已经到期的规则结果。

撤销先写入原始设置，再按提交时相同的规则执行到期和配额限制。事件会区分手动启用访问与调整限制后恢复访问。生成节点配置前，撤销会检查当前受管理入站的容量；拒绝时，人员记录和回执均保持原状。

| 命令 | 审核的更改 |
|---|---|
| `meridian client bulk extend --days 7` | 延长有效期或待使用时长 |
| `meridian client bulk expiry --expires never` | 设置或清除到期时间 |
| `meridian client bulk quota --limit 50GB --reset month --reset-day 15` | 设置或清除配额与重置策略 |
| `meridian client bulk reset-traffic` | 重置周期流量（不可逆） |
| `meridian client bulk enable` | 按有效状态启用 |
| `meridian client bulk disable` | 停用 |
| `meridian client bulk tag --set-tag none` | 设置或清除标签 |
| `meridian client bulk devices --devices unlimited` | 设置设备限制 |
| `meridian client bulk renewal --renew-days 30 --renewals 5` | 设置或清除续期 |
| `meridian client bulk profiles --set-profile PROFILE` | 替换访问配置成员关系（为每个要保留的配置重复 `--set-profile`） |
| `meridian client bulk remove` | 通过服务的冻结预览和提交原子移除用户 |
| `meridian client bulk undo ID` | 十分钟内撤销可逆字段 |
| `meridian client bulk receipt ID` | 读取持久回执 |

共享筛选：`--search TEXT`、`--status STATUS`、`--tag TAG`、`--profile PROFILE`、`--expiring-within DAYS`、`--quota-at-least PERCENT`、`--never-used`、`--attention`、`--attention-reason REASON`、`--lifecycle STATE`、`--sort name|usage|expiry|activity` 与 `--order asc|desc`。`--attention` 匹配任何原因，不能与 `--attention-reason` 同用。周期状态：`pending`、`renewing`、`fixed`、`unlimited`。先按忽略大小写的显示名称，再按完整用户名排序。规则见[客户端管理](/zh/client-management/)。

批量预览将所选人员和行版本冻结十分钟。提交在一个事务中应用所有审核的更改，并返回不含备注或凭据的持久回执。可逆修改可在十分钟内撤销一次；删除和流量重置不可逆。所有人员都由服务管理。

先运行 `meridian client remove sample-a sample-b --dry-run --json` 预览，再运行 `meridian client remove sample-a sample-b --yes --json` 提交。拒绝确认不会写入。允许零人员；`meridian test` 没有活跃人员时报告证据不可用（退出码 3）。`--proposal` 已退役。使用单人 `client remove NAME --cut-off` 披露并关闭已有会话；否则先前传输可能继续。

`meridian client bulk extend --months 1 --client sample-a --dry-run --json`

`meridian client bulk renewal --renew-months 1`

`meridian client bulk renewal --no-renew`

`meridian client bulk disable --tag TRIAL_7 --yes --json`



```bash
meridian client routing NAME [POLICY] [--inherit] [--dry-run] [--yes] [--json]
```

**`client routing`** — 读取或覆盖单人的客户端路由策略（`--inherit` 清除个人覆盖）；用 `--dry-run` 预览、`--yes` 保存。优先级、格式支持与权限见[分流路由](/zh/split-routing/)。



### meridian privacy

选择控制服务保存哪些信息。设备限制和每日历史默认均关闭；应用服务器组配置不会改变这些设置。[隐私](/zh/privacy/)说明每个级别保存什么，以及服务器被夺取后的后果。

```bash
meridian privacy [--json]
meridian privacy show [--json]
meridian privacy set [--devices off|private|full] [--device-limit N] [--history off|daily] [--history-days N] [--yes] [--json]
```

| 选项 | 默认 | 描述 |
| --- | --- | --- |
| `--devices LEVEL` | 不变 | `off`、带密钥指纹 `private` 或设备详情 `full` |
| `--device-limit N` | 不变（初始 3） | 未设置个人上限时使用的默认上限，1–100 |
| `--history LEVEL` | 不变 | `off`：累计总量和最后活跃；`daily`：人员和服务器的 UTC 每日总量 |
| `--history-days N` | 不变（初始 90） | 保留 7–730 个 UTC 天，含今天 |
| `--yes`, `-y` | | 跳过确认；JSON 变更必须提供 |
| `--json` | | 输出 `meridian.output/v1` envelope |

单独运行 `privacy` 等同于 `privacy show`：显示设置、隐私说明和最近 50 次变更。`set` 只更改传入选项，说明提高级别会保存什么、降低级别会删除什么，并要求确认。相同值不会产生变更。JSON 的 `data` 包含设置和变更；`set` 还报告 `deleted` 中的删除记录数和 `rekeyed_devices` 中的转换数。日志保存令牌名称、`owner` 或 `root`、时间和前后值。恢复后清空私密设备记录，因为指纹密钥永远不包含在快照中。

### meridian profile

任何非 `default` 成员关系都需要审核，即使服务中的访问配置映射和声明指纹都已缺失。预览和设置写入会拒绝遗漏用户仍所属配置的映射。请通过已审核的修改恢复缺失配置，或先将相关用户分配到其他配置。

审核每个配置允许的出口与路径。`default` 始终允许全部访问，不能编辑或删除。

```bash
meridian profile add limited --grant exit:main --dry-run --json
meridian profile add limited --grant exit:main --yes --json
meridian profile set limited --grant inbound:main:main-reality --yes
meridian profile set limited --empty --yes
meridian profile list --json
meridian profile remove limited --dry-run --json
meridian profile remove limited --yes --json
```

重复 `--grant` 可组合 `exit:`、`gateway:`、`inbound:` 和 `endpoint:` 引用。`set` 替换整个授权列表，`--empty` 清空授权。预览列出获得或失去访问的用户、共享入站及会话断开范围。配置仍有成员时无法删除，须先调整成员关系。apply 保留现有成员关系、密钥和 URL。启用配置后，`plan`、`apply` 和部署导入都包含相同的访问预览。

### meridian server

管理保存的 SSH 服务器（`~/.config/meridian/servers.json`）。

```
meridian server add [USER@]IP[:PORT]|local [--name NAME] [--user USER] [--ssh-port PORT]
meridian server list [--json]
meridian server billing SERVER [--allowance SIZE] [--reset-day DAY] [--provider TEXT] [--pay-on DATE] [--pay-every month|year|none] [--dry-run] [--yes] [--json]
meridian server remove NAME_OR_IP [--yes]
```

| 标志 | 默认值 | 说明 |
|------|---------|-------------|
| `--name NAME` | (无) | 服务器的显示名称 |
| `--user/-u USER` | root | SSH 用户 |
| `--ssh-port PORT` | 22 | SSH 端口 |
| `--yes`, `-y` | | 跳过删除确认（`server remove`） |

`server add local` 会保存当前这台机器；之后的命令会直接在本机上运行，而不通过 SSH。名称和地址必须唯一；`server add` 遇到冲突时会报错拒绝，而不会改写已有服务器。`server remove` 仅删除已保存的连接配置，只要该服务器仍在拓扑中承担角色就会拒绝删除。

控制服务保存已声明服务器的流量额度和付款日期。`server billing SERVER` 接受已保存的服务器名称、连接配置 ID 或地址。省略的选项保留原值；不带选项时读取当前设置。`server list --json` 返回已保存的连接配置、`metadata` 和计算得到的下次付款日期。控制服务不可用时，仍会列出已保存的服务器，但不会显示当前额度和付款信息。

| 服务器设置 | 默认值 | 含义 |
|---|---|---|
| `--allowance SIZE` | 未设置 | 每月流量限额，例如 `20TB` 或 `50GB`；`none` 取消限额。与用户配额一样，1 GB 等于 1,073,741,824 字节 |
| `--reset-day DAY` | 1 | UTC 时间每月第 1–31 天的零点；较短月份使用最后一天 |
| `--provider TEXT` | 空 | 单行纯文本，最多 80 个字符；`none` 清除名称 |
| `--pay-on DATE` | 未设置 | YYYY-MM-DD，也可填写已过期的单次付款日期；`none` 同时清除日期和重复周期 |
| `--pay-every PERIOD` | none | `month`、`year` 或 `none`；重复付款需要指定日期 |
| `--dry-run` | | 审阅变更，暂不应用 |
| `--yes`、`-y` | | 应用已审阅的变更并跳过确认；JSON 模式或没有终端时必须使用 |
| `--json` | | 为 `server list` 或 `server billing` 输出 `meridian.output/v1` 信封 |

```bash
meridian server billing edge --allowance 20TB --reset-day 15 --provider "示例服务商" --pay-on 2026-11-15 --pay-every month --dry-run --json
meridian server billing edge --allowance 20TB --reset-day 15 --yes
meridian server billing edge --allowance none --pay-on none --yes
```

启用额度或更改重置日时，控制服务从保存设置的那一刻开始计量。本周期此前的用量未知。仅更改额度大小、服务商或付款日期会保留周期用量。每月和每年的付款日期在读取时计算：原日期按 UTC 过去后，自动选择下一次，并在较短月份和闰年之后恢复原始基准日。单次日期过期后保持逾期状态。移除服务器的最后一个角色会删除其信息；迁移出口时，信息仍属于原物理服务器。额度与提醒用于提示，不会阻止流量。

### meridian node

管理出口服务器。第一个服务器用 `meridian setup`（或 `meridian deploy`）设置；用 `meridian node add` 添加更多出口。

```
meridian node add [USER@]IP[:PORT] [flags]
meridian node list [--json]
meridian node set EXIT [flags]
meridian node restart NODE [--core|--all] [--yes] [--json]
meridian node remove NAME_OR_IP [--yes] [--force] [--forget-unreachable]
meridian node replace EXIT [USER@]NEW_IP[:PORT] [--name NAME] [--yes] [--forget-unreachable]
meridian node sni EXIT NEW_SNI [--self-steal] [--yes]
meridian node telegram-proxy EXIT [DOMAIN] [--auto] [--carrier MODE] [--remove] [--yes]
```

| 标志 | 默认值 | 说明 |
|------|---------|-------------|
| `--name NAME` | (自动) | 节点的友好名称 |
| `--user USER` | 已保存或 root | 节点上的 SSH 用户 |
| `--ssh-port PORT` | 已保存或 22 | 节点的 SSH 端口（`node add`、`node replace`） |
| `--sni`, `-s HOST` | (自动) | 此节点的 Reality 伪装目标（不指定时优先选择节点同子网内的网站，否则为 `www.google.com`） |
| `--domain`, `-d DOMAIN` | (无) | 节点域名：XHTTP 迁移到该域名上并新增 WSS，二者都经由 Cloudflare CDN；Hysteria2 使用其证书 |
| `--no-domain` | 关 | `node set`：清除出口域名并回退到其 IPv4 地址（移除 WSS） |
| `--self-steal` / `--no-self-steal` | 关 | `node add`：用指向该节点的你自己的域名（`--sni`，否则 `--domain`）伪装。`node sni` / `node set`：由出口自身提供 Reality SNI（`--no-self-steal` 切回借用公开网站） |
| `--warp` / `--no-warp` | 关 | `node set`：默认将出口全部流量经由 Cloudflare WARP 路由 |
| `--geo-block` / `--no-geo-block` | 关 | `node set`：在此出口屏蔽俄罗斯目的地 |
| `--block-bittorrent` / `--no-block-bittorrent` | 关 | `node set`：通过 Xray 原生协议嗅探在此出口拦截识别到的 BitTorrent 连接 |
| `--egress-address IP` | (主机默认) | `node set`：出口主机上用于 Xray `direct` 出站（`sendThrough`）的源 IPv4/IPv6 地址；应用前会在主机接口上校验 |
| `--no-egress-address` | 关 | `node set`：清除自定义出站地址，恢复使用主机默认出站地址 |
| `--hysteria2` / `--no-hysteria2` | 开 | `node set`：启用或禁用此出口上的 Hysteria2 UDP 路径 |
| `--fingerprint FP` | chrome | `node set`：uTLS 指纹（`chrome`、`firefox`、`safari`、`ios`、`android`、`edge`、`random`、`randomized`） |
| `--dry-run` | 关 | `node set`：仅预览变更和审核哈希，不执行应用 |
| `--telegram-proxy-domain DOMAIN` | (无) | `node add`：指向此出口的专用仅 DNS 域名，用于可选的 [Telegram WEB 代理](/zh/telegram-proxy/)（`telemt` WEB 模式），或填 `auto` 使用无需域名的快速测试 `sslip.io` 地址 |
| `--telegram-proxy-carrier MODE` | https | `node add`：Telegram WEB 代理传输载体（`https`、`https-lanes`、`websocket`、`websocket-lanes`） |
| `--auto` | 关 | `node telegram-proxy`：无需域名，自动使用 `sslip.io` 快速测试地址（共享 Let's Encrypt 限额，且绑定当前服务器 IP） |
| `--carrier MODE` | https | `node telegram-proxy`：传输载体（`https`、`https-lanes`、`websocket`、`websocket-lanes`） |
| `--remove` | 关 | `node telegram-proxy`：关闭并移除此出口上的 Telegram WEB 代理 |
| `--country CC` | 地址注册机构 | 显示在连接名称中的国家；注册机构信息有误时（任播或租用地址段）请手动指定 |
| `--yes` | | 跳过确认提示 |
| `--forget-unreachable` | | `node remove`, `node replace`: 被移除的服务器无法通过 SSH 连接（被封锁或已删除）时，忘记其上部署的内容，而不是让清理失败；在你删除它之前，它会继续为原有用户提供服务 |
| `--force` | | `node remove`：同时删除指向此出口的中继链 |
| `--json` | | 将 `node list` / `node set` / `node restart` 作为 `meridian.output/v1` 信封发出 |

**`node add`** — 通过 SSH 连接，将服务器作为出口加入拓扑，并应用已审核的计划（系统加固、节点 agent 和 Xray、向控制服务注册）。对已添加的服务器再次运行并传入 `--name` 或 `--country` 可原地更新其显示名称或国家代码。现有客户端会在下次订阅刷新时收到新出口。

**`node list`** — 列出节点及其 agent 的实时状态、版本和流量。如果控制服务无法访问，已配置的节点会显示为 `unknown`，命令以退出码 `3` 结束。

**`node set`** — 查看或修改已部署出口节点的设置，无需重新注册节点或轮换 Reality 密钥。不带选项时显示当前设置；省略的选项保持原值。`--name` 设置显示名称（传 `""` 重置为出口 ID），用于 `node list`、网页面板和订阅备注，同时保留内部 `node_id` 和流量历史。`--country`、`--domain` / `--no-domain`、`--sni`、`--self-steal` / `--no-self-steal`、`--warp` / `--no-warp`、`--geo-block` / `--no-geo-block`、`--block-bittorrent` / `--no-block-bittorrent`、`--egress-address` / `--no-egress-address`、`--hysteria2` / `--no-hysteria2` 和 `--fingerprint` 均通过标准审核流程应用（可用 `--dry-run` 预览）。

**`node restart`** — 向节点 agent 发送签名命令，并等待服务就绪。默认或 `--core` 重启 Xray（`netcore`）；`--all` 逐一重启当前节点文档管理的所有运行中服务。每个服务重启时，其现有连接都会中断。`--core` 和 `--all` 互斥；`--json` 需要 `--yes`。JSON 在 `data.nodes[]` 中保留各条命令及节点的 `done`、`failed` 或 `timed_out` 结果。失败退出码为 `4`，等待五分钟后超时的退出码为 `3`。网页面板的服务器视图提供 **重启 Xray** 按钮，并展示相同的重连提示和执行结果。

重启核心、重置入站及其回退重启，都要求当前持有的文档已应用，并且磁盘上的 `core.json` 与该文档渲染出的凭据完全一致。文档尚未应用或配置过旧时，会在重启或重置核心前返回可重试的失败。先执行 apply，再提交新命令；重复使用同一命令 ID 会返回已保存的结果。

**`node remove`** — 从拓扑中移除一个出口或路由网关。它会列出将被删除的所有资源（节点记录和文档、其 agent 和 Xray、防火墙规则、客户端接入点），请求确认后原样执行该审查计划；服务器本身仍保留在已保存的服务器列表中。控制服务器不能通过此命令移除（请使用 `meridian teardown`）；仍有中继指向该出口时也会拒绝（请先移除中继或传入 `--force`）；有路由网关经由该出口接入集群，或移除后会破坏拓扑（例如导致出口池为空或失去默认出口）时同样会拒绝。绑定到被移除网关的路由规则会一并删除。

**`node replace`** — 将一个出口移到另一个服务器。`EXIT` 是出口 ID 或其服务器的保存名称或 IP；新服务器使用与 `node add` 相同的目标语法（保存的名称或 `local` 也可用）并像 `server add` 一样被保存。出口保留其 ID、Reality 密钥、协议路径、SNI、WARP 和地理设置以及指向它的每个中继，所以中继用户保持工作，直接用户在下一次订阅刷新时获得新地址。审查列出将部署在新服务器上的内容以及在旧服务器上清理的每个资源（agent 和 Xray、nginx 文件、防火墙规则和证书）；保存的服务器保留。对于控制服务器拒绝（移动它会改变每个订阅 URL；丢失时请使用 `meridian restore`），以及对于已经有角色的新服务器拒绝。

**`node sni`** — 为出口的 Reality 路径设置新的伪装 SNI。`EXIT` 是出口 ID 或其服务器的保存名称或 IP。它拒绝 `apple.com`、`icloud.com` 名称和 `www.microsoft.com`，通过 SSH 检查出口能否以 TLS 1.3 和 HTTP/2 访问新站点，显示审查（跟随出口 SNI 的中继、保留自己 SNI 的中继、基于该路径的路由网关以及将清理的内容），确认后应用。旧名称会被替换而不是并存：应用在下次订阅刷新（每 6 小时）或手动刷新时切换，在此之前无法通过 Reality 连接。XHTTP、WSS 和 Hysteria2 不变。当 `meridian test --probe` 报告伪装 SNI 被封锁时使用。使用 `--self-steal` 时，`NEW_SNI` 是你拥有的域名：它不做可达性检查，而是检查该域名是否解析到出口（无法解析时停止，指向别处时警告），出口会为它申请 Let's Encrypt 证书并自己回应探测。

**`node telegram-proxy`** — 在现有出口上启用、更新或移除可选的 Telegram WEB 代理（`telemt` WEB 模式，服务名 `netweb`）。传入指向该出口的专用仅 DNS `DOMAIN`，或传 `--auto`（或字面值 `auto`）使用免配 DNS 的 `sslip.io` 快速测试地址（共享 Let's Encrypt 限额，且绑定当前 IP；随时可切回自有子域名）。用 `--carrier` 选择传输方式，用 `--remove` 停用并移除。详见 [Telegram WEB 代理](/zh/telegram-proxy/)。


### meridian relay

管理中继 — Realm TCP 转发器，给用户一个到国外出口的国内入口点。中继承载 Reality 流量。

```
meridian relay add [USER@]RELAY_IP[:PORT] --exit EXIT [flags]
meridian relay list [--exit EXIT] [--json]
meridian relay remove RELAY [--exit EXIT] [--yes] [--forget-unreachable]
meridian relay sni RELAY NEW_SNI [--exit EXIT] [--yes]
```

| 标志 | 默认值 | 说明 |
|------|---------|-------------|
| `--exit/-e EXIT` | (add 需要) | 出口服务器 IP 或名称 |
| `--name NAME` | (自动) | 中继的友好名称（如 "ru-moscow"） |
| `--port/-p PORT` | 443 | 中继服务器上的监听端口 |
| `--sni/-s HOST` | 出口的目标 | 此中继的 Reality 伪装目标；省略以使用出口的 |
| `--user/-u USER` | 已保存或 root | 中继服务器上的 SSH 用户 |
| `--ssh-port PORT` | 已保存或 22 | 中继服务器的 SSH 端口（`relay add`） |
| `--yes/-y` | | 跳过确认提示 |
| `--forget-unreachable` | | `relay remove`: 被移除的服务器无法通过 SSH 连接（被封锁或已删除）时，忘记其上部署的内容，而不是让清理失败；在你删除它之前，它会继续为原有用户提供服务 |
| `--json` | | 将 `relay list`（`data.relays[]`）作为 `meridian.output/v1` 信封发出 |

**`relay add`** — 添加单跳中继到拓扑并应用它。客户端在下次订阅刷新时接收它。若要让一台中继服务器同时服务多个出口，可为每个新增出口再次运行 `relay add` 并指定不同的 `--port`（Realm 直接转发原始 TCP、不读取 SNI，因此每台中继主机只有一个出口可使用 `443` 端口）。对于多于一跳的链，使用 `meridian setup`。

**`relay remove`** — `RELAY` 是中继服务器的 IP 或保存的名称，或中继链 ID。删除通过该服务器的每条链（用 `--exit` 缩小范围），列出将删除的内容（Realm 单元、防火墙规则、出口端侦听器、客户端接入点），确认，并应用审查的删除。服务器留在保存的服务器中。

**`relay sni`** — 为通过某服务器的中继链（或按 ID 指定的一条链；用 `--exit` 缩小范围）设置新的伪装 SNI。它拒绝与 `node sni` 相同的名称，检查出口能否访问该站点（中继自己的名称由出口上的 Reality 侦听器提供），审查、确认并应用。传入出口自己的 SNI 会让中继重新跟随出口。应用在下次订阅刷新时切换。

要检查中继的跳跃，运行 `meridian check RELAY`。

### meridian route

从出口将选定的目标通过 Cloudflare WARP、直接或不通过任何地方发送，领先于出口的默认出站。

```
meridian route add EXIT VALUE... --via warp|direct|block [--name ID] [--yes] [--json]
meridian route add EXIT --preset ai [--via warp|direct|block] [--name ID] [--yes] [--json]
meridian route list [EXIT] [--json]
meridian route remove EXIT ROUTE [--yes] [--json]
```

| 标志 | 默认值 | 说明 |
|------|---------|-------------|
| `--via ACTION` | 使用 `--preset` 时为 `warp`，否则 add 必填 | `warp`、`direct` 或 `block` |
| `--preset NAME` | | 用命名的目标集合代替 `VALUE`：`ai`（AI 服务） |
| `--name ID` | 预设名，或带编号的操作 | 路由 ID 显示在 `route list` 并由 `route remove` 使用 |
| `--yes/-y` | | 跳过 `route add` 和 `route remove` 的确认（使用 `--json` 时必需） |
| `--json` | | 发出 `meridian.output/v1` 信封（`data.override` 用于 add/remove，`data.exits[]` 用于 list） |

`EXIT` 是出口 ID、保存的服务器名称或 IP。每个 `VALUE` 是一个域名（包括子域名）、`geosite:NAME` 或 `geoip:NAME`；一个路由持有一种。

**`route add`** — 将路由添加到拓扑中的出口并应用它。路由按添加它们的顺序匹配。没有 WARP 的出口上的 `warp` 路由仅为该路由设置 WARP；其他流量保持直接。

**`route list`** — 显示每个出口的默认出站及其路由的匹配顺序。

**`route remove`** — 删除一个路由并应用更改；其目标遵循出口的默认出站。当出口上不再有任何内容使用 WARP（没有 `warp` 路由，也没有 `--warp`）时，应用更改会从服务器上移除 WARP 客户端。

### meridian fleet

基于实时控制服务的集群健康状态与资源清单、应用历史、升级，以及可编辑的集群文件。

```
meridian fleet status [--json]
meridian fleet inventory [--json]
meridian fleet history [--json]
meridian fleet events [--since ID] [--limit N] [--json]
meridian fleet usage [--days N] [--json]
meridian fleet routing [--json]
meridian fleet routing set POLICY [--dry-run] [--yes] [--json]
meridian fleet routing explain DESTINATION [--client NAME] [--format FORMAT] [--port PORT] [--network tcp|udp] [--protocol other|bittorrent] [--json]
meridian fleet response-rules test [--user-agent UA] [--accept TYPE] [--client NAME] [--suffix SUFFIX] [--json]
meridian fleet contact [--text TEXT] [--link LINK|none] [--dry-run] [--yes] [--json]
meridian fleet title [TITLE] [--dry-run] [--yes] [--json]
meridian fleet refresh [HOURS] [--dry-run] [--yes] [--json]
meridian fleet notice [--client NAME] [--json]
meridian fleet notice show [--client NAME] [--json]
meridian fleet notice set TEXT [--until WHEN] [--client NAME] [--dry-run] [--yes] [--json]
meridian fleet notice clear [--yes] [--json]
meridian fleet language [auto|en|ru|fa|zh] [--yes] [--json]
meridian fleet upgrade [--latest | --tested] [--yes]
meridian fleet export [--json]
meridian fleet import FILE [--dry-run] [--yes] [--forget-unreachable] [--json]
```

| 标志 | 默认值 | 说明 |
|------|---------|-------------|
| `--since ID` | 0 | `fleet events`：读取此游标之后的事件 |
| `--limit N` | 100 | `fleet events`：返回 1–2000 条事件 |
| `--days N` | 30 | `client usage` 或 `fleet usage` 的 UTC 天数，1–730，受已保存保留时间限制 |
| `--json` | | 将结果作为 `meridian.output/v1` 信封发出（`status`、`inventory`、`history`、`events`、`usage`、`routing`、`response-rules test`、`contact`、`title`、`refresh`、`notice`、`language`、`export`、`import`） |
| `--latest` | | 查找所支持主版本内更新的 Realm 与 `telemt`（Telegram WEB 代理）发行版；默认保留已测试或已选择的版本 |
| `--tested` | | `fleet upgrade`：跳过 GitHub；Realm 和 `telemt` 保持在已测试的版本或你已升级到的版本 |
| `--yes`, `-y` | | `fleet upgrade`、`fleet routing set`、`fleet notice set`/`clear`、`fleet import`：跳过确认 |
| `--dry-run` | | `fleet routing set`、`fleet notice set`、`fleet import`：显示变更和预览，不应用任何内容 |
| `--forget-unreachable` | | `fleet import`：忘记已移除且 SSH 端口无响应的服务器上部署的内容 |

**`fleet status`** — 控制服务健康状态、每个 agent 的最近报告及其是否已应用当前配置、中继监听端口以及客户端数量。没有用户不会降低健康状态；已禁用、达到限额或过期的客户端会正常统计，属于你的主动设置而非故障。中继监听端口可达只能证明 TCP 连通，因此未经完整验证的中继路由会使健康状态保持为 `unknown`；请用 `meridian test` 测试完整路径。退出码 `0` 表示健康，`4` 表示降级，`3` 表示未知。

`active` 列统计最近一次报告中流量有所增长的人数，报告采集时间显示在表格下方。迟到的旧报告不会覆盖较新的活跃数据。节点流量总计在计数器更换周期后仍会保留；`traffic_counting_since` 标记完整持久统计的起点，升级前仅补入仍保留的计数证据。

`GET /api/nodes/NODE` 返回持久保存的 `traffic_bytes`、最近报告的活跃统计窗口以及完整计数起点；可通过 `meridian api schema service-node-status` 查看其数据契约。

`fleet status --json` 也返回每个节点的当前 `capacity`：`status`、可为 `null` 的 `sample` 和 `values`、接收时间及样本年龄。未报告、不可用和过期数据都与实测零值区分。`GET /api/nodes/{node_id}/capacity?hours=24` 使用 `fleet.read` 读取当前、近期和小时数据，可选 1–168 个 UTC 小时区间。面板将 CPU、内存、主机网络速率与计入用户用量的流量分开显示；一小时内存样本、七天小时汇总和空白区间的说明见[隐私](/zh/privacy/)。

**`fleet inventory`** — 列出已配置的服务器、角色、节点和中继，并在控制服务可达时附带实时状态。绝不会输出 API 令牌或秘密路径。如果实时状态不可用，仍会显示已配置的清单并附带警告，命令以退出码 `3` 结束。要判断 `apply` 是否有待执行的变更，请使用 `plan --json`。

**`fleet history`** — 控制服务记录的每一次经过审核的应用，最新的在前：编号、时间、作者（机器的令牌名称；CLI 自身的令牌为 `root`，网页面板为 `owner`）、状态（`proposed`、`approved`、`applied` 或 `failed`）以及计划哈希的开头部分。`--json` 返回 `data.revisions[]`。

**`fleet events`** — 查看本地用户、令牌和隐私变更，以及节点离线和恢复事件。从 `--since ID` 之后按时间顺序显示（默认 `0`）。`--limit N` 返回 1–2000 条事件，默认 100 条。JSON 包含 `data.events[]`、`next_cursor` 和 `has_more`；继续读取时使用返回的游标。每条事件包含 UTC 时间、类型、执行者（令牌名称、`root`、`owner` 或 `system`）、对象，以及更改的字段名、令牌权限范围或隐私审计记录 ID 等简短详情。不会记录凭据、原始错误、客户端地址或设备数据。最多保留最近 180 天内的 2,000 条事件，并纳入快照。`GET /api/events?after=ID&limit=N` 需要 `read` 权限，也允许已登录的所有者访问。

自定义令牌的事件使用 CLI 当前语言显示实际权限名称；兼容预设令牌仍显示其权限范围标签。

**`fleet upgrade`**: 控制服务和节点 agent 升级到安装的 Meridian 版本，并保留节点身份。中继和 Telegram WEB 代理默认使用此版本 Meridian 测试过的 Realm 与 `telemt` 版本，或此集群此前选定的更高版本。只有指定 `--latest` 时才会在 GitHub 上查找同一主版本的新发行版。Meridian 保存所选版本，并按公布的 SHA-256 校验每个归档。命令先显示版本，确认后应用方案，再运行 `meridian check`。若无法读取版本，会在更改前以退出码 3 停止。

**`fleet routing`** — 从本地拓扑读取当前客户端路由策略，并解释两种选项。`ru-split`（默认）让匹配规则的俄罗斯目的地、私有地址和局域网直连；`full` 让互联网流量通过 VPN，包括俄罗斯目的地，同时保留私有地址和局域网直连。两者都会阻止 QUIC。 仅在 `ru-split` 下，Xray JSON 才会直连已识别的 BitTorrent 对等节点。`full` 下的公网对等连接通过 VPN。使用 `fleet routing set POLICY` 编辑拓扑、审核、确认并应用此次审核的内容。没有终端或使用 `--json` 时，更改需要 `--yes`；`--dry-run` 显示审核结果而不应用。JSON 返回 `data.client_routing`、`choices[]` 以及适用的审核和应用结果。应用会在下次刷新订阅或手动刷新后收到策略。网页面板在“设置”中只读显示策略。出口地理封锁单独设置；Base64 链接不携带路由规则。有关格式限制及如何在出口允许俄罗斯目的地，请参见[客户端路由](/zh/split-routing/)。

**`fleet export`** — 把集群已审查的拓扑输出为可编辑的 YAML 文件：出口及其协议路径、中继、网关、出口池、路由规则、路由和访问配置。导出文件不包含用户、订阅名称、刷新间隔、公开联系方式、服务器额度或付款信息。已保存的服务器按名称列出，没有名称时使用地址。文件以 `schema: meridian.fleet/v1` 开头。Reality 密钥、API 令牌、客户端链接以及 XHTTP 和 WSS 的传输路径都留在 Meridian 中，不会列出。`--json` 在 `data.document` 下返回同一份文档。

导入 JSON 导出文件时，请仅传入 `data.document` 的内容。导出会保留应用响应规则及其中的 URL 路径。

**`fleet import`** — 读取编辑后的拓扑文件（或从 stdin 使用 `-`），显示更改与退休资源，再确认并应用审核哈希。如果旧文件显式包含订阅设置、联系方式、额度或付款信息，`fleet import FILE --dry-run` 会将这些字段与控制服务的当前值比较。未指定的字段保持不变。如果文件同时更改拓扑和服务设置，请先去掉这些字段并导入拓扑，再预览原文件。

**`fleet usage`** — 显示每台服务器每个 UTC 天的总字节数，包括已删除服务器仍在保留期内的用量。`--days N` 选择保留期内 1–730 天。每日历史须开启；JSON 在 `data` 中返回服务器组总量和 `nodes[].daily`。

**`fleet title`, `fleet refresh`** — 用 `fleet title [TITLE]` 更改订阅名称，用 `fleet refresh [HOURS]` 更改刷新间隔（1–168 小时）。省略参数即可读取当前值。用 `--dry-run` 预览，或用 `--yes` 直接保存。如果其他人已保存更改，请重新预览。

**`fleet contact`** — 在**设置 → 常规**中或用 `fleet contact` 修改公开说明和支持链接。在面板修改联系方式前需要重新确认身份。未指定的字段保持原值；`--text ""` 清除说明，`--link none` 清除链接。JSON 返回 `data.owner_contact` 和 `data.version`。 在旧文件中，省略 `owner_contact` 会保留当前联系方式。显式提供时会替换整个联系方式：`owner_contact: {}` 清空两个字段，只提供文本则删除旧链接。预览会显示每一项更改。

**服务器流量额度** — `fleet status` 和网页面板的“服务器”页面显示周期用量、服务商、重置日、下次付款日期以及服务器提醒。用量是已接受用户流量的估算值（上传 + 下载），不包含协议开销、服务器自身下载以及中继转发流量。报告计入接收时所在的 UTC 周期，因此延迟报告可能增加后一个周期的用量。中继及未运行 agent 的控制服务器显示 **未计量**，不显示用量数字。 在**服务器**中或用 `meridian server billing SERVER` 修改付款信息。只需要连接控制服务，即使出口离线也可保存。

`GET /api/servers` 需要 read 权限，返回 `server-usage` 合同：服务器信息、UTC 周期边界、已计数字节、计量开始时间、下次付款以及计量范围。`GET /api/attention` 增加 `servers[]`：达到 80% 时为 `allowance_near`，达到 100% 时为 `allowance_exceeded`，付款日期在 7 天内时为 `payment_due`，已过期的单次日期为 `payment_overdue`。查询参数 `allowance_percent` 和 `allowance_exceeded_percent` 的范围是 1–100，前者不得高于后者；`payment_days` 的范围是 1–30。额度与付款提醒会设置 `summary.needs_attention`；部署健康状态和退出码继续表示服务运行状态。

通知由管理者维护，保存在控制服务中。直接运行 `fleet notice` 等效于 `fleet notice show`。`fleet notice set` 先显示预览，再请求确认；`--until WHEN` 设置到期时间，`--client NAME` 使用真实账户信息，`--dry-run` 仅预览而不保存，JSON 修改需要 `--yes`。`fleet notice clear` 确认清除。参见[客户端管理](/zh/client-management/)。

默认 `auto` 使连接页和帮助页跟随每个人的浏览器语言，应用状态提示保持英语。明确选择 `en`、`ru`、`fa` 或 `zh` 可设置页面的初始语言和应用提示语言。`fleet language` 读取设置，`fleet language CODE --yes --json` 保存设置。`client set NAME --language CODE` 设置用户语言，`--language default` 恢复全局默认值。用户在页面上保存的选择优先，且随时可以切换语言。状态代码保持英文。这些服务设置在经过审核的应用操作和加密备份中保留。


**`fleet routing set` / `fleet routing explain`** — `meridian fleet routing set POLICY [--dry-run] [--yes] [--json]` 切换集群默认客户端路由策略；`meridian fleet routing explain DESTINATION [--client NAME] [--format FORMAT] [--port PORT] [--network tcp|udp] [--protocol other|bittorrent] [--json]` 按已应用的服务设置离线解释首次匹配的规则，不发起 DNS 或网络请求。策略规则、格式能力及 `POST /api/delivery-policies/explain` 见[分流路由](/zh/split-routing/)。


**`fleet response-rules test`** 使用 `--user-agent UA`、可选的 `--accept TYPE`、`--client NAME`、`--suffix SUFFIX` 及 `--json` 读取已应用的应用规则，解释首个自定义或内置匹配、格式或拒绝、策略来源和脱敏后的响应头修改。输入临时保留，限 512/256 个字符；不会获取订阅、查询 DNS、注册设备或写入状态。`--client` 接受 1–64 个字符的账户名或显示名；空值或超长值会返回输入错误（退出码 2）。规则在 `delivery.response_rules` 中编辑，通过 `fleet export` 导出并用 `fleet import` 审阅。应用规则需要 Meridian 控制服务；使用 Remnawave 时，请先运行 `meridian migrate` 再添加规则。[路由指南](/zh/split-routing/)说明字段、优先级和拒绝行为。

### meridian context

在一台电脑上保存多组互相独立的服务器（例如一组给家人、一组用于工作），并选择命令作用于哪一组。

```
meridian context list [--json]
meridian context use NAME
meridian context rename OLD NEW
meridian context remove NAME [--yes]
```

| 标志 | 默认值 | 说明 |
|------|---------|-------------|
| `--json` | | `context list`：输出 `meridian.output/v1` 信封 |
| `--yes`, `-y` | | `context remove`：不经询问删除仍有服务器的上下文 |

**`context list`** — 列出每个上下文的控制服务器以及出口、中继和路由网关的数量，只读取本机保存的信息；`*` 标记当前上下文：

```
  * default   198.51.100.10    2 exits, 1 relay
    family    198.51.100.40    1 exit
```

**`context use`** — 让之后的所有命令都作用于 NAME。`meridian deploy IP --context NAME` 会创建新上下文，任何命令都可以加 `--context NAME` 临时操作另一组服务器。

**`context rename`** — 重命名上下文，不影响其服务器。

**`context remove`** — 只删除本机上该上下文的文件，从不连接服务器：服务器继续运行，但本机将无法再管理它们。它拒绝删除当前上下文；如果该组仍有服务器，会先询问（`--yes` 跳过询问）。`default` 上下文就是 Meridian 的主目录本身，因此不能重命名，只有在另一个上下文接管了这组服务器之后才能删除。这样的副本在 `context list` 中标为已被取代，并拒绝任何更改；此时删除 `default` 只会删除这组服务器的文件，SSH 密钥和偏好设置保留。

### meridian check

检查服务器健康状态，或检查一台新服务器能否运行 Meridian。检查项取决于服务器在集群中的角色：

- **尚未加入集群** — 部署前检查：伪装目标可达性与 DNS、端口 443 是否空闲及外部可达性、域名 DNS、操作系统、磁盘空间和系统时钟。不会安装任何软件；当端口 443 空闲时，会短暂启动监听进程以测试防火墙。DNS 查询使用服务器自身的解析器。
- **控制服务器、出口或路由网关** — 控制服务（能响应、属于此集群、版本兼容）、每个节点的 agent（在线、已应用当前配置、构建为最新）、SSH（或本机访问）、每个已编译的公开与内部端口、TLS 证书和磁盘空间。从另一台机器运行时，还会对控制服务器执行数据流检查：下载约 50 KB 数据，若在约 16–24 KB 后卡住则发出警告（从你所在网络测得的限速特征）。
- **中继** — 服务器上运行的每个 Realm 跃点：服务处于活动状态且能连通下一跳，并且中继链的公开入口接受来自你机器的 TCP 连接。

不指定服务器时，会依次检查集群中的每台服务器。

```
meridian check [SERVER] [--domain NAME] [--sni HOST] [--user USER]
               [--ssh-port PORT] [--ai] [--json]
meridian check [CONTROL-SERVER] --repair [--yes] [--user USER] [--ssh-port PORT]
```

`--domain` 和 `--sni` 适用于尚未部署的服务器：检查域名解析到服务器以及特定伪装目标可达。`--user` 和 `--ssh-port` 覆盖保存的 SSH 用户和端口。`--ai` 复制 AI 就绪诊断提示到剪贴板。`--json` 发出单个 `meridian.output/v1` 信封，每个服务器和范围都有一份报告。

缺失证据永不视为成功。退出 `0` 表示每个检查都通过，`4` 表示发现问题，`3` 表示需要的证据不可用，`2` 表示无效输入。每个失败都打印其修复。使用 `meridian test` 通过整条路由推动真实流量。

**`--repair`** — 恢复已停止或损坏的控制服务，例如升级失败之后。服务无响应时，所有 `meridian apply` 都会拒绝执行，因为应用锁保存在服务内部。修复会使用服务器自身的配置，在 `/opt/ctld` 下重新安装同一版本的 `meridian-vpn`，重写 `ctld` 单元，重启服务并等待其响应。拓扑、用户、节点文档、应用锁和修订都原样保留在数据库中。它只作用于集群的控制服务器（如果指定 `SERVER`，必须是该服务器），会先显示审阅内容，并在做出任何更改前请求确认；`--yes` 跳过确认，没有终端时必须使用。它没有 `--json` 输出。以下情况会拒绝执行：

- 服务仍在响应：请使用 `meridian apply`；
- 服务器缺少配置（`/etc/ctld/config.json`）或数据库：使用 [`meridian restore`](#meridian-restore) 从快照重建；
- 服务器记录的安装版本与当前 Meridian 不同：按错误提示运行对应的版本（例如 `uvx --from 'meridian-vpn==4.0.0' meridian check --repair`）。开发用的源码检出会用自己的构建覆盖较旧的版本。

### meridian scan

使用固定 RealiTLScanner 版本在服务器自己的网络上找伪装目标。Meridian 在运行之前验证其 SHA-256 校验和并之后删除远程工作空间。

```
meridian scan [SERVER] [--user USER] [--ssh-port PORT]
```

RealiTLScanner 扫描 IPv4 范围；仅 IPv6 的服务器退出 `3`。选择结果打印使用它的命令 — 它不改变已部署的拓扑。跳过退出 `0`，无效选择退出 `2`，无合适目标退出 `4`，扫描器或下载失败退出 `3`。

### meridian test

从你的设备测试交付的 VPN 流量。不需要 SSH。

完整测试会选择一个活跃客户端，获取控制服务下发给该客户端的同一份 Xray JSON，并通过自动回退组以及目标服务器的每条路径发送真实流量。首次运行可能需要最多 120 秒下载并校验固定版本的 Xray 运行时。流量检查会轮换多个独立的公网 IP 观测服务并与直连请求比对，因此观测服务本身故障会判定为“不确定”（inconclusive），而不会误报为连接失败。在受控环境中可通过 `MERIDIAN_CONNECT_TEST_URL` 指定观测服务地址。

每条路径都会报告首字节时间（TTFB）。当某条路径失败时，Meridian 会向其端点发起普通 TCP 连接，以区分是**能连上但无流量通过**（服务器有响应，但 VPN 会话无法传输数据：凭据不匹配或连接被阻断）还是**无法连接**（该端口没有任何响应）。使用 `--json` 时，`data.transports` 会列出每条路径的结果（`ok`、`no_traffic`、`unreachable`、`failed`、`egress_mismatch`、`inconclusive`、`invalid`）及 `first_byte_ms`。

如果控制服务宕机、返回 HTTP `429` 或 `5xx` 导致无法获取订阅，命令以退出码 `3` 结束。其他订阅被拒情况（如 `400` 或 `422`）视为测试失败，退出码为 `4`。

```
meridian test [SERVER|DOMAIN] [--domain NAME] [--sni NAME]
              [--client NAME] [--basic] [--probe] [--timeout SECONDS] [--json]
```

未指定目标时，`test` 会测试其所在的已保存服务器，或你唯一已保存的服务器。有多台时，它会依次测试你的集群的每个公共入口（每个出口，然后是每个中继的入口），并以最差的结果退出；此时 `--json` 会在 `data.results` 中为每台服务器返回一个结果。

`--client` 指定要测试的活跃客户端。`--basic` 仅运行网络和 TLS 检查，不下载 Xray，且无法验证纯 UDP 路径；不能与 `--client` 同时使用（退出码 `2`）。`--timeout`（默认 `5`，范围 `1`–`30`）限制单次网络操作的超时时间，不计入首次下载 Xray 的时间。

退出码 `0` 表示所有检查均通过，`4` 表示发现问题，`3` 表示缺少必要证据。`--json` 会输出包含所有检查项与发现的 `meridian.output/v1` 信封。

#### 审查者的视角：`meridian test --probe`

`--probe` 不发送流量，而是从审查方主动探测器的视角检查服务器，看部署是否会暴露自身特征。它可用于任意 IP 或域名，当目标属于你保存的拓扑时还会执行更严格的检查。

检查内容紧跟实际部署：公开与内部端口暴露情况、HTTP/TLS 响应行为、SNI 一致性与伪装、常见代理与管理面板路径、WebSocket 升级、反向 DNS、HTTP/2、旧版 TLS 协议以及已配置的域名。`--sni` 可覆盖通用 TLS 探测使用的 SNI。对于纯 UDP 监听端口，命令不会凭空猜测，而是提示需要运行完整的 `meridian test`。

`--probe` 还能回答“到底是什么被封锁了？”。它会先带上伪装 SNI 与服务器建立 TLS 连接；如果失败，则不带 SNI 重试，并直接连接真实的伪装站点，从而判断看起来被封锁的是**服务器 IP** 还是**伪装 SNI**。如果真实站点同样无法直连，结果会判定为“不确定”，而不会误报为问题。使用 self-steal 伪装时，真实站点就是服务器本身，没有独立的对照组：当连接完全不通时，结果为“不确定”。在控制服务器上，它还会下载连接页面的约 50 KB 脚本，检测传输是否会在约 16–24 KB 后卡住——这正是境外 IP 被限速时的典型表现。当 WSS 路径经过 CDN 时，也会通过 CDN 执行同样的下载检测。这些结果只有在受审查的网络内部运行时才有意义。`--probe` 不能与 `--basic`、`--client` 或 `--domain` 同时使用。退出码与 `test` 相同；跳过的检查绝不会算作通过。

`meridian probe [SERVER|DOMAIN] [--sni NAME] [--timeout SECONDS] [--json]` 等同于 `meridian test IP --probe`。

### meridian doctor

收集用于提交错误报告的系统诊断信息。

```
meridian doctor [SERVER] [--sni HOST] [--user USER] [--ssh-port PORT] [--ai]
```

`--sni` 指定要诊断的伪装目标，`--user` 和 `--ssh-port` 覆盖已保存的 SSH 用户和端口，`--ai` 将脱敏后的 AI 诊断提示词复制到剪贴板，而不是打印 issue 模板。

`doctor` 会根据服务器承担的角色进行检查：纯中继服务器不会按出口检查，路由网关也会单独标注。若缺少系统工具或 SSH 连接中断，报告会标记为不确定（退出码 `3`），已收集到的部分仍会正常显示。

### meridian logs

无需登录服务器，即可显示其最近的日志（已脱敏）。

```
meridian logs [SERVER] [--lines N] [--grep TEXT] [--component NAME]
              [--user USER] [--ssh-port PORT]
```

| 标志 | 默认值 | 说明 |
|------|---------|-------------|
| `--lines`, `-n N` | `100` | 每个日志显示的行数（`1`–`10000`） |
| `--grep`, `-g TEXT` | | 仅显示包含此文本的行；不区分大小写，按字面匹配而非正则表达式 |
| `--component`, `-c NAME` | 全部 | 仅 `node`、`panel`、`nginx` 或 `relay`；重复使用可选择多个 |

`logs` 读取服务器各角色所运行的内容：出口和路由网关在 `node` 下显示 agent（`netagent`）和 Xray（`netcore`），启用 Telegram WEB 代理的出口还会在 `node` 下包含 `netweb`；控制服务器在 `panel` 下显示控制服务（`ctld`），二者都显示 nginx 错误日志，中继则显示其 Realm 单元的日志。`--user` 和 `--ssh-port` 覆盖保存的 SSH 用户和端口。

Meridian 会将可识别的令牌、密码、密钥、UUID、订阅 ID 和私有路径替换为 `[REDACTED]`，并删除终端控制字符。主机的 nginx 错误日志可能包含对其他站点的请求，分享前请先检查。需要提交支持报告时，可运行 `meridian doctor`；它会检查 nginx 配置，不读取该日志。

没有集群角色的服务器，或其未运行的 `--component`，会在连接之前以 `2` 退出。无法读取的日志（服务缺失、SSH 连接丢失）会显示为不可用，命令以 `3` 退出。

### meridian token

按具体操作签发令牌。先预览权限，令牌秘密只显示一次。

```bash
meridian token capabilities [--json]
meridian token list [--json]
meridian token create NAME [--capability ACTION ... | --scope PRESET] [--expires-days DAYS | --expires-at UTC | --never-expires] [--dry-run] [--yes] [--json]
meridian token revoke TOKEN_ID [--yes] [--json]
```

选择一个 --scope 预设，或重复 --capability。默认有效期为 90 天；不过期必须明确使用 --never-expires。--dry-run 不签发令牌，JSON 修改需要 --yes。JSON 的 data.preview 保留权限预览，只有签发输出中的 data.issued.token 显示秘密。

拒绝创建或撤销，或在没有终端且没有 --yes 的情况下执行，都会以代码 1 退出，不修改任何令牌。创建使用服务预览中显示的确切到期时间，等待确认不会延长有效期。若该时间已过，请获取新的预览。

列出、创建和撤销令牌需要已配置的 Meridian 控制服务。未保存服务 URL 或访问凭证时，命令以代码 2 退出并提示部署步骤；Remnawave 服务器会提示运行 `meridian migrate`。本地权限目录在未配置服务器时仍可查看。

抓取指标时明确选择 `--capability metrics.read`；它通过现有私有控制入口读取 Prometheus 文本，不允许修改账户或配置。兼容预设保留已冻结的权限。先使用 `--dry-run` 审阅，再使用 `--yes` 签发；[用户管理](/zh/client-management/)提供了带认证的 Prometheus 配置。

### meridian panel

显示网页面板的地址；在面板还没有所有者时，同时显示一次性设置链接。

```
meridian panel [--setup-link]
```

| 标志 | 默认值 | 说明 |
|------|---------|-------------|
| `--setup-link` | | 即使面板已有所有者，也打印恢复链接：它会设置新密码、关闭登录验证码、移除所有通行密钥，并让所有设备退出登录 |

设置链接只能使用一次，有效期 15 分钟；打开它来设置所有者的密码。面板有所有者之后，`panel` 会打印地址以及是否已开启登录验证码。请像保护密码一样保护地址和设置链接。在网页面板中你可以管理用户、通知、语言、隐私和 API 令牌；服务器、修订和拓扑设置在那里是只读的。详见[网页面板](/zh/client-management/#网页面板)。

### meridian teardown

从服务器上卸载 Meridian。

```
meridian teardown [SERVER] [--user USER] [--ssh-port PORT] [--yes] [--discard-backup]
```

卸载最后一台控制服务器会删除用户、设置、订阅和正在使用的数据库。确认前会显示最近一次已验证的异机备份和此后的变更数。必要时，Meridian 会尝试在管理电脑上保存并验证最新备份。停止服务后会再次检查数据库；如果刚发生过编辑，就保留数据库并中止卸载。`--yes` 只跳过常规确认。只有愿意丢失未备份的数据时才另加 `--discard-backup`。无法确认备份的旧版服务也需要明确选择。

准备阶段失败时，Meridian 会还原暂存文件和服务原有的启动设置。如果提示退役已提交，集群已经停止。修复提示中的清理问题，再次运行同一命令即可，无需添加 `--discard-backup`。VPS 上保留一份私有记录，即使未收到 SSH 回应，也可以安全重试。

仅删除经过验证的控制服务、agent、Xray、托管的 nginx 监听配置、证书、带标记的防火墙规则和本地集群配置。发现其他 nginx 站点、其他证书的续期任务、无法识别的服务或旧面板时，会在删除前停止。SSH 加固、系统包、其他服务及未标记的防火墙规则会保留。在专用主机上会停止 nginx 并禁止其开机启动，避免卸载后公开默认 HTTP 站点。如果集群有多台服务器，先通过集群计划移除其他角色。

`--yes` 跳过确认；角色检查仍先运行。拒绝退出 `1`。未知的服务器名称或零个或多个可能目标退出 `2` 而不是提示。

### meridian backup

控制服务状态的加密快照、接收快照的机器，以及恢复密钥。

```
meridian backup pull [--name NAME]
meridian backup recovery-key [--yes]
meridian backup devices
meridian backup revoke ID [--yes]
```

| 标志 | 默认值 | 说明 |
|------|---------|-------------|
| `--name NAME` | 这台电脑的主机名 | `backup pull`：这台机器的密钥首次注册时使用的名称 |
| `--yes`, `-y` | | `backup recovery-key`、`backup revoke`：跳过确认提示 |

每个修改集群的命令执行之后，Meridian 都会把控制服务的最新快照保存到 `cluster.yml` 旁边的 `snapshots/` 中（保留最近几份）。快照包含用户、限额、流量、修订、API 令牌，以及这台机器的 `cluster.yml` 和 `servers.json` 副本，因此可以在一台什么都没有的机器上重建集群。它加密给每台已注册机器的密钥和恢复密钥，从不包含签名密钥、会话或网页面板密码。保存失败只会给出警告，绝不会让触发它的命令失败。

**`backup pull`** — 立即保存一份快照。机器上的首次 pull 会创建它的密钥（`device.key`，只有你能读取）并向控制服务注册。 如果这台电脑上的集群文件已过时，快照不足以重建当前集群，不完整的副本会保存在 `snapshots/partial/`。它不会替换完整的恢复副本，也不计入已确认的保存记录。请在上次执行 `meridian apply` 的电脑上运行此命令。

**`backup recovery-key`** — 生成集群的恢复密钥，或在询问后替换已有的恢复密钥，并只显示一次。Meridian 只保留其公钥部分，所以请写下或打印出来并离线保存。集群首次部署时已经会显示一个。不支持 `--json`。

**`backup devices`** — 列出快照所加密给的机器密钥，包括它们的 ID 和注册时间，以及集群是否已有恢复密钥。

**`backup revoke`** — 不再为某台机器（例如丢失的笔记本电脑）的密钥加密新快照。它已经持有的快照仍可用它的密钥读取；请在它拉取新快照之前撤销。

### meridian restore

restore 会先检查快照是否属于当前集群，然后再核对访问配置或访问目标服务器。指定 `--force` 也会保留这项检查。请选择当前集群的快照，或在另一个空上下文中恢复其他集群的快照。

空上下文会在确认远程恢复之前导入经过验证的部署文件。保存的文件会合并快照数据库中的访问配置使用历史，并清除从原机器带来的未完成恢复记录。即使审核失败或取消确认，这些文件仍会保留；已完成的恢复记录也会保留。已有的 `cluster.yml` 只要尚未包含拓扑也可导入；读取后的文件变更会拒绝此次写入。

用快照在另一台服务器上重建丢失或被查扣的控制服务器。

```
meridian restore --to SERVER [--snapshot FILE] [--recovery-key] [--force]
                 [--name NAME] [--user USER] [--ssh-port PORT] [--yes]
```

| 标志 | 默认值 | 说明 |
|------|---------|-------------|
| `--to SERVER` | （必需） | 新的控制服务器：IP、`user@IP:port` 或已保存的名称 |
| `--snapshot FILE` | 最新保存的 | 要恢复的快照 |
| `--recovery-key` | | 用恢复密钥而不是这台机器的密钥打开快照；密钥会以隐藏方式询问，或从标准输入读取一行。这台机器没有自己的密钥时，在终端中不加此选项也会询问 |
| `--force` | | 即使旧控制服务仍在响应也执行恢复 |
| `--name NAME` | （无） | 新服务器的名称 |
| `--user/-u USER` | root | 新服务器上的 SSH 用户 |
| `--ssh-port PORT` | 22 | 新服务器上的 SSH 端口 |
| `--yes`, `-y` | | 跳过确认 |

restore 会打开快照，审核它要做的事并请求确认。然后它用快照在新服务器上安装控制服务，在拓扑中把控制服务器（以及旧服务器上的出口，如果有的话）移到新地址，并运行常规的已审核应用。恢复后的服务会获得新的证书颁发机构、新的签名密钥和新的 API 令牌，因此每个 agent 都会重新注册，被查扣的服务器无法签发你的节点会接受的任何内容。用户保留各自的账户、限额和流量。恢复后的网页面板没有所有者，因此结束时会打印用于设置新密码的一次性设置链接；随后 restore 会列出其他电脑的备份密钥，并在终端中逐个提出吊销。

使用裸 IP 时，每个订阅 URL 都包含控制服务器的地址，因此所有链接都会改变：审核时会说明这一点，结束时会打印每个人的新链接，包括在网页面板中添加的人。使用域名时，只要域名的 DNS 记录指向新服务器，链接就保持不变；审核时会列出这些记录。

只要旧控制服务器还在响应，restore 就会拒绝执行，因为两个控制服务会让集群分裂；`--force` 可以覆盖这一点，例如旧服务器已被查扣时。如果 `--snapshot` 指定的文件比最新保存的快照旧，它会发出警告：旧快照会带回你之后删除的令牌、机器和用户。中途停止的 restore 可以再次运行，会从中断处继续。

restore 还会在暂存数据库或访问目标服务器前，将快照访问配置与本地拓扑核对；`--force` 不会跳过此检查。有声明指纹时，可在拓扑审核中改变同一声明所涵盖的连接。没有指纹的快照要求编译后的授权映射完全一致。即使保留较新的本地拓扑，恢复也会合并快照中的历史访问配置使用记录，并在检查点固定已审核的声明。请选择匹配的快照，或将对应的部署文件恢复到新上下文，完成后再用 `meridian apply` 审核所需的已保存修改。参见[恢复](/zh/recovery/)。

在没有该集群的机器上，请传入快照文件，restore 会询问恢复密钥：会先恢复快照自带的集群文件副本。如果这台机器上的副本比快照中的旧，restore 会把集群放进一个新的上下文，并在审核中说明后，从旧上下文接管集群；旧上下文会被标记为已被取代，并拒绝任何修改，直到你用 `meridian context remove` 删除它。

### meridian migrate

把运行 Remnawave 面板的集群就地迁移到 Meridian 的控制服务，并保留每条链接。

```
meridian migrate [--yes]
```

| 标志 | 默认值 | 说明 |
|------|---------|-------------|
| `--yes`, `-y` | | 跳过确认 |

migrate 会先审核迁移内容：要迁移的客户端、某个客户端无法保留的内容，以及没有任何一方会保留的面板数据（面板的管理员账户和 API 令牌、按天的用量历史、HWID 设备注册、非 Meridian 设置的面板插件和响应规则、客户端 IP 转发（它服务于面板按用户的 IP 限制），以及 Remnawave 订阅页面；Meridian 自己的连接页面会保留）。确认后，它会：

1. 备份面板数据库，连同你的集群文件，保存到你机器上的 `backups/` 和控制服务器上的 `/var/backups/meridian-migration/`
2. 在面板旁边安装控制服务，并以相同的密钥、订阅 ID、状态、限额、到期时间和流量导入每个客户端
3. 停止面板（其数据保留），并删除每个节点的容器
4. 应用集群：每个出口都会装上 agent，并向控制服务注册
5. 检查每个客户端的订阅链接是否完全没有变化
6. 删除 Remnawave

没有回滚；备份就是退路。每一步都会保存，因此中途停止的迁移再次运行时会继续，已完成的迁移不会再做任何事。如果链接检查失败，Remnawave 会保留在原处（处于停止状态），命令会以错误结束。没有终端时请传入 `--yes`，否则 migrate 会在审核后停止。`meridian deploy` 发现 Remnawave 集群时会提议迁移。

### meridian import-3xui

读取 3x-ui SQLite 备份并通过已配置的控制服务导入支持的客户端。默认 `--dry-run`，`--apply` 执行事务导入。重复使用 `--user NAME` 选择客户端，`--replace` 明确允许覆盖现有同名用户。保留旧链接时同时提供 `--old-port PORT`、`--old-path PREFIX`（以 `/` 结尾）和 `--nginx-file FILE`；仅在应用时写入私密 nginx location include 文件。保留原 TLS 服务器及回退路由。源备份只读。

### meridian update

更新 CLI 到 PyPI 上其主要版本的最新版本。较新的主要版本仅被宣布；`--major` 在你阅读发行说明后移至该版本。测试版遵循其主要版本的较新测试版，然后是稳定版本。Meridian 尝试 uv、pipx 和 pip，仅在活跃 `meridian` 命令显示新版本时报告成功。退出 `0` 意味着已是最新或已更新；`3` 意味着更新或其验证失败。更新 CLI 不改变你的服务器。

```
meridian update [--major]
```

### meridian serve

运行控制服务。Meridian 会把它安装为控制服务器上的 `ctld` systemd 单元，由该单元运行这条命令；你不需要自己运行它。

```
meridian serve [--config FILE]
```

| 标志 | 默认值 | 说明 |
|------|---------|-------------|
| `--config FILE` | `/etc/ctld/config.json` | 由 Meridian 写入的服务配置 |

该服务在 nginx 之后监听 `127.0.0.1:3000`，并把状态保存在 `/var/lib/ctld/` 下的一个 SQLite 文件中。它不记录任何请求，因此订阅 ID 和秘密路径永远不会进入日志。`meridian logs SERVER -c panel` 可以查看它的日志。

### meridian api

检查 JSON 输出背后的机器可读契约，用于脚本和 UI 客户端。

```
meridian api schemas [--json] [--include-schemas]
meridian api commands [--json] [--include-schemas]
meridian api schema NAME [--envelope|--json]
meridian api workflow NAME [--json]
```

| 标志 | 默认值 | 说明 |
|------|---------|-------------|
| `--json` | | 将目录作为 `meridian.output/v1` 信封发出 |
| `--include-schemas` | | 为 `api schemas` 或 `api commands` 包含完整 JSON Schemas（意味着 JSON 输出） |
| `--envelope`, `--json` | | 将 `api schema NAME` 包裹在 `meridian.output/v1` 信封中而不是打印原始模式 |

**`api schemas`** — 列出模式名称如 `output-envelope`、`deploy-request`、`deploy-result`、`deploy-plan`、`plan-envelope`、`apply-envelope`、`client-list-envelope`、`fleet-status-envelope` 和 `event`。

**`api commands`** — 列出命令契约：argv、信封和数据模式、可能的状态和结果、退出码含义、命令接受的每个选项（`machine_flags`）以及 `interrupt_behavior`。参数、选项和说明都读取自 CLI 本身。Ctrl-C 退出 `130` 无 JSON 信封（`interrupt_behavior: "exit_130_without_envelope"`）。

**`api schema NAME`** — 打印一个 JSON Schema，例 `meridian api schema output-envelope`。

**`api workflow NAME`** — 打印一个 UI 可渲染的工作流，例 `meridian api workflow deploy --json`。

### meridian help

向 AI 智能体介绍 Meridian，或显示某条命令的帮助。

```
meridian help [agents | COMMAND...]
```

**`meridian help agents`** 打印一份面向 AI 智能体的 Markdown 指南：Meridian 的用途、集群与其已审核拓扑如何配合、状态存放在哪里、安全驱动 CLI 的规则（非交互标志、JSON 信封、先计划后应用、删除前确认、把链接当作机密）、退出码以及常见任务。它始终输出纯 Markdown，因此智能体可以从管道中读取。

**`meridian help COMMAND`** 显示与 `meridian COMMAND --help` 相同的帮助，例如 `meridian help node add`。不带参数时打印顶层帮助。未知主题以退出码 `2` 退出。

## 全局选项

全局选项在命令之前，例 `meridian --quiet doctor`。命令选项如 `test --json` 在其后。

| 标志 | 说明 |
|------|-------------|
| `--version`, `-v` | 显示 CLI 版本并退出 |
| `--verbose` | 启用调试日志 |
| `--quiet`, `-q` | 压制进度输出 |
| `--context NAME` | 操作另一组服务器（[meridian context](#meridian-context)）；默认：`MERIDIAN_CONTEXT`，否则为当前上下文。也可以写在命令之后，如 `meridian deploy 203.0.113.5 --context work` |
| `--lang CODE` | CLI 输出语言：`en`、`ru`、`fa` 或 `zh`（默认：`MERIDIAN_LANG`、已保存的选择或终端语言） |
| `--json` | 从支持它的命令请求 JSON 信封；其他命令明确失败 |
| `--install-completion` | 为当前 shell 安装补全 |
| `--show-completion` | 为当前 shell 打印补全脚本 |

JSON 输出使用 `meridian.output/v1` 信封（`schema`、`command`、`operation_id`、`status`、`summary`、`data`、`warnings`、`errors`）。所有列出了 `--json` 的命令都支持该格式：`deploy`、`plan`、`apply`、`check`、`test`、`probe`，所有 `client`、`route`、`profile`、`privacy`、`token` 和 `api` 命令，除 `upgrade` 外的所有 `fleet` 子命令，以及 `node list`/`restart`、`relay list`、`server list`/`billing` 和 `context list`。全局 `--json` 与子命令自身的 `--json` 等效。所有敏感信息在输出为 JSON 前都会自动脱敏。运行 `meridian api commands --json` 可查看完整契约列表。

## 常见服务器选项

这些在命令间重复出现；每个命令仅接受其自己部分中列出的选项。

| 标志 | 被使用 |
|------|---------|
| `SERVER` 参数 | deploy、check、scan、test、doctor、logs、teardown、node add、relay add、server add |
| `--user`, `-u USER` | deploy、check、node add、relay add、server add、scan、doctor、logs、teardown、restore |
| `--ssh-port PORT` | deploy、check、node add、relay add、server add、scan、doctor、logs、teardown、restore |
| `--sni HOST` | deploy、check、node add、relay add、test、doctor |
| `--domain DOMAIN` | deploy、check、node add、test |
| `--self-steal` | deploy、node add、node sni |

客户端命令直接使用控制服务的 API，不接受服务器参数。`test` 从你的设备运行并不使用 SSH。

## 服务器解析

与 `ssh` 一样，先写服务器：IP、已保存的名称、`user@host:port`，或 `local`（在当前机器上运行，不经 SSH）。`--user` 和 `--ssh-port` 补充目标中未写明的部分，且不能与之冲突。用户或端口留空表示使用已保存的值，没有则为 `root` 和 `22`。未指定服务器时，Meridian 使用本地模式（在已部署的服务器上运行时）或唯一已保存的服务器。没有候选或有多个候选时以退出码 `2` 结束，而不会提示选择。
