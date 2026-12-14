---
title: نحوهٔ کار Xray و nginx در کنار پنل VPN
description: مسیر اتصال در پورت ۴۴۳ را در Meridian 4 دنبال کنید و ببینید سرویس کنترل، پایگاه دادهٔ SQLite و عامل‌های نوشته‌شده با Rust چگونه بدون Docker کار می‌کنند.
sidebar:
  label: معماری
---

## پشته فناوری

- **VLESS+Reality** (Xray-core) — پروتکل اصلی. خود را به‌عنوان وب‌سایت TLS واقعی جا می‌زند: هر کسی که سرور را probe می‌کند گواهینامه واقعی آن سایت را می‌بیند (ترجیحاً سایتی که کنار سرور شما میزبانی می‌شود). فقط کلاینت‌هایی با کلید صحیح وارد تونل VPN می‌شوند.
- **XHTTP** (Xray-core) — یک مسیر TLS روی دامنه شما، یا وقتی دامنه ندارید، روی IP سرور با گواهینامه IP از Let's Encrypt.
- **WSS** (Xray-core) — یک مسیر TLS روی دامنه خودتان که در حالت domain اضافه می‌شود. وقتی Cloudflare دامنه را proxy می‌کند، این مسیر و XHTTP از CDN عبور می‌کنند و از IP block جان سالم به‌در می‌برند.
- **Hysteria2** (Xray-core) — آخرین راه‌حل روی UDP/443 برای شبکه‌های lossy که در obfuscation salamander پیچیده شده تا شبیه QUIC نباشد. به‌طور پیش‌فرض روشن است (`--no-hysteria2` آن را خاموش می‌کند).
- **پروکسی WEB تلگرام (`netweb`)** — [`telemt`](https://github.com/telemt/telemt) 3.5.17 اختیاری در حالت WEB روی دامنهٔ جداگانه و `base_path` تصادفی محرمانه (ببینید [پروکسی WEB تلگرام](/fa/telegram-proxy/)). درخواست‌های بدون احراز هویت و `/` به طعمهٔ loopback 404 پیش‌فرض nginx می‌روند؛ `netagent` رمزهای HMAC هر فرد را زنده از `ctld` همگام‌سازی می‌کند.
- **سرویس کنترل و پنل وب** — سرویس خود Meridian (`meridian serve`، در حال اجرا به‌عنوان `ctld`) روی سرور کنترل. کاربران، ترافیک، revisionها، تنظیمات حریم خصوصی و پشتیبان‌ها را در یک فایل SQLite نگه می‌دارد، اشتراک را در همهٔ قالب‌ها و صفحه‌های اتصال ارائه می‌کند و پنل وب توکار (کنسول مالک) را میزبانی می‌کند. به‌صورت یک واحد systemd اجرا می‌شود، بدون Docker و بدون سرور پایگاه داده.
- **agent گره** — یک برنامهٔ کوچک و ایستای Rust روی هر exit و هر routing gateway. خودش از طریق HTTPS روی پورت 443 به سرویس کنترل وصل می‌شود، امضای سندی را که دریافت می‌کند بررسی می‌کند و Xray (و در صورت فعال بودن، `netweb`) را به‌صورت سرویس‌های جداگانه اجرا می‌کند. گره‌ها هیچ پورت مدیریتی باز نمی‌کنند.
- **nginx** — TCP/443 عمومی را در اختیار دارد. ماژول stream بدون خاتمه TLS اتصالات را بر اساس SNI مسیریابی می‌کند؛ ماژول http برای سرویس کنترل، صفحات اتصال، اشتراک، مسیرهای domain و vhost اختیاری پروکسی WEB تلگرام TLS را خاتمه می‌دهد. گواهینامه‌ها از Let's Encrypt از طریق [acme.sh](https://github.com/acmesh-official/acme.sh) می‌آیند.
- **Realm** — TCP forwarder روی سرورهای relay.
- **uTLS** — اتصالات کلاینت Client Hello TLS یک مرورگر را کپی می‌کنند (Chrome، با نسخه‌های Firefox به‌عنوان ورودی‌های پشتیبان)، بنابراین مثل ترافیک معمولی مرورگر به نظر می‌رسند.

در نخستین اعمال تنظیمات بررسی‌شده، عنوان اشتراک، فاصلهٔ به‌روزرسانی، تماس عمومی مالک و صورت‌حساب سرورها از پیکربندی ناوگان مقداردهی می‌شوند؛ پس از آن پنل و خط فرمان آن‌ها را مستقیماً در سرویس کنترل ویرایش می‌کنند (حتی اگر خروجی آفلاین باشد) و اعمال‌های بعدی توپولوژی این ویرایش‌ها را حفظ می‌کنند.

## توپولوژی سرویس

### سرور تنها (`meridian deploy IP`)

```mermaid
%% caption: مسیریابی ترافیک تک‌سرور روی TCP 443 و TCP 80.
flowchart TD
    Internet((Internet)) -->|TCP 443| Nginx["nginx stream<br>SNI router"]
    Nginx -->|"SNI = camouflage target"| XrayReal["Xray Reality<br>(netcore via netagent)"]
    Nginx -->|"no SNI / server IP"| NginxHTTP["nginx http<br>:8443"]
    NginxHTTP -->|/page-path/| Page["Connection pages"]
    NginxHTTP -->|/page-path/sub/| Sub["Subscriptions"]
    NginxHTTP -->|/secret-path/| Service["Control service (ctld)<br>console, API, agents"]
    Internet -->|TCP 80| NginxACME["nginx<br>ACME challenges"]
    class Nginx,Service accent
    class XrayReal ok
    class NginxACME muted
```

بخش‌های عمومی این نمودار مسیرهای URL را نشان می‌دهند که `ctld` ارائه می‌کند: ریشهٔ مسیر صفحه پیوندهای قدیمی UUID را هدایت می‌کند و `/sub/` صفحهٔ مرورگر، پیکربندی برنامه و فایل‌های مشترک را تحویل می‌دهد.

nginx stream TLS را خاتمه **نمی‌دهد**. SNI را از Client Hello می‌خواند و جریان TCP خام را forward می‌کند. سرویس کنترل، صفحات اتصال و اشتراک با گواهینامه Let's Encrypt برای IP سرور (کوتاه‌مدت، تجدید خودکار) ارائه می‌شوند.

پیوند مشترک یک نشانی دارد: `/<page-path>/sub/<token>`. مرورگر صفحهٔ اتصال را دریافت می‌کند و برنامه پیکربندی مناسب خود را. پنل وب، API و نقطهٔ اتصال عامل‌ها روی مسیر مخفی جداگانه‌ای هستند که پیوندهای مشترک هرگز آن را افشا نمی‌کنند.

سرویس صفحه، `config.json` و مانیفست آن را از کاربران، نقطه‌های اتصال، ظاهر و کشورهای سرورهای خروجیِ فعلی می‌سازد. هر فرد، از جمله کسانی که در پنل وب اضافه شده‌اند، صفحه دارد. پاسخ‌های شخصی با `Cache-Control: no-store` و منع نمایه‌سازی ارائه می‌شوند؛ فایل‌های مشترکِ بستهٔ نصب‌شده زیر `/<page-path>/sub/~pwa/` نسخه‌ای بر پایهٔ محتوا دارند. nginx سیاست Referrer-Policy و فشرده‌سازی را اعمال می‌کند و سرویس CSP و دیگر سرآیندهای محافظ صفحه را می‌فرستد. پیوندهای قدیمی `/<page-path>/<uuid>/` به URL اشتراک فعلی هدایت می‌شوند. اعمال به‌روزرسانی فایل‌های قدیمی صفحه را حذف می‌کند و service worker قدیمی نسخه‌های کش‌شده را آزاد می‌کند.

### حالت Domain

```mermaid
%% caption: حالت دامنه همراه با Cloudflare CDN، پروتکل UDP Hysteria2 و پروکسی WEB تلگرام اختیاری (netweb).
flowchart TD
    Internet((Internet)) -->|TCP 443| Nginx["nginx stream<br>SNI router"]
    CDN["Cloudflare CDN"] -->|TCP 443| Nginx
    Nginx -->|"SNI = camouflage target"| XrayReal["Xray Reality"]
    Nginx -->|"SNI = your domain"| NginxDomain["nginx http<br>(domain cert)"]
    Nginx -->|"SNI = tg proxy domain"| NginxTG["nginx http<br>(tg proxy cert)"]
    Nginx -->|"no SNI / server IP"| NginxHTTP["nginx http :8443<br>ctld, pages, subs"]
    NginxHTTP -->|"/xhttp-path (no domain)"| XrayXHTTP
    NginxDomain -->|/xhttp-path| XrayXHTTP["Xray XHTTP"]
    NginxDomain -->|/ws-path| XrayWSS["Xray WSS"]
    NginxTG -->|"/base-path/"| NetWeb["netweb<br>(telemt WEB)"]
    NginxTG -->|"/"| Decoy["Stock 404 decoy<br>(loopback)"]
    Internet -.->|"UDP 443 (salamander)"| XrayHy2["Xray Hysteria2"]
    class Nginx,NginxDomain,NginxTG accent
    class XrayReal,XrayXHTTP,XrayWSS,XrayHy2,NetWeb ok
    class Decoy muted
```

دامنهٔ VPN فقط مسیرهای XHTTP/WSS را حمل می‌کند و پروکسی WEB تلگرام اختیاری نام میزبان فقط-DNS اختصاصی خود را دارد (`/` طعمهٔ 404 پیش‌فرض nginx را برمی‌گرداند)؛ سرویس کنترل، پنل وب و صفحات روی گواهینامه IP می‌مانند.

### Relays

```mermaid
%% caption: هدایت TCP رمزنگاری‌شدهٔ سرتاسری از طریق سرور واسطهٔ Realm.
flowchart LR
    Client([Client]) -->|TCP 443| Relay["Relay<br>(Realm / netfwd)"]
    Relay -->|raw TCP| Exit["Exit server<br>(abroad)"]
    Exit --> Internet((Internet))
    class Relay accent
    class Exit ok
```

relay ترافیک TCP خام را از IP داخلی به شنوندهٔ Reality روی سرور خروجی منتقل می‌کند. رمزنگاری سرتاسری بین کلاینت و خروجی برقرار است و relay هرگز متن آشکار را نمی‌بیند. سرورهای relay فقط Reality را حمل می‌کنند. `meridian setup` همچنین می‌تواند زنجیره‌های relay چندگامی و دروازه‌های مسیریابی بسازد که سرور خروجی (یا مجموعه‌ای از خروجی‌ها با بررسی سلامت) را بر اساس قانون انتخاب می‌کنند یا ترافیک منطبق را مستقیم از خود دروازه بیرون می‌فرستند.

### سرویس کنترل و agentها

```mermaid
%% caption: صفحهٔ کنترل: هر agent خودش از طریق HTTPS روی پورت 443 به ctld وصل می‌شود.
flowchart LR
    CLI["meridian CLI<br>(your machine)"] -->|"HTTPS, API token"| Service["Control service (ctld)<br>(control server)"]
    Owner(["Owner's browser"]) -->|"HTTPS, password"| Service
    Agent1["netagent<br>(exit: netcore + netweb)"] -->|"HTTPS long poll"| Service
    Agent2["netagent<br>(routing gateway)"] -->|"HTTPS long poll"| Service
    Apps(["Client apps"]) -->|"subscription"| Service
    class Service accent
    class Agent1,Agent2 ok
    class CLI,Owner,Apps muted
```

همهٔ اتصال‌ها به سمت سرویس کنترل است؛ هیچ چیزی به یک گره وصل نمی‌شود. هر agent خودش از طریق HTTPS روی 443 وصل می‌شود، منتظر سند جدید می‌ماند و گزارش می‌دهد چه چیزی را اعمال کرده و چه مقدار ترافیک شمرده است. سرویس کنترل هر سند گره را با کلید خود ناوگان امضا می‌کند و agent سندی را که امضایش تأیید نشود رد می‌کند، پس سند جعلی یا تکراری هیچ چیزی را تغییر نمی‌دهد. گرهٔ جدید با یک توکن ثبت یک‌بارمصرف که Meridian از طریق SSH به آن می‌دهد عضو می‌شود و سپس گواهینامه‌ای از مرجع صدور گواهی خود ناوگان دریافت می‌کند.

مصرف در هر گزارش فقط یک بار شمرده می‌شود، حتی اگر گزارش دوباره ارسال شود. سرویس به‌صورت پیش‌فرض مجموع مصرف از آغاز و آخرین فعالیت را بدون آدرس IP کاربران نگه می‌دارد. تنظیمات [حریم خصوصی](/fa/privacy/) مجموع روزانهٔ افراد و سرورها با مدت نگهداری محدود و اثر انگشت یا جزئیات کامل دستگاه را اضافه می‌کند.

## نحوه کار Reality

1. هر exit یک **x25519 keypair** دارد. کلاینت‌ها کلید عمومی را دریافت می‌کنند؛ کلید خصوصی روی سرور می‌ماند.
2. کلاینت روی پورت 443 با TLS Client Hello که نام هدف camouflage را شامل است (به مثال `www.google.com`) اتصال برقرار می‌کند.
3. برای ناظر، این اتصال عادی HTTPS به آن سایت است.
4. **prober** بدون کلید از طریق به سایت واقعی عبور می‌کند و گواهینامه معتبر آن را می‌بیند.
5. کلاینت با احراز هویت معتبر تونل VLESS را دریافت می‌کند.
6. **uTLS** Client Hello را مطابق Chrome می‌سازد، TLS fingerprinting را شکست می‌دهد.

برای نحوهٔ تعامل DPI، آزمون فعال و بررسی SNI/ASN با این لایه‌ها، [مسدودسازی چگونه کار می‌کند](/fa/how-blocking-works/) را ببینید.

## مدل State

- **توپولوژی** — `~/.config/meridian/cluster.yml` سرورها، نقش‌ها، پروتکل‌ها، مسیرها، دسترسی سرویس و وضعیت اعمال را نگه می‌دارد. افراد در SQLite سرویس کنترل زندگی می‌کنند.
- **افراد** — سرویس کنترل حساب‌ها، نام‌ها، کلیدها، وضعیت، سقف‌ها، انقضا و عضویت‌ها را در SQLite نگه می‌دارد؛ تغییرات CLI و پنل وب فوری‌اند.
- **Revisions** — سرویس کنترل هر apply بازبینی‌شده را ثبت می‌کند: چه کسی آن را انجام داد، طرح آن و اینکه اعمال شد یا نه. `meridian fleet history` آن‌ها را فهرست می‌کند.
- **Snapshots**: پس از تغییر از طریق CLI، نسخهٔ رمزنگاری‌شده روی همان رایانه‌ای ذخیره می‌شود که فرمان را اجرا کرده است. تغییرات بعدی پنل ممکن است هنوز در آن نسخه نباشند. ببینید [بازیابی](/fa/recovery/#سرور-کنترل-از-دست-رفت).
- **Saved servers** — `~/.config/meridian/servers.json` جزئیات اتصال SSH را شامل می‌شود.

## Plan و apply

Meridian توپولوژی را به قواعد دیوار آتش، مسیرهای nginx، گواهی‌ها، سرویس‌های Realm، عامل‌ها، اسناد گره، نقاط اتصال و تنظیمات سرویس تبدیل می‌کند. `plan` آن‌ها را بررسی می‌کند و `apply` هش بررسی‌شده را با نقاط بازیابی و قفل سرویس اعمال می‌کند. افراد مستقیماً در سرویس ساخته و حذف می‌شوند.

پس از همگرایی، منابعی که از توپولوژی خارج شده‌اند حذف می‌شوند. همه افراد تحت مدیریت سرویس‌اند. بارگذاری نسخه قدیمی ۴ افراد را در رکورد انتقال می‌گذارد: apply تأییدشده بعدی انتقال را اعلام می‌کند، حساب‌های موجود را حفظ می‌کند و پس از ثبت افراد مفقود را می‌سازد. پایان کار قابل تکرار است. سرور کنترل با `restore` جابه‌جا یا با `teardown` حذف می‌شود.

وضعیت، محدودیت‌ها و تاریخ انقضای کلاینت‌ها مال شماست، از CLI یا پنل وب؛ apply هرگز آن‌ها را تغییر نمی‌دهد.

## اختصاص Port

| Port | Service | Scope |
|------|---------|-------|
| 443/TCP | nginx stream (SNI router) | Public |
| 443/UDP | Xray Hysteria2 (on by default) | Public |
| 80/TCP | nginx (ACME challenges) | Public |
| 8443 | nginx http (control service, pages, subscriptions) | Internal |
| 8444 | nginx http, PROXY-protocol listener | Internal |
| 3000 | Control service (web panel, API, agents, subscriptions, pages) | localhost |
| 10000+ | Xray Reality (per-exit) | host network, firewalled |
| 18000+ | nginx http TLS vhosts (domain, self-steal, Telegram WEB proxy) | localhost |
| 19000+ | `netweb` (`telemt` 3.5.17 WEB mode, optional per-exit) | localhost |
| 19500+ | nginx stock-404 decoy upstream for `netweb` (optional) | localhost |
| 20000+ | Xray WSS (domain mode, per-exit) | host network, firewalled |
| 30000+ | Xray XHTTP (per-exit) | host network, firewalled |

Backend Xray و `netweb` ports از طریق nginx قابل دسترسی است؛ UFW آن‌ها را از اینترنت block می‌کند. agentها فقط خودشان وصل می‌شوند، پس هیچ گره‌ای پورت مدیریتی باز نمی‌کند. سرورهای Relay فقط SSH و پورت شنوندگی خود را باز می‌کنند.

## سرویس‌ها

نام واحدها و دایرکتوری‌ها خنثی است؛ پس میزبانی که `systemctl` یا `/opt` را نگاه می‌کند چیزی نمی‌بیند که نام نرم‌افزار VPN یا پراکسی را بدهد. `meridian check` و `meridian doctor` نقش پشت هر نام را نشان می‌دهند. سرورها به Docker نیازی ندارند.

**روی سرور کنترل:**
- `ctld` — سرویس کنترل، یعنی `meridian serve` از نصب pin‌شده در `/opt/ctld`، روی `127.0.0.1:3000` پشت nginx

**روی هر exit و routing gateway** (و سرور کنترل، وقتی خودش هم exit است):
- `netagent` — agent گره
- `netcore` — Xray که agent آن را اجرا و پیکربندی می‌کند
- `netweb` — پروکسی WEB تلگرام اختیاری (`telemt` 3.5.17 در حالت WEB، فقط روی خروجی‌ها) با پیکربندی و راه‌اندازی مجدد توسط agent

**روی هر relay:**
- `netfwd-*` — یک سرویس Realm برای هر گام relay

agent یک برنامهٔ ایستا برای سرورهای x86-64 و ARM64 است. وقتی نسخهٔ جدید build تازه‌ای می‌آورد، Meridian آن را در جا ارتقا می‌دهد و هویت گره را حفظ می‌کند.

## اشتراک‌گذاری VPS با سرویس‌های دیگر

Meridian به‌صورت بومی و بدون Docker اجرا می‌شود و می‌توانید آن را کنار ربات‌ها، APIها یا وب‌سایت‌های موجود روی یک VPS اجرا کنید، به شرط آنکه بدانید مالک کدام پورت‌ها، فایل‌ها و تنظیمات سیستمی است.

- **روی سرور مشترک از `--no-harden` استفاده کنید.** به‌طور پیش‌فرض Meridian تنظیمات SSH (ورود فقط با کلید)، fail2ban و فایروال UFW را اعمال می‌کند. روی میزبان مشترک `--no-harden` بدهید تا تنظیمات SSH و فایروال شما دست‌نخورده بماند (باز نگه داشتن پورت‌های TCP/UDP `443` و TCP `80` بر عهدهٔ شما خواهد بود). حتی با `--no-harden`، پایهٔ سرور همچنان بسته‌های لازم و `nginx` نسخهٔ ≥ 1.25 را نصب می‌کند، منطقهٔ زمانی را روی `UTC` می‌گذارد، BBR (`fq`) را فعال می‌کند و `unattended-upgrades` در APT را پیکربندی می‌کند.
- **هم‌زیستی روی پورت‌های 443 و 80.** `nginx` پورت عمومی `443/TCP` را از طریق ماژول `stream` (`ssl_preread on`) در اختیار دارد، بنابراین سرویس دیگری نمی‌تواند مستقیماً روی `443/TCP` گوش دهد. برای میزبانی وب‌سایت یا وب‌هوک HTTPS دیگر، برنامهٔ خود را روی یک پورت آزاد loopback (مثلاً `127.0.0.1:8080`) پشت vhost اختصاصی nginx اجرا کنید و نام میزبان آن را در `/etc/nginx/stream.d/` مسیریابی کنید. Meridian فایل‌های شما در `/etc/nginx/sites-enabled/` را تغییر نمی‌دهد و فقط سایت پیش‌فرض دست‌نخوردهٔ بستهٔ Debian/Ubuntu (`default`، تأییدشده با چک‌سام) را غیرفعال می‌کند. فایل‌های `meridian-v4-*.conf` و پاسخ‌دهندهٔ ACME روی پورت 80 (`meridian-v4-acme.conf`) را دست نزنید تا تمدید گواهینامه‌های Let's Encrypt ادامه یابد.
- **پورت‌ها و مسیرهای داخلی Meridian را اشغال نکنید.** سرویس‌های دیگر را روی `127.0.0.1:3000` (`ctld`)، `8443`/`8444` (TLS داخلی nginx)، `10085` (Xray gRPC API)، `127.0.0.1:40000` (WARP SOCKS5 اختیاری) یا بازه‌های `10000+` / `18000+` / `19000+` / `20000+` / `30000+` نبندید و خارج از `/opt/ctld/`، `/etc/ctld/`، `/var/lib/ctld/`، `/etc/netagent/`، `/usr/local/lib/netagent/`، `/var/lib/netagent/`، `/var/lib/netweb/`، `/etc/netfwd/` و `/etc/ssl/meridian/` نگه دارید.
- **ایزوله‌سازی واحدهای systemd.** سرویس `ctld.service` با کاربر اختصاصی کم‌امتیاز `ctld:ctld` و محدودیت‌های `ProtectSystem=strict`، `ProtectHome=yes`، `PrivateTmp=yes`، `NoNewPrivileges=yes`، `MemoryMax=256M` و اجازهٔ نوشتن فقط در `/var/lib/ctld` اجرا می‌شود. سرویس اختیاری `netweb.service` نیز همین قرنطینهٔ `ProtectSystem=strict` / `ProtectHome=yes` / `PrivateTmp=yes` را دارد (نوشتن فقط در `/var/lib/netweb`). سرویس `netagent.service` در کد خود یک فهرست سفید سخت‌گیرانه دارد و فقط زیر `/etc/netagent/` و `/usr/local/lib/netagent/` می‌نویسد و تنها واحدهای `net*.service` را مدیریت می‌کند.

## Teardown

روی آخرین سرور کنترل، `meridian teardown IP` پیش از حذف پایگاه دادهٔ فعال، نسخهٔ پشتیبان تأییدشده در یک رایانهٔ دیگر را بررسی می‌کند. فقط منابع تأییدشدهٔ Meridian را برمی‌دارد و در نصب مشترک مبهم متوقف می‌شود. نصب‌های 3.x را حذف نمی‌کند.

## محل فایل‌ها

### روی سرور کنترل
- `/opt/ctld/` — نصب pin‌شدهٔ سرویس کنترل
- `/etc/ctld/config.json` — پیکربندی آن
- `/var/lib/ctld/` — پایگاه دادهٔ آن (کاربران، ترافیک، revisionها، کلیدهای پشتیبان)
- `/etc/nginx/stream.d/meridian-v4-*.conf` — SNI routing
- `/etc/nginx/sites-available/meridian-v4-*.conf` — سایت‌های TLS و reverse proxy
- `/etc/ssl/meridian/` — گواهینامه‌ها

### روی هر exit و routing gateway
- `/usr/local/bin/netagent` — agent
- `/usr/local/bin/netweb` — باینری ایستای اختیاری `telemt` 3.5.17 (در صورت فعال بودن پروکسی WEB تلگرام)
- `/etc/netagent/` — اطلاعات ثبت، پیکربندی Xray و در صورت نیاز `netweb.toml` (`0600`)
- `/var/lib/netagent/` — کلیدها، گواهینامه و وضعیت آن
- `/var/lib/netweb/` — دایرکتوری وضعیت اختیاری `netweb`
- `/usr/local/lib/netagent/` — Xray

### روی هر relay
- `/etc/netfwd/` — پیکربندی Realm، اجرا شده از `/usr/local/bin/netfwd` توسط سرویس‌های systemd `netfwd-*`. میزبان‌های relay هیچ واحد مریدیان‌نام‌شده، مسیر یا نظر firewall (`fw-*`) ندارند.

### روی ماشین شما
- `~/.config/meridian/cluster.yml` — topology، دسترسی سرویس کنترل، کلیدها
- `~/.config/meridian/cluster.yml.bak` — backup گرفته‌شده پیش از عملیات تخریبی
- `~/.config/meridian/servers.json` — سرورهای SSH ذخیره شده
- `~/.config/meridian/setup.json` — پیشرفت `meridian setup` (بدون اسرار)
- `~/.config/meridian/snapshots/` — snapshotهای رمزنگاری‌شدهٔ سرویس کنترل
- `~/.config/meridian/device.key` — کلید این ماشین برای آن snapshotها
- `~/.config/meridian/ssh/meridian_ed25519` — کلید SSH مدیریت‌شده، وقتی تولید شود
- `~/.config/meridian/cache/` — update-check cache

این دایرکتوری در صورت تنظیم بودن `$XDG_CONFIG_HOME` از آن پیروی می‌کند و `MERIDIAN_HOME` آن را بازنویسی می‌کند. تا زمانی که `~/.config/meridian/` وجود ندارد، Meridian اگر `~/.meridian-v4/` یا `~/.meridian/` یک ناوگان داشته باشد (فایل `servers.json` دارد) از آن‌ها هم استفاده می‌کند. وضعیت Meridian 3.x در `~/.meridian/` هرگز دست نمی‌خورد.

چند ناوگان می‌توانند به‌صورت زمینه (`meridian context`) روی یک دستگاه باشند. این دایرکتوری زمینهٔ `default` است؛ هر زمینهٔ دیگر `cluster.yml`، نسخهٔ پشتیبان آن، `servers.json`، `setup.json`، snapshotها و کلید دستگاه خودش را در `contexts/NAME/` نگه می‌دارد، و کلید SSH، کش بررسی به‌روزرسانی، انتخاب زبان و Xray محلی مشترک می‌مانند. انتخاب با `--context`، سپس `MERIDIAN_CONTEXT`، سپس `current-context` ذخیره‌شده است؛ `MERIDIAN_HOME` یک ناوگان را ثابت می‌کند.

## پروفایل‌های دسترسی

پروفایل‌های نام‌گذاری‌شده بخشی از توپولوژی بازبینی‌شده‌اند و به مرجع‌های پایدار ورودی احراز هویت کامپایل می‌شوند. سرویس عضویت را در جدول جدا نگه می‌دارد و یک نگاشت مرجع دسترسی برای ساخت سند سرور، تحویل و پیش‌نمایش فعال می‌کند. apply عضویت را حفظ می‌کند؛ default کل ناوگان را مجاز می‌کند. نشانی‌های عمومی یک ورودی، اجرای دسترسی مشترک دارند. حذف دسترسی از رسیدهای موجود مسدودسازی جریان برای نسخهٔ کلید استفاده می‌کند، بدون ذخیرهٔ مشاهدهٔ اتصال.


## سیاست‌های مسیریابی دستگاه

پیکربندی بازبینی‌شده قانون‌های نام‌دار و محدود مقصد و تنظیم DNS را نگه می‌دارد. یک نمایش مشترک به Xray JSON، Mihomo، Stash و sing-box تبدیل می‌شود؛ Base64 این تنظیم‌ها را حمل نمی‌کند. پیش‌فرض سرورها و پروفایل‌های دسترسی با یک تابع انتخاب می‌شوند و پیش‌فرض‌های متعارض پذیرفته نمی‌شوند. اتصال مستقیم شبکهٔ محلی و جداسازی اثرانگشت حفظ می‌شود. برنامه‌ها از داده‌های جغرافیایی نسخهٔ ثابت و از پیش نصب‌شده استفاده می‌کنند، بدون دریافت مجموعه‌قانون از راه دور. [مسیریابی دستگاه](/fa/split-routing/) را ببینید.

- **قوانین پاسخ برنامه** — `delivery.response_rules` بازبینی‌شده پیش از انتخابگر داخلی، قالب، عدم ارائه، سرآیندهای نوع‌دار و سیاست برنامه را انتخاب می‌کند. سرویس، آزمون CLI و پیش‌نمایش پنل یک تصمیم خالص و حل‌کنندهٔ سیاست مشترک دارند؛ سرآیندهای درخواست گذرا می‌مانند.
