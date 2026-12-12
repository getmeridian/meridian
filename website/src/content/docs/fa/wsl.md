---
title: راه‌اندازی Windows و WSL
description: راه‌اندازی Meridian 4 در Windows با استفاده از Windows Terminal و WSL 2.
---

در Windows، ابزار Meridian را داخل **WSL 2** و در **Windows Terminal** اجرا کنید (روی Windows 11 از پیش نصب است و برای Windows 10 از Microsoft Store در دسترس است). از `conhost.exe` قدیمی، PowerShell بومی، Command Prompt و Git Bash استفاده نکنید. Windows Terminal فهرست‌های جهت‌دار ویزارد و کدهای QR ترمینال را تمیز نمایش می‌دهد و WSL 2 ابزار استاندارد OpenSSH و مجوزهای فایل لینوکس را فراهم می‌کند.

## ۱. نصب WSL 2

**Windows Terminal** را به‌صورت Administrator باز کنید، وارد یک تب PowerShell شوید و اجرا کنید:

```powershell
wsl --install
```

در صورت نیاز Windows را ری‌استارت کنید، سپس **Ubuntu** (یا Debian) را در یک تب جدید در Windows Terminal باز کنید. مطمئن شوید توزیع شما روی WSL 2 اجرا می‌شود:

```powershell
wsl --list --verbose
# اگر VERSION برابر 1 بود:
wsl --set-version Ubuntu 2
```

## ۲. نصب Meridian داخل WSL

در تب Ubuntu داخل Windows Terminal اجرا کنید:

```bash
sudo apt update && sudo apt install -y curl openssh-client ca-certificates
curl -sSf https://getmeridian.org/install.sh | sh
exec "$SHELL" -l
meridian --version
```

## ۳. استقرار با ویزارد تعاملی یا CLI

برای شروع ویزارد تعاملی، دستور `meridian` (پیش از پیکربندی هر سروری) یا `meridian setup` را اجرا کنید:

```bash
meridian setup
```

با کلیدهای جهت‌نما در فهرست‌ها جابه‌جا شوید و با `Enter` تأیید کنید. ویزارد آدرس سرور را می‌پرسد، زیرشبکهٔ سرور را برای یافتن سایت استتار اسکن می‌کند، امکان افزودن کاربران را می‌دهد و پیش از اعمال تغییرات یک بازبینی نشان می‌دهد.

اگر VPS فقط گذرواژهٔ `root` می‌پذیرد، نیازی به ساخت دستی کلید SSH ندارید. وقتی `meridian setup` یا `meridian deploy` به یک سرور دارای گذرواژه وصل می‌شود، به‌طور خودکار کلید `~/.config/meridian/ssh/meridian_ed25519` را می‌سازد و کلید عمومی را روی سرور نصب می‌کند. گذرواژه فقط یک بار استفاده می‌شود و هرگز ذخیره نمی‌شود.

برای یک سرور بدون پرسش‌های تعاملی، از `meridian deploy` استفاده کنید:

```bash
meridian deploy 198.51.100.10
# کاربر غیر root با sudo بدون گذرواژه:
meridian deploy 198.51.100.10 --user ubuntu
```

نسخهٔ Meridian 4 زیرشبکهٔ VPS را به‌طور خودکار برای انتخاب سایت استتار اسکن می‌کند، بنابراین نیازی به وارد کردن `--sni` ندارید.

## ۴. گزینه‌های کلید SSH در WSL

برای مدیریت کلید SSH در WSL سه راه دارید:

- **سپردن ساخت کلید به Meridian:** ساده‌ترین روش برای یک VPS تازه با ورود گذرواژه‌ای. Meridian کلید `~/.config/meridian/ssh/meridian_ed25519` را می‌سازد و مدیریت می‌کند.
- **وارد کردن کلید موجود از Windows:** کلید را به فایل‌سیستم لینوکس WSL کپی کنید و مجوز آن را اصلاح کنید (OpenSSH کلیدهای داخل `/mnt/c/` را رد می‌کند):
  ```bash
  mkdir -p ~/.ssh && chmod 700 ~/.ssh
  cp /mnt/c/Users/<you>/.ssh/id_ed25519* ~/.ssh/ && chmod 600 ~/.ssh/id_ed25519
  ```
- **ساخت کلید جدید داخل WSL:** یک کلید تازه بسازید و `~/.ssh/id_ed25519.pub` را به پنل VPS یا `~/.ssh/authorized_keys` سرور اضافه کنید:
  ```bash
  ssh-keygen -t ed25519 -C "meridian-wsl"
  cat ~/.ssh/id_ed25519.pub
  ```

اگر کلید شما passphrase دارد، پیش از استقرار آن را در agent داخلی WSL بارگذاری کنید:

```bash
eval "$(ssh-agent -s)" && ssh-add ~/.ssh/id_ed25519
```

## ۵. باز کردن لینک‌های چاپ‌شده در مرورگر Windows

وقتی Meridian لینک‌های پنل وب (`meridian panel`) یا صفحات اتصال کاربران را چاپ می‌کند:

- کلید `Ctrl` را نگه دارید و مستقیم روی لینک در Windows Terminal کلیک کنید.
- یا هر لینکی را از شل WSL با `explorer.exe` باز کنید:
  ```bash
  explorer.exe "https://198.51.100.10/<page-path>/sub/<token>"
  ```

## ۶. مرزهای فایل‌سیستم و وضعیت ناوگان

کلیدهای SSH و وضعیت Meridian را داخل فایل‌سیستم لینوکس WSL (`~/`) نگه دارید، نه زیر `/mnt/c/`. فایل‌های متصل‌شده از Windows مجوزهای باز دارند که OpenSSH آن‌ها را رد می‌کند و دسترسی به آن‌ها از ابزارهای لینوکس کندتر است.

```mermaid
%% caption: کلیدهای SSH و وضعیت ناوگان Meridian را در فایل‌سیستم لینوکس WSL نگه دارید، نه زیر /mnt/c/.
flowchart LR
    subgraph Windows["Windows filesystem (/mnt/c/)"]
        WinKey["/mnt/c/Users/NAME/.ssh/<br>Mounted perms (0777)<br>OpenSSH rejects keys here"]
        Browser["Windows browser<br>Ctrl+click or explorer.exe"]
    end
    subgraph WSL["WSL 2 Linux filesystem (ext4)"]
        WSLKey["~/.ssh/id_ed25519 (0600)<br>or ~/.config/meridian/ssh/"]
        State["~/.config/meridian/<br>cluster.yml, servers.json, snapshots/"]
        CLI["meridian CLI<br>in Windows Terminal"]
    end
    WinKey -->|"one-time cp + chmod 600"| WSLKey
    WSLKey --> CLI
    State --> CLI
    CLI -->|"printed URLs"| Browser
    class WinKey warn
    class WSLKey,State ok
    class CLI accent
    class Browser muted
```

توپولوژی ناوگان، سرورهای ذخیره‌شده و snapshotها در `~/.config/meridian/` داخل توزیع WSL شما ذخیره می‌شوند. فرمان‌های روزمره (`meridian client add`، `meridian panel` و `meridian check`) را از همین توزیع اجرا کنید.

برای پشتیبان‌گیری از توپولوژی یا انتقال آن به دستگاه دیگر، خروجی بگیرید:

```bash
meridian fleet export > fleet.yml
```

## مشکلات رایج

- **`meridian` پس از نصب پیدا نمی‌شود:** مسیر `~/.local/bin` را به پروفایل شل اضافه کنید و شل را دوباره باز کنید:
  ```bash
  echo 'export PATH="$HOME/.local/bin:$PATH"' >> ~/.bashrc && exec "$SHELL" -l
  ```
- **خطای `Permission denied` یا `UNPROTECTED PRIVATE KEY FILE` در SSH:** کلید را از `/mnt/c/` به `~/.ssh` منتقل کنید و مجوزها را محدود کنید:
  ```bash
  chmod 700 ~/.ssh && chmod 600 ~/.ssh/id_ed25519
  ```
- **به‌هم‌ریختگی فهرست‌های جهت‌دار یا کدهای QR:** از `conhost.exe` قدیمی به Windows Terminal مهاجرت کنید. اگر ناچار به استفاده از ترمینال ساده هستید، با تنظیم `MERIDIAN_PLAIN_PROMPTS=1` از promptهای شماره‌دار استفاده کنید.
- **بررسی سلامت سرورها:** دستور `meridian check` را برای بررسی ناوگان و گره‌ها از همان توزیع WSL اجرا کنید که `~/.config/meridian/` در آن قرار دارد.

## قدم‌های بعدی

- [شروع کار](/fa/getting-started/): اولین سرور خود را راه‌اندازی کنید و صفحات اتصال را به اشتراک بگذارید
- [نصب](/fa/installation/): نصب تأییدشده، نصب دستی با uv یا pipx و به‌روزرسانی‌ها
- [عیب‌یابی](/fa/troubleshooting/): راه‌حل مشکلات رایج استقرار و اتصال
