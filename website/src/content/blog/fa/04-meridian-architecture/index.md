---
title: "Meridian چگونه کنار هم چفت می‌شود: مسیریابی SNI، عامل‌های برون‌رو و توپولوژی بازبینی‌شده"
description: "چرا Meridian 4 توپولوژی را از وضعیت زندهٔ کاربران جدا می‌کند، تفکیک SNI با nginx و عامل‌های Rust فقط-برون‌رو چگونه کار می‌کنند و چطور plan/apply ناوگان‌های چندسروره را پیش‌بینی‌پذیر نگه می‌دارد."
date: 2026-03-17
updated: 2026-12-12
author: "Meridian Team"
category: engineering
tags:
  - architecture
  - nginx
  - xray
  - control-service
  - sni-routing
  - rust
readingTime: 6
heroAlt: "سه لایهٔ معماری نیمه‌شفاف با جریان‌های مسیریابی رمزنگاری‌شده"
---

ناوگان Meridian 4 کار خود را بین سه لایهٔ مجزا تقسیم می‌کند. کنترل TCP 443 عمومی در اختیار nginx است که تصمیم می‌گیرد هر جریان خام TLS به کجا برود. سرویس‌های بومی (`ctld` روی سرور کنترل، عامل ایستای Rust یعنی `netagent` به همراه Xray `netcore` روی هر خروجی، و `Realm` ایستا روی سرورهای واسطه) کنترل و ترافیک را بدون هیچ کانتینر Dockerی پیش می‌برند. همچنین یک فایل توپولوژی بازبینی‌شده روی کامپیوتر خودتان (`cluster.yml`) باعث می‌شود تغییرات چندسروره به‌جای بداهه‌کاری، تکرارپذیر باشند.

این نوشته منطق مهندسی پشت این مرزها را توضیح می‌دهد. برای جدول کامل پورت‌ها، نام واحدهای سرویس و مسیر فایل‌ها، [مرجع معماری](/fa/architecture/) را ببینید.

## نقش‌ها بدون سنگینی کانتینرها

هر سرور یک یا چند نقش مشخص می‌گیرد:

- **سرور کنترل:** سرویس کنترل توکار Meridian (`ctld` + یک فایل SQLite در حالت WAL) را روی `127.0.0.1:3000` اجرا می‌کند و میزبان کنسول مالک، صفحه‌های اتصال شخصی، نقطه‌های اشتراک و API ناوگان است. معمولاً به‌طور هم‌زمان نقش اولین خروجی شما را هم دارد.
- **خروجی (Exit):** جایی که ترافیک کاربران به سمت اینترنت آزاد خارج می‌شود. عامل ایستای Rust (`netagent`) را کنار Xray (`netcore`)، nginx و در صورت نیاز `netweb` (`telemt` 3.5.17 برای پروکسی WEB تلگرام) اجرا می‌کند. هیچ پایگاه داده، زمان اجرای Python یا پورت مدیریتی ورودی روی آن وجود ندارد.
- **سرور واسطه (Relay):** یک انتقال‌دهندهٔ TCP با `Realm` (`netfwd`) بدون کپی اضافه روی نشانی‌ای که کاربران می‌توانند به آن وصل شوند. بدون nginx، بدون Xray و بدون هیچ کلیدی روی دیسک.
- **دروازهٔ مسیریابی (Gateway):** یک گرهٔ مسیریابی Xray جلوی چند خروجی یا استخر خروجی‌های دارای پایش سلامت که مقصدها را بر اساس دامنه، `geosite:` یا قانون کشوری هدایت می‌کند.

دستور `meridian deploy IP` کوچک‌ترین ناوگان را می‌سازد (یک سرور در نقش کنترل + خروجی). دستور `meridian node add` خروجی اضافه می‌کند و `meridian relay add` سرور واسطه می‌افزاید. ویزارد راهنمای `meridian setup` می‌تواند هر چیدمانی، از جمله زنجیره‌های چندگامی relay و دروازه‌های مسیریابی را سرهم کند.

```mermaid
%% caption: سرویس کنترل، عامل‌های گره Rust فقط-برون‌رو، سرورهای خروجی و یک سرور واسطهٔ داخلی اختیاری با Realm.
flowchart LR
    You["Your machine<br>cluster.yml"] -->|"HTTPS API"| ControlSvc
    You -->|SSH| Exit2
    subgraph Control["Control server"]
        ControlSvc["Control service<br>ctld + SQLite"]
        Node1["netagent (Rust)<br>Xray (netcore)"]
    end
    subgraph Exit2["Exit 2"]
        Node2["netagent (Rust)<br>Xray (netcore)"]
    end
    Node1 -->|"outbound mTLS sync"| ControlSvc
    Node2 -->|"outbound mTLS sync"| ControlSvc
    App([Client app]) -->|direct| Node1
    App -->|direct| Node2
    App --> Relay["Relay<br>Realm (netfwd)"]
    Relay -->|raw TCP| Node2
    class ControlSvc accent
    class Node1,Node2 ok
```

به جهت پیکان میان `netagent` و `ctld` دقت کنید. پنل‌های چندگره‌ای سنتی روی هر خروجی یک پورت API مدیریتی باز می‌کنند تا پنل کنترل به صورت ورودی به آن وصل شود. Meridian 4 این جهت را برعکس می‌کند: هر خروجی با یک توکن ثبت یک‌بارمصرف عضو می‌شود، از مرجع صدور گواهی خود ناوگان یک گواهی mTLS می‌گیرد و خودش به‌صورت **برون‌رو** از طریق HTTPS عادی روی پورت 443 و با long-poll به `ctld` وصل می‌شود. هر سند وضعیت مطلوب با Ed25519 امضا می‌شود؛ `netagent` پیش از اعمال تغییرات امضا را تأیید می‌کند و حتی اگر `ctld` آفلاین شود، انقضای کلاینت‌ها را به‌طور محلی اعمال می‌کند.

## یک پورت عمومی با مسیریابی SNI

هر خروجی ماژول `stream` در nginx را روی TCP 443 اجرا می‌کند. این ماژول فیلد SNI را در TLS Client Hello بررسی می‌کند و جریان خام TCP را بدون رمزگشایی Reality هدایت می‌کند:

- **هدف استتار** به شنوندهٔ Reality در Xray روی loopback می‌رود.
- **دامنهٔ شما** در حالت دامنه به سرور داخلی TLS در nginx می‌رود که گواهی دامنه را برای XHTTP و WSS نگه می‌دارد.
- **نام میزبان پروکسی تلگرام** در صورت فعال بودن، به nginx HTTP برای `netweb` (`telemt`) می‌رود، در حالی که `/` و آزمون‌های بدون احراز هویت به یک طعمهٔ loopback با پاسخ استاندارد `404` و `access_log off` هدایت می‌شوند.
- **IP خام یا نبود SNI** به nginx HTTP روی `:8443` با گواهی کوتاه‌مدت Let's Encrypt برای IP می‌رسد و کنسول مالک (روی مسیر محرمانهٔ خودش) و صفحه‌های اتصال و اشتراک‌ها (روی مسیر جداگانه) را ارائه می‌کند.
- **هر SNI دیگر** مستقیم به سایت استتار واقعی روی پورت 443 منتقل می‌شود.

```mermaid
%% caption: مسیریابی SNI روی پورت 443 ترافیک Reality، مسیرهای دامنه، پروکسی WEB تلگرام، پنل کنترل و آزمون‌های ناشناخته را بدون رمزگشایی Reality تفکیک می‌کند.
flowchart TD
    App([Client app]) -->|TCP 443| Stream["nginx stream<br>reads SNI"]
    Stream -->|camouflage target| Reality["Xray Reality"]
    Stream -->|your domain| DomainTLS["nginx http<br>domain certificate"]
    Stream -->|Telegram hostname| TgTLS["nginx http<br>netweb or 404 decoy"]
    Stream -->|bare IP or no SNI| IPTLS["nginx http<br>IP certificate"]
    Stream -->|any other name| Site[("Real camouflage site")]
    DomainTLS -->|"/xhttp-path, /ws-path"| XrayTLS["Xray XHTTP / WSS"]
    IPTLS -->|"/xhttp-path (no domain)"| XrayTLS
    IPTLS -->|"/page-path/ (control server)"| Pages["Connection pages<br>and subscriptions"]
    IPTLS -->|"/secret-path/ (control server)"| Panel["Owner web console"]
    App -.->|"UDP 443, salamander"| Hy2["Xray Hysteria2"]
    class Stream accent
    class Reality,XrayTLS,Hy2,TgTLS ok
    class Site muted
```

شنونده‌های داخلی Xray از پورت‌های loopback تخصیص‌یافته با هش استفاده می‌کنند که در اعمال‌های مجدد ثابت می‌مانند و پشت UFW از اینترنت غیرقابل دسترس هستند.

## چهار روش اتصال در یک اشتراک

هر اشتراک تمام روش‌های فعال را به ترتیب اولویت فهرست می‌کند تا کلاینت‌های چندمسیره (Happ، FlClashX، Clash Mi و sing-box) در صورت اختلال به‌طور خودکار جابه‌جا شوند:

- **Reality** (اصلی، TCP 443): پروتکل VLESS درون TLS 1.3 که خود را جای همسایه‌ای در زیرشبکه (یا دامنهٔ فقط-DNS خودتان با `--self-steal`) جا می‌زند و از اثر انگشت uTLS کروم با پشتیبان فایرفاکس استفاده می‌کند.
- **XHTTP** (TCP 443): پروتکل VLESS درون درخواست‌های عادی HTTPS روی یک مسیر محرمانه که در حالت دامنه از CDN کلودفلر عبور می‌کند.
- **WSS** (TCP 443، فقط در حالت دامنه): پروتکل VLESS روی WebSocket پشت دامنهٔ شما و کلودفلر.
- **Hysteria2** (UDP 443، پیش‌فرض روشن): آخرین راه‌حل روی UDP پیچیده در مبهم‌سازی salamander تا شبیه QUIC نباشد.

![چهار روش اتصال به ترتیب اشتراک: Reality روی TCP 443 که تنها روشی است که relay منتقل می‌کند؛ XHTTP روی مسیر محرمانه و از طریق کلودفلر در حالت دامنه؛ WSS که به دامنه نیاز دارد؛ و Hysteria2 روی UDP 443 به‌عنوان آخرین راه‌حل.](./connection-methods.webp)

در حالت دامنه (`--domain`)، کلودفلر مسیرهای XHTTP و WSS را پروکسی می‌کند تا در صورت مسدود شدن IP سرور VPS، کلاینت‌ها همچنان وصل بمانند. Reality و Hysteria2 همچنان مستقیم به IP خروجی وصل می‌شوند (کلودفلر ترافیک خام Reality یا UDP را منتقل نمی‌کند) و کنسول و صفحه‌های اتصال روی گواهی IP می‌مانند تا دامنهٔ شما فقط مسیرهای پروکسی را حمل کند.

سرورهای واسطه برنامهٔ `Realm` را اجرا می‌کنند (واحدهای `netfwd-*` در `/etc/netfwd/`، بدون هیچ نشانه یا نام Meridian روی دیسک) و TCP خام را به شنوندهٔ Reality روی خروجی می‌رسانند. رمزنگاری TLS سرتاسری میان کلاینت و خروجی باقی می‌ماند، بنابراین سرور واسطه نه کلیدی دارد و نه متن آشکار را می‌بیند.

## دو نوع وضعیت: توپولوژی در برابر افراد

ابزارهای قدیمی‌تر استقرار پروکسی می‌کوشیدند همه چیز را در یک جا نگه دارند که از هر دو سمت دردسر ایجاد می‌کند: ویرایش دستی سرورها به مرور دچار انحراف می‌شود، و از سوی دیگر اجبار به اجرای یک بازاستقرار کامل SSH فقط برای متوقف کردن گوشی یک نفر بیش از حد کند است. Meridian 4 وضعیت را دقیقاً روی مرز طبیعی آن جدا می‌کند:

- **توپولوژی متعلق به `cluster.yml` و `plan`/`apply` است.** سرورها، نقش‌ها، مسیرهای پروتکل، relayها، دروازه‌ها، قوانین مسیریابی و تعریف پروفایل‌های دسترسی در فایل `cluster.yml` روی کامپیوتر شما قرار دارند. دستورهایی مانند `deploy`، `setup`، `node add`، `relay add`، `route add` و `profile add` توپولوژی را به‌روز می‌کنند. یک کامپایلر خالص (بدون I/O و بدون تولید راز) آن را به منابع تایپ‌شده با ترتیب وابستگی تبدیل می‌کند: قواعد UFW، پیکربندی‌های nginx، گواهی‌ها، واحدهای systemd و بسته‌های امضاشدهٔ وضعیت مطلوب.
- **افراد متعلق به پایگاه دادهٔ SQLite در `ctld` هستند.** افزودن یک عضو خانواده (`meridian client add`)، چرخش لینک لو رفته (`reissue`)، تغییر سهمیه‌ها یا زمان‌بندی‌ها و مدیریت عضویت‌ها در کنسول مالک، نوشتن‌های فوری و ثبت‌شده در API سرویس `ctld` هستند که ظرف چند ثانیه توسط `netagent` به خروجی‌ها می‌رسند.

```mermaid
%% caption: ویرایش‌های توپولوژی از کامپایلر خالص، هش بازبینی، اعمال دارای نقطهٔ ذخیره و حفاظ نسل ctld می‌گذرند، در حالی که افراد و سهمیه‌ها مستقیم در SQLite سرویس ctld نوشته می‌شوند.
flowchart LR
    Topo["cluster.yml<br>servers, paths, relays, routes"] --> Compiler["Pure compiler<br>no I/O, typed resources"]
    Compiler --> Plan["meridian plan<br>live diff + plan_hash"]
    Plan --> Apply["meridian apply<br>checkpointed per step"]
    Apply -->|"CAS generation fence"| Ctld["ctld + SQLite<br>revisions, people, quotas"]
    People["CLI / Owner Console<br>client add, reissue, quotas"] -->|"immediate HTTPS API"| Ctld
    Ctld -->|"Ed25519-signed state"| Agent["netagent on exits<br>reloads Xray & telemt"]
    class Compiler,Plan accent
    class Apply,Ctld,Agent ok
```

دو سازوکار ایمنی از اجراهای چندماشینه و نیمه‌کاره محافظت می‌کنند:

1. **اعمال دارای نقطهٔ ذخیره و مشاهدهٔ پس از اعمال.** دستور `meridian apply` دقیقاً به `plan_hash` و `review_hash` تأییدشده توسط شما مقید است، برای هر گام نقاط ذخیرهٔ ماندگار در `cluster.yml` ثبت می‌کند، هر گام زمان‌منقضی‌شده را پیش از تلاش دوباره مشاهده می‌کند و منابع حذف‌شده را تنها پس از همگرایی توپولوژی جدید برمی‌دارد.
2. **حفاظ نسل (generation fence) در سرور کنترل.** سرویس `ctld` یک شمارندهٔ نسل ناوگان با مقایسه و تعویض (CAS) و یک اجارهٔ قفل (lease) نگه می‌دارد. اگر لپ‌تاپ قدیمی‌تری را با یک `cluster.yml` کهنه (یا نسخهٔ CLI قدیمی‌تر از `ctld`) باز کنید، Meridian از اعمال آن سر باز می‌زند تا بی‌سروصدا روی وضعیت جدیدتر ناوگان ننویسد.

هر استقرار با دریافت پیکربندی واقعی یک کلاینت و عبور دادن ترافیک زنده از آن به پایان می‌رسد (`meridian test` همین بررسی سرتاسری را هر زمان دیگری اجرا می‌کند).

برای فهرست کامل پورت‌ها، واحدهای systemd و مسیر فایل‌ها، [مرجع معماری](/fa/architecture/) را ببینید.
