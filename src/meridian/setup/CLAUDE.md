# setup — resumable setup application service
## Design decisions
**People seeds stay in the draft** — `SetupAccessSelection.people` carries service `UserCreate` requests, with usernames left unassigned for other scripts; apply creates missing seeds through the service after committing topology, before verification.
**Secret-free draft** — `setup.json` stores only validated server refs, topology choices, stage progress, and reviewed/applied hashes, replaced atomically (0600) at every stage boundary; passwords, keys, and tokens use one-time runtime channels.
**Server shelf IDs** — names and IPs resolve to immutable `srv-*` profile IDs before entering the draft.
**Reviewed runtime** — setup hashes resolved targets and runtime pins, persists intent before mutation, and before handoff verifies delivered subscriptions and each XHTTP/WSS endpoint's certificate as its clients will (subscriptions alone passed while every TLS client was refused).
**Retirement-bound review** — `SetupReview.review_hash` binds the plan hash to the exact retirement set and the SSH targets of every server it touches, including removed ones; the plan hash alone stays the generation identity.
**Default paths are invisible-first** — `default_exit_paths()` is the one builder for deploy, `node add`, and the wizard: Reality always, XHTTP and Hysteria2 on the domain or the IPv4 address, WebSocket only with a domain. Redeploys keep saved SNI, fingerprint, and paths.
**Attested control-service bootstrap** — `control_service.py` installs the service behind the control server's nginx and saves its URL and admin token in `cluster.panel`, so links keep their shape; readiness attests only the bootstrap's own inputs, so editing another server never re-runs it.

## What's done well
- Downstream answers are invalidated whenever an earlier stage changes, and apply accepts only the exact hash shown at review.
- `plan` and `apply` run the same compiler and runtime as setup.

## Pitfalls
- **Wizard names resolve through the service** — local transliteration can select another person whose username was taken; preserve only explicit saved usernames and let the service assign new ones.
- **Handoff resolves only draft seeds** — use live usernames for traffic tests and links; verification preserves every status's URL but checks documents only for active people.
- **A missing profile route proves absence only while health answers** — a service older than profiles has no such route, so `plan` before an upgrade read it as an outage; a 404 without a healthy service stays unavailable.
- **Profile discovery reads the private catalog** — declarations, named profiles, and non-default memberships all require review, even when the settings map and fingerprint are absent.
- **Every apply checks profile declarations before the fence** — use `profile_review.py` to compare live intent-level grants; a saved but unapplied edit must not ride the next imperative command, and live maps without a fingerprint need review.
- **Observed profile history saves with accepted intent** — remember live service use after the fleet fence accepts, in the existing topology save; a separate earlier save persists forgotten bindings even when the fence refuses.
- **Unsent profiles remain resumable** — save the sticky flag only when it flips, immediately before the named-profile settings request; bootstrap credentials and saved intent alone cannot block a retry, while a lost settings reply keeps history.
- **Verification waits for node documents signed late** — settings and accounts apply after workloads, and each write signs a new document; a single read failed System Lab's first deploy.
- **Preserve access profiles through setup selections** — reviewed grants travel with the access draft, including when the wizard re-asks names.
- **Approve and apply `review_hash`, never `plan.plan_hash`** — a plan hash cannot see what the change removes.
- **Control bootstrap values come from the exit on the control server** — the first exit in plan order changed whenever an earlier-sorting exit was added, re-running the bootstrap with another server's ports.
- **A self-steal exit bootstraps with the default SNI** — the operator's own name would point the server at itself.
- **Review keeps a control-service fleet on its backend** — intent files omit the default, so `review` reads it from the committed intent.
- **The bootstrap waits until the service answers** — nginx's reload returns while old workers still serve the self-signed certificate, so the observation right after a fresh install failed until a resume.
- **The bootstrap needs an agent build first** — `require_agent_build()` refuses before provisioning, or a source install leaves a running service with no nodes.
- **Never add credential-shaped fields to `SetupDraft`.**
- **The fleet document never sets what it hides** — it writes names for `srv-*` IDs and drops transport paths; import refuses a `path:` key, and every value read before validation guards its own shape.
- **Preserve every intent field through `SetupDraft.from_intent()`/`to_intent()`** and when the wizard re-asks roles (relay ports, egress overrides, server metadata), or review drops them silently.
- **Do not skip stages** — presentation adapters call `SetupDraftService`; remote checkpoints live in typed cluster state, not `setup.json`.
- **Readiness separates confirmed drift from unavailable evidence**, and control-service readiness requires a current certificate naming the service (its domain, else the IP): an exit's IP certificate once replaced a panel domain's while readiness only read the attestation.
- **Apply refuses Meridian 2.x/3.x leftovers and non-apt systems before persisting intent** (`legacy_guard.py`) — V4 never replaces or tears down 3.x (`teardown_host.py` refuses `/opt/3x-ui`); advise a fresh VPS, or for a dedicated old server an OS reinstall or `uvx --from 'meridian-vpn<4' meridian teardown`.
