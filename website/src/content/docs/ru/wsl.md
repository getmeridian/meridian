---
title: Настройка в Windows (WSL)
description: Установка и запуск Meridian 4 в Windows через Windows Terminal и WSL 2.
---

В Windows запускайте Meridian внутри **WSL 2** через **Windows Terminal** (он встроен в Windows 11 и доступен в Microsoft Store для Windows 10). Не используйте старое окно `conhost.exe`, PowerShell, `cmd.exe` или Git Bash. В Windows Terminal корректно работают списки мастера со стрелками и QR-коды в консоли, а WSL 2 даёт стандартный OpenSSH и права доступа Linux.

## 1. Установите WSL 2

Откройте **Windows Terminal** от имени администратора, перейдите на вкладку PowerShell и выполните:

```powershell
wsl --install
```

Перезагрузите компьютер, если система попросит, затем откройте **Ubuntu** (или Debian) в новой вкладке Windows Terminal. Убедитесь, что используется версия 2:

```powershell
wsl --list --verbose
# Если в столбце VERSION указана 1:
wsl --set-version Ubuntu 2
```

## 2. Установите Meridian внутри WSL

На вкладке Ubuntu в Windows Terminal выполните:

```bash
sudo apt update && sudo apt install -y curl openssh-client ca-certificates
curl -sSf https://getmeridian.org/install.sh | sh
exec "$SHELL" -l
meridian --version
```

## 3. Разверните сервер через мастер или CLI

Запустите пошаговый мастер командой `meridian` (пока ни один сервер не настроен) или `meridian setup`:

```bash
meridian setup
```

Перемещайтесь по спискам стрелками и подтверждайте выбор клавишей `Enter`. Мастер спросит адрес сервера, просканирует подсеть сервера для подбора сайта маскировки, предложит добавить пользователей и покажет сводку перед применением изменений.

Если VPS принимает только пароль `root`, заранее создавать SSH-ключи не нужно. Когда `meridian setup` или `meridian deploy` подключается к серверу с входом по паролю, Meridian сам создаёт ключ `~/.config/meridian/ssh/meridian_ed25519` и устанавливает его на сервер. Пароль используется один раз и нигде не сохраняется.

Для одного сервера без интерактивных вопросов запустите `meridian deploy`:

```bash
meridian deploy 198.51.100.10
# Пользователь не root с беспарольным sudo:
meridian deploy 198.51.100.10 --user ubuntu
```

Meridian 4 сам сканирует подсеть VPS и подбирает подходящий сайт маскировки, поэтому указывать `--sni` вручную не нужно.

## 4. Варианты работы с SSH-ключами в WSL

В WSL есть три способа настроить SSH-ключ:

- **Доверить создание ключа Meridian:** самый простой вариант для нового VPS с входом по паролю. Meridian сам создаст и будет использовать `~/.config/meridian/ssh/meridian_ed25519`.
- **Импортировать существующий ключ из Windows:** скопируйте его в файловую систему Linux внутри WSL и задайте строгие права (OpenSSH отвергает ключи, лежащие в `/mnt/c/`):
  ```bash
  mkdir -p ~/.ssh && chmod 700 ~/.ssh
  cp /mnt/c/Users/<you>/.ssh/id_ed25519* ~/.ssh/ && chmod 600 ~/.ssh/id_ed25519
  ```
- **Создать новый ключ внутри WSL:** сгенерируйте ключ и добавьте `~/.ssh/id_ed25519.pub` в панели VPS-провайдера или в `~/.ssh/authorized_keys` на сервере:
  ```bash
  ssh-keygen -t ed25519 -C "meridian-wsl"
  cat ~/.ssh/id_ed25519.pub
  ```

Если ключ защищён парольной фразой, добавьте его в `ssh-agent` внутри WSL перед развёртыванием:

```bash
eval "$(ssh-agent -s)" && ssh-add ~/.ssh/id_ed25519
```

## 5. Как открывать ссылки в браузере Windows

Когда Meridian выводит ссылки на веб-панель (`meridian panel`) или страницы подключения пользователей:

- Зажмите `Ctrl` и кликните по ссылке прямо в Windows Terminal.
- Либо откройте любую ссылку из консоли WSL через `explorer.exe`:
  ```bash
  explorer.exe "https://198.51.100.10/<page-path>/sub/<token>"
  ```

## 6. Границы файловых систем и состояние флота

Храните SSH-ключи и состояние Meridian в файловой системе Linux внутри WSL (`~/`), а не в `/mnt/c/`. Смонтированные каталоги Windows имеют слишком открытые права, из-за чего OpenSSH отказывается принимать ключи, а Linux-утилиты работают с ними медленнее.

```mermaid
%% caption: Храните SSH-ключи и состояние флота Meridian в файловой системе Linux внутри WSL, а не в /mnt/c/.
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

Топология флота, список серверов и снимки хранятся в `~/.config/meridian/` внутри вашего дистрибутива WSL. Повседневные команды (`meridian client add`, `meridian panel`, `meridian check`) запускайте из того же дистрибутива.

Чтобы сохранить резервную копию топологии или перенести её на другой компьютер, выполните экспорт:

```bash
meridian fleet export > fleet.yml
```

## Частые проблемы

- **Команда `meridian` не найдена после установки:** добавьте `~/.local/bin` в профиль оболочки и перезапустите её:
  ```bash
  echo 'export PATH="$HOME/.local/bin:$PATH"' >> ~/.bashrc && exec "$SHELL" -l
  ```
- **Ошибка SSH `Permission denied` или `UNPROTECTED PRIVATE KEY FILE`:** перенесите ключ из `/mnt/c/` в `~/.ssh` и задайте строгие права:
  ```bash
  chmod 700 ~/.ssh && chmod 600 ~/.ssh/id_ed25519
  ```
- **Ломаются списки со стрелками или QR-коды:** переключитесь со старого `conhost.exe` на Windows Terminal. Если приходится работать в базовом терминале, включите нумерованные меню переменной `MERIDIAN_PLAIN_PROMPTS=1`.
- **Проверка состояния серверов:** запускайте `meridian check` для проверки флота и узлов из того же дистрибутива WSL, где лежит `~/.config/meridian/`.

## Что почитать дальше

- [С чего начать](/ru/getting-started/): развёртывание первого сервера и выдача страниц подключения
- [Установка](/ru/installation/): проверка контрольных сумм, установка через uv или pipx и обновления
- [Решение проблем](/ru/troubleshooting/): диагностика развёртывания и подключений
