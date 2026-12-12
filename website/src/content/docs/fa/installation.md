---
title: نصب ابزار خط فرمان Meridian 4
description: بستهٔ meridian-vpn را در macOS، لینوکس یا ویندوز با WSL نصب کنید. روش بررسی نصب‌کننده، انتخاب نسخهٔ ۴ با uv یا pipx و مهاجرت از 3.x را بخوانید.
sidebar:
  label: نصب
---

## نصب سریع

```
curl -sSf https://getmeridian.org/install.sh | bash
```

این اسکریپت:
1. اگر [uv](https://docs.astral.sh/uv/) موجود نباشد آن را نصب می‌کند، pipx یا pip را به‌عنوان جایگزین استفاده می‌کند. نصب‌کنندهٔ uv با نسخه pin شده و پیش از اجرا با SHA-256 بررسی می‌شود.
2. بستهٔ `meridian-vpn` را از PyPI نصب می‌کند. برای نصب یک انتشار مشخص، شمارهٔ نسخهٔ منتشرشده را در `MERIDIAN_VERSION` قرار دهید.
3. در صورت نیاز پوشه ابزار را به PATH شل اضافه می‌کند
4. فقط وقتی sudo بدون گذرواژه در دسترس باشد `/usr/local/bin/meridian` را ایجاد می‌کند

## نصب تأییدشده

از [انتشارهای GitHub](https://github.com/getmeridian/meridian/releases) نسخه‌ای را انتخاب کنید که `install.sh` و `SHA256SUMS` را به پیوست دارد. در مثال زیر، برچسب انتشار را بدون `v` ابتدایی در `VERSION` قرار دهید و سپس فایل‌ها را دانلود و بررسی کنید:

```
VERSION=4.0.0b24  # نمونه: نسخه‌ای را که انتخاب کردید وارد کنید
curl -fLO https://github.com/getmeridian/meridian/releases/download/v$VERSION/install.sh
curl -fLO https://github.com/getmeridian/meridian/releases/download/v$VERSION/SHA256SUMS
sha256sum -c SHA256SUMS          # macOS: shasum -a 256 -c SHA256SUMS
less install.sh                  # optional: read it
MERIDIAN_VERSION=$VERSION bash install.sh
```

برای بررسی نسخهٔ موجود در getmeridian.org، خروجی `curl -sSf https://getmeridian.org/install.sh | sha256sum` را با `SHA256SUMS` همان release مقایسه کنید؛ تا وقتی اسکریپت پس از آن release تغییر نکرده باشد یکسان‌اند. وقتی جدیدترین release یک نسخهٔ بتا باشد، نسخهٔ موجود در وب‌سایت به‌طور پیش‌فرض همان بتا را نصب می‌کند و همان یک خط باعث می‌شود checksum آن با فایل پیوست release فرق کند.

## نصب دستی

با uv (توصیه شده):
```
uv tool install 'meridian-vpn>=4.0.0b0,<5'
```

با pipx:
```
pipx install 'meridian-vpn>=4.0.0b0,<5'
```

این فرمان‌ها Meridian 4 را نصب می‌کنند و نسخه‌های پیش‌انتشار 4.x را هم می‌پذیرند. برای نصب آخرین نسخهٔ پایدار، بدون محدود کردن نسخهٔ اصلی، `uv tool install meridian-vpn` یا `pipx install meridian-vpn` را اجرا کنید. این راهنما برای Meridian 4 است.

## به‌روزرسانی

```
meridian update
```

Meridian پیش از دستورهای تعاملی PyPI را بررسی می‌کند و نوتیس می‌دهد وقتی نسخه جدیدتری موجود است. هیچ به‌روزرسانی خودکار نصب نمی‌کند. `meridian update` با هر کدام از package manager‌هایی که ابزار را نصب کردند ارتقا می‌دهد و تأیید می‌کند که دستور فعال `meridian` نسخه جدید را نشان می‌دهد. برای automation از `MERIDIAN_DISABLE_UPDATE_CHECK=1` استفاده کنید.

به‌روزرسانی CLI هیچ تغییری بر روی سرورهای شما ایجاد نمی‌کند. اگر سرور کار می‌کند، عجله‌ای نیست؛ [یادداشت انتشار](https://github.com/getmeridian/meridian/releases) را بخوانید و سپس وقتی آماده باشید دستور `meridian deploy` (یا `meridian apply`) را دوباره اجرا کنید.

## ارتقا از 3.x

Meridian 4 **ارتقای درجا نیست**. پنل 3x-ui با سرویس کنترل و پنل وب خود Meridian جایگزین شده است و لینک‌های سرور 3.x قابل انتقال نیستند: هر کاربر به لینک جدیدی نیاز دارد.

سرورهای 3.x شما همچنان کار می‌کنند. سه گزینه پیش رو دارید:

- **ادامهٔ مدیریت سرورهای قدیمی با 3.x.** نسخهٔ 3.x ابزار CLI را نصب کنید (یا دستورهای موردی را با `uvx --from 'meridian-vpn<4' meridian ...` اجرا کنید):
  ```
  uv tool install 'meridian-vpn<4'
  ```
  (یا `pipx install 'meridian-vpn<4'`). در Meridian 3.17.3 و بالاتر، اجرای `meridian update` روی شاخهٔ 3.x می‌ماند، مگر اینکه `--major` بدهید.
- **مهاجرت به یک VPS تازه با Meridian 4 (پیشنهادی).**
  1. یک سرور تازه با Meridian 4 مستقر کنید: `meridian deploy NEW_IP`
  2. صفحه‌های اتصال جدید را به کاربران بدهید (`meridian client add NAME` برای هر نفر)
  3. پس از آنکه همه با لینک جدید متصل شدند، سرور قدیمی را در پنل میزبان حذف کنید، **فقط اگر آن VPS مختص Meridian 3.x بود**. اگر سرویس دیگری هم دارد، آن را روشن نگه دارید تا از داده‌ها نسخهٔ پشتیبان بگیرید و نصب قدیمی را از سرویس‌های دیگر جدا کنید. ناوگان جدید 4.x مالک سرور قدیمی نیست.
- **استفادهٔ مجدد از یک VPS اختصاصی 3.x.** Meridian 4 از استقرار روی سروری که هنوز 3.x دارد خودداری می‌کند، و **`meridian teardown` نسخهٔ ۴ هرگز 3.x را حذف نمی‌کند** (فقط ناوگان‌های تأییدشدهٔ 4.x را جمع‌آوری می‌کند). اگر آن VPS صرفاً به Meridian 3.x اختصاص داشته (هرگز سرور مشترک را پاک نکنید)، به کاربران اطلاع دهید که دسترسی فعلی قطع می‌شود و به لینک‌های جدید نیاز دارند؛ سپس سیستم‌عامل را در پنل میزبان دوباره نصب کنید یا ابتدا 3.x را با CLI نسخهٔ 3.x حذف کنید:
  ```
  uvx --from 'meridian-vpn<4' meridian teardown OLD_IP
  ```
  پس از آن Meridian 4 را روی سرور تمیز مستقر کنید.

Meridian 4 وضعیت خودش را در `~/.config/meridian/` نگه می‌دارد و وضعیت 3.x در `~/.meridian/` را هرگز نمی‌خواند و تغییر نمی‌دهد، پس هر دو نسخه می‌توانند روی یک ماشین کنار هم باشند؛ دستورهای fleet که فقط وضعیت 3.x را پیدا کنند، این گزینه‌ها را توضیح می‌دهند.

**بتاهای اولیهٔ Meridian 4 (Remnawave) متفاوت‌اند:** ناوگانی که با نسخه‌ای قدیمی‌تر از Meridian 4 مستقر شده روی پنل Remnawave اجرا می‌شود، نه 3x-ui. آن را می‌توان در جا و با حفظ همهٔ لینک‌ها با `meridian migrate` منتقل کرد: ببینید [انتقال از Remnawave](/fa/deploy/#انتقال-از-remnawave).

این مستندات Meridian 4 را شرح می‌دهند. [مستندات Meridian 3.17.3](https://github.com/getmeridian/meridian/tree/v3.17.3/website/src/content/docs/fa) برای سرورهایی که روی 3.x نگه می‌دارید در GitHub باقی می‌مانند.

## نیازمندی‌ها

- ابزار خط فرمان با **Python 3.11 تا 3.15** کار می‌کند. روی سرور، uv نسخهٔ جداگانه‌ای از Python 3.15 را برای سرویس مدیریت نصب می‌کند. نیازی به تغییر پایتون سیستم نیست.
- **دسترسی SSH** به سرور شما، به‌عنوان root یا کاربر با sudo بدون گذرواژه. ورود با کلید بهترین است؛ اگر سرور فقط گذرواژه می‌پذیرد، `meridian deploy` و `meridian setup` پیشنهاد می‌کنند برای Meridian کلیدی بسازند و یک بار با همان گذرواژه نصبش کنند (ببینید [سرورهای فقط با گذرواژه](/fa/deploy/#سرورهای-فقط-با-گذرواژه))

کدهای QR ترمینال با بستهٔ موجود `segno` رسم می‌شوند؛ به وابستگی سیستمی نیاز ندارد.

## تأیید نصب

```
meridian --version
```
