---
title: IP Blocked Recovery
description: Diagnose a server block and recover through CDN fallback, relays, replacement exits, or snapshot restore.
---

## Diagnose

Run from your own machine (no SSH required):

```bash
meridian test 198.51.100.10
```

If TCP port 443 fails from your network but succeeds from another network or VPN, the IP is likely blocked. A failure from every network points to a cloud firewall or an offline server.

When no path on an exit answers, `meridian test` prints a ready-to-run `node replace` command (`data.recovery` in `--json`).

To separate an IP block from a blocked camouflage SNI, run [`meridian test 198.51.100.10 --probe`](/en/cli-reference/#censors-view-meridian-test---probe) from inside the censored network (see [How Blocking Works](/en/how-blocking-works/)). People without the CLI can open their connection page: if it loads, the control server is still reachable from their network.

```mermaid
%% caption: Start with meridian test and --probe to separate local blocks from outages, then pick the matching recovery command.
flowchart TD
    Start(["Connection stopped"]) --> Test["meridian test IP<br>and meridian test IP --probe"]
    Test -->|"fails everywhere"| Infra["Check cloud firewall<br>and server status"]
    Test -->|"only SNI blocked"| SNI["Change SNI in place<br>node sni / relay sni"]
    Test -->|"IP blocked locally"| Relief["Immediate relief:<br>Cloudflare XHTTP/WSS<br>or domestic relay"]
    Relief -->|"control server reachable"| Move["Add or move exit:<br>node add / node replace"]
    Relief -->|"control server lost"| Restore["Rebuild from snapshot:<br>meridian restore --to NEW_IP"]
    class Start danger
    class Test accent
    class Infra muted
    class SNI ok
    class Relief warn
    class Move ok
    class Restore warn
```

## Immediate relief

- **Domain mode with Cloudflare**: when your `--domain` record is proxied, XHTTP and WSS reach Cloudflare instead of the blocked IP. Xray JSON, Mihomo, and sing-box subscriptions switch over automatically; other apps can select XHTTP or WSS manually.
- **Domestic relay**: clients connecting through a relay stay online as long as the relay still reaches the exit.
- **Manual relay share**: if a friend cannot open their connection page while you can still reach the web panel, open their account under **People**, copy an individual relay connection or QR code, and send it privately. That single link does not auto-refresh; switch back to the subscription once the page opens again.

## Recovery options

### Add a replacement exit

Fastest option whenever your control server is still reachable:

```bash
# 1. Provision a new VPS with a clean IP
# 2. Add it to the fleet
meridian node add 198.51.100.20 --name replacement
```

Existing accounts stay intact and apps receive the new exit on their next subscription refresh (or a manual refresh).

### Or move the blocked exit to a new server

`node replace` moves an exit to a fresh server while preserving its ID, keys, protocol paths, and relays, then cleans up the old server:

```bash
meridian node replace exit-1 198.51.100.20
```

Clients pick up the new address on their next subscription refresh. The control server cannot be moved with `node replace` because its address is part of every subscription URL.

If the old server is unreachable from your machine too, `node replace` still deploys the new server first so users recover; only old-server cleanup fails. Finish cleanup later with `meridian apply` from a network that reaches it, or tell Meridian to forget it:

```bash
meridian apply --forget-unreachable
```

You can also pass `--forget-unreachable` directly to `node replace`. Note that whatever stayed on the old VPS keeps serving its previous users (including people you remove later) until you delete or wipe the VM at your provider.

If the replaced exit also ran [Telegram WEB Proxy](/en/telegram-proxy/) on your own subdomain or DDNS, update its `A` record to the new IP so existing Telegram links keep working. Quick-test `sslip.io` addresses change with the IP.

### Add a domain for CDN fallback

If the old exit had no domain, attach one to the replacement:

```bash
meridian node add 198.51.100.20 --domain vpn.example.com
```

See [Domain Mode](/en/domain-mode/) for Cloudflare setup.

### Add a relay

Place a domestic relay in front of the exit so users have an entry point that survives foreign IP blocks:

```bash
meridian relay add 203.0.113.10 --exit 198.51.100.20
```

To repoint an existing relay to a different exit, remove it with `meridian relay remove` and re-add it with the new `--exit`.

### Control server lost

If the control server is deleted, seized, or permanently blocked, rebuild it on a new server from an encrypted snapshot:

```bash
meridian restore --to 198.51.100.30
```

CLI changes save an encrypted snapshot on the computer that ran the command, while later panel edits may be newer. Check **Overview** in the panel to see when a managing device last confirmed a save and how many changes followed. Run `meridian backup pull` on a separate managing computer or download an encrypted copy from the panel, storing the file off the VPS and the recovery key separately. A browser download does not update the last confirmed save.

Restore reviews the plan, installs the control service on the new server from the snapshot, and applies the fleet: every exit's agent enrolls with the new server and people keep their accounts, limits, and traffic. Meridian uses local fleet files when they are at least as new as the snapshot's copy, and the snapshot's copy otherwise. On a machine without local fleet files, Meridian saves the files read from the snapshot even if you stop at the review.

Before touching the new server, restore refuses two snapshot mismatches even with `--force`:

- **Another fleet's snapshot**: select this fleet's snapshot, or restore the other fleet into a new context (`--context NAME`).
- **Different access profiles**: select a matching snapshot, or restore into a new context and review profile changes afterwards with `meridian apply`.

What changes during restore:

- **Links**: on a bare IP, subscription URLs include the control server's IP, so restore prints everyone's new link (including people added in the web panel). With a domain, links stay the same once DNS points to the new IP; the review lists the records.
- **Old server**: restore refuses while the old control server still answers, preventing a split fleet. Pass `--force` if you no longer trust it (for example after seizure). If a reachable old server fails to retire its web config, fix the reported issue and re-run restore; restored data stays on the replacement.
- **Keys**: the new server generates a fresh fleet authority and signing keys so a seized server cannot sign accepted documents. The restored panel starts without an owner and prints a one-time setup link (`meridian panel` prints another if it expires). Restore also lists other backup device keys so you can revoke any you no longer hold.
- **Another machine**: copy the snapshot file over and run `meridian restore --to NEW_IP --snapshot FILE`; without that machine's device key, restore asks for the recovery key. The machine still needs SSH access to the new server and exits.

The recovery key is shown once after your first deploy; `meridian backup recovery-key` creates a new one. Keep it offline away from managing machines. See [`meridian restore`](/en/cli-reference/#meridian-restore).

## Managing from more than one machine

Fleet state lives in `~/.config/meridian/`. To manage from a second computer, copy that directory excluding `device.key` and `snapshots/` so the second computer registers its own backup key on its first change, and sync it again after changes made elsewhere. List and revoke backup devices with `meridian backup devices` and `meridian backup revoke`.

The control service records the last applied change so one machine cannot silently overwrite another. `meridian plan` warns ahead of time:

- **"Another machine changed this fleet"**: copy `~/.config/meridian/` from the machine that applied last, then retry.
- **"Another apply is running"**: wait for the active run to finish (a crashed remote run's lease expires within 30 minutes; a crashed run on your own machine does not block you).
- **"This control server belongs to a different copy of the fleet"**: this `~/.config/meridian/` does not match the fleet on that control server.

### If a managing computer is lost

From a trusted computer, run `meridian backup devices` and revoke the missing device with `meridian backup revoke ID` (this protects future snapshots only; it does not erase existing snapshots or revoke SSH or API access).

If the full configuration directory was on the lost computer, treat its SSH key and shared fleet admin credential as compromised:

1. Verify a separate administrator SSH key on every server and remove the lost SSH key from every account.
2. Revoke scoped API tokens stored on the lost computer.
3. Restore a trusted snapshot to a replacement control server to rotate the shared fleet admin credential, then update your other managing computers from the trusted copy.
4. If the offline recovery key was on the lost computer, rotate it with `meridian backup recovery-key` and save a fresh snapshot.

## Prepare before a block

1. Add a domestic relay: `meridian relay add RELAY_IP --exit EXIT_IP`
2. Add a domain for Cloudflare CDN fallback: `--domain vpn.example.com`
3. Combine both so clients have domestic relay, Cloudflare CDN, and direct paths
4. Keep your recovery key offline so `meridian restore` can rebuild a lost control server
5. Back up `~/.config/meridian/` so another computer can take over management

## Keep the old server

Blocks sometimes lift after days or weeks. Avoid tearing down a blocked VPS immediately and re-check occasionally:

```bash
meridian test 198.51.100.10
```

When you decide to retire it, run `meridian node remove`.
