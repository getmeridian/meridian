---
title: Windows 和 WSL 设置
description: 使用 Windows Subsystem for Linux 在 Windows 上设置 Meridian。
---

在 Windows 上，请在 **Windows Subsystem for Linux (WSL 2)** 中运行 Meridian，而不是原生 PowerShell、命令提示符或 Git Bash——WSL 提供与其余文档一致的标准 OpenSSH 和 Linux 文件权限。

## 1. 安装 WSL 2

以管理员身份打开 PowerShell：

```powershell
wsl --install
```

按提示重启后，从开始菜单打开 **Ubuntu**（或 Debian），并确认其版本为 2：

```powershell
wsl --list --verbose
# 若 VERSION 显示为 1：
wsl --set-version Ubuntu 2
```

## 2. 在 WSL 内安装 Meridian

在 WSL 终端中运行：

```bash
sudo apt update && sudo apt install -y curl openssh-client ca-certificates
curl -sSf https://getmeridian.org/install.sh | bash
exec "$SHELL" -l
meridian --version
```

## 3. 在 WSL 内设置 SSH 密钥

在 WSL 主目录中生成密钥（不要放在 `/mnt/c/` 下）：

```bash
ssh-keygen -t ed25519 -C "meridian-wsl"
cat ~/.ssh/id_ed25519.pub
```

将公钥添加到 VPS 提供商控制台或服务器的 `~/.ssh/authorized_keys`，然后测试登录：

```bash
ssh root@198.51.100.10
```

如果密钥设有密码短语，部署前先加载到 WSL 自己的 agent：

```bash
eval "$(ssh-agent -s)" && ssh-add ~/.ssh/id_ed25519
```

*（如果服务器仅接受 `root` 密码，可跳过手动配密钥——交互式 `meridian deploy` 会为你创建并安装密钥。）*

## 4. 从 WSL 部署

```bash
meridian deploy 198.51.100.10
# 使用免密 sudo 的非 root 用户：
meridian deploy 198.51.100.10 --user ubuntu
```

Meridian 将集群配置保存在 WSL 内的 `~/.config/meridian/`。后续命令（`meridian client add`、`meridian test` 等）请在同一 WSL 发行版中运行。

## 常见问题

- **安装后找不到 `meridian`：** 将 `~/.local/bin` 加入 shell 配置并重新加载：
  ```bash
  echo 'export PATH="$HOME/.local/bin:$PATH"' >> ~/.bashrc && exec "$SHELL" -l
  ```
- **SSH 提示 `Permission denied`：** 将密钥留在 WSL 的 `~/.ssh` 中（切勿放在 `/mnt/c/`，SSH 会拒绝 Windows 挂载路径的权限）并修正权限：
  ```bash
  chmod 700 ~/.ssh && chmod 600 ~/.ssh/id_ed25519
  ```
- **交互式提示异常：** 直接通过参数传值（`meridian deploy 198.51.100.10 --sni www.cloudflare.com`）或设置 `MERIDIAN_PLAIN_PROMPTS=1`。
- **文件存放位置：** `~/.ssh` 和 `~/.config/meridian` 应始终位于 WSL 文件系统中，不要放在 `/mnt/c/`。

## 后续步骤

- [快速开始](/zh/getting-started/) — 部署你的第一台服务器
- [安装](/zh/installation/) — CLI 安装选项
- [故障排除](/zh/troubleshooting/) — 常见部署和连接问题
