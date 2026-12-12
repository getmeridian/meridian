---
title: Windows and WSL Setup
description: Set up Meridian 4 on Windows using Windows Terminal and WSL 2.
---

On Windows, run Meridian inside **WSL 2** using **Windows Terminal** (included on Windows 11 and available from the Microsoft Store on Windows 10). Avoid legacy `conhost.exe`, PowerShell, Command Prompt, and Git Bash. Windows Terminal renders arrow-key wizard lists and terminal QR codes cleanly, while WSL 2 gives you standard OpenSSH and Linux file permissions.

## 1. Install WSL 2

Open **Windows Terminal** as Administrator, switch to a PowerShell tab, and run:

```powershell
wsl --install
```

Restart Windows if prompted, then open **Ubuntu** (or Debian) as a new tab in Windows Terminal. Confirm that your distribution uses WSL 2:

```powershell
wsl --list --verbose
# If VERSION shows 1:
wsl --set-version Ubuntu 2
```

## 2. Install Meridian inside WSL

In your Ubuntu tab inside Windows Terminal:

```bash
sudo apt update && sudo apt install -y curl openssh-client ca-certificates
curl -sSf https://getmeridian.org/install.sh | sh
exec "$SHELL" -l
meridian --version
```

## 3. Deploy with the guided wizard or CLI

Start the guided wizard by running `meridian` (before any server is configured) or `meridian setup`:

```bash
meridian setup
```

Use the arrow keys to move through lists and `Enter` to confirm. The wizard asks for your server address, scans the server's subnet for a camouflage site, lets you add people, and shows a review before making changes.

If your VPS only accepts a root password, you do not need to set up SSH keys ahead of time. When `meridian setup` or `meridian deploy` connects to a password-only server, it creates `~/.config/meridian/ssh/meridian_ed25519` and installs the public key on the server automatically. The password is used once and never saved.

For a single server without prompts, use `meridian deploy` directly:

```bash
meridian deploy 198.51.100.10
# Non-root user with passwordless sudo:
meridian deploy 198.51.100.10 --user ubuntu
```

Meridian 4 scans your VPS subnet to pick a camouflage target automatically, so you do not need to pass `--sni`.

## 4. SSH key options in WSL

You have three ways to handle SSH keys in WSL:

- **Let Meridian create its own key:** the simplest path on a fresh password-only VPS. Meridian generates and manages `~/.config/meridian/ssh/meridian_ed25519` for you.
- **Import an existing key from Windows:** copy it into the WSL Linux filesystem and fix its permissions (OpenSSH rejects keys stored under `/mnt/c/`):
  ```bash
  mkdir -p ~/.ssh && chmod 700 ~/.ssh
  cp /mnt/c/Users/<you>/.ssh/id_ed25519* ~/.ssh/ && chmod 600 ~/.ssh/id_ed25519
  ```
- **Generate a new key inside WSL:** create a dedicated key and add `~/.ssh/id_ed25519.pub` to your VPS provider or the server's `~/.ssh/authorized_keys`:
  ```bash
  ssh-keygen -t ed25519 -C "meridian-wsl"
  cat ~/.ssh/id_ed25519.pub
  ```

If your key has a passphrase, load it into WSL's SSH agent before deploying:

```bash
eval "$(ssh-agent -s)" && ssh-add ~/.ssh/id_ed25519
```

## 5. Open printed URLs in your Windows browser

When Meridian prints links for the Owner Console (`meridian panel`) or user connection pages:

- Hold `Ctrl` and click the URL directly in Windows Terminal.
- Or open any URL from the WSL shell with `explorer.exe`:
  ```bash
  explorer.exe "https://198.51.100.10/<page-path>/sub/<token>"
  ```

## 6. Filesystem boundaries and fleet state

Keep SSH keys and Meridian state inside the WSL Linux filesystem (`~/`), never under `/mnt/c/`. Files mounted from Windows expose permissive permissions that OpenSSH refuses and are slower to access from Linux tools.

```mermaid
%% caption: Keep SSH keys and Meridian fleet state in the WSL Linux filesystem, not under /mnt/c/.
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

Meridian stores fleet topology, saved servers, and snapshots in `~/.config/meridian/` inside your WSL distribution. Run day-to-day commands (`meridian client add`, `meridian panel`, `meridian check`) from the same distribution.

To back up your topology or move it to another machine, export it to a file:

```bash
meridian fleet export > fleet.yml
```

## Common gotchas

- **`meridian` not found after install:** add `~/.local/bin` to your shell profile and reload:
  ```bash
  echo 'export PATH="$HOME/.local/bin:$PATH"' >> ~/.bashrc && exec "$SHELL" -l
  ```
- **SSH `Permission denied` or `UNPROTECTED PRIVATE KEY FILE`:** move the key out of `/mnt/c/` into `~/.ssh` and lock down permissions:
  ```bash
  chmod 700 ~/.ssh && chmod 600 ~/.ssh/id_ed25519
  ```
- **Broken arrow-key lists or QR codes:** switch from legacy `conhost.exe` to Windows Terminal. If you must use a basic terminal, fall back to numbered prompts with `MERIDIAN_PLAIN_PROMPTS=1`.
- **Checking server health:** run `meridian check` (which verifies your fleet and nodes) from the same WSL distribution where `~/.config/meridian/` lives.

## Next steps

- [Getting Started](/en/getting-started/): deploy your first server and share connection pages
- [Installation](/en/installation/): verified installs, manual uv or pipx setup, and updates
- [Troubleshooting](/en/troubleshooting/): common deployment and connection fixes
