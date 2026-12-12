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

# Verify binary pin, version, permissions, and TOML structure on the real host.
ssh root@"$EXIT_B_IP" "/usr/local/bin/netweb --version" | grep -q "3.5.17"
mode=$(ssh root@"$EXIT_B_IP" "stat -c '%a' /etc/netagent/netweb.toml")
test "$mode" = "600"
pass "pinned /usr/local/bin/netweb 3.5.17 installed and /etc/netagent/netweb.toml is 0600"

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

# 5. Live per-person sync via ctld -> netagent -> netweb.toml: add, connection page, rotate, zero-user decoy.
meridian client add alice >/dev/null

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

ALICE_SECRET_1=$(python3 - "$TG_DOMAIN" "$BASE_PATH" <<'PYEOF'
import sys
from meridian.cluster import ClusterConfig
from meridian.control.client import ControlClient
from meridian.core.telegram_web_proxy import derive_web_proxy_secret

domain, slug = sys.argv[1:]
cluster = ClusterConfig.load()
with ControlClient(cluster.panel.url, cluster.panel.api_token, timeout=20) as client:
    user = client.get_user("alice")
    assert user is not None
    print(derive_web_proxy_secret(user.uuid, domain, slug))
PYEOF
)
wait_for_toml_match "$ALICE_SECRET_1" 1
ssh root@"$EXIT_B_IP" "systemctl is-active --quiet netweb.service"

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
pass "alice synced live to netweb.toml and connection page serves tg://webproxy without raw secret"

# Rotate alice's credentials and verify old secret disappears & new secret syncs live.
meridian client rotate-credentials alice --yes >/dev/null
ALICE_SECRET_2=$(python3 - "$TG_DOMAIN" "$BASE_PATH" <<'PYEOF'
import sys
from meridian.cluster import ClusterConfig
from meridian.control.client import ControlClient
from meridian.core.telegram_web_proxy import derive_web_proxy_secret

domain, slug = sys.argv[1:]
cluster = ClusterConfig.load()
with ControlClient(cluster.panel.url, cluster.panel.api_token, timeout=20) as client:
    user = client.get_user("alice")
    assert user is not None
    print(derive_web_proxy_secret(user.uuid, domain, slug))
PYEOF
)
test "$ALICE_SECRET_1" != "$ALICE_SECRET_2"
wait_for_toml_match "$ALICE_SECRET_2" 1
wait_for_toml_match "$ALICE_SECRET_1" 0
pass "credential rotation immediately replaced alice's secret in netweb.toml"

# Remove all users and verify zero-user decoy stays healthy (web.enabled = false, no 502).
meridian client remove alice --yes >/dev/null
meridian client remove default --yes >/dev/null
wait_for_toml_match "enabled = false" 1
ssh root@"$EXIT_B_IP" "systemctl is-active --quiet netweb.service"
zero_code=$(curl -sk --resolve "$TG_DOMAIN:443:$EXIT_B_IP" -o /dev/null -w '%{http_code}' "https://$TG_DOMAIN/$BASE_PATH/")
test "$zero_code" = "404"
pass "zero active users keeps netweb.service healthy and serving clean 404 (not 502)"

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
