---
title: Windows 和 WSL 设置
description: 在 Windows 上使用 Windows Terminal 和 WSL 2 设置 Meridian 4。
---

在 Windows 上，请在 **Windows Terminal** 中运行 **WSL 2** 来使用 Meridian（Windows 11 已预装 Windows Terminal，Windows 10 可在 Microsoft Store 安装）。不要使用旧版 `conhost.exe`、原生 PowerShell、命令提示符或 Git Bash。Windows Terminal 能清晰显示向导的方向键列表和终端二维码，WSL 2 则提供标准 OpenSSH 和 Linux 文件权限。

## 1. 安装 WSL 2

以管理员身份打开 **Windows Terminal**，切换到 PowerShell 标签页并运行：

```powershell
wsl --install
```

按提示重启 Windows，然后在 Windows Terminal 中打开新的 **Ubuntu**（或 Debian）标签页，确认其版本为 WSL 2：

```powershell
wsl --list --verbose
# 若 VERSION 显示为 1：
wsl --set-version Ubuntu 2
```

## 2. 在 WSL 内安装 Meridian

在 Windows Terminal 的 Ubuntu 标签页中运行：

```bash
sudo apt update && sudo apt install -y curl openssh-client ca-certificates
curl -sSf https://getmeridian.org/install.sh | sh
exec "$SHELL" -l
meridian --version
```

## 3. 使用交互式向导或 CLI 部署

在尚未配置服务器时直接运行 `meridian`，或运行 `meridian setup` 启动交互式向导：

```bash
meridian setup
```

使用方向键浏览列表，按 `Enter` 确认。向导会询问服务器地址、扫描服务器所在子网以挑选伪装网站、让你添加用户，并在执行更改前展示审核摘要。

如果你的 VPS 仅接受 `root` 密码，无需提前手动配置 SSH 密钥。当 `meridian setup` 或 `meridian deploy` 连接仅支持密码的服务器时，Meridian 会自动创建 `~/.config/meridian/ssh/meridian_ed25519` 并将公钥安装到服务器。密码只使用一次，绝不保存。

如果只有一台服务器且不想回答提示，可以直接使用 `meridian deploy`：

```bash
meridian deploy 198.51.100.10
# 使用免密 sudo 的非 root 用户：
meridian deploy 198.51.100.10 --user ubuntu
```

Meridian 4 会自动扫描 VPS 所在子网来选择伪装目标，无需手动传递 `--sni`。

## 4. WSL 中的 SSH 密钥方式

在 WSL 中处理 SSH 密钥有三种方式：

- **让 Meridian 自动创建密钥：** 对于仅支持密码的新 VPS，这是最省事的方式。Meridian 会自动生成并管理 `~/.config/meridian/ssh/meridian_ed25519`。
- **从 Windows 导入已有密钥：** 将密钥复制到 WSL 的 Linux 文件系统中并修正权限（OpenSSH 会拒绝存放在 `/mnt/c/` 下的密钥）：
  ```bash
  mkdir -p ~/.ssh && chmod 700 ~/.ssh
  cp /mnt/c/Users/<you>/.ssh/id_ed25519* ~/.ssh/ && chmod 600 ~/.ssh/id_ed25519
  ```
- **在 WSL 中生成新密钥：** 创建专用密钥，并将 `~/.ssh/id_ed25519.pub` 添加到 VPS 提供商控制台或服务器的 `~/.ssh/authorized_keys`：
  ```bash
  ssh-keygen -t ed25519 -C "meridian-wsl"
  cat ~/.ssh/id_ed25519.pub
  ```

如果密钥设有密码短语，部署前先加载到 WSL 的 SSH agent：

```bash
eval "$(ssh-agent -s)" && ssh-add ~/.ssh/id_ed25519
```

## 5. 在 Windows 浏览器中打开终端链接

当 Meridian 输出网页面板（`meridian panel`）或用户连接页面的链接时：

- 在 Windows Terminal 中按住 `Ctrl` 并直接点击链接。
- 或者在 WSL 终端中通过 `explorer.exe` 打开任意网址：
  ```bash
  explorer.exe "https://198.51.100.10/<page-path>/sub/<token>"
  ```

## 6. 文件系统边界与集群状态

请将 SSH 密钥和 Meridian 状态保存在 WSL 的 Linux 文件系统（`~/`）中，不要放在 `/mnt/c/` 下。Windows 挂载目录的权限过于宽松，OpenSSH 会拒绝使用其中的密钥，Linux 工具访问也更慢。

```mermaid
%% caption: 请将 SSH 密钥和 Meridian 集群状态保存在 WSL 的 Linux 文件系统中，不要放在 /mnt/c/ 下。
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

Meridian 将集群拓扑、已保存服务器和快照存放在 WSL 发行版内的 `~/.config/meridian/` 中。日常命令（`meridian client add`、`meridian panel`、`meridian check`）请在同一发行版中运行。

如需备份拓扑或迁移到其他电脑，可导出为文件：

```bash
meridian fleet export > fleet.yml
```

## 常见问题

- **安装后找不到 `meridian`：** 将 `~/.local/bin` 加入 shell 配置并重新加载：
  ```bash
  echo 'export PATH="$HOME/.local/bin:$PATH"' >> ~/.bashrc && exec "$SHELL" -l
  ```
- **SSH 提示 `Permission denied` 或 `UNPROTECTED PRIVATE KEY FILE`：** 将密钥从 `/mnt/c/` 移到 `~/.ssh` 并收紧权限：
  ```bash
  chmod 700 ~/.ssh && chmod 600 ~/.ssh/id_ed25519
  ```
- **方向键列表或二维码显示错乱：** 从旧版 `conhost.exe` 切换到 Windows Terminal。如果只能使用基础终端，可设置 `MERIDIAN_PLAIN_PROMPTS=1` 改用数字编号提示。
- **检查服务器健康状态：** 在存放 `~/.config/meridian/` 的同一 WSL 发行版中运行 `meridian check` 来检查集群和节点。

## 后续步骤

- [快速开始](/zh/getting-started/)：部署你的第一台服务器并分享连接页面
- [安装](/zh/installation/)：校验安装、使用 uv 或 pipx 手动安装与更新
- [故障排除](/zh/troubleshooting/)：常见部署和连接问题排查
