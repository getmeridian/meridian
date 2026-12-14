---
title: Manage a VPN with an AI coding agent
description: Use Claude Code, Codex or Cursor with the Meridian CLI. Read JSON results, review a plan before applying changes and keep access links private.
sidebar:
  label: AI Agents
---

Meridian is built to be driven by AI agents as well as people. An agent can deploy servers, add people, edit exit settings (`node set`), upgrade a fleet, read health checks, and explain failures using the same CLI you would — no separate MCP server or wrapper daemon is required for any agent with shell access.

## Point your agent at Meridian

Ask the agent to run this before it does anything else:

```bash
meridian help agents
```

It prints a short Markdown guide for agents: what Meridian does, how the fleet fits together, where its state lives, the rules for using the CLI safely, exit codes, and common tasks. The same guide is at [getmeridian.org/agents.md](https://getmeridian.org/agents.md).

To make this permanent, add a line to your project's agent instructions (`AGENTS.md`, `CLAUDE.md`, or your tool's equivalent):

```markdown
Our VPN servers are managed with Meridian. Run `meridian help agents` before using it.
```

## What the CLI gives agents

- **No prompts.** Commands that change something accept `--yes`. The `setup` wizard needs a terminal, so agents use `deploy`, `node add`, `node telegram-proxy` (see [Telegram WEB Proxy](/en/telegram-proxy/)), `relay add`, and `client add`, or `setup --intent FILE --yes`.
- **JSON envelopes.** Commands with `--json` print one `meridian.output/v1` envelope on stdout, errors included. Progress and warnings go to stderr.
- **Contracts.** `meridian api commands` lists every command with a machine-readable contract; `meridian api schema NAME` prints its JSON Schema.
- **Meaningful exit codes.** `0` is success, `2` a user error, `3` missing evidence (SSH, the control service, or local state), and `4` a completed check that found problems. See the [CLI reference](/en/cli-reference/) for each command, and [How blocking works](/en/how-blocking-works/) when interpreting `meridian test --probe` diagnostics.
- **Review before change.** `meridian plan` shows what would change, and `meridian apply --yes` applies exactly that.

## What the docs give agents

- **Every page as Markdown.** Add `.md` to a page's address, for example [/en/relay.md](/en/relay.md). Each page also links its Markdown version in its `<head>`.
- **Copy page and Page tools.** Copy the guide as Markdown under its title, or open Page tools to read the Markdown or open the guide in ChatGPT or Claude.
- **llms.txt.** [/llms.txt](/llms.txt) indexes the docs for language models, and [/llms-full.txt](/llms-full.txt) holds all of them in one file.

## Keep secrets out of the chat

Connection pages, subscription URLs, and Telegram WEB proxy links give whoever holds them access to your servers. The agent guide tells agents to hand each link only to the person it belongs to and never to print a web panel setup link unless you ask. Don't paste links into a chat you share with others. `meridian doctor` produces a redacted report that is safe to share.
