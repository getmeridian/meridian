---
title: Troubleshooting
description: Choose the right diagnostic command and resolve common deployment, network, and blocking issues.
---

## Which tool to use

```mermaid
%% caption: Choose the diagnostic command that matches your stage: SSH server checks, client-side tests, censor probes, or a full debug bundle.
flowchart LR
    Need(["What do you<br>need to check?"]) -->|"before install<br>(via SSH)"| Pre["meridian check IP<br>OS, disk, port 443, SNI, DNS"]
    Need -->|"fleet health<br>(via SSH)"| Health["meridian check<br>services, agents, relays, certs"]
    Need -->|"cannot connect<br>(no SSH)"| Test["meridian test IP<br>TCP, TLS, subscription, traffic"]
    Need -->|"censor exposure<br>(no SSH)"| Probe["meridian test IP --probe<br>IP vs SNI block, ports, decoys"]
    Need -->|"collect logs<br>(via SSH)"| Doc["meridian doctor IP<br>full bundle (+ --ai prompt)"]
    class Need accent
    class Pre muted
    class Health ok
    class Test ok
    class Probe warn
    class Doc danger
```

Add `--ai` to `meridian check` or `meridian doctor` to copy an AI-ready diagnostic prompt to your clipboard.

## Can't connect at all

### Port 443 not reachable

**Causes:** cloud provider firewall blocks port 443 inbound, ISP blocks the server IP, server or VPN services are down, or UFW blocks 443.

**Fixes:**
1. Open port `443/TCP` (and `443/UDP` for Hysteria2) inbound in your cloud provider's firewall or security group.
2. Test from a second network (mobile data or another Wi-Fi) to rule out a local ISP block.
3. SSH in and verify services and listener: `systemctl status ctld netagent netcore nginx` and `ss -tlnp sport = :443`.
4. Verify UFW allows port 443: `ufw status` should list `443/tcp ALLOW`.

### TLS handshake fails

**Causes:** Xray (`netcore`) is stopped, another service holds port 443, or the Reality camouflage SNI is unreachable from the server.

**Fixes:**
1. Check Xray and agent logs: `meridian logs IP -c node -n 20`.
2. Confirm nginx owns port 443: `ss -tlnp sport = :443`.
3. Test the camouflage site from the exit: `meridian check IP --sni HOST`.

### Domain not reachable

**Causes:** DNS A record does not point to the server IP, nginx failed to issue a TLS certificate, or nginx SNI routing is misconfigured.

**Fixes:**
1. Verify DNS: `dig +short yourdomain.com @8.8.8.8`.
2. Check nginx: `systemctl status nginx` and `nginx -t`.
3. Inspect Meridian's config files (`meridian-v4-*`): `ls /etc/nginx/stream.d/ /etc/nginx/sites-enabled/`.
4. If troubleshooting [Telegram WEB Proxy](/en/telegram-proxy/), confirm its dedicated subdomain is **DNS-only** (Cloudflare grey cloud, not proxied).

## Connection drops after seconds

Usually caused by path MTU issues or an ISP resetting or throttling long-lived TLS connections (see [How Blocking Works](/en/how-blocking-works/)). Try another network, switch to XHTTP or WSS (domain mode), or connect through a domestic relay.

## Deploy fails

### "No traffic passes through it"

The server deployed, but real traffic failed through the `--sni` camouflage site. Find a nearby site with `meridian scan IP` and re-run deploy with the new `--sni`. Without `--sni`, Meridian tries `www.google.com`, `dl.google.com`, and `www.cloudflare.com` in order.

### "The server cannot reach any Reality camouflage target"

Outbound HTTPS from the server is blocked. Check the provider's outbound firewall or supply a reachable site with `--sni`.

### Interrupted or failed deploy

Deploys and applies are checkpointed. Fix the reported cause and re-run the exact command; completed steps are skipped.

### Port 443 conflict

Another service (such as Apache or an existing nginx setup) occupies port 443. Stop it or start from a clean VPS. `meridian check IP` names the conflicting process.

### Migration from Remnawave stops

`meridian migrate` checkpoints every step: fix the cause and re-run to resume (a completed migration is a no-op). Database backups are saved before changes in `~/.config/meridian/backups/` and `/var/backups/meridian-migration/` on the control server. If the post-apply links check fails, Remnawave stays stopped in place and Meridian says so; [open an issue](https://github.com/getmeridian/meridian/issues) with `meridian doctor` output.

### SSH connection errors

Test manually with `ssh root@SERVER_IP` (pass `--user` if not `root`). For password-only servers, run `meridian deploy` interactively without `--yes` so it installs an SSH key (see [Password-only servers](/en/deploy/#password-only-servers)), or run `ssh-copy-id root@SERVER_IP` once.

### A node agent is offline or doesn't apply

Check `meridian logs IP -c node -n 50` for `netagent` and Xray (`netcore`). Typical causes are a local port conflict (Xray binds topology ports directly) or blocked outbound TCP 443 from the exit to the control server.

Run `meridian check IP`, fix reported items, then run `meridian apply` to re-enroll a lost agent identity or upgrade an older build. Check live state via `meridian fleet status` or **Servers** in the web panel.

### Disk space insufficient

Meridian requires at least 2 GB free. Reclaim space with `journalctl --vacuum-time=1d`, `apt-get clean`, and checking `/var/log/`.

### DNS resolution fails (domain mode)

Certificate issuance requires the domain's A record to point directly at the server (grey cloud in Cloudflare during deploy). Update DNS, allow 5 to 15 minutes for propagation, verify with `meridian check IP --domain DOMAIN`, and re-run deploy.

## Was working, now stopped

Most commonly, the server IP or camouflage SNI was blocked. Run `meridian test IP` and `meridian test IP --probe` to separate network blocks from TLS, subscription, or tunnel failures (see [How Blocking Works](/en/how-blocking-works/) and [IP Blocked Recovery](/en/recovery/)).

Other causes and fixes:

| Symptom | Fix |
|---------|-----|
| Server rebooted and services stayed off | Run `meridian plan` and `meridian apply` (or `systemctl restart ctld netagent nginx`) |
| Control service stopped or broken (`meridian apply` gets no answer) | Run `meridian check --repair` to reinstall the same version and restart with data intact ([`meridian check`](/en/cli-reference/#meridian-check)) |
| Disk full | Inspect with `df -h /` and clear logs via `journalctl --vacuum-time=1d` |
| Control server permanently lost | Rebuild from snapshot with `meridian restore` ([Control server lost](/en/recovery/#control-server-lost)) |
| Connected, IPs open, domain names fail | Exit cannot reach its encrypted DNS resolvers; check **Encrypted DNS** in `meridian check` and allow outbound TCP 443 to those IPs |

## Slow speeds

1. Pick a geographically closer VPS (for example Finland, Netherlands, or Sweden for Europe and the Middle East).
2. Check host load with `htop` or `uptime`.
3. Try the XHTTP or WSS path in domain mode (Cloudflare routing can outperform direct paths on some ISPs).
4. Verify BBR is active: `sysctl net.ipv4.tcp_congestion_control`.

Do **not** run OpenVPN or WireGuard on the same server; their signatures can flag the IP (see [How Blocking Works](/en/how-blocking-works/)).

## AI-powered help

Copy a self-contained diagnostic prompt for any AI assistant:

```bash
meridian doctor --ai
```

Or generate a full report for a [GitHub issue](https://github.com/getmeridian/meridian/issues):

```bash
meridian doctor
```

## Relay not working

See [Relay Nodes: Troubleshooting](/en/relay/#troubleshooting) for relay port conflicts, cloud firewalls, unreachable exits, and `netfwd-*` service logs.

## Interpreting pre-flight checks

| Check | What it tests | If it fails |
|-------|---------------|-------------|
| Camouflage target | Server can reach the camouflage site | Outbound is restricted; try another site with `--sni` |
| Camouflage target DNS | Site resolves via the server's DNS | Fix server DNS resolver or pick another `--sni` |
| Port 443 | Port 443 is free or owned by Meridian | Stop the conflicting service or use a clean VPS |
| Port 443 from outside | Public internet reaches port 443 | Open `443/TCP` inbound in cloud firewall |
| Domain DNS | Domain resolves to server IP | Update DNS A record |
| Server OS | Ubuntu or Debian with `apt` | Reinstall with Ubuntu or Debian (CentOS, Fedora, Alpine unsupported) |
| Disk space | At least 2 GB free | Free up disk space |
| Clock sync | Client/server drift under 1 minute | Enable NTP and automatic time on both sides |

## Interpreting doctor output

| Section | What to look for |
|---------|------------------|
| Local Machine | OS compatibility |
| Server | OS version, uptime (recent reboot?), disk and memory usage |
| Services | `ctld` (control service), `netagent` (agent), and `netcore` (Xray) active |
| Exit node Logs | Agent and Xray startup errors, "failed to start", certificate errors |
| Listening Ports | Port 443 owned by nginx (missing means nginx is stopped) |
| Firewall (UFW) | `443/tcp` listed as `ALLOW` |
| Camouflage Target | `CONNECTED` with valid certificate chain |
| Domain DNS | Resolves to server IP |

## Interpreting test output

| Check | Pass | Fail or skipped |
|-------|------|-----------------|
| TCP reachability | Every public TCP listener accepts connections | Firewall, ISP block, server down, or wrong topology |
| TLS/SNI camouflage | Target presents expected camouflage identity | TLS routing, certificate, DNS, or SNI mismatch |
| Domain root | Hardened `403`/`404` response returned | DNS/nginx error or unintended public content |
| Subscription | Control service returns valid Xray JSON for an active client | Missing/inactive client or control service unreachable |
| Automatic fallback | Delivered policy carried real traffic | Balancer, routing, credential, or endpoint failure |
| Protocol checks | Each outbound carried real traffic | Protocol listener, firewall, or config error |

Full tests rotate independent public IP observers and check them directly as well: if neither VPN nor direct paths obtain an IP, the result is inconclusive rather than a false protocol failure. Set `MERIDIAN_CONNECT_TEST_URL` only when running your own observer endpoint.

The first full test may spend up to 120 seconds downloading and verifying the pinned Xray binary from GitHub. Afterwards, `--timeout` (default `5`, range `1` to `30`) governs individual network operations. Exit codes: `0` passed, `4` negative findings, `3` inconclusive (required evidence skipped). Basic mode cannot verify UDP-only Hysteria2 traffic.

If every check passes yet a client app still fails to connect, re-scan the QR code, confirm automatic date and time on the device, or try another recommended app (Happ, FlClashX, Clash Mi, or Throne on desktop).
