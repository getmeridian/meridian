---
title: راه‌اندازی Windows و WSL
description: راه‌اندازی Meridian در Windows با استفاده از Windows Subsystem for Linux.
---

در Windows، به‌جای PowerShell بومی، Command Prompt یا Git Bash، ‏Meridian را داخل **Windows Subsystem for Linux (WSL 2)** اجرا کنید تا OpenSSH استاندارد و مجوزهای فایل لینوکس مطابق بقیهٔ مستندات داشته باشید.

## ۱. نصب WSL 2

PowerShell را به‌صورت Administrator باز کنید:

```powershell
wsl --install
```

در صورت نیاز سیستم را ری‌استارت کنید، سپس **Ubuntu** (یا Debian) را از Start menu باز کنید و مطمئن شوید نسخهٔ ۲ فعال است:

```powershell
wsl --list --verbose
# اگر VERSION برابر 1 بود:
wsl --set-version Ubuntu 2
```

## ۲. نصب Meridian داخل WSL

در ترمینال WSL اجرا کنید:

```bash
sudo apt update && sudo apt install -y curl openssh-client ca-certificates
curl -sSf https://getmeridian.org/install.sh | bash
exec "$SHELL" -l
meridian --version
```

## ۳. تنظیم کلید SSH داخل WSL

کلید را داخل پوشهٔ home لینوکس بسازید (نه زیر `/mnt/c/`):

```bash
ssh-keygen -t ed25519 -C "meridian-wsl"
cat ~/.ssh/id_ed25519.pub
```

کلید عمومی را به پنل VPS یا `~/.ssh/authorized_keys` سرور اضافه کنید و ورود را امتحان کنید:

```bash
ssh root@198.51.100.10
```

اگر کلید شما passphrase دارد، پیش از استقرار آن را در agent داخلی WSL بارگذاری کنید:

```bash
eval "$(ssh-agent -s)" && ssh-add ~/.ssh/id_ed25519
```

*(اگر VPS فقط گذرواژهٔ `root` می‌پذیرد، نیازی به ساخت دستی کلید نیست — اجرای تعاملی `meridian deploy` کلید را خودش می‌سازد و نصب می‌کند.)*

## ۴. استقرار از WSL

```bash
meridian deploy 198.51.100.10
# برای کاربر غیر root با sudo بدون گذرواژه:
meridian deploy 198.51.100.10 --user ubuntu
```

Meridian فایل‌های ناوگان را در `~/.config/meridian/` داخل WSL نگه می‌دارد. فرمان‌های بعدی (`meridian client add`، `meridian test` و غیره) را از همین توزیع WSL اجرا کنید.

## مشکلات رایج

- **`meridian` پس از نصب پیدا نمی‌شود:** مسیر `~/.local/bin` را به پروفایل شل اضافه کنید و شل را دوباره باز کنید:
  ```bash
  echo 'export PATH="$HOME/.local/bin:$PATH"' >> ~/.bashrc && exec "$SHELL" -l
  ```
- **خطای `Permission denied` در SSH:** کلیدها را داخل `~/.ssh` در WSL نگه دارید (نه زیر `/mnt/c/` که SSH مجوزهایش را رد می‌کند) و مجوزها را اصلاح کنید:
  ```bash
  chmod 700 ~/.ssh && chmod 600 ~/.ssh/id_ed25519
  ```
- **اختلال در promptهای تعاملی:** مقادیر را مستقیم با پرچم بدهید (`meridian deploy 198.51.100.10 --sni www.cloudflare.com`) یا `MERIDIAN_PLAIN_PROMPTS=1` تنظیم کنید.
- **مسیرهای Windows:** پوشه‌های `~/.ssh` و `~/.config/meridian` را در فایل‌سیستم WSL نگه دارید، نه در `/mnt/c/`.

## قدم‌های بعدی

- [شروع کار](/fa/getting-started/) — اولین سرور خود را deploy کنید
- [نصب](/fa/installation/) — گزینه‌های نصب CLI
- [عیب‌یابی](/fa/troubleshooting/) — مشکلات رایج deploy و اتصال
