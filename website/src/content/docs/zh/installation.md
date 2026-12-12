---
title: 安装 Meridian 4 命令行工具
description: 在 macOS、Linux 或 Windows 的 WSL 中安装 meridian-vpn。了解如何验证安装脚本、用 uv 或 pipx 指定版本 4，以及如何从 3.x 迁移。
sidebar:
  label: 安装
---

## 快速安装

```
curl -sSf https://getmeridian.org/install.sh | bash
```

此脚本：
1. 如果没有 [uv](https://docs.astral.sh/uv/)，则安装它，pipx 或 pip 作为后备方案。uv 安装程序按版本固定，并在运行前用 SHA-256 校验。
2. 从 PyPI 安装 `meridian-vpn`。要安装某个指定版本，请将 `MERIDIAN_VERSION` 设为其已发布的版本号。
3. 必要时将工具目录加入你的 shell PATH
4. 仅在无密码 sudo 可用时创建 `/usr/local/bin/meridian`

## 验证安装

在 [GitHub 发布页](https://github.com/getmeridian/meridian/releases)选择一个附有 `install.sh` 和 `SHA256SUMS` 的版本。在下面的命令中，将 `VERSION` 设为该标签去掉开头 `v` 的版本号，然后下载并校验文件：

```
VERSION=4.0.0b24  # 示例：请改为你选择的版本
curl -fLO https://github.com/getmeridian/meridian/releases/download/v$VERSION/install.sh
curl -fLO https://github.com/getmeridian/meridian/releases/download/v$VERSION/SHA256SUMS
sha256sum -c SHA256SUMS          # macOS: shasum -a 256 -c SHA256SUMS
less install.sh                  # optional: read it
MERIDIAN_VERSION=$VERSION bash install.sh
```

要检查 getmeridian.org 上的副本，请把 `curl -sSf https://getmeridian.org/install.sh | sha256sum` 的结果与该发布版本的 `SHA256SUMS` 对比；只要脚本在该发布之后没有变动，两者就会一致。当最新发布版本是测试版时，网站上的副本默认安装的就是该测试版，仅这一行就会使它的校验和与发布附件不同。

## 手动安装

使用 uv（推荐）：
```
uv tool install 'meridian-vpn>=4.0.0b0,<5'
```

使用 pipx：
```
pipx install 'meridian-vpn>=4.0.0b0,<5'
```

以上命令安装 Meridian 4，也允许安装 4.x 的预发布版。如需安装最新稳定版且不限主版本，请运行 `uv tool install meridian-vpn` 或 `pipx install meridian-vpn`。本指南介绍的是 Meridian 4。

## 更新

```
meridian update
```

Meridian 会在交互式命令前定期检查 PyPI，并在有新版本时打印通知。它从不自动安装更新。`meridian update` 通过安装它的任何包管理器升级，并确认活跃的 `meridian` 命令报告新版本。设置 `MERIDIAN_DISABLE_UPDATE_CHECK=1` 在自动化中关闭后台检查。

更新 CLI 不会改动你服务器上的任何内容。如果服务器运行正常，无需急于更新；先阅读[发行说明](https://github.com/getmeridian/meridian/releases)，准备好后再运行相同的 `meridian deploy` 命令（或 `meridian apply`）以应用新版本。

## 从 3.x 升级

Meridian 4 **不是就地升级**。它用自己的控制服务和网页面板替换了 3x-ui 面板，3.x 服务器上的链接无法直接继承：每个用户都需要新链接。

你的 3.x 服务器会继续正常运行。你有三种选择：

- **继续用 3.x 管理旧服务器。** 安装 3.x CLI（或使用 `uvx --from 'meridian-vpn<4' meridian ...` 临时运行）：
  ```
  uv tool install 'meridian-vpn<4'
  ```
  （或 `pipx install 'meridian-vpn<4'`）。Meridian 3.17.3 及更高版本在你运行 `meridian update` 时会留在 3.x，除非你传入 `--major`。
- **迁移到一台新的 Meridian 4 VPS（推荐）。**
  1. 用 Meridian 4 部署一台新服务器：`meridian deploy NEW_IP`
  2. 把新的连接页面发给你的用户（为每个人运行 `meridian client add NAME`）
  3. 所有人都能用新链接连接后，**只有旧 VPS 专用于 Meridian 3.x 时**，才在服务商处删除它。如果还运行其他服务，先保留旧主机，备份数据并分离旧部署。新的 4.x 集群不管理旧主机。
- **复用一台专用的 3.x VPS。** Meridian 4 会拒绝部署到仍在运行 3.x 的主机上，且 **Meridian 4 的 `meridian teardown` 绝不会卸载 3.x**（它只清理经过验证的 4.x 集群）。如果这台 VPS 仅用于 Meridian 3.x（切勿清空共享服务器），请先告知现有用户连接会中断且需要新链接，然后在服务商处重装系统，或先使用 3.x CLI 移除旧部署：
  ```
  uvx --from 'meridian-vpn<4' meridian teardown OLD_IP
  ```
  之后再在干净的服务器上部署 Meridian 4。

Meridian 4 把自己的状态保存在 `~/.config/meridian/`，从不读取或改动 `~/.meridian/` 中的 3.x 状态，因此两个版本可以共存于同一台机器；只找到 3.x 状态的集群命令会改为提示上述选项。

**早期的 Meridian 4 测试版（Remnawave）属于另一情况：** 由更早的 Meridian 4 版本部署的集群运行的是 Remnawave 面板，而非 3x-ui。它可以使用 `meridian migrate` 就地迁移并保留所有链接：见[从 Remnawave 迁移](/zh/deploy/#从-remnawave-迁移)。

本文档介绍的是 Meridian 4。仍在使用 3.x 的服务器可以参阅保留在 GitHub 上的 [Meridian 3.17.3 文档](https://github.com/getmeridian/meridian/tree/v3.17.3/website/src/content/docs/zh)。

## 系统要求

- 命令行工具支持 **Python 3.11–3.15**。uv 会在 VPS 上为管理服务单独安装 Python 3.15，不会更改系统的 Python。
- 对服务器的 **SSH 访问权限**，使用 `root` 或拥有免密 `sudo` 权限的用户。优先使用密钥登录；如果服务器只接受密码，`meridian deploy` 和 `meridian setup` 会提示为 Meridian 创建密钥，并用该密码一次性完成安装（见[仅密码登录的服务器](/zh/deploy/#仅密码登录的服务器)）

终端二维码由内置的 `segno` 包渲染，不需要额外系统依赖。

## 验证安装

```
meridian --version
```
