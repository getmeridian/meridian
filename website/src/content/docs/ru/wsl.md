---
title: Настройка в Windows (WSL)
description: Как установить и запускать Meridian в Windows с помощью подсистемы Windows для Linux (WSL).
---

В Windows запускайте Meridian внутри **Windows Subsystem for Linux (WSL 2)**, а не напрямую из PowerShell, `cmd.exe` или Git Bash: WSL даёт стандартный OpenSSH и корректные права доступа Linux к файлам ключей.

## 1. Установите WSL 2

Откройте PowerShell от имени администратора:

```powershell
wsl --install
```

Перезагрузите компьютер, если система попросит, затем откройте **Ubuntu** (или Debian) из меню «Пуск». Убедитесь, что используется версия 2:

```powershell
wsl --list --verbose
# Если в столбце VERSION указана 1:
wsl --set-version Ubuntu 2
```

## 2. Установите Meridian внутри WSL

В терминале WSL:

```bash
sudo apt update && sudo apt install -y curl openssh-client ca-certificates
curl -sSf https://getmeridian.org/install.sh | bash
exec "$SHELL" -l
meridian --version
```

## 3. Настройте SSH-ключ внутри WSL

Создайте ключ в домашнем каталоге WSL (не в `/mnt/c/`):

```bash
ssh-keygen -t ed25519 -C "meridian-wsl"
cat ~/.ssh/id_ed25519.pub
```

Добавьте открытый ключ в панели VPS-провайдера или в `~/.ssh/authorized_keys` на сервере и проверьте вход:

```bash
ssh root@198.51.100.10
```

Если ключ защищён парольной фразой, добавьте его в `ssh-agent` внутри WSL:

```bash
eval "$(ssh-agent -s)" && ssh-add ~/.ssh/id_ed25519
```

*(Если сервер принимает только пароль `root`, ключ можно не создавать вручную — интерактивный `meridian deploy` сам создаст и установит ключ.)*

## 4. Запустите развёртывание из WSL

```bash
meridian deploy 198.51.100.10
# Для пользователя не root с беспарольным sudo:
meridian deploy 198.51.100.10 --user ubuntu
```

Файлы конфигурации сохраняются в `~/.config/meridian/` внутри WSL. Последующие команды (`meridian client add`, `meridian test` и др.) запускайте из того же дистрибутива WSL.

## Частые проблемы

- **Команда `meridian` не найдена после установки:** добавьте `~/.local/bin` в профиль оболочки и перезапустите её:
  ```bash
  echo 'export PATH="$HOME/.local/bin:$PATH"' >> ~/.bashrc && exec "$SHELL" -l
  ```
- **Ошибка SSH `Permission denied`:** храните ключи в `~/.ssh` внутри WSL (не в `/mnt/c/`, чьи права Windows SSH отвергает) и задайте строгие права:
  ```bash
  chmod 700 ~/.ssh && chmod 600 ~/.ssh/id_ed25519
  ```
- **Сбои интерактивных списков:** передайте параметры флагами (`meridian deploy 198.51.100.10 --sni www.cloudflare.com`) или задайте `MERIDIAN_PLAIN_PROMPTS=1`.
- **Хранение файлов:** держите `~/.ssh` и `~/.config/meridian` в файловой системе WSL, а не на `/mnt/c/`.

## Что почитать дальше

- [С чего начать](/ru/getting-started/) — развёртывание первого сервера
- [Установка](/ru/installation/) — все способы установки и обновления CLI
- [Решение проблем](/ru/troubleshooting/) — диагностика подключения и серверов
