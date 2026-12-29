# Import 3x-ui clients

`meridian import-3xui FILE` reviews a 3x-ui SQLite backup read-only, then imports
VLESS/VMess clients through the configured Meridian control service. It does not
copy the panel's administrators, listeners, keys, device registrations, or other
protocols. Both the older inbound JSON schema and the newer client/membership
schema are supported; unsupported or malformed backups are refused.

## Review and apply

Deploy the destination fleet first and take its normal encrypted backup. Keep the
source panel/backup until every old subscription has been checked.

```sh
meridian --context production import-3xui /backup/x-ui.db
meridian --context production import-3xui /backup/x-ui.db --apply
```

The default `--dry-run` reads the destination's current users as well as the
source backup. `--apply` sends one transactional import and reports the service's
actual created/unchanged/replaced counts. `--replace` is opt-in. The server still
checks all credential collisions at commit time. Existing matching users stay
unchanged by default. `--user NAME` (repeatable) selects particular source names.

The import preserves each supported UUID, canonical subscription token, account
status, byte quota, absolute expiry (Unix milliseconds), comment, and available
traffic counters. The source `users` table holds panel administrators, not VPN
clients. Empty or malformed UUID/token/name rows are reported and skipped.
Nonzero renewal/reset schedules and deferred (negative) expiry require manual
review before importing; they are not silently converted to unlimited accounts.
Device/IP limits and source tags are not mapped to Meridian device limits or tags.

Duplicate UUIDs represent one account. The first matching inbound (ordered by
inbound ID) supplies its canonical name/token; explicit `--user` selection can
choose a different canonical row. Maximum recorded counters and the strictest
account limits are kept, and a disabled duplicate does not become active. Shared
names/tokens across different UUIDs cause the whole import to stop. If duplicates
are independent paid accounts, resolve them in the backup before importing.

## Keep legacy subscription URLs

The old HTTPS origin, certificate, port and path must remain under your control.
The command can generate a private nginx **location include**, not a new server
or a TLS configuration. Supply the original public port and the path prefix,
including its terminal slash, with a new output file:

```sh
meridian --context production import-3xui /backup/x-ui.db \
  --old-port 2096 --old-path /legacy/ --nginx-file ./legacy-locations.conf
meridian --context production import-3xui /backup/x-ui.db --apply \
  --old-port 2096 --old-path /legacy/ --nginx-file ./legacy-locations.conf
```

Only `--apply` writes the include, with mode 0600. It contains credentials;
never commit it, paste it into public logs, or make it readable to other users.
On the destination host, insert it *inside* the existing legacy subscription
`server` block (not as a top-level `conf.d` server). It maps each exact old
subscription path to `/sub/<canonical-token>` on Meridian's loopback service
(port 3000), preserving application request headers and URI query parameters.
Different old tokens of one merged UUID all map to the canonical account.

Keep the original TLS certificate and the operator's existing fallback for
non-imported paths. Do not expose the old admin panel or move its listener to a
public port. Configure the legacy listener and any loopback fallback yourself;
this command neither changes nginx nor exposes the old panel. Validate the full
configuration with `nginx -t`, reload it, and test a migrated and an unmigrated
legacy URL from an actual client before cut-over. The nginx access log must also
remain disabled for any legacy fallback, and aliases must be removed when
revoking or reissuing their canonical subscription token.

## Rollback

The source backup is never changed. Removing the location include and reloading
nginx restores the prior legacy routing if that server is still running. The
import does not change topology or remove 3x-ui. To roll back account changes,
use the normal reviewed control-service backup/restore procedure.
