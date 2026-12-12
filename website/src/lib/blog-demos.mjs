/**
 * Interactive, animated HTML/CSS/SVG demos embedded in blog posts via comment markers:
 *   <!-- demo:sni-demux -->
 *   <!-- demo:footprint -->
 *   <!-- demo:outbound-fleet -->
 *
 * Self-contained HTML with zero external runtime dependencies, localized into en/ru/fa/zh
 * from the Markdown file's path. Progressive-enhancement JS in BlogPost.astro wires tabs
 * and auto-cycling; without JS, the default state still renders cleanly with CSS animation.
 */

const LOCALES = ['en', 'ru', 'fa', 'zh'];

function localeFromFile(filePath = '') {
  const match = filePath.replace(/\\/g, '/').match(/\/blog\/(en|ru|fa|zh)\//);
  return match && LOCALES.includes(match[1]) ? match[1] : 'en';
}

function esc(text) {
  return String(text)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

const SNI_COPY = {
  en: {
    eyebrow: 'Interactive Demo / Port 443',
    title: 'One TCP port, four destinations, zero fingerprints',
    subtitle: 'Click a traffic type to watch how nginx stream routes raw TLS Client Hello packets without terminating Reality.',
    pause: 'Pause cycle',
    play: 'Auto cycle',
    tabs: [
      {
        id: 'reality',
        label: 'Reality client',
        sni: 'SNI: neighbor-site.example (valid x25519 token)',
        route: 'nginx stream :443 -> Xray Reality -> VLESS tunnel',
        verdict: 'Authenticated inside TLS 1.3 session ID. Encrypted tunnel opens.',
        tone: 'ok',
      },
      {
        id: 'prober',
        label: 'Active prober',
        sni: 'SNI: neighbor-site.example (missing or forged token)',
        route: 'nginx stream :443 -> Xray Reality -> Real camouflage site',
        verdict: 'Relayed untouched. Prober receives the real site CA certificate.',
        tone: 'warn',
      },
      {
        id: 'owner',
        label: 'Owner / relative',
        sni: 'No SNI (bare IP) -> secret /panel or /sub path',
        route: 'nginx stream :443 -> nginx http :8443 -> ctld + SQLite',
        verdict: 'Short-lived Let\'s Encrypt IP cert serves Owner Console or Connection Page.',
        tone: 'accent',
      },
      {
        id: 'telegram',
        label: 'Telegram WEB',
        sni: 'SNI: tg.your-domain.example -> secret base_path vs /',
        route: 'nginx stream :443 -> netweb (telemt) | probes -> stock 404 decoy',
        verdict: 'Valid tg://webproxy path reaches telemt; root and scans hit stock 404 (access_log off).',
        tone: 'accent',
      },
    ],
    nodes: {
      ingress: 'Incoming TCP 443',
      demux: 'nginx stream',
      demuxSub: 'reads SNI only',
      reality: 'Xray Reality',
      realitySub: '127.0.0.1',
      tunnel: 'VLESS tunnel',
      decoySite: 'Real target site',
      panel: 'ctld + Pages',
      panelSub: 'IP cert :8443',
      tg: 'netweb / 404 decoy',
      tgSub: 'telemt 3.5.17',
    },
    caption: 'Every service shares TCP 443. Internal ports stay on loopback behind UFW.',
  },
  ru: {
    eyebrow: 'Интерактивное демо / Порт 443',
    title: 'Один TCP-порт, четыре маршрута, ни одной лишней подписи',
    subtitle: 'Переключайте тип трафика, чтобы увидеть, как nginx stream распределяет TLS Client Hello без расшифровки Reality.',
    pause: 'Пауза',
    play: 'Автопоказ',
    tabs: [
      {
        id: 'reality',
        label: 'Клиент Reality',
        sni: 'SNI: соседний-сайт.example (верный токен x25519)',
        route: 'nginx stream :443 -> Xray Reality -> туннель VLESS',
        verdict: 'Токен в TLS 1.3 session ID подтверждён. Открыт зашифрованный туннель.',
        tone: 'ok',
      },
      {
        id: 'prober',
        label: 'Активный сканер',
        sni: 'SNI: соседний-сайт.example (без токена или подделка)',
        route: 'nginx stream :443 -> Xray Reality -> настоящий сайт-маскировка',
        verdict: 'Соединение уходит на настоящий сайт. Сканер получает подлинный сертификат CA.',
        tone: 'warn',
      },
      {
        id: 'owner',
        label: 'Панель / семья',
        sni: 'Без SNI (голый IP) -> секретный путь /panel или /sub',
        route: 'nginx stream :443 -> nginx http :8443 -> ctld + SQLite',
        verdict: 'Краткоживущий IP-сертификат Let\'s Encrypt открывает панель или страницу подключения.',
        tone: 'accent',
      },
      {
        id: 'telegram',
        label: 'Telegram WEB',
        sni: 'SNI: tg.your-domain.example -> секретный путь или /',
        route: 'nginx stream :443 -> netweb (telemt) | сканеры -> чистый 404',
        verdict: 'Ссылка tg://webproxy идёт в telemt; корень и сканеры получают стандартный 404 без логов.',
        tone: 'accent',
      },
    ],
    nodes: {
      ingress: 'Вход TCP 443',
      demux: 'nginx stream',
      demuxSub: 'читает только SNI',
      reality: 'Xray Reality',
      realitySub: '127.0.0.1',
      tunnel: 'Туннель VLESS',
      decoySite: 'Настоящий сайт',
      panel: 'ctld и страницы',
      panelSub: 'IP-серт :8443',
      tg: 'netweb / 404-приманка',
      tgSub: 'telemt 3.5.17',
    },
    caption: 'Все сервисы делят один TCP 443. Внутренние порты живут на 127.0.0.1 за UFW.',
  },
  fa: {
    eyebrow: 'دموی تعاملی / پورت 443',
    title: 'یک پورت TCP، چهار مقصد، بدون اثر انگشت اضافه',
    subtitle: 'روی هر نوع ترافیک کلیک کنید تا ببینید nginx stream چطور بسته‌های TLS Client Hello را بدون رمزگشایی Reality هدایت می‌کند.',
    pause: 'توقف چرخش',
    play: 'پخش خودکار',
    tabs: [
      {
        id: 'reality',
        label: 'کاربر Reality',
        sni: 'SNI: neighbor-site.example (توکن معتبر x25519)',
        route: 'nginx stream :443 -> Xray Reality -> تونل VLESS',
        verdict: 'توکن درون session ID تأیید شد. تونل رمزنگاری‌شده باز می‌شود.',
        tone: 'ok',
      },
      {
        id: 'prober',
        label: 'پروب فعال سانسور',
        sni: 'SNI: neighbor-site.example (بدون توکن یا جعلی)',
        route: 'nginx stream :443 -> Xray Reality -> سایت واقعی هدف',
        verdict: 'اتصال دست‌نخورده عبور می‌کند. پروب گواهی واقعی CA سایت مقصد را می‌گیرد.',
        tone: 'warn',
      },
      {
        id: 'owner',
        label: 'پنل / خانواده',
        sni: 'بدون SNI (IP مستقیم) -> مسیر مخفی پنل یا صفحه اتصال',
        route: 'nginx stream :443 -> nginx http :8443 -> ctld + SQLite',
        verdict: 'گواهی کوتاه‌مدت IP از Let\'s Encrypt پنل مدیریت یا صفحه اتصال را باز می‌کند.',
        tone: 'accent',
      },
      {
        id: 'telegram',
        label: 'پروکسی وب تلگرام',
        sni: 'SNI: tg.your-domain.example -> مسیر مخفی یا /',
        route: 'nginx stream :443 -> netweb (telemt) | اسکن -> صفحه 404 استاندارد',
        verdict: 'مسیر معتبر به telemt می‌رسد؛ ریشه و اسکن‌ها پاسخ 404 استاندارد بدون لاگ می‌گیرند.',
        tone: 'accent',
      },
    ],
    nodes: {
      ingress: 'ورودی TCP 443',
      demux: 'nginx stream',
      demuxSub: 'فقط خواندن SNI',
      reality: 'Xray Reality',
      realitySub: '127.0.0.1',
      tunnel: 'تونل VLESS',
      decoySite: 'سایت واقعی هدف',
      panel: 'ctld و صفحات',
      panelSub: 'گواهی IP :8443',
      tg: 'netweb / تله 404',
      tgSub: 'telemt 3.5.17',
    },
    caption: 'همه سرویس‌ها روی TCP 443 قرار دارند. پورت‌های داخلی پشت UFW روی loopback می‌مانند.',
  },
  zh: {
    eyebrow: '交互式演示 / 443 端口',
    title: '一个 TCP 端口、四条去向、零多余指纹',
    subtitle: '点击下方流量类型，观察 nginx stream 如何在不解密 Reality 的情况下按 SNI 分流 TLS Client Hello。',
    pause: '暂停轮播',
    play: '自动轮播',
    tabs: [
      {
        id: 'reality',
        label: 'Reality 客户端',
        sni: 'SNI: neighbor-site.example（有效 x25519 令牌）',
        route: 'nginx stream :443 -> Xray Reality -> VLESS 隧道',
        verdict: 'TLS 1.3 session ID 中的令牌验证通过，建立加密隧道。',
        tone: 'ok',
      },
      {
        id: 'prober',
        label: '主动探测者',
        sni: 'SNI: neighbor-site.example（无令牌或伪造令牌）',
        route: 'nginx stream :443 -> Xray Reality -> 真实伪装网站',
        verdict: '连接原样转发给真实目标站，探测者拿到对方的正牌 CA 证书。',
        tone: 'warn',
      },
      {
        id: 'owner',
        label: '管理员 / 家人',
        sni: '无 SNI（裸 IP）-> 秘密管理路径或连接页路径',
        route: 'nginx stream :443 -> nginx http :8443 -> ctld + SQLite',
        verdict: '通过 Let\'s Encrypt 短期 IP 证书访问管理面板或一键连接页。',
        tone: 'accent',
      },
      {
        id: 'telegram',
        label: 'Telegram WEB',
        sni: 'SNI: tg.your-domain.example -> 秘密路径或根路径 /',
        route: 'nginx stream :443 -> netweb (telemt) | 探测 -> 标准 404 诱饵',
        verdict: '有效的 tg://webproxy 路径进入 telemt；根路径和扫描请求收到无日志的标准 404。',
        tone: 'accent',
      },
    ],
    nodes: {
      ingress: '入站 TCP 443',
      demux: 'nginx stream',
      demuxSub: '仅读取 SNI',
      reality: 'Xray Reality',
      realitySub: '127.0.0.1',
      tunnel: 'VLESS 隧道',
      decoySite: '真实伪装站点',
      panel: 'ctld 与连接页',
      panelSub: 'IP 证书 :8443',
      tg: 'netweb / 404 诱饵',
      tgSub: 'telemt 3.5.17',
    },
    caption: '所有服务共用 TCP 443，内部监听端口全部绑定在 loopback 并由 UFW 拦截。',
  },
};

const FOOTPRINT_COPY = {
  en: {
    eyebrow: 'Interactive Demo / Server Footprint',
    title: 'What actually runs on your VPS',
    subtitle: 'Switch server roles to compare Meridian 4\'s native processes against a typical Docker + database panel stack.',
    roles: [
      {
        id: 'control',
        label: 'Control + Exit',
        m4RamLabel: 'Fits comfortably on 1 GB RAM / 1 vCPU',
        m4Pct: 24,
        m4Procs: ['ctld (Python stdlib + 1 WAL SQLite)', 'netagent (static Rust)', 'netcore (Xray)', 'nginx', 'netweb (optional telemt)'],
        m4Note: 'Zero Docker daemon. Zero PostgreSQL. Zero Valkey. Every internal port stays behind UFW.',
        dkRamLabel: 'Typically asks for 2+ GB RAM / 2 vCPU',
        dkPct: 86,
        dkProcs: ['dockerd + containerd', 'PostgreSQL', 'Valkey / Redis', 'Web panel container', 'Subscription container', 'Node container + proxy'],
        dkNote: 'Published container ports write iptables rules that bypass UFW unless explicitly loopback-bound.',
      },
      {
        id: 'exit',
        label: 'Extra Exit',
        m4RamLabel: 'Fits on 512 MB - 1 GB RAM / 1 vCPU',
        m4Pct: 16,
        m4Procs: ['netagent (static Rust, outbound-only)', 'netcore (Xray)', 'nginx', 'netweb (optional telemt)'],
        m4Note: 'No panel, no database, no Python, no inbound management port opened on the firewall.',
        dkRamLabel: 'Typically 1 GB+ RAM + Docker runtime',
        dkPct: 54,
        dkProcs: ['dockerd + containerd', 'Node control container', 'Xray container', 'Inbound node API port'],
        dkNote: 'Still pulls the Docker daemon and opens a control-to-node management port.',
      },
      {
        id: 'relay',
        label: 'Domestic Relay',
        m4RamLabel: 'Runs on the smallest VPS plan',
        m4Pct: 6,
        m4Procs: ['netfwd (single static Realm binary)'],
        m4Note: 'One zero-copy static binary. No Docker, no Python, no nginx, no Xray, no keys on disk.',
        dkRamLabel: 'Often manual iptables or Docker forwarder',
        dkPct: 38,
        dkProcs: ['dockerd + forwarder container', 'or hand-written systemd/iptables'],
        dkNote: 'Requires manual drift tracking and separate firewall maintenance.',
      },
    ],
    m4Heading: 'Meridian 4 (Native)',
    dkHeading: 'Docker + DB Panel Stack',
    m4Badge: 'Zero Docker',
    dkBadge: 'Container + DB Stack',
  },
  ru: {
    eyebrow: 'Интерактивное демо / Ресурсы сервера',
    title: 'Что на самом деле работает на вашем VPS',
    subtitle: 'Переключайте роли сервера, чтобы сравнить нативный стек Meridian 4 с типовой панелью на Docker и базах данных.',
    roles: [
      {
        id: 'control',
        label: 'Контроль + Выход',
        m4RamLabel: 'Спокойно работает на 1 ГБ RAM / 1 vCPU',
        m4Pct: 24,
        m4Procs: ['ctld (Python stdlib + 1 файл SQLite WAL)', 'netagent (статический Rust)', 'netcore (Xray)', 'nginx', 'netweb (опц. telemt)'],
        m4Note: 'Никакого Docker, PostgreSQL и Valkey. Все внутренние порты закрыты UFW.',
        dkRamLabel: 'Обычно просит от 2 ГБ RAM / 2 vCPU',
        dkPct: 86,
        dkProcs: ['dockerd + containerd', 'PostgreSQL', 'Valkey / Redis', 'Контейнер панели', 'Контейнер подписок', 'Контейнер узла + прокси'],
        dkNote: 'Опубликованные порты Docker пишут правила iptables в обход UFW, если их не привязать к loopback.',
      },
      {
        id: 'exit',
        label: 'Дополнительный выход',
        m4RamLabel: 'Работает на 512 МБ - 1 ГБ RAM / 1 vCPU',
        m4Pct: 16,
        m4Procs: ['netagent (статический Rust, только исходящий)', 'netcore (Xray)', 'nginx', 'netweb (опц. telemt)'],
        m4Note: 'Без панели, базы и Python. На файрволе не открыт ни один порт управления.',
        dkRamLabel: 'Обычно от 1 ГБ RAM + движок Docker',
        dkPct: 54,
        dkProcs: ['dockerd + containerd', 'Контейнер агента узла', 'Контейнер Xray', 'Входящий порт API узла'],
        dkNote: 'Всё равно тянет Docker-демон и открывает входящий порт управления узлом.',
      },
      {
        id: 'relay',
        label: 'Внутренний ретранслятор',
        m4RamLabel: 'Хватает самого младшего тарифа VPS',
        m4Pct: 6,
        m4Procs: ['netfwd (один статический бинарник Realm)'],
        m4Note: 'Один zero-copy бинарник. Без Docker, Python, nginx, Xray и ключей на диске.',
        dkRamLabel: 'Часто ручной iptables или контейнер',
        dkPct: 38,
        dkProcs: ['dockerd + контейнер форвардера', 'или ручные правила systemd/iptables'],
        dkNote: 'Приходится вручную следить за конфигами и правилами файрвола.',
      },
    ],
    m4Heading: 'Meridian 4 (нативный)',
    dkHeading: 'Панель на Docker + БД',
    m4Badge: 'Без Docker',
    dkBadge: 'Контейнеры и БД',
  },
  fa: {
    eyebrow: 'دموی تعاملی / مصرف منابع سرور',
    title: 'دقیقاً چه چیزهایی روی VPS شما اجرا می‌شود',
    subtitle: 'نقش سرور را عوض کنید تا پشته بومی Meridian 4 را با پنل‌های مبتنی بر Docker و پایگاه‌داده مقایسه کنید.',
    roles: [
      {
        id: 'control',
        label: 'کنترل + خروجی',
        m4RamLabel: 'راحت روی 1 GB رم و 1 هسته اجرا می‌شود',
        m4Pct: 24,
        m4Procs: ['ctld (کتابخانه استاندارد Python + یک فایل SQLite)', 'netagent (باینری ایستای Rust)', 'netcore (Xray)', 'nginx', 'netweb (اختیاری telemt)'],
        m4Note: 'بدون Docker، بدون PostgreSQL، بدون Valkey. تمام پورت‌های داخلی پشت UFW می‌مانند.',
        dkRamLabel: 'معمولاً 2 GB+ رم و 2 هسته می‌خواهد',
        dkPct: 86,
        dkProcs: ['dockerd + containerd', 'PostgreSQL', 'Valkey / Redis', 'کانتینر پنل وب', 'کانتینر صفحه اشتراک', 'کانتینر نود + پراکسی'],
        dkNote: 'پورت‌های منتشرشده کانتینرها قوانین iptables می‌نویسند که UFW را دور می‌زنند.',
      },
      {
        id: 'exit',
        label: 'خروجی اضافه',
        m4RamLabel: 'روی 512 MB تا 1 GB رم اجرا می‌شود',
        m4Pct: 16,
        m4Procs: ['netagent (باینری Rust، فقط خروجی)', 'netcore (Xray)', 'nginx', 'netweb (اختیاری telemt)'],
        m4Note: 'بدون پنل، بدون دیتابیس، بدون Python و بدون هیچ پورت مدیریتی ورودی روی فایروال.',
        dkRamLabel: 'معمولاً 1 GB+ رم + سرویس Docker',
        dkPct: 54,
        dkProcs: ['dockerd + containerd', 'کانتینر کنترل نود', 'کانتینر Xray', 'پورت ورودی API نود'],
        dkNote: 'همچنان به سرویس Docker و باز کردن پورت مدیریتی روی نود نیاز دارد.',
      },
      {
        id: 'relay',
        label: 'رله داخلی',
        m4RamLabel: 'روی کوچک‌ترین پلن VPS اجرا می‌شود',
        m4Pct: 6,
        m4Procs: ['netfwd (یک باینری ایستای Realm)'],
        m4Note: 'یک باینری سبک بدون Docker، Python، nginx، Xray یا ذخیره کلید روی دیسک.',
        dkRamLabel: 'معمولاً iptables دستی یا کانتینر فورواردر',
        dkPct: 38,
        dkProcs: ['dockerd + کانتینر فورواردر', 'یا اسکریپت دستی systemd/iptables'],
        dkNote: 'نیازمند نگهداری دستی فایروال و پیکربندی جداگانه است.',
      },
    ],
    m4Heading: 'Meridian 4 (بومی)',
    dkHeading: 'پنل Docker + دیتابیس',
    m4Badge: 'بدون Docker',
    dkBadge: 'کانتینر + دیتابیس',
  },
  zh: {
    eyebrow: '交互式演示 / 服务器开销',
    title: '你的 VPS 上究竟运行着什么',
    subtitle: '切换服务器角色，对比 Meridian 4 原生进程与常见的 Docker + 数据库面板栈。',
    roles: [
      {
        id: 'control',
        label: '控制 + 出口',
        m4RamLabel: '1 GB 内存 / 1 vCPU 即可轻松运行',
        m4Pct: 24,
        m4Procs: ['ctld（Python 标准库 + 单个 SQLite WAL）', 'netagent（静态 Rust）', 'netcore（Xray）', 'nginx', 'netweb（可选 telemt）'],
        m4Note: '零 Docker、零 PostgreSQL、零 Valkey，所有内部端口均受 UFW 保护。',
        dkRamLabel: '通常要求 2 GB+ 内存 / 2 vCPU',
        dkPct: 86,
        dkProcs: ['dockerd + containerd', 'PostgreSQL', 'Valkey / Redis', 'Web 面板容器', '订阅页容器', '节点容器 + 反向代理'],
        dkNote: '容器发布的端口会直接写入 iptables 规则，容易绕过 UFW 防火墙。',
      },
      {
        id: 'exit',
        label: '额外出口节点',
        m4RamLabel: '512 MB - 1 GB 内存 / 1 vCPU 即可运行',
        m4Pct: 16,
        m4Procs: ['netagent（静态 Rust，仅出站）', 'netcore（Xray）', 'nginx', 'netweb（可选 telemt）'],
        m4Note: '无面板、无数据库、无 Python，防火墙无需开放任何入站管理端口。',
        dkRamLabel: '通常需要 1 GB+ 内存 + Docker 运行时',
        dkPct: 54,
        dkProcs: ['dockerd + containerd', '节点控制容器', 'Xray 容器', '入站节点 API 端口'],
        dkNote: '仍需运行 Docker 守护进程并暴露节点管理端口。',
      },
      {
        id: 'relay',
        label: '境内中继',
        m4RamLabel: '最小规格 VPS 即可胜任',
        m4Pct: 6,
        m4Procs: ['netfwd（单个静态 Realm 二进制）'],
        m4Note: '单个零拷贝静态程序。无 Docker、无 Python、无 nginx、无 Xray、磁盘不存密钥。',
        dkRamLabel: '通常需要手写 iptables 或 Docker 转发容器',
        dkPct: 38,
        dkProcs: ['dockerd + 转发容器', '或手工维护 systemd/iptables'],
        dkNote: '需要手工跟踪配置漂移和防火墙规则。',
      },
    ],
    m4Heading: 'Meridian 4（原生）',
    dkHeading: 'Docker + 数据库面板',
    m4Badge: '零 Docker',
    dkBadge: '容器与数据库栈',
  },
};

const FLEET_COPY = {
  en: {
    eyebrow: 'Interactive Demo / Outbound Fleet Control',
    title: 'Zero inbound management ports, signed state, safe resumes',
    subtitle: 'Step through how Meridian 4 pushes changes from your laptop to exits and straight into a relative\'s phone.',
    steps: [
      {
        id: 'compile',
        num: '1',
        label: 'Compile & Plan',
        badge: 'plan_hash: 8f3a...c91e',
        detail: 'Your laptop compiles cluster.yml into dependency-ordered resources with zero I/O, observes live servers, and binds your review to a cryptographic plan hash.',
      },
      {
        id: 'fence',
        num: '2',
        label: 'Fence & Apply',
        badge: 'generation 14 / CAS locked',
        detail: 'ctld checks the fleet generation fence so a stale laptop can never overwrite newer state. Every apply step checkpoints locally so interrupted runs resume cleanly.',
      },
      {
        id: 'sync',
        num: '3',
        label: 'Outbound netagent',
        badge: 'mTLS + Ed25519 verified',
        detail: 'Rust netagent on each exit dials out over HTTPS/443 via long-poll (zero inbound ports), verifies the Ed25519-signed desired state, reloads Xray/telemt, and enforces expiry even offline.',
      },
      {
        id: 'pwa',
        num: '4',
        label: 'One-Tap PWA',
        badge: 'no-store / 96 KB self-check',
        detail: 'Your relative opens one personal link in their language, adds the subscription in one tap (Happ / FlClashX / Clash Mi), or runs the built-in 96 KB freeze probe.',
      },
    ],
    diagram: {
      laptop: 'Your machine',
      laptopSub: 'cluster.yml / plan/apply',
      ctld: 'ctld + SQLite',
      ctldSub: 'CAS fence / Ed25519',
      exit: 'Exits (netagent)',
      exitSub: 'dials OUT on 443',
      phone: 'Relative\'s phone',
      phoneSub: 'Connection Page PWA',
    },
  },
  ru: {
    eyebrow: 'Интерактивное демо / Управление флотом',
    title: 'Ни одного входящего порта управления, подписанное состояние, безопасный повтор',
    subtitle: 'Пройдите путь изменения от вашего ноутбука до выходных серверов и телефона родственника.',
    steps: [
      {
        id: 'compile',
        num: '1',
        label: 'Сборка и план',
        badge: 'plan_hash: 8f3a...c91e',
        detail: 'Компилятор превращает cluster.yml в граф ресурсов без сети, сверяет его с живыми серверами и фиксирует ваш просмотр хешем плана.',
      },
      {
        id: 'fence',
        num: '2',
        label: 'Защита и apply',
        badge: 'поколение 14 / CAS-замок',
        detail: 'ctld проверяет поколение флота, чтобы старая копия cluster.yml не перезаписала свежее состояние. Каждый шаг сохраняет чекпоинт.',
      },
      {
        id: 'sync',
        num: '3',
        label: 'Исходящий netagent',
        badge: 'mTLS + подпись Ed25519',
        detail: 'Агент netagent на Rust сам подключается наружу по HTTPS/443 (ноль входящих портов), проверяет подпись Ed25519, обновляет Xray и telemt и следит за сроками даже офлайн.',
      },
      {
        id: 'pwa',
        num: '4',
        label: 'Страница в 1 тап',
        badge: 'no-store / тест 96 КБ',
        detail: 'Родственник открывает свою ссылку на нужном языке, добавляет подписку одним нажатием или запускает встроенный тест на зависание 14–24 КБ.',
      },
    ],
    diagram: {
      laptop: 'Ваш компьютер',
      laptopSub: 'cluster.yml / plan/apply',
      ctld: 'ctld + SQLite',
      ctldSub: 'CAS-замок / Ed25519',
      exit: 'Выходы (netagent)',
      exitSub: 'исходящий HTTPS 443',
      phone: 'Телефон семьи',
      phoneSub: 'Страница подключения',
    },
  },
  fa: {
    eyebrow: 'دموی تعاملی / کنترل ناوگان خروجی‌محور',
    title: 'صفر پورت مدیریتی ورودی، وضعیت امضاشده، ادامه ایمن',
    subtitle: 'مراحل رسیدن یک تغییر از لپ‌تاپ شما به سرورهای خروجی و گوشی اعضای خانواده را دنبال کنید.',
    steps: [
      {
        id: 'compile',
        num: '1',
        label: 'کامپایل و طرح',
        badge: 'plan_hash: 8f3a...c91e',
        detail: 'کامپایلر فایل cluster.yml را به منابع مرتب‌شده تبدیل می‌کند، سرورهای زنده را می‌سنجد و بررسی شما را به هش طرح گره می‌زند.',
      },
      {
        id: 'fence',
        num: '2',
        label: 'قفل نسل و اجرا',
        badge: 'نسل 14 / قفل CAS',
        detail: 'سرویس ctld شماره نسل را بررسی می‌کند تا نسخه قدیمی از لپ‌تاپ دیگر وضعیت جدید را بازنویسی نکند. هر مرحله با چک‌پوینت ذخیره می‌شود.',
      },
      {
        id: 'sync',
        num: '3',
        label: 'netagent خروجی',
        badge: 'mTLS + امضای Ed25519',
        detail: 'عامل Rust به صورت خروجی از طریق HTTPS/443 متصل می‌شود (صفر پورت ورودی)، امضای Ed25519 را بررسی می‌کند و انقضا را حتی در نبود ctld اعمال می‌کند.',
      },
      {
        id: 'pwa',
        num: '4',
        label: 'صفحه تک‌لمسی',
        badge: 'no-store / تست 96 KB',
        detail: 'عضو خانواده لینک شخصی را به زبان خودش باز می‌کند، با یک لمس اشتراک را اضافه می‌کند یا تست جریان 96 KB را اجرا می‌کند.',
      },
    ],
    diagram: {
      laptop: 'رایانه شما',
      laptopSub: 'cluster.yml / plan/apply',
      ctld: 'ctld + SQLite',
      ctldSub: 'قفل CAS / Ed25519',
      exit: 'خروجی‌ها (netagent)',
      exitSub: 'اتصال خروجی روی 443',
      phone: 'گوشی کاربر',
      phoneSub: 'صفحه اتصال PWA',
    },
  },
  zh: {
    eyebrow: '交互式演示 / 出站式集群控制',
    title: '零入站管理端口、签名状态、断点续跑',
    subtitle: '逐步查看配置变更如何从你的电脑抵达出口节点，并同步到家人的手机。',
    steps: [
      {
        id: 'compile',
        num: '1',
        label: '编译与计划',
        badge: 'plan_hash: 8f3a...c91e',
        detail: '纯编译器将 cluster.yml 编译为按依赖排序的资源列表，对比线上状态，并将你的确认绑定到 plan_hash。',
      },
      {
        id: 'fence',
        num: '2',
        label: '代数围栏与执行',
        badge: '第 14 代 / CAS 锁',
        detail: 'ctld 校验集群代数围栏，防止旧电脑上的过期配置覆盖新状态；每个步骤写入检查点，中断后可无缝续跑。',
      },
      {
        id: 'sync',
        num: '3',
        label: '出站 netagent',
        badge: 'mTLS + Ed25519 验签',
        detail: '每个出口上的 Rust netagent 通过 HTTPS/443 主动出站长轮询（零入站端口），校验 Ed25519 签名并热更新 Xray/telemt。',
      },
      {
        id: 'pwa',
        num: '4',
        label: '一键连接页 PWA',
        badge: 'no-store / 96 KB 探测',
        detail: '家人打开专属多语言链接，一键导入 Happ / FlClashX / Clash Mi，或直接运行内置 96 KB 限速冻结检测。',
      },
    ],
    diagram: {
      laptop: '你的电脑',
      laptopSub: 'cluster.yml / plan/apply',
      ctld: 'ctld + SQLite',
      ctldSub: 'CAS 围栏 / Ed25519',
      exit: '出口节点 (netagent)',
      exitSub: '443 端口主动出站',
      phone: '家人手机',
      phoneSub: '一键连接页 PWA',
    },
  },
};

function renderSniDemo(locale) {
  const c = SNI_COPY[locale] || SNI_COPY.en;
  const first = c.tabs[0];
  const tabsHtml = c.tabs
    .map(
      (t, i) =>
        `<button type="button" class="m4-tab${i === 0 ? ' is-active' : ''}" data-demo-tab="${esc(t.id)}" data-sni="${esc(t.sni)}" data-route="${esc(t.route)}" data-verdict="${esc(t.verdict)}" data-tone="${esc(t.tone)}" aria-pressed="${i === 0 ? 'true' : 'false'}">${esc(t.label)}</button>`,
    )
    .join('');

  return `<figure class="m4-demo m4-demo--sni" data-demo="sni" data-state="reality" data-autoplay="true">
  <div class="m4-demo__head">
    <div>
      <p class="m4-demo__eyebrow">${esc(c.eyebrow)}</p>
      <p class="m4-demo__title">${esc(c.title)}</p>
      <p class="m4-demo__sub">${esc(c.subtitle)}</p>
    </div>
    <button type="button" class="m4-demo__toggle" data-demo-play data-label-pause="${esc(c.pause)}" data-label-play="${esc(c.play)}" aria-pressed="true">${esc(c.pause)}</button>
  </div>
  <div class="m4-demo__tabs" role="group" aria-label="${esc(c.eyebrow)}">${tabsHtml}</div>
  <div class="m4-sni__stage" dir="ltr">
    <svg class="m4-sni__svg" viewBox="0 0 820 300" role="img" aria-label="${esc(c.title)}">
      <!-- Flow paths -->
      <path class="m4-path m4-path--in" d="M 155 150 L 285 150" />
      <path class="m4-path m4-path--reality m4-path--prober" d="M 415 130 C 460 130, 470 74, 520 74" />
      <path class="m4-path m4-path--reality" d="M 642 64 C 668 64, 674 44, 692 44" />
      <path class="m4-path m4-path--prober" d="M 642 84 C 668 84, 674 112, 692 112" />
      <path class="m4-path m4-path--owner" d="M 415 156 C 480 156, 510 184, 615 184" />
      <path class="m4-path m4-path--telegram" d="M 415 170 C 480 170, 500 250, 615 250" />

      <!-- Animated packet pulses -->
      <path class="m4-pulse m4-pulse--in" d="M 155 150 L 285 150" />
      <path class="m4-pulse m4-pulse--reality" d="M 415 130 C 460 130, 470 74, 520 74 M 642 64 C 668 64, 674 44, 692 44" />
      <path class="m4-pulse m4-pulse--prober" d="M 415 130 C 460 130, 470 74, 520 74 M 642 84 C 668 84, 674 112, 692 112" />
      <path class="m4-pulse m4-pulse--owner" d="M 415 156 C 480 156, 510 184, 615 184" />
      <path class="m4-pulse m4-pulse--telegram" d="M 415 170 C 480 170, 500 250, 615 250" />

      <!-- Nodes -->
      <g class="m4-node m4-node--ingress">
        <rect x="18" y="118" width="138" height="64" rx="12" />
        <text x="87" y="146" class="m4-node__t">${esc(c.nodes.ingress)}</text>
        <text x="87" y="166" class="m4-node__s">TLS 1.3 Client Hello</text>
      </g>
      <g class="m4-node m4-node--demux">
        <rect x="285" y="112" width="132" height="76" rx="14" />
        <text x="351" y="144" class="m4-node__t">${esc(c.nodes.demux)}</text>
        <text x="351" y="166" class="m4-node__s">${esc(c.nodes.demuxSub)}</text>
      </g>
      <g class="m4-node m4-node--reality">
        <rect x="518" y="44" width="124" height="60" rx="12" />
        <text x="580" y="70" class="m4-node__t">${esc(c.nodes.reality)}</text>
        <text x="580" y="90" class="m4-node__s">${esc(c.nodes.realitySub)}</text>
      </g>
      <g class="m4-node m4-node--tunnel">
        <rect x="690" y="18" width="118" height="50" rx="10" />
        <text x="749" y="48" class="m4-node__t">${esc(c.nodes.tunnel)}</text>
      </g>
      <g class="m4-node m4-node--decoy">
        <rect x="690" y="86" width="118" height="50" rx="10" />
        <text x="749" y="116" class="m4-node__t">${esc(c.nodes.decoySite)}</text>
      </g>
      <g class="m4-node m4-node--owner">
        <rect x="614" y="154" width="194" height="58" rx="12" />
        <text x="711" y="180" class="m4-node__t">${esc(c.nodes.panel)}</text>
        <text x="711" y="200" class="m4-node__s">${esc(c.nodes.panelSub)}</text>
      </g>
      <g class="m4-node m4-node--telegram">
        <rect x="614" y="224" width="194" height="58" rx="12" />
        <text x="711" y="250" class="m4-node__t">${esc(c.nodes.tg)}</text>
        <text x="711" y="270" class="m4-node__s">${esc(c.nodes.tgSub)}</text>
      </g>
    </svg>
  </div>
  <div class="m4-sni__readout" data-tone="${esc(first.tone)}">
    <div class="m4-sni__meta">
      <code data-readout-sni>${esc(first.sni)}</code>
      <code data-readout-route>${esc(first.route)}</code>
    </div>
    <p class="m4-sni__verdict" data-readout-verdict>${esc(first.verdict)}</p>
  </div>
  <figcaption class="m4-demo__cap">${esc(c.caption)}</figcaption>
</figure>`;
}

function renderFootprintDemo(locale) {
  const c = FOOTPRINT_COPY[locale] || FOOTPRINT_COPY.en;
  const first = c.roles[0];
  const tabsHtml = c.roles
    .map(
      (r, i) =>
        `<button type="button" class="m4-tab${i === 0 ? ' is-active' : ''}" data-fp-tab="${esc(r.id)}" data-m4-ram="${esc(r.m4RamLabel)}" data-m4-pct="${r.m4Pct}" data-m4-procs="${esc(JSON.stringify(r.m4Procs))}" data-m4-note="${esc(r.m4Note)}" data-dk-ram="${esc(r.dkRamLabel)}" data-dk-pct="${r.dkPct}" data-dk-procs="${esc(JSON.stringify(r.dkProcs))}" data-dk-note="${esc(r.dkNote)}" aria-pressed="${i === 0 ? 'true' : 'false'}">${esc(r.label)}</button>`,
    )
    .join('');

  const chips = (arr) => arr.map((p) => `<span class="m4-chip">${esc(p)}</span>`).join('');

  return `<figure class="m4-demo m4-demo--fp" data-demo="footprint">
  <div class="m4-demo__head">
    <div>
      <p class="m4-demo__eyebrow">${esc(c.eyebrow)}</p>
      <p class="m4-demo__title">${esc(c.title)}</p>
      <p class="m4-demo__sub">${esc(c.subtitle)}</p>
    </div>
  </div>
  <div class="m4-demo__tabs" role="group" aria-label="${esc(c.eyebrow)}">${tabsHtml}</div>
  <div class="m4-fp__grid">
    <div class="m4-fp__col m4-fp__col--m4">
      <div class="m4-fp__colhead">
        <strong>${esc(c.m4Heading)}</strong>
        <span class="m4-badge m4-badge--ok">${esc(c.m4Badge)}</span>
      </div>
      <div class="m4-fp__barwrap">
        <div class="m4-fp__bar m4-fp__bar--m4" data-fp-m4-bar style="width:${first.m4Pct}%"></div>
      </div>
      <p class="m4-fp__ram" data-fp-m4-ram>${esc(first.m4RamLabel)}</p>
      <div class="m4-fp__chips" data-fp-m4-procs>${chips(first.m4Procs)}</div>
      <p class="m4-fp__note" data-fp-m4-note>${esc(first.m4Note)}</p>
    </div>
    <div class="m4-fp__col m4-fp__col--dk">
      <div class="m4-fp__colhead">
        <strong>${esc(c.dkHeading)}</strong>
        <span class="m4-badge m4-badge--muted">${esc(c.dkBadge)}</span>
      </div>
      <div class="m4-fp__barwrap">
        <div class="m4-fp__bar m4-fp__bar--dk" data-fp-dk-bar style="width:${first.dkPct}%"></div>
      </div>
      <p class="m4-fp__ram" data-fp-dk-ram>${esc(first.dkRamLabel)}</p>
      <div class="m4-fp__chips" data-fp-dk-procs>${chips(first.dkProcs)}</div>
      <p class="m4-fp__note" data-fp-dk-note>${esc(first.dkNote)}</p>
    </div>
  </div>
</figure>`;
}

function renderFleetDemo(locale) {
  const c = FLEET_COPY[locale] || FLEET_COPY.en;
  const first = c.steps[0];
  const tabsHtml = c.steps
    .map(
      (s, i) =>
        `<button type="button" class="m4-tab${i === 0 ? ' is-active' : ''}" data-fleet-tab="${esc(s.id)}" data-badge="${esc(s.badge)}" data-detail="${esc(s.detail)}" aria-pressed="${i === 0 ? 'true' : 'false'}"><span class="m4-tab__num">${esc(s.num)}</span>${esc(s.label)}</button>`,
    )
    .join('');

  return `<figure class="m4-demo m4-demo--fleet" data-demo="fleet" data-step="compile">
  <div class="m4-demo__head">
    <div>
      <p class="m4-demo__eyebrow">${esc(c.eyebrow)}</p>
      <p class="m4-demo__title">${esc(c.title)}</p>
      <p class="m4-demo__sub">${esc(c.subtitle)}</p>
    </div>
  </div>
  <div class="m4-demo__tabs" role="group" aria-label="${esc(c.eyebrow)}">${tabsHtml}</div>
  <div class="m4-fleet__track" dir="ltr">
    <div class="m4-fleet__node" data-node="compile">
      <span class="m4-fleet__dot"></span>
      <strong>${esc(c.diagram.laptop)}</strong>
      <small>${esc(c.diagram.laptopSub)}</small>
    </div>
    <div class="m4-fleet__link" data-link="fence"><span></span></div>
    <div class="m4-fleet__node" data-node="fence">
      <span class="m4-fleet__dot"></span>
      <strong>${esc(c.diagram.ctld)}</strong>
      <small>${esc(c.diagram.ctldSub)}</small>
    </div>
    <div class="m4-fleet__link m4-fleet__link--rev" data-link="sync"><span></span></div>
    <div class="m4-fleet__node" data-node="sync">
      <span class="m4-fleet__dot"></span>
      <strong>${esc(c.diagram.exit)}</strong>
      <small>${esc(c.diagram.exitSub)}</small>
    </div>
    <div class="m4-fleet__link" data-link="pwa"><span></span></div>
    <div class="m4-fleet__node" data-node="pwa">
      <span class="m4-fleet__dot"></span>
      <strong>${esc(c.diagram.phone)}</strong>
      <small>${esc(c.diagram.phoneSub)}</small>
    </div>
  </div>
  <div class="m4-fleet__card">
    <span class="m4-badge m4-badge--accent" data-fleet-badge>${esc(first.badge)}</span>
    <p data-fleet-detail>${esc(first.detail)}</p>
  </div>
</figure>`;
}

const RENDERERS = {
  '<!-- demo:sni-demux -->': renderSniDemo,
  '<!-- demo:footprint -->': renderFootprintDemo,
  '<!-- demo:outbound-fleet -->': renderFleetDemo,
};

export function remarkBlogDemos() {
  return (tree, file) => {
    const locale = localeFromFile(file.path || file.history?.[0] || '');
    const visit = (node) => {
      node.children?.forEach((child, index) => {
        if (child.type === 'html') {
          const renderer = RENDERERS[child.value.trim()];
          if (renderer) {
            node.children[index] = { type: 'html', value: renderer(locale) };
            return;
          }
        }
        visit(child);
      });
    };
    visit(tree);
  };
}
