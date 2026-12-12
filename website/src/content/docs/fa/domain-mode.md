---
title: حالت دامنه
description: افزودن مسیر پشتیبان CDN Cloudflare، پنهان‌سازی self-steal و نقش‌های جداگانهٔ DNS.
---

## حالت دامنه چه می‌افزاید

```bash
meridian deploy 198.51.100.10 --domain vpn.example.com
```

بدون دامنه، سرور خروجی از قبل Reality، XHTTP و Hysteria2 را روی آدرس IP خود با گواهی IP از Let's Encrypt ارائه می‌دهد. افزودن `--domain` دو تغییر ایجاد می‌کند:

- **XHTTP** به دامنهٔ شما منتقل می‌شود و مسیر **WSS** هم روی آن اضافه می‌شود؛ Meridian گواهی Let's Encrypt را با acme.sh صادر و به‌طور خودکار تمدید می‌کند.
- پس از فعال شدن پروکسی در Cloudflare، هر دو مسیر از CDN Cloudflare عبور می‌کنند و در صورت مسدود شدن IP سرور همچنان کار می‌کنند.

سرویس کنترل، پنل وب و صفحات اتصال روی گواهی IP سرور باقی می‌مانند؛ دامنه فقط مسیرهای VPN را حمل می‌کند.

Hysteria2 روی UDP/443 نیز به گواهی دامنه منتقل می‌شود (ببینید [Hysteria2 و Cloudflare](#hysteria2-و-cloudflare)). گزینهٔ `--no-hysteria2` آن را خاموش می‌کند.

```mermaid
%% caption: مقایسهٔ چهار نقش DNS: حالت پیش‌فرض بدون دامنه، مسیر پشتیبان CDN در Cloudflare، حالت self-steal فقط-DNS و زیردامنهٔ جداگانهٔ فقط-DNS برای پروکسی وب تلگرام.
flowchart LR
    IP["IP-only deploy<br>no domain"] -->|"direct IP cert"| Base["Reality + XHTTP<br>+ Hysteria2 UDP/443"]
    CF["VPN domain<br>--domain (proxied)"] -->|"Cloudflare CDN<br>orange cloud"| CDN["XHTTP + WSS via CDN<br>Hysteria2 direct UDP"]
    SS["Self-steal domain<br>--self-steal (DNS-only)"] -->|"direct TLS :443<br>grey cloud"| Own["Reality imitates your site<br>stock nginx 404 to probes"]
    TG["Telegram subdomain<br>separate DNS-only"] -->|"direct HTTPS :443<br>no CDN proxy"| Web["Telegram WEB proxy<br>secret base path"]
    class IP muted
    class CF accent
    class CDN ok
    class SS accent
    class Own ok
    class TG warn
    class Web ok
```

### Self-steal و پروکسی وب تلگرام

روی همین سرور خروجی، دامنه‌ها دو نقش دیگر هم دارند که هر دو به رکورد **فقط DNS** نیاز دارند (ابر خاکستری در Cloudflare، بدون پروکسی):

- **Self-steal (`--self-steal`)** به Reality امکان می‌دهد به‌جای سایت شخص ثالث، از دامنهٔ خودتان تقلید کند: دستور `meridian deploy 198.51.100.10 --sni www.example.com --self-steal` (یا `--domain vpn.example.com --self-steal`) را اجرا کنید. Meridian گواهی Let's Encrypt صادر می‌کند و به بررسی‌های بدون احراز هویت با صفحهٔ استاندارد `404` nginx پاسخ می‌دهد. چون نام پروکسی‌شده در Cloudflare به آدرس‌های Cloudflare اشاره می‌کند، ترکیب self-steal و CDN Cloudflare به دو نام نیاز دارد: یک نام فقط-DNS برای `--sni` و یک نام پروکسی‌شده برای `--domain`.
- **پروکسی وب تلگرام** به زیردامنهٔ اختصاصی و فقط-DNS خودش نیاز دارد (مثلاً `tg.example.com`) که از `--domain`، `--sni` و دامنهٔ پنل جدا باشد. آن را پشت پروکسی Cloudflare نگذارید. ببینید [پروکسی وب تلگرام](/fa/telegram-proxy/).

## راه‌اندازی Cloudflare

این ترتیب را دقیق رعایت کنید تا صدور گواهی با خطا روبه‌رو نشود:

1. دامنه را در Cloudflare اضافه کنید و یک **رکورد A** به آدرس IP سرور بسازید.
2. آیکن ابر را **خاکستری** نگه دارید (DNS only).
3. دستور `meridian deploy 198.51.100.10 --domain vpn.example.com` را اجرا کنید تا Meridian گواهی را صادر کند.
4. رکورد را به **ابر نارنجی** تغییر دهید (Proxied).
5. در بخش SSL/TLS گزینهٔ **Full (Strict)** را انتخاب کنید و در تنظیمات Network گزینهٔ **WebSockets** را روشن کنید.

فرمان `deploy` این مراحل را در پایان دوباره چاپ می‌کند.

> **مهم:** صدور و تمدید گواهی با چالش HTTP-01 روی پورت 80 انجام می‌شود. گزینهٔ **Always Use HTTPS** در Cloudflare این چالش را مختل می‌کند؛ آن را خاموش کنید یا مسیر `/.well-known/acme-challenge/*` را مستثنی کنید.

در برخی شبکه‌های محدودشده، اتصال‌های عبوری از Cloudflare پس از حدود ۱۶ تا ۲۴ کیلوبایت متوقف می‌شوند و آدرس‌های CDN خارجی معمولاً در فهرست سفید موبایل قرار ندارند. مسیرهای CDN را در کنار Reality و سرورهای واسطه به‌عنوان مسیر پشتیبان نگه دارید. ببینید [مسدودسازی چگونه کار می‌کند](/fa/how-blocking-works/).

## لینک‌های اتصال

اشتراک و صفحهٔ اتصال هر فرد همهٔ مسیرهای تنظیم‌شده را فهرست می‌کند:

| مسیر | نحوهٔ عبور | چه زمانی کمک می‌کند |
|------|-----------|---------------------|
| Reality | مستقیم به IP سرور | مسیر اصلی، کمترین تأخیر |
| XHTTP | دامنهٔ شما (در حالت پروکسی از طریق Cloudflare) | زمانی که Reality مسدود یا کند شده باشد |
| WSS | دامنهٔ شما (در حالت پروکسی از طریق Cloudflare) | زمانی که IP سرور مسدود شده باشد |
| Hysteria2 | IP سرور روی UDP/443 با گواهی دامنه | شبکه‌های دارای اتلاف بسته یا مسدودیت TCP |

برنامه‌هایی که از اشتراک Xray JSON، Mihomo یا sing-box استفاده می‌کنند، هنگام از کار افتادن یک مسیر به‌طور خودکار به مسیر بعدی می‌روند. برنامه‌های دیگر هر مسیر را به‌صورت یک گزینهٔ جداگانه نشان می‌دهند.

## Hysteria2 و Cloudflare

Hysteria2 روی UDP به‌طور مستقیم به IP سرور وصل می‌شود و از دامنه فقط برای اعتبارسنجی گواهی TLS استفاده می‌کند. به همین دلیل، پروکسی شدن رکورد A در Cloudflare (که ترافیک UDP دلخواه را عبور نمی‌دهد) آن را از کار نمی‌اندازد. مبهم‌سازی salamander ظاهر بسته‌ها را از QUIC پنهان می‌کند. در شبکه‌هایی که UDP مسدود است، برنامه‌ها به مسیرهای TCP بالاتر در اشتراک برمی‌گردند.

## اضافه کردن دامنه بعداً

دستور استقرار خود را دوباره با `--domain` اجرا کنید؛ لینک‌های Reality قبلی همچنان کار می‌کنند. برای حذف دامنه، استقرار را بدون `--domain` اجرا کنید: WSS حذف می‌شود، XHTTP و Hysteria2 به گواهی IP سرور برمی‌گردند و اشتراک‌ها به‌طور خودکار به‌روز می‌شوند.
