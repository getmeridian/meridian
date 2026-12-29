# Import 3x-ui users without changing their subscriptions

`meridian import-3xui FILE` reads a **3x-ui panel SQLite backup** (opened read-only; the
panel is never written) and turns its users into reviewed Meridian imports.

## What carries over

| 3x-ui field | Meridian field |
|---|---|
| `uuid` | `uuid` (keeps every link working) |
| `subId` | `sub_token` (the subscription token the app already has) |
| `status` | `status` (`active` / `disabled` / `limited` / `expired`) |
| `data_limit` | `traffic_limit_bytes` |
| `expire_date` | `expire_at` (a far-future "never" becomes no expiry) |
| `used_traffic` / `lifetime_used_traffic` | `used_traffic_bytes` / `lifetime_traffic_bytes` |
| `traffic_limit_strategy` | `traffic_limit_strategy` |
| `note` / `tag` | `note` / `tag` |

The panel's **own inbounds are never imported** -- Meridian builds its own listeners.

## Behaviour

- **Default is backward compatible**: a fleet with no extra settings keeps everything
  published (see `connection_choices` for the per-profile protocol/fingerprint filter).
- **Empty or malformed subscription id rows are skipped** and reported (`--dry-run` lists
  them); they never become a Meridian link.
- **Duplicates are refused**: two rows sharing username, UUID or subscription id abort the
  whole import (all-or-nothing via `UserImportBatch`).
- **Existing users are never overwritten** unless `--replace` is passed; a conflict aborts
  with exit code 2.
- **Transactional**: on `--apply` the batch commits as one unit (`import_users`).
- **Disabled accounts** are imported as `disabled` (no credential minted, no traffic owed).

## Keep the old subscription address working

Pass the public port and path the old panel served, and the command prints the nginx
`server` block that serves *current Meridian configs* on the **unchanged** port, path and
token. TLS and app-format negotiation are untouched, so a legacy app keeps fetching its
format through the same URL:

```sh
meridian import-3xui /backup/3x-ui.db --old-port 2096 --old-path /sub/legacy-token
```

The block is printed, not written: the operator drops it into `conf.d` and reloads nginx.

## Dry run first, then apply

```sh
meridian import-3xui /backup/3x-ui.db                 # report only
meridian import-3xui /backup/3x-ui.db --apply         # commit (transactional)
meridian import-3xui /backup/3x-ui.db --user alice --user bob --apply
```

## Condition

The old address must stay reachable and under the operator's control until every client
has refreshed. The block preserves the public port, path and token; it does not forward
to the panel anymore (the panel can be retired after the cut-over).

## Tests and rollback

- `tests/test_backup_users.py`: reader (uuid/sub_id/status/limits/expiry/traffic),
  skipped empty-token and malformed-uuid rows, duplicate refusal, `--user` selection,
  unknown-name error, existing-user conflict detection + `--replace` clear, inbound
  dropping, and the nginx block (port/path/tls on and off, bad port/path rejection),
  dry-run vs applied outcome.
- Rollback: nothing is written on `--dry-run`; on `--apply` the import is one
  transaction (`meridian backup pull` snapshots the store beforehand). The nginx block is
  a plain `conf.d` file - delete it and reload to undo the address preservation.
