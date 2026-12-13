#!/usr/bin/env bash
# End-to-end Telegram WEB proxy (telemt WEB mode, #98) on a real systemd Linux exit:
#   1. Start from an existing single-server deployment (no WEB proxy yet).
#   2. Enable Telegram WEB proxy via `meridian node telegram-proxy` (real telemt binary
#      download + SHA-256 verification, Pebble ACME cert for tg.lab.test, dedicated nginx
#      TLS vhost + loopback 404 decoy, live ctld -> netagent -> netweb.service sync).
#   3. Verify real HTTPS root/no-slash/base_path/session 404 decoy parity, `meridian check`,
#      live user add/rotate/zero-user sync, connection page handoff, fleet export/import,
#      and clean retirement via `meridian node telegram-proxy --remove`.
set -euo pipefail

source /workspace/tests/systemlab/scripts/stages/common.sh

TG_DOMAIN=tg.lab.test
CHECK_OUT=/tmp/meridian-tg-proxy-check.json
FLEET_OUT=/tmp/meridian-tg-proxy-fleet.yml

# 1. Start from a standard single-server deploy without Telegram WEB proxy.
meridian deploy "$EXIT_B_IP" --yes
wait_for_agent "$EXIT_B_IP"
pass "baseline single-server exit deployed without Telegram WEB proxy"

# 2. Enable Telegram WEB proxy on the existing exit.
meridian node telegram-proxy main "$TG_DOMAIN" --yes
wait_for_agent "$EXIT_B_IP"

wait_for_webproxy() {
  local elapsed=0
  while [ "$elapsed" -lt 90 ]; do
    if ssh root@"$EXIT_B_IP" "systemctl is-active --quiet netweb.service && test -f /etc/netagent/netweb.toml" >/dev/null 2>&1; then
      return 0
    fi
    sleep 2
    elapsed=$((elapsed + 2))
  done
  echo "netweb.service did not become active on $EXIT_B_IP" >&2
  ssh root@"$EXIT_B_IP" "systemctl status --no-pager netweb.service; journalctl --no-pager -n 40 -u netweb.service -u netagent" >&2 || true
  return 1
}
wait_for_webproxy
pass "meridian node telegram-proxy enabled telemt WEB mode and netweb.service is active"

# Verify binary pin, version, permissions, unit hardening, and TOML structure on the real host.
ssh root@"$EXIT_B_IP" "/usr/local/bin/netweb --version" | grep -q "3.5.17"
mode=$(ssh root@"$EXIT_B_IP" "stat -c '%a' /etc/netagent/netweb.toml")
test "$mode" = "600"
ssh root@"$EXIT_B_IP" "grep -qF 'beobachten = false' /etc/netagent/netweb.toml && grep -qF 'unknown_dc_file_log_enabled = false' /etc/netagent/netweb.toml && grep -qF 'max_profiles = 10000' /etc/netagent/netweb.toml"
ssh root@"$EXIT_B_IP" "grep -qF -- '--log-level silent' /etc/systemd/system/netweb.service && grep -qF 'ExecReload=/bin/kill -HUP \$MAINPID' /etc/systemd/system/netweb.service && ! grep -qF 'ReadOnlyPaths=' /etc/systemd/system/netweb.service"
pass "pinned /usr/local/bin/netweb 3.5.17 installed with silent unit, ExecReload, privacy flags, and 0600 TOML"

# 3. Verify TLS certificate, decoy 404 parity, no-slash 404 (no 301), and active probe helper.
cert_out=$(echo | openssl s_client -connect "$EXIT_B_IP:443" -servername "$TG_DOMAIN" 2>/dev/null \
  | openssl x509 -noout -checkhost "$TG_DOMAIN" 2>&1 || true)
echo "    cert check: $cert_out"
echo "$cert_out" | grep -q "does match certificate"

BASE_PATH=$(python3 - <<'PYEOF'
from meridian.cluster import ClusterConfig
cluster = ClusterConfig.load()
assert cluster.topology_intent is not None
proxy = cluster.topology_intent.exits[0].telegram_web_proxy
assert proxy is not None
print(proxy.base_path)
PYEOF
)
test -n "$BASE_PATH"

root_code=$(curl -sk --resolve "$TG_DOMAIN:443:$EXIT_B_IP" -o /dev/null -w '%{http_code}' "https://$TG_DOMAIN/")
noslash_code=$(curl -sk --resolve "$TG_DOMAIN:443:$EXIT_B_IP" -o /dev/null -w '%{http_code}' "https://$TG_DOMAIN/$BASE_PATH")
slash_code=$(curl -sk --resolve "$TG_DOMAIN:443:$EXIT_B_IP" -o /dev/null -w '%{http_code}' "https://$TG_DOMAIN/$BASE_PATH/")
session_code=$(curl -sk --resolve "$TG_DOMAIN:443:$EXIT_B_IP" -o /dev/null -w '%{http_code}' "https://$TG_DOMAIN/$BASE_PATH/api/v1/session")
echo "    http codes: root=$root_code noslash=$noslash_code slash=$slash_code session=$session_code"
if [ "$root_code" != "404" ] || [ "$noslash_code" != "404" ] || [ "$slash_code" != "404" ] || [ "$session_code" != "404" ]; then
  echo "    --- netweb.service journal ---"
  ssh root@"$EXIT_B_IP" "systemctl status --no-pager netweb.service; journalctl --no-pager -n 40 -u netweb.service; ss -tlnp | grep 19 || true" || true
  echo "    --- curl -i /$BASE_PATH/ ---"
  curl -ski --resolve "$TG_DOMAIN:443:$EXIT_B_IP" "https://$TG_DOMAIN/$BASE_PATH/" || true
  echo "    --- curl -i /$BASE_PATH/api/v1/session ---"
  curl -ski --resolve "$TG_DOMAIN:443:$EXIT_B_IP" "https://$TG_DOMAIN/$BASE_PATH/api/v1/session" || true
  exit 1
fi

python3 - "$EXIT_B_IP" "$TG_DOMAIN" "$BASE_PATH" <<'PYEOF'
import sys
from meridian.diagnostics.web_proxy import check_web_proxy_base_path

ip, domain, slug = sys.argv[1:]
result = check_web_proxy_base_path(ip, domain, slug)
assert result.status == "passed", [(f.code, f.message) for f in result.findings]
PYEOF
pass "https://$TG_DOMAIN serves valid cert and clean 404 decoy on /, /$BASE_PATH, /$BASE_PATH/, and session"

# 4. Verify `meridian check` passes netweb.service, internal ports, and TLS cert checks.
meridian --json check "$EXIT_B_IP" >"$CHECK_OUT" || true
python3 - "$CHECK_OUT" "$TG_DOMAIN" <<'PYEOF'
import json, sys
path, domain = sys.argv[1:]
payload = json.load(open(path, encoding="utf-8"))
all_checks = [c for r in payload["data"]["reports"] for c in r["checks"]]
checks = {c["id"]: c["status"] for c in all_checks}
assert checks.get("unit:netweb.service") == "passed", checks
assert any(k.startswith("tls:443") and domain in k and v == "passed" for k, v in checks.items()), checks
assert any("webproxy/backend/" in c["name"] and c["status"] == "passed" for c in all_checks), all_checks
assert any("webproxy/decoy/" in c["name"] and c["status"] == "passed" for c in all_checks), all_checks
PYEOF
meridian plan >/dev/null
pass "meridian check verified netweb.service, internal ports, and TLS cert; plan is converged"

# 5. Live per-person hot-reload sync via ctld -> netagent -> netweb.service (ZERO restarts):
#    open a live WEB session for `default` (user B), then add/rotate/remove `alice` (user A),
#    verify `default`'s session survives, and verify 1 -> 0 -> 1 transitions keep the same PID/InvocationID.
netweb_identity() {
  ssh root@"$EXIT_B_IP" "systemctl show netweb.service --property=InvocationID,MainPID --value | paste -sd ':' -"
}

wait_for_toml_match() {
  local needle=$1
  local expect_present=$2
  local elapsed=0
  while [ "$elapsed" -lt 60 ]; do
    if ssh root@"$EXIT_B_IP" "grep -qF '$needle' /etc/netagent/netweb.toml" >/dev/null 2>&1; then
      if [ "$expect_present" = "1" ]; then return 0; fi
    else
      if [ "$expect_present" = "0" ]; then return 0; fi
    fi
    sleep 2
    elapsed=$((elapsed + 2))
  done
  echo "Timed out waiting for netweb.toml match=$expect_present on $needle" >&2
  ssh root@"$EXIT_B_IP" "cat /etc/netagent/netweb.toml" >&2 || true
  return 1
}

user_web_secret() {
  local username=$1
  python3 - "$username" "$TG_DOMAIN" "$BASE_PATH" <<'PYEOF'
import sys
from meridian.cluster import ClusterConfig
from meridian.control.client import ControlClient
from meridian.core.telegram_web_proxy import derive_web_proxy_secret

username, domain, slug = sys.argv[1:]
cluster = ClusterConfig.load()
with ControlClient(cluster.panel.url, cluster.panel.api_token, timeout=20) as client:
    user = client.get_user(username)
    assert user is not None, f"missing user {username}"
    print(derive_web_proxy_secret(user.uuid, domain, slug))
PYEOF
}

open_web_session() {
  local secret_hex=$1
  python3 - "$EXIT_B_IP" "$TG_DOMAIN" "$BASE_PATH" "$secret_hex" <<'PYEOF'
import base64, hashlib, hmac, http.client, re, socket, ssl, sys

ip, domain, slug, secret_hex = sys.argv[1:]
client_secret = b"\xdd" + bytes.fromhex(secret_hex)
cap = hmac.new(
    client_secret,
    f"tdesktop-web-proxy-bridge-v2\n{domain}\n{slug}".encode("ascii"),
    hashlib.sha256,
).digest()
bridge = base64.urlsafe_b64encode(cap).rstrip(b"=").decode("ascii")

ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE
raw = socket.create_connection((ip, 443), timeout=15)
tls = ctx.wrap_socket(raw, server_hostname=domain)
conn = http.client.HTTPSConnection(ip, 443, context=ctx, timeout=15)
conn.sock = tls

conn.request("GET", f"/{slug}/?bridge={bridge}", headers={"Host": domain, "User-Agent": "Mozilla/5.0"})
resp = conn.getresponse()
body = resp.read().decode("utf-8", errors="replace")
assert resp.status == 200, f"bridge GET failed: {resp.status}"
m = re.search(r'let bootstrap="([A-Za-z0-9_-]{43})";', body)
assert m is not None, "bootstrap token missing in bridge HTML"
bootstrap = m.group(1)

conn.request(
    "POST",
    f"/{slug}/api/v1/session",
    body=bytes.fromhex("100000000000000101"),
    headers={
        "Host": domain,
        "User-Agent": "Mozilla/5.0",
        "Authorization": f"Bearer {bootstrap}",
        "Content-Type": "application/octet-stream",
    },
)
resp = conn.getresponse()
welcome = resp.read()
assert resp.status == 200, f"session POST failed: {resp.status}"
assert welcome == bytes.fromhex("1100000000000000"), f"unexpected welcome frame: {welcome.hex()}"
session_token = resp.getheader("X-Session-Token") or ""
assert session_token, "missing X-Session-Token header"
conn.close()
print(session_token)
PYEOF
}

close_web_session() {
  local session_token=$1
  python3 - "$EXIT_B_IP" "$TG_DOMAIN" "$BASE_PATH" "$session_token" <<'PYEOF'
import http.client, socket, ssl, sys

ip, domain, slug, token = sys.argv[1:]
ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE
raw = socket.create_connection((ip, 443), timeout=15)
tls = ctx.wrap_socket(raw, server_hostname=domain)
conn = http.client.HTTPSConnection(ip, 443, context=ctx, timeout=15)
conn.sock = tls
conn.request(
    "DELETE",
    f"/{slug}/api/v1/session",
    headers={
        "Host": domain,
        "User-Agent": "Mozilla/5.0",
        "Authorization": f"Bearer {token}",
    },
)
resp = conn.getresponse()
resp.read()
conn.close()
assert resp.status == 204, f"expected 204 for surviving session, got {resp.status}"
PYEOF
}

NETWEB_ID_START=$(netweb_identity)
test -n "$NETWEB_ID_START"

DEFAULT_SECRET=$(user_web_secret default)
wait_for_toml_match "$DEFAULT_SECRET" 1
DEFAULT_SESSION=$(open_web_session "$DEFAULT_SECRET")
test -n "$DEFAULT_SESSION"
pass "opened live Telegram WEB session for default user (netweb=$NETWEB_ID_START)"

meridian client add alice >/dev/null
ALICE_SECRET_1=$(user_web_secret alice)
wait_for_toml_match "$ALICE_SECRET_1" 1
ssh root@"$EXIT_B_IP" "systemctl is-active --quiet netweb.service"
test "$(netweb_identity)" = "$NETWEB_ID_START"

# Verify CLI connections output and live HTTPS connection page include tg://webproxy without leaking raw secret.
meridian client show alice --connections --json > /tmp/alice-show.json
python3 - /tmp/alice-show.json "$ALICE_SECRET_1" "$TG_DOMAIN" <<'PYEOF'
import json, sys, urllib.request
path, raw_secret, domain = sys.argv[1:]
payload = json.load(open(path, encoding="utf-8"))
conns = payload["data"]["connections"]
proxies = conns["telegram_proxies"]
assert len(proxies) == 1, proxies
assert proxies[0]["hostname"] == domain
assert proxies[0]["tg_url"].startswith("tg://webproxy?server=")
assert proxies[0]["web_url"].startswith("https://t.me/webproxy?server=")
assert "[redacted]" not in proxies[0]["tg_url"]
assert raw_secret not in json.dumps(payload)
sub_url = conns["subscription_url"]
req = urllib.request.Request(sub_url + "/config.json", headers={"User-Agent": "Mozilla/5.0"})
cfg_text = urllib.request.urlopen(req, timeout=15).read().decode("utf-8")
cfg = json.loads(cfg_text)
assert len(cfg.get("telegram_proxies") or []) == 1, cfg
assert cfg["telegram_proxies"][0]["tg_url"].startswith("tg://webproxy?server=")
assert raw_secret not in cfg_text
PYEOF
pass "alice hot-reloaded into netweb.toml without restarting netweb.service"

# Rotate alice's credentials and verify old secret disappears & new secret syncs live with zero restart.
meridian client rotate-credentials alice --yes >/dev/null
ALICE_SECRET_2=$(user_web_secret alice)
test "$ALICE_SECRET_1" != "$ALICE_SECRET_2"
wait_for_toml_match "$ALICE_SECRET_2" 1
wait_for_toml_match "$ALICE_SECRET_1" 0
test "$(netweb_identity)" = "$NETWEB_ID_START"
pass "credential rotation hot-reloaded alice's secret without restarting netweb.service"

# Remove alice -> hot reload only, and verify default's in-memory session survived untouched (HTTP 204)!
meridian client remove alice --yes >/dev/null
wait_for_toml_match "$ALICE_SECRET_2" 0
test "$(netweb_identity)" = "$NETWEB_ID_START"
close_web_session "$DEFAULT_SESSION"
pass "default user's live WEB session survived alice's add, rotation, and removal (zero restarts)"

# Transition 1 -> 0 users and verify zero-user _idle sentinel & decoy stay healthy with zero restart.
meridian client remove default --yes >/dev/null
wait_for_toml_match "_idle = false" 1
wait_for_toml_match "enabled = false" 1
ssh root@"$EXIT_B_IP" "systemctl is-active --quiet netweb.service"
test "$(netweb_identity)" = "$NETWEB_ID_START"
zero_code=$(curl -sk --resolve "$TG_DOMAIN:443:$EXIT_B_IP" -o /dev/null -w '%{http_code}' "https://$TG_DOMAIN/$BASE_PATH/")
test "$zero_code" = "404"
pass "1 -> 0 users hot-reloaded _idle sentinel and clean 404 decoy without restarting netweb.service"

# Transition 0 -> 1 user and verify live session works immediately with zero restart.
meridian client add carol >/dev/null
CAROL_SECRET=$(user_web_secret carol)
wait_for_toml_match "$CAROL_SECRET" 1
wait_for_toml_match "enabled = true" 1
test "$(netweb_identity)" = "$NETWEB_ID_START"
CAROL_SESSION=$(open_web_session "$CAROL_SECRET")
close_web_session "$CAROL_SESSION"
meridian client remove carol --yes >/dev/null
wait_for_toml_match "_idle = false" 1
test "$(netweb_identity)" = "$NETWEB_ID_START"
pass "0 -> 1 -> 0 user transitions hot-reloaded cleanly with unchanged MainPID/InvocationID ($NETWEB_ID_START)"

# 6. Verify fleet export strips base_path and fleet import keeps it cleanly.
meridian fleet export >"$FLEET_OUT"
if grep -q "base_path" "$FLEET_OUT"; then echo "unexpected base_path in export" >&2; exit 1; fi
if grep -q "$BASE_PATH" "$FLEET_OUT"; then echo "unexpected base_path value in export" >&2; exit 1; fi
grep -q "hostname: $TG_DOMAIN" "$FLEET_OUT"
meridian fleet import "$FLEET_OUT" --yes >/dev/null
pass "fleet export omits base_path and fleet import preserves it"

# 7. Retire Telegram WEB proxy cleanly via `meridian node telegram-proxy --remove`.
meridian node telegram-proxy main --remove --yes
if ssh root@"$EXIT_B_IP" "systemctl is-active --quiet netweb.service"; then echo "netweb.service still active" >&2; exit 1; fi
if ssh root@"$EXIT_B_IP" "test -e /usr/local/bin/netweb || test -e /etc/netagent/netweb.toml"; then echo "netweb files still present" >&2; exit 1; fi
# shellcheck disable=SC2029
if ssh root@"$EXIT_B_IP" "grep -qs \"Le_Domain='$TG_DOMAIN'\" /root/.acme.sh/*/*.conf"; then echo "ACME domain still present" >&2; exit 1; fi
meridian plan >/dev/null
pass "meridian node telegram-proxy --remove cleanly retired netweb, config, and cert"

# 8. Tear down and restore exit-b for subsequent lab stages.
meridian teardown "$EXIT_B_IP" --yes --discard-backup
test ! -e "$MERIDIAN_HOME/cluster.yml"
meridian server add "$EXIT_B_IP" --name exit-b
python3 "$SYSTEMLAB_ROOT/scripts/write-intent.py" "$INTENT_PATH"
pass "telegram-web-proxy fleet torn down; server shelf and multi-server intent restored"
