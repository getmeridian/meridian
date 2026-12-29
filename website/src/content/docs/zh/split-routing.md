---
title: 客户端路由
description: 选择 ru-split 或 full 策略，定义命名路由策略与 DNS，并按应用配置订阅响应规则。
---

## 问题背景

Meridian 默认启用**服务器端地理封锁**：出口会丢弃发往俄罗斯域名（`geosite:category-ru`）和俄罗斯 IP 段（`geoip:ru`）的流量，避免你的 VPS IP 出现在境内服务日志中而被识别封锁（参见[封锁如何工作](/zh/how-blocking-works/)）。

如果没有客户端分流路由，开启 VPN 时银行、Yandex、VK、Gosuslugi 等俄罗斯本地站点将无法打开。

## 解决方案：设备端分流路由

在默认分流策略下，应用会通过本地运营商**直连**局域网和匹配的俄罗斯站点，其他公网站点则走 VPN：

```mermaid
%% caption: 在 ru-split 下，局域网与匹配的俄罗斯站点从设备直连，其余流量走 VPN；出口地理封锁继续作为安全兜底。
flowchart LR
    App(["Device app<br>ru-split policy"]) -->|"LAN + matched<br>Russian sites/IPs"| Direct["Local ISP<br>(direct)"]
    App -->|"other public sites<br>(VPN tunnel)"| Exit["Exit server<br>(geo-block safety net)"]
    Exit -->|"allowed"| Internet((Internet))
    Exit -.->|"unmatched RU"| Drop["Dropped at exit"]
    class App accent
    class Direct ok
    class Exit ok
    class Drop danger
    class Internet muted
```

这样既保留服务器端地理封锁兜底，又让本土服务保持可用且不浪费 VPN 流量。

## Meridian 中如何实现

默认客户端策略是 **`ru-split`**。Xray JSON、Mihomo 和 Stash 订阅会直连以下目标：

- 局域网与私有地址段（`geosite:private`、`geoip:private`）
- `.ru`、`.su`、`.рф` 域名以及 `geosite:category-ru`
- 俄罗斯 IP 段（`geoip:ru`）

`sing-box` 使用同一预设，但仅内置私有 IP 和三个俄罗斯域名后缀规则，不下载 geosite 或 geoip 数据库，因此其他俄罗斯域名和 IP 仍可能经过隧道。

两种预设都会在直连规则之后阻止 QUIC（UDP 443），便于应用回退到 TCP。在 `ru-split` 下，Xray JSON 会将已识别的 BitTorrent 连接设为直连（对端会看到设备公网 IP；加密连接和 UDP DHT/uTP 仍可能走 VPN）。在 `full` 下，公网对等连接走 VPN。Mihomo、Stash 和 sing-box 没有 BitTorrent 匹配器。

### 选择策略

| 策略 | 设备端路由 |
|------|------------|
| `ru-split`（默认） | 私有/局域网地址和匹配的俄罗斯目标直连；其余流量走隧道 |
| `full` | 全部公网流量（含俄罗斯目标）走隧道；私有/局域网地址保持直连 |

```bash
meridian fleet routing
meridian fleet routing set full --dry-run
meridian fleet routing set full --yes
meridian fleet routing set ru-split --yes
```

不带参数运行会显示当前策略。更改策略会编辑拓扑、展示审阅结果，并在确认后精确应用该审阅内容。无交互终端或带 `--json` 时传入 `--yes`；`--dry-run --json` 仅返回审阅结果。应用会在下次刷新订阅（默认每 6 小时，由 `delivery.update_interval_hours` 控制）或手动刷新后生效。`meridian setup` 默认使用 `ru-split`。

`fleet export` 和 `fleet import` 会保存 `delivery.client_routing: full` 并省略默认值 `ru-split`（删除该字段即可恢复 `ru-split`）。网页面板在**设置 / 常规**中只读展示策略及对应 CLI 命令。

纯 Base64 链接列表不携带路由规则，需在应用内手动配置或改用结构化订阅。Hiddify 获取 sing-box 文档并遵循其内联规则。

### 规则从哪里来

控制服务通过统一的客户端中间表示生成全部结构化订阅。设备路由用 [`meridian fleet routing`](/zh/cli-reference/#meridian-fleet)，出口出站覆盖用 [`meridian route`](/zh/cli-reference/#meridian-route)，网关规则见[通过路由网关](#通过路由网关)。

## 两层机制如何配合

| 层级 | 作用 | 防范风险 |
|------|------|----------|
| **服务器端地理封锁** | 在出口丢弃发往俄罗斯的流量 | 境外 VPS IP 暴露在俄罗斯应用和服务日志中 |
| **设备端分流路由（`ru-split`）** | 从设备直连匹配的俄罗斯流量 | 境内应用打不开、中继双倍流量消耗以及境内应用上报境外 IP |
| **境内 Realm 中继（多跳）** | 经境内中继 IP 接入并将加密 TCP 转发至境外出口 | 本地 ISP/TSPU 看到直连境外出口 IP 或 ASN |

将 **`ru-split` + 出口 `--geo-block` + 境内[中继节点](/zh/relay/)** 组合使用，可以从双向保护境外出口 IP：俄罗斯应用和银行不会在日志中看到境外 VPS IP（避免关联封禁），同时本地运营商只看到发往境内中继的连接，而不是直连境外出口。

`full` 只改变客户端路由。要经由出口访问俄罗斯站点，部署时需传 `--no-geo-block`，或对已有出口运行 `meridian node set EXIT --no-geo-block`。如需同时在出口端拦截识别到的 BitTorrent 握手，见[服务器端 BitTorrent 拦截](/zh/deploy/#服务器端-bittorrent-拦截)。

## 通过路由网关

路由网关（由 `meridian setup` 配置）在出口前方运行 Xray，按规则把请求发往指定出口、出口池、**直接从网关发出**或阻止。境内网关配合直连规则可从自身俄罗斯 IP 访问俄罗斯站点，即使客户端仅支持 Base64。请将客户端路由设为 `full`，确保俄罗斯流量先到达网关，而不是直接从设备发出：

```mermaid
%% caption: 配合客户端 full 策略，境内路由网关从自身 IP 直连俄罗斯站点，其余流量转发给境外出口。
flowchart LR
    Device(["Device app<br>full policy"]) -->|"all traffic"| GW["Routing gateway<br>(Xray in Russia)"]
    GW -->|"Russian zones,<br>category-ru, RU IPs"| Direct["Direct from gateway<br>(gateway RU IP)"]
    GW -->|"everything else"| Exit["Foreign exit<br>(or exit pool)"]
    Exit --> Internet((Internet))
    class Device accent
    class GW warn
    class Direct ok
    class Exit ok
    class Internet muted
```

在向导的路由步骤中，为域名后缀 `ru, su, рф`、列表 `category-ru` 和国家 `RU` 添加规则，去向都选**直接从网关发出**。后缀（`"match": "domain"`）和列表（`"match": "geosite"`）直接比对域名；国家规则会先在网关做 DNS 解析。拓扑文件中直连规则写作 `"action": "direct"` 且无 `target_ref`。按顺序首次匹配生效。

这部分流量不经过境外出口，出口地理封锁保持开启。与中继不同，网关本身就是出站点：俄罗斯服务会看到网关 IP，相关投诉也会发给网关服务商（参见[选择托管](/zh/hosting/)）。

## DNS 注意事项

Xray JSON 通过 VPN 隧道解析未命中直连规则的域名，避免境外域名查询泄漏给本地 ISP。`ru-split` 下 Mihomo 仅对按 IP 发起的连接匹配俄罗斯 IP 段，不对其他域名触发本地 DNS 查询。若应用提供独立的防 DNS 泄漏开关，建议开启。

## 命名策略与 DNS

在导出的配置中编辑 `delivery.delivery_policies`，并通过 `meridian fleet import` 审阅应用。设置 `delivery.default_policy` 或运行 `meridian fleet routing set work --dry-run` 与 `meridian fleet routing set work --yes`。内置预设名（`ru-split`、`full`）不可替换。

```json
{
  "delivery_policies": [{
    "id": "work",
    "preset": "full",
    "rules": [{
      "match": {"kind": "domain_suffix", "values": ["example.test"]},
      "action": {"kind": "block"}
    }],
    "dns": {
      "resolvers": [{"transport": "doh", "address": "198.51.100.53", "path": "/dns-query"}],
      "fake_ip": false
    }
  }],
  "default_policy": "work"
}
```

请将示例中的 RFC 5737 文档 IP 替换为你自己的解析器地址。

- **访问配置默认（`profile_policies`）**：将访问配置名（含 `default`）映射到策略；未映射的配置继承集群默认。同一用户的多个已映射配置必须指向同一策略。单人/批量预览、`--dry-run`、撤销试运行以及 `access.creation_settings` 校验都会拒绝冲突的默认映射，除非已保存的个人覆盖解决了冲突。用 `fleet routing` 选择内置预设会清除命名默认策略；删除可选字段可恢复内置行为。
- **匹配器（`match.kind`）**：`domain_suffix`、`domain_full`、`domain_keyword`（ASCII）、固定版本的 `geosite` 与 `geoip`、`cidr`、`port`（`{"start": 8443, "end": 8445}`，省略 `end` 为单端口）、`network`（`tcp` 或 `udp`）。同一匹配内的多个值为“或”关系；可选 `network` 和 `ports` 限定整条规则。匹配顺序：局域网直连最先、自定义规则按书写顺序其次、预设尾部规则最后（首次匹配生效）。Stash 用 `LAN` 表示私有段并保留 `no-resolve`。geosite 属性按固定数据中的字面键名匹配（如 `@!cn`）。
- **动作**：`{"kind":"proxy"}`、`{"kind":"direct"}`、`{"kind":"block"}` 或 `{"kind":"exit","exit":"west"}`。出口组仅包含用户有权使用的连接；若下发配置不含目标出口，匹配流量会被阻止，不会回退到其他出口。Xray 独立配置和指纹配置保持隔离。
- **DNS**：`transport: doh | dot | plain`、单播 IP `address` 及可选 `port`（默认 443、853、53）。DoH 支持受限 `path`，普通 DNS 支持 `protocol: udp | tcp`。加密解析器证书必须对其 IP 有效。拒绝需要域名引导解析的主机名、凭据、原始模板和正则。客户端不支持的传输会被省略，绝不降级为普通 DNS。
- **上限与地理数据**：每策略最多 128 条规则、每条域名/IP 匹配最多 64 个值、每策略最多 4 个解析器、目录最多 64 项策略；单策略不超过 64 KB（65,536 字节），总目录不超过 256 KB（262,144 字节）。地理列表名称必须存在于客户端固定版本文件中，Meridian 绝不添加远程规则集拉取。应用后刷新订阅即可生效。

**发布连接**：编辑集群导出文件中的 `delivery.connection_choices`，然后使用 `meridian fleet import` 审核并应用。全局默认限制协议，具名访问配置进一步缩小其成员可见的集合。选择的 TLS 指纹替换主连接指纹并省略其他副本；不指定则保留现有变体。多个成员资格取显式协议限制的交集，显式指纹冲突时省略 TLS 连接（UDP Hysteria2 不受影响）。没有此字段时订阅不变。访问授权与服务器监听器不变。

```yaml
delivery:
  connection_choices:
    profiles:
      foreign:
        protocols: [xhttp]
        fingerprint: edge
```


### 私有个人路由

无需修改账户或节点访问权限，即可查看或覆盖单个用户的有效路由策略：

```bash
meridian client routing person
meridian client routing person work --dry-run --json
meridian client routing person work --yes --json
meridian client routing person --inherit --yes
```

网页面板的用户卡片复用同一审阅流程，草稿仅存于内存。有效策略优先级（从高到低）：

1. 私有个人覆盖
2. 匹配的应用响应规则
3. 一致的访问配置默认
4. 集群命名默认策略
5. 集群内置预设

覆盖在 `apply`、凭证重签与加密快照中保持保留，删除用户时随之移除，并在应用下次刷新订阅时生效。

**权限与隐私**：读取需要 `people.read` 和 `people.private`，分配额外需要 `people.delivery`，读取目录需要 `delivery.read`。已签发的 API 令牌保留原有固定权限，新增范围需签发新令牌。缺少私有权限时覆盖会被隐藏，绝不出现在订阅、事件或已审阅拓扑中。预览不写入状态；确认必须提交 `review_hash`，若覆盖、成员关系或目录变化需重新预览。

| 操作 | 含义 |
| --- | --- |
| `GET /api/delivery-policies` | 已审阅目录与访问配置默认（`delivery.read`） |
| `GET /api/users/{username}/delivery-policy` | 私有覆盖与有效策略（`people.read`、`people.private`） |
| `PUT /api/users/{username}/delivery-policy` | `{"policy": "work", "confirm": false}` 返回预览；提交 `review_hash` 确认；`policy: null` 继承（`people.delivery`、`people.read`、`people.private`） |

## 预览与解释路由

按格式预览编译输出，或离线解释指定目的地的命中规则：

```bash
meridian client preview person --suffix singbox --json
meridian fleet routing set work --dry-run --json
meridian fleet routing explain chat.example.test:443 --client person --format singbox --json
meridian fleet routing explain 198.51.100.10 --format xray-json --port 443 --network tcp --protocol other --json
```

`client preview` 与面板订阅预览会展示有效策略、来源、各格式的有序规则与 DNS、被省略的功能及原因，并支持输入目的地检查。Xray 预览会区分缺少指定出口的单连接配置和指纹配置。规则编号跨格式统一（局域网直连、自定义规则、预设尾部），即使单条策略规则会编译成多条客户端条目。

`fleet routing explain` 依据服务当前已应用设置及可选个人覆盖计算首次命中的规则与动作（省略 `--client` 检查集群默认）。默认按 TCP 和普通流量计算（`--protocol bittorrent` 提供模拟协议证据），不发起 DNS、可达性或任何网络请求。地理数据仅从本地缓存且通过固定哈希校验的 Xray 压缩包读取；若更早规则需要缺失端口或未缓存地理数据，结果返回未知。Xray 使用 `IPIfNonMatch` 先匹配域名，未匹配域名直接进隧道而不走本地 DNS 路由；IP 规则匹配按 IP 发起的连接。实际运行时的应用可达性仍会影响自动组选路。

| 格式 / 应用 | 目的地规则 | DNS | fake-IP | 指定出口 | BitTorrent |
| --- | --- | --- | --- | --- | --- |
| Xray JSON 应用 | 全部 8 类匹配器 | DoH、普通（公共 DNS 走自动组，LAN 直连） | 省略 | 仅限下发配置内 | 尽力检测 |
| Mihomo / Clash Meta | 全部 8 类 | DoH、DoT、普通 | 支持 | 仅主连接 | 省略 |
| Stash | 全部 8 类 | DoH、DoT、普通 | 原生模式，省略自定义 | 仅主连接 | 省略 |
| sing-box / Hiddify | 内联域名、CIDR、端口、TCP/UDP、私有 IP | DoH、DoT、普通 | 支持 | 仅受支持连接 | 省略 |
| Base64 链接应用 | 无 | 无 | 不支持 | 不支持 | 不支持 |

`POST /api/delivery-policies/explain` 接收 `destination` 及可选 `person`、`format`、`port`、`network`、`protocol`（需要 `delivery.explain`；指定 `person` 时额外需要 `people.read` 与 `people.private`）。订阅预览中的策略详情与目的地解释同样需要私有权限。连接页 `/info` 可提供 `user.deliveryCapabilities`（仅含格式名、支持标志和省略代码，只存于内存），不含策略名、个人覆盖、成员关系、目的地或节点详情。

## 按应用选择订阅响应


在导出文件中编辑 `delivery.response_rules` 并通过 `meridian fleet import` 应用。规则按书写顺序评估，首次命中决定唯一动作（动作不叠加）。空列表保持现有订阅字节完全不变。规则随加密快照保存，并在面板**设置 / 高级**中只读展示。

每条 `match` 必须包含 `user_agent`，可选加一条 `accept`（两者须同时匹配）。条件支持 `operator: equals | prefix | contains` 和非空、不区分大小写的字面值 `value`（1–256 字符）。不支持转发地址、设备头、鉴权头、正则表达式和版本比较。`User-Agent` 和 `Accept` 仅在请求期间瞬时评估，在所有隐私级别下都不存储也不记录日志。

```yaml
delivery_policies:
  - id: mobile
    preset: full
response_rules:
  - name: legacy-desktop
    match:
      user_agent: {operator: prefix, value: "NekoRay/"}
    action: {kind: block}
  - name: mobile
    match:
      user_agent: {operator: prefix, value: "Hiddify/"}
      accept: {operator: contains, value: "*/*"}
    action:
      kind: format
      format: singbox
      policy: mobile
      headers:
        profile_title: "Meridian 手机"
        update_interval_hours: 12
        support_url: "https://support.example.test/help"
```

**支持的动作：**

- `format`：`browser`、`base64`、`xray-json`、`mihomo`、`stash` 或 `singbox`（覆盖后缀、`Accept` 与内置识别；`browser` 在基础 URL 返回 HTML，带非空后缀返回账户 JSON）。可附带 `policy` 和 `headers`。
- `policy`：选择命名策略并可选设置 `headers`，保留内置格式。
- `headers`：仅修改类型化响应头，保留内置格式。允许字段：`profile_title`（1–100 字符）、`update_interval_hours`（整数小时 1–168）、`support_url`（最多 2048 字符，不含凭据的绝对 `https:`、`tg:` 或 `mailto:` 链接）和 `announce`（最多 500 字符）。值必须为单行纯文本；标题和公告以 UTF-8 Base64 编码。空的 `support_url` 或 `announce` 会清除继承的响应头；省略或 `null` 表示继承。拒绝其他响应头名称和控制字符。
- `block`：不含其他字段。对应用文档和个人页面文件返回与未知令牌完全一致的 404（响应体与响应头），不注册设备。这仅属于交付策略，不能替代账户或访问配置限制。

应用规则在[策略优先级](#私有个人路由)中排第二位，低于个人私有覆盖、高于一致的访问配置默认。成员关系审阅仍会拒绝冲突的访问配置默认，除非存在已保存的个人覆盖。

**上限**：最多 64 条规则、总计 64 KB（65,536 字节）；名称最多 48 个小写字母、数字、连字符或下划线。拒绝重名、等价条件以及被前面规则完全遮蔽的规则（请把精确例外放在宽前缀之前）。

### 测试请求

```bash
meridian fleet response-rules test --user-agent "Hiddify/2" --accept "*/*" --json
meridian fleet response-rules test --user-agent "Hiddify/2" --accept "*/*" --client person --suffix json --json
```

该命令直接读取已应用的服务设置，不拉取订阅、不查询 DNS、不写入任何状态，返回命中的自定义或内置规则、匹配运算符、格式或拒绝结果、有效策略与来源、脱敏后的响应头变更（空字符串表示移除）及原因。传入 `--client` 可纳入个人覆盖与访问配置。单行输入上限为 `User-Agent` 512 字符、`Accept` 256 字符。

`POST /api/response-rules/test` 接收 `user_agent`、`accept`、`suffix` 及可选 `person`（需要 `delivery.test`；带 `person` 时额外需要 `people.read` 和 `people.private`）。面板**设置 / 高级**的订阅预览使用同一引擎：用户留空可测集群默认，填写用户可查看可用连接、省略项、路由及目的地检查（草稿仅留内存）。
