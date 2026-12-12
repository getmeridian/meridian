---
title: Windows and WSL Setup
description: Set up Meridian on Windows using Windows Subsystem for Linux.
---

On Windows, run Meridian inside **Windows Subsystem for Linux (WSL 2)** rather than native PowerShell, Command Prompt, or Git Bash — WSL gives you standard OpenSSH and Linux file permissions matching the rest of the docs.

## 1. Install WSL 2

Open PowerShell as Administrator:

```powershell
wsl --install
```

Restart if prompted, then open **Ubuntu** (or Debian) from the Start menu. Confirm it runs version 2:

```powershell
wsl --list --verbose
# If VERSION shows 1:
wsl --set-version Ubuntu 2
```

## 2. Install Meridian inside WSL

In the WSL terminal:

```bash
sudo apt update && sudo apt install -y curl openssh-client ca-certificates
curl -sSf https://getmeridian.org/install.sh | bash
exec "$SHELL" -l
meridian --version
```

## 3. Set up SSH keys inside WSL

Generate a key in your WSL home directory (not under `/mnt/c/`):

```bash
ssh-keygen -t ed25519 -C "meridian-wsl"
cat ~/.ssh/id_ed25519.pub
```

Add the public key to your VPS provider or the server's `~/.ssh/authorized_keys`, then verify login:

```bash
ssh root@198.51.100.10
```

If your key has a passphrase, load it into WSL's own agent before deploying:

```bash
eval "$(ssh-agent -s)" && ssh-add ~/.ssh/id_ed25519
```

*(If your VPS accepts only a root password, you can skip manual key setup — an interactive `meridian deploy` creates and installs a key for you.)*

## 4. Deploy from WSL

```bash
meridian deploy 198.51.100.10
# Non-root user with passwordless sudo:
meridian deploy 198.51.100.10 --user ubuntu
```

Meridian saves its fleet files in `~/.config/meridian/` inside WSL. Run later commands (`meridian client add`, `meridian test`, etc.) from the same WSL distribution.

## Common gotchas

- **`meridian` not found after install:** add `~/.local/bin` to your shell profile and reload:
  ```bash
  echo 'export PATH="$HOME/.local/bin:$PATH"' >> ~/.bashrc && exec "$SHELL" -l
  ```
- **SSH `Permission denied`:** keep keys in `~/.ssh` inside WSL (never under `/mnt/c/`, whose Windows-mounted permissions SSH rejects) and tighten permissions:
  ```bash
  chmod 700 ~/.ssh && chmod 600 ~/.ssh/id_ed25519
  ```
- **Interactive prompt glitches:** pass options directly (`meridian deploy 198.51.100.10 --sni www.cloudflare.com`) or set `MERIDIAN_PLAIN_PROMPTS=1`.
- **Editing files from Windows:** keep `~/.ssh` and `~/.config/meridian` in the WSL filesystem, not `/mnt/c/`.

## Next steps

- [Getting Started](/en/getting-started/) — deploy your first server
- [Installation](/en/installation/) — CLI install options
- [Troubleshooting](/en/troubleshooting/) — common deployment and connection issues
