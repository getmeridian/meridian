//! Applying the Telegram WEB proxy (`telemt` / `netweb`) config and managed users.
//!
//! The rendered TOML (`netweb.toml`) is the durable source of truth on disk. When
//! `web_proxy_config` itself did not change, `netweb.service` is active, and only
//! `web_proxy_users` changed (or local offline expiry removed expired users), the
//! agent atomically commits the updated TOML and hot-reloads `netweb.service` via
//! `systemctl reload` (SIGHUP) without dropping active Telegram sessions. When the
//! loopback read-only `[server.api]` is configured, reload convergence is confirmed
//! deterministically through `GET /v1/config/state?sections=access,web`.

use std::collections::{BTreeMap, BTreeSet, HashMap, HashSet};
use std::fmt::Write as _;
use std::fs;
use std::io::Write as _;
use std::path::Path;
use std::time::{Duration, Instant};

use serde_json::Value;

use crate::apply::{Engine, Failure, Outcome, last_line, truncate, unrecorded};
use crate::fsutil::{self, host_path};
use crate::info;
use crate::model::{Resource, Spec, WebProxyConfigSpec, WebProxyUser, WebProxyUsersSpec};
use crate::state::LedgerEntry;
use crate::system::Exec;

pub const WEB_PROXY_UNIT: &str = "netweb.service";
pub const WEB_PROXY_BINARY: &str = "/usr/local/bin/netweb";
pub const WEB_PROXY_STATE_DIR: &str = "/var/lib/netweb";
pub const MAX_WEB_PROXY_PROFILES: usize = 10_000;

const IDLE_USER: &str = "_idle";
const IDLE_SECRET: &str = "00000000000000000000000000000000";
const RELOAD_TIMEOUT: Duration = Duration::from_secs(3);
const READY_TIMEOUT: Duration = Duration::from_secs(10);
const API_REQUEST_TIMEOUT: Duration = Duration::from_secs(1);
const SHOW_TIMEOUT: Duration = Duration::from_secs(5);
const MAX_API_BODY_BYTES: u64 = 512 * 1024;

fn toml_str(value: &str) -> String {
    serde_json::to_string(value).expect("string serializes as JSON/TOML basic string")
}

/// Deterministic `telemt` WEB-mode TOML renderer matching Python `render_telemt_toml` byte-for-byte.
pub fn render_toml(spec: &WebProxyConfigSpec, users: &[WebProxyUser]) -> String {
    let mut ordered: Vec<&WebProxyUser> = users.iter().collect();
    ordered.sort_by(|a, b| a.user_id.cmp(&b.user_id));

    let classic = if spec.padding_mode == "plain" {
        "true"
    } else {
        "false"
    };
    let secure = if spec.padding_mode == "dd" {
        "true"
    } else {
        "false"
    };
    let enabled = if ordered.is_empty() { "false" } else { "true" };

    let mut out = String::with_capacity(1024 + ordered.len() * 140);
    let _ = writeln!(out, "# Managed by Meridian. Manual edits will be replaced.");
    let _ = writeln!(out, "[general]");
    let _ = writeln!(out, "data_path = {}", toml_str(WEB_PROXY_STATE_DIR));
    let _ = writeln!(out, "config_strict = true");
    let _ = writeln!(out, "use_middle_proxy = false");
    let _ = writeln!(out, "middle_proxy_nat_probe = false");
    let _ = writeln!(out, "beobachten = false");
    let _ = writeln!(out, "unknown_dc_file_log_enabled = false");
    let _ = writeln!(out);
    let _ = writeln!(out, "[general.modes]");
    let _ = writeln!(out, "classic = {classic}");
    let _ = writeln!(out, "secure = {secure}");
    let _ = writeln!(out, "tls = false");
    let _ = writeln!(out);
    let _ = writeln!(out, "[general.links]");
    let _ = writeln!(out, "show = []");
    let _ = writeln!(out);
    let _ = writeln!(out, "[censorship]");
    let _ = writeln!(out, "mask = false");
    let _ = writeln!(out, "tls_emulation = false");
    let _ = writeln!(out);
    let _ = writeln!(out, "[network]");
    let _ = writeln!(out, "stun_use = false");
    let _ = writeln!(out, "http_ip_detect_urls = []");
    let _ = writeln!(out);
    let _ = writeln!(out, "[server.api]");
    if let (Some(addr), Some(token)) = (spec.api_address.as_deref(), spec.api_token.as_deref()) {
        let _ = writeln!(out, "enabled = true");
        let _ = writeln!(out, "listen = {}", toml_str(addr));
        let _ = writeln!(out, "whitelist = [\"127.0.0.1/32\"]");
        let _ = writeln!(out, "gray_action = \"drop\"");
        let _ = writeln!(
            out,
            "auth_header = {}",
            toml_str(&format!("Bearer {token}"))
        );
        let _ = writeln!(out, "read_only = true");
    } else {
        let _ = writeln!(out, "enabled = false");
    }
    let _ = writeln!(out);
    let _ = writeln!(out, "[[server.listeners]]");
    let _ = writeln!(out, "ip = \"127.0.0.1\"");
    let _ = writeln!(out, "port = {}", spec.listen_port);
    let _ = writeln!(out, "transport = \"web\"");
    let _ = writeln!(out, "proxy_protocol = false");
    let _ = writeln!(out, "web_client_ip_source = \"x_forwarded_for\"");
    let _ = writeln!(out, "web_trusted_proxy_cidrs = [\"127.0.0.1/32\"]");
    let _ = writeln!(out);
    let _ = writeln!(out, "[access.users]");
    if ordered.is_empty() {
        let _ = writeln!(out, "{IDLE_USER} = {}", toml_str(IDLE_SECRET));
        let _ = writeln!(out);
        let _ = writeln!(out, "[access.user_enabled]");
        let _ = writeln!(out, "{IDLE_USER} = false");
    } else {
        for user in &ordered {
            let _ = writeln!(out, "{} = {}", user.user_id, toml_str(&user.secret));
        }
    }
    let _ = writeln!(out);
    let _ = writeln!(out, "[web]");
    let _ = writeln!(out, "enabled = {enabled}");
    let _ = writeln!(out, "carrier = {}", toml_str(&spec.carrier));
    let _ = writeln!(out, "decoy_fasttrack_mode = \"off\"");
    let _ = writeln!(out, "http_connection_capacity_action = \"drop\"");
    let _ = writeln!(out);
    let _ = writeln!(out, "[web.limits]");
    let _ = writeln!(out, "max_profiles = {MAX_WEB_PROXY_PROFILES}");
    let _ = writeln!(out, "max_sessions_global = 128");
    let _ = writeln!(out, "max_sessions_per_ip = 128");
    let _ = writeln!(out, "max_bootstraps_global = 512");
    let _ = writeln!(out, "max_bootstraps_per_ip = 512");
    let _ = writeln!(out);
    let _ = writeln!(out, "[[web.vhosts]]");
    let _ = writeln!(out, "host = {}", toml_str(&spec.hostname));
    let _ = writeln!(out, "base_path = {}", toml_str(&spec.base_path));
    let _ = writeln!(out, "public_addr = {}", toml_str(&spec.public_addr));
    let _ = writeln!(out);
    let _ = writeln!(out, "[web.vhosts.decoy]");
    let _ = writeln!(out, "mode = \"http_upstream\"");
    let _ = writeln!(
        out,
        "upstream = {}",
        toml_str(&format!("http://127.0.0.1:{}", spec.decoy_port))
    );
    for user in &ordered {
        let _ = writeln!(out);
        let _ = writeln!(out, "[[web.vhosts.profiles]]");
        let _ = writeln!(out, "user = {}", toml_str(&user.user_id));
        let _ = writeln!(out, "secret_mode = {}", toml_str(&spec.padding_mode));
        let _ = writeln!(out, "max_sessions = 16");
    }
    out
}

/// Configured loopback control API address and bearer token from the held document, if enabled.
pub(crate) fn api(resources: &[Resource]) -> Option<(&str, &str)> {
    resources.iter().find_map(|r| match &r.spec {
        Spec::WebProxyConfig(config) => {
            Some((config.api_address.as_deref()?, config.api_token.as_deref()?))
        }
        _ => None,
    })
}

fn loopback_agent(timeout: Duration) -> ureq::Agent {
    ureq::Agent::config_builder()
        .http_status_as_error(false)
        .https_only(false)
        .proxy(None)
        .timeout_global(Some(timeout))
        .user_agent(format!("netagent/{}", crate::VERSION))
        .build()
        .new_agent()
}

fn api_get_json(
    api_address: &str,
    api_token: &str,
    path_and_query: &str,
    timeout: Duration,
) -> Result<(u16, Value), String> {
    let url = format!("http://{api_address}{path_and_query}");
    let response = loopback_agent(timeout)
        .get(&url)
        .header("Authorization", format!("Bearer {api_token}"))
        .call()
        .map_err(|err| {
            format!(
                "web proxy API request failed: {}",
                scrub_token(&err.to_string(), api_token)
            )
        })?;
    let status = response.status().as_u16();
    let body = response
        .into_body()
        .into_with_config()
        .limit(MAX_API_BODY_BYTES)
        .read_to_vec()
        .map_err(|err| {
            format!(
                "web proxy API read failed: {}",
                scrub_token(&err.to_string(), api_token)
            )
        })?;
    let parsed: Value = serde_json::from_slice(&body)
        .map_err(|_| format!("web proxy API returned non-JSON (HTTP {status})"))?;
    Ok((status, parsed))
}

fn scrub_token(text: &str, token: &str) -> String {
    if token.is_empty() {
        text.to_string()
    } else {
        text.replace(token, "<redacted>")
    }
}

pub(crate) fn unit_invocation(exec: &dyn Exec, unit_name: &str) -> Result<String, String> {
    let output = exec
        .run_timeout(
            "systemctl",
            &[
                "show",
                unit_name,
                "--property=ActiveState,MainPID,InvocationID",
            ],
            &[],
            SHOW_TIMEOUT,
        )
        .map_err(|_| format!("{unit_name} invocation could not be checked"))?;
    if !output.success {
        return Err(format!("{unit_name} invocation could not be checked"));
    }
    let field = |key: &str| {
        output
            .stdout
            .lines()
            .find_map(|line| line.strip_prefix(key))
    };
    if !matches!(
        field("ActiveState="),
        Some("active" | "activating" | "reloading")
    ) {
        return Err(format!("{unit_name} is not running"));
    }
    let pid = field("MainPID=")
        .and_then(|s| s.parse::<u32>().ok())
        .unwrap_or(0);
    if pid == 0 {
        return Err(format!("{unit_name} has no main process"));
    }
    field("InvocationID=")
        .map(str::trim)
        .filter(|id| !id.is_empty())
        .map(str::to_string)
        .ok_or_else(|| format!("{unit_name} has no invocation id"))
}

fn remaining(exec: &dyn Exec, deadline: Instant, cap: Duration) -> Result<Duration, String> {
    let left = deadline.saturating_duration_since(exec.now());
    if left.is_zero() {
        Err("web proxy API probe timed out".into())
    } else {
        Ok(left.min(cap))
    }
}

/// Wait until `netweb.service` answers `GET /v1/health` with `ok: true, data.status == "ok"`.
pub(crate) fn wait_ready(
    exec: &dyn Exec,
    unit_name: &str,
    api_address: &str,
    api_token: &str,
) -> Result<(), String> {
    let deadline = exec.now() + READY_TIMEOUT;
    let invocation = unit_invocation(exec, unit_name)?;
    let mut pause = Duration::from_millis(100);
    loop {
        if unit_invocation(exec, unit_name)? != invocation {
            return Err(format!("{unit_name} process changed before API readiness"));
        }
        let timeout = remaining(exec, deadline, API_REQUEST_TIMEOUT)?;
        let probe = api_get_json(api_address, api_token, "/v1/health", timeout);
        if unit_invocation(exec, unit_name)? != invocation {
            return Err(format!("{unit_name} process changed before API readiness"));
        }
        if let Ok((200, body)) = probe
            && body.get("ok").and_then(Value::as_bool) == Some(true)
            && body.pointer("/data/status").and_then(Value::as_str) == Some("ok")
        {
            return Ok(());
        }
        let left = deadline.saturating_duration_since(exec.now());
        if left.is_zero() {
            return Err("web proxy API health check timed out".into());
        }
        exec.sleep(pause.min(left));
        pause = (pause * 2).min(Duration::from_secs(1));
    }
}

#[derive(Debug, PartialEq, Eq)]
enum ReloadCheck {
    Converged,
    Pending,
    Rejected(String),
}

fn evaluate_config_state(body: &Value) -> ReloadCheck {
    if body.get("ok").and_then(Value::as_bool) != Some(true) {
        return ReloadCheck::Pending;
    }
    let Some(data) = body.get("data") else {
        return ReloadCheck::Pending;
    };
    let desired_status = data.get("desired_status").and_then(Value::as_str);
    let comparison_status = data.pointer("/comparison/status").and_then(Value::as_str);
    let watcher_phase = data.pointer("/watcher/phase").and_then(Value::as_str);
    let watcher_matches = data.get("watcher_matches_desired").and_then(Value::as_bool);

    if matches!(desired_status, Some("invalid" | "unreadable")) {
        return ReloadCheck::Rejected(format!(
            "telemt reported desired_status={}",
            desired_status.unwrap_or("unknown")
        ));
    }
    if matches!(watcher_phase, Some("rejected" | "publication_failed"))
        && watcher_matches != Some(false)
    {
        let code = data
            .pointer("/watcher/error_code")
            .and_then(Value::as_str)
            .unwrap_or("rejected");
        return ReloadCheck::Rejected(format!("telemt watcher rejected reload ({code})"));
    }
    if desired_status == Some("valid")
        && comparison_status == Some("published_match")
        && watcher_matches == Some(true)
    {
        return ReloadCheck::Converged;
    }
    ReloadCheck::Pending
}

fn confirm_reload(exec: &dyn Exec, api_address: &str, api_token: &str) -> Result<(), String> {
    let deadline = exec.now() + RELOAD_TIMEOUT;
    let mut pause = Duration::from_millis(50);
    loop {
        let timeout = remaining(exec, deadline, API_REQUEST_TIMEOUT)?;
        let last_err = match api_get_json(
            api_address,
            api_token,
            "/v1/config/state?sections=access,web",
            timeout,
        ) {
            Ok((200, body)) => match evaluate_config_state(&body) {
                ReloadCheck::Converged => return Ok(()),
                ReloadCheck::Rejected(reason) => return Err(reason),
                ReloadCheck::Pending => "telemt reload did not converge within timeout".into(),
            },
            Ok((status, _)) => format!("telemt config state returned HTTP {status}"),
            Err(err) => err,
        };
        let left = deadline.saturating_duration_since(exec.now());
        if left.is_zero() {
            return Err(last_err);
        }
        exec.sleep(pause.min(left));
        pause = (pause * 2).min(Duration::from_millis(250));
    }
}

struct LivePlan {
    unit_name: String,
    preserve_flows: bool,
}

impl Engine<'_> {
    pub(crate) fn apply_web_proxy_config(
        &self,
        spec: &WebProxyConfigSpec,
        resources: &[Resource],
        entries: &HashMap<String, LedgerEntry>,
        changed: &mut BTreeSet<String>,
        placed: &mut HashSet<String>,
    ) -> Outcome {
        match self.try_web_proxy_config(spec, resources, entries, changed, placed) {
            Ok(outcome) => outcome,
            Err(failure) => Outcome::Failed(failure),
        }
    }

    fn try_web_proxy_config(
        &self,
        spec: &WebProxyConfigSpec,
        resources: &[Resource],
        entries: &HashMap<String, LedgerEntry>,
        changed: &mut BTreeSet<String>,
        placed: &mut HashSet<String>,
    ) -> Result<Outcome, Failure> {
        fsutil::check_path(&spec.path).map_err(|msg| Failure::new("path_not_allowed", msg))?;
        let users_res = match resources.iter().find(|r| r.kind == "web_proxy_users") {
            Some(r) => match &r.spec {
                Spec::WebProxyUsers(u) => Some((u, r)),
                Spec::Invalid(reason) => {
                    return Err(Failure::new(
                        "validation_failed",
                        format!("malformed web_proxy_users resource: {reason}"),
                    ));
                }
                _ => None,
            },
            None => None,
        };
        let users_slice: &[WebProxyUser] = users_res.map_or(&[], |(u, _)| u.users.as_slice());
        let rendered = render_toml(spec, users_slice);
        let bytes = rendered.as_bytes();
        let installed = Some(crate::jcs::sha256_hex(bytes));
        let dest = host_path(&self.root, &spec.path);
        let current = fsutil::read_optional(&dest)
            .map_err(|err| Failure::io(&err, "cannot read web proxy config"))?;
        let expiry_projected = users_res.is_some_and(|(_, r)| r.expiry_filtered);
        let recorded = entries
            .get(&spec.id)
            .filter(|e| e.kind == "web_proxy_config");
        let unit_name = self.web_proxy_unit_name(spec, resources);
        let running = unit_name
            .as_deref()
            .is_some_and(|name| self.query("is-active", name) == "active");
        // An interrupted offline expiry may have committed netweb.toml before reload
        // confirmation completed. Retry the hot reload without restarting netweb.service.
        let recover_expiry = expiry_projected
            && current.as_deref() == Some(bytes)
            && unrecorded(recorded, &installed)
            && recorded.is_some()
            && running;
        if !recover_expiry && current.as_deref() == Some(bytes) {
            fsutil::ensure_mode_owner(&dest, 0o600, None)
                .map_err(|err| Failure::io(&err, "cannot set mode"))?;
            if let Some((_, r)) = users_res {
                placed.insert(r.id.clone());
            }
            return Ok(Outcome::Applied {
                changed: unrecorded(recorded, &installed),
                installed,
            });
        }

        let tmp = if recover_expiry {
            None
        } else {
            let (tmp, mut file) = fsutil::create_temp(&dest, "netagent-tmp.toml")
                .map_err(|err| Failure::io(&err, "cannot write web proxy config"))?;
            let written = file.write_all(bytes).and_then(|()| file.sync_all());
            drop(file);
            if let Err(err) = written {
                let _ = fs::remove_file(&tmp);
                return Err(Failure::io(&err, "cannot write web proxy config"));
            }
            if spec.api_address.is_none()
                && let Err(failure) = self.healthcheck_web_proxy(&tmp)
            {
                let _ = fs::remove_file(&tmp);
                return Err(failure);
            }
            Some(tmp)
        };

        let live = self.web_proxy_live_plan(
            spec,
            resources,
            entries,
            users_res,
            current.as_deref(),
            unit_name.as_deref(),
            recover_expiry,
        );
        let live_done = if let Some(plan) = live {
            self.apply_web_proxy_live(spec, &dest, tmp.as_deref(), &plan)?
        } else {
            if let Some(tmp_path) = tmp.as_deref() {
                self.keep_previous(&dest);
                fsutil::commit(tmp_path, &dest, 0o600, None)
                    .map_err(|err| Failure::io(&err, "cannot install web proxy config"))?;
            }
            false
        };
        if let Some((_, r)) = users_res {
            placed.insert(r.id.clone());
        }
        if live_done {
            info!("hot-reloaded web proxy users; wrote {}", spec.path);
            return Ok(Outcome::Applied {
                changed: false,
                installed,
            });
        }
        info!("wrote web proxy config {}", spec.path);
        if let Some((_, r)) = users_res {
            let same = entries
                .get(&r.id)
                .is_some_and(|entry| entry.kind == r.kind && entry.applied_sha256 == r.hash);
            if !same {
                changed.insert(r.id.clone());
            }
        }
        Ok(Outcome::Applied {
            changed: true,
            installed,
        })
    }

    fn healthcheck_web_proxy(&self, tmp: &Path) -> Result<(), Failure> {
        let binary = host_path(&self.root, WEB_PROXY_BINARY)
            .to_string_lossy()
            .into_owned();
        let tmp_arg = tmp.to_string_lossy().into_owned();
        match self.exec.run(&binary, &["healthcheck", &tmp_arg], &[]) {
            Ok(output) if output.success => Ok(()),
            Ok(output) => Err(Failure::new(
                "validation_failed",
                truncate(
                    &format!(
                        "netweb rejected the config: {}",
                        last_line(&output.stdout, &output.stderr)
                    ),
                    300,
                ),
            )),
            Err(err) => Err(Failure::new(
                "validation_failed",
                truncate(&format!("cannot run netweb: {err}"), 300),
            )),
        }
    }

    fn web_proxy_unit_name(
        &self,
        spec: &WebProxyConfigSpec,
        resources: &[Resource],
    ) -> Option<String> {
        resources.iter().find_map(|r| match &r.spec {
            Spec::Unit(unit)
                if unit.restart_on.iter().any(|id| id == &spec.id)
                    || unit.name == WEB_PROXY_UNIT =>
            {
                Some(unit.name.clone())
            }
            _ => None,
        })
    }

    #[allow(clippy::too_many_arguments)]
    fn web_proxy_live_plan(
        &self,
        spec: &WebProxyConfigSpec,
        resources: &[Resource],
        entries: &HashMap<String, LedgerEntry>,
        users_res: Option<(&WebProxyUsersSpec, &Resource)>,
        current: Option<&[u8]>,
        unit_name: Option<&str>,
        recover_expiry: bool,
    ) -> Option<LivePlan> {
        let config = resources.iter().find(|r| r.id == spec.id)?;
        let config_entry = entries.get(&config.id)?;
        if config_entry.kind != config.kind || config_entry.applied_sha256 != config.hash {
            return None;
        }
        let (cur_users, cur_res) = users_res?;
        let users_entry = entries
            .get(&cur_res.id)
            .filter(|e| e.kind == cur_res.kind)?;
        let prev_resource = Resource::parse(&users_entry.resource).ok()?;
        let Spec::WebProxyUsers(prev_users) = &prev_resource.spec else {
            return None;
        };
        if prev_resource.raw == cur_res.raw {
            return None;
        }
        let before = render_toml(spec, &prev_users.users);
        if recover_expiry {
            if config_entry.installed_sha256.as_deref()
                != Some(crate::jcs::sha256_hex(before.as_bytes()).as_str())
            {
                return None;
            }
        } else if current != Some(before.as_bytes()) {
            return None;
        }
        let unit_name = unit_name?;
        if self.query("is-active", unit_name) != "active" {
            return None;
        }
        let before_map: BTreeMap<&str, &str> = prev_users
            .users
            .iter()
            .map(|u| (u.user_id.as_str(), u.secret.as_str()))
            .collect();
        let pure_removal = cur_users
            .users
            .iter()
            .all(|u| before_map.get(u.user_id.as_str()) == Some(&u.secret.as_str()))
            && cur_users.users.len() < prev_users.users.len();
        Some(LivePlan {
            unit_name: unit_name.to_string(),
            preserve_flows: cur_res.expiry_filtered && pure_removal,
        })
    }

    fn apply_web_proxy_live(
        &self,
        spec: &WebProxyConfigSpec,
        dest: &Path,
        tmp: Option<&Path>,
        plan: &LivePlan,
    ) -> Result<bool, Failure> {
        let invocation = match unit_invocation(self.exec, &plan.unit_name) {
            Ok(id) => id,
            Err(msg) => {
                if plan.preserve_flows {
                    if let Some(tmp_path) = tmp {
                        let _ = fs::remove_file(tmp_path);
                    }
                    return Err(Failure::new("offline_expiry_pending", msg));
                }
                if let Some(tmp_path) = tmp {
                    self.keep_previous(dest);
                    fsutil::commit(tmp_path, dest, 0o600, None)
                        .map_err(|err| Failure::io(&err, "cannot install web proxy config"))?;
                }
                return Ok(false);
            }
        };

        if let Some(tmp_path) = tmp {
            self.keep_previous(dest);
            fsutil::commit(tmp_path, dest, 0o600, None)
                .map_err(|err| Failure::io(&err, "cannot install web proxy config"))?;
        }

        if let Err(msg) = self.systemctl(&["reload", &plan.unit_name]) {
            if plan.preserve_flows {
                return Err(Failure::new(
                    "offline_expiry_pending",
                    format!(
                        "could not reload {} during local expiry: {msg}",
                        plan.unit_name
                    ),
                ));
            }
            info!(
                "{} reload failed: {msg}; restarting instead",
                plan.unit_name
            );
            return Ok(false);
        }

        if let (Some(api_address), Some(api_token)) =
            (spec.api_address.as_deref(), spec.api_token.as_deref())
            && let Err(msg) = confirm_reload(self.exec, api_address, api_token)
        {
            if plan.preserve_flows {
                return Err(Failure::new(
                    "offline_expiry_pending",
                    format!(
                        "could not confirm {} reload during local expiry: {msg}",
                        plan.unit_name
                    ),
                ));
            }
            info!(
                "{} reload confirmation failed: {msg}; restarting instead",
                plan.unit_name
            );
            return Ok(false);
        }

        if unit_invocation(self.exec, &plan.unit_name).ok().as_deref() != Some(invocation.as_str())
        {
            if plan.preserve_flows {
                return Err(Failure::new(
                    "offline_expiry_pending",
                    format!(
                        "{} restarted during local expiry; retrying against its new instance",
                        plan.unit_name
                    ),
                ));
            }
            info!(
                "{} changed invocation during reload; reconciling with a restart",
                plan.unit_name
            );
            return Ok(false);
        }
        Ok(true)
    }
}

/// `web_proxy_users` is applied once `web_proxy_config` has rendered and installed `netweb.toml`.
pub(crate) fn users_outcome(
    resource: &Resource,
    resources: &[Resource],
    config_seen: bool,
    statuses: &HashMap<String, &'static str>,
    placed: &HashSet<String>,
    changed: &BTreeSet<String>,
) -> Outcome {
    let config = resources
        .iter()
        .find(|r| matches!(r.spec, Spec::WebProxyConfig(_)));
    let Some(config) = config else {
        return Outcome::Failed(Failure::new(
            "validation_failed",
            "the document has no web_proxy_config",
        ));
    };
    if !config_seen {
        return Outcome::Failed(Failure::new(
            "validation_failed",
            "web_proxy_users must follow web_proxy_config",
        ));
    }
    if placed.contains(&resource.id) {
        Outcome::Applied {
            changed: changed.contains(&resource.id),
            installed: None,
        }
    } else if statuses.get(&config.id) == Some(&"applied") {
        Outcome::Failed(Failure::new(
            "internal",
            "web proxy users were not composed into the config",
        ))
    } else {
        Outcome::Blocked
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::system::CmdOutput;
    use std::io::{self, BufRead, BufReader, Write};
    use std::net::TcpListener;
    use std::sync::{Arc, Mutex};
    use std::thread;

    fn sample_spec(api_address: Option<&str>, api_token: Option<&str>) -> WebProxyConfigSpec {
        WebProxyConfigSpec {
            id: "webproxy-config".into(),
            kind: "web_proxy_config".into(),
            depends_on: Vec::new(),
            path: "/etc/netagent/netweb.toml".into(),
            hostname: "tg.example.com".into(),
            base_path: "secretpath99".into(),
            public_addr: "198.51.100.10:443".into(),
            listen_port: 19123,
            decoy_port: 19512,
            carrier: "https".into(),
            padding_mode: "dd".into(),
            api_address: api_address.map(str::to_string),
            api_token: api_token.map(str::to_string),
        }
    }

    struct StubExec {
        clock: Instant,
        elapsed: Mutex<Duration>,
    }

    impl StubExec {
        fn new() -> Self {
            Self {
                clock: Instant::now(),
                elapsed: Mutex::new(Duration::ZERO),
            }
        }
    }

    impl Exec for StubExec {
        fn run(
            &self,
            _program: &str,
            _args: &[&str],
            _env: &[(&str, &str)],
        ) -> io::Result<CmdOutput> {
            Ok(CmdOutput {
                success: true,
                stdout: "ActiveState=active\nMainPID=77\nInvocationID=0000000000000000000000000000004d\n".into(),
                stderr: String::new(),
            })
        }

        fn sleep(&self, duration: Duration) {
            *self.elapsed.lock().unwrap() += duration;
        }

        fn now(&self) -> Instant {
            self.clock + *self.elapsed.lock().unwrap()
        }
    }

    fn spawn_api_mock(
        expected_auth: String,
        responses: Vec<(u16, Value)>,
    ) -> (String, thread::JoinHandle<Vec<String>>) {
        let listener = TcpListener::bind("127.0.0.1:0").unwrap();
        let addr = listener.local_addr().unwrap().to_string();
        let queue = Arc::new(Mutex::new(std::collections::VecDeque::from(responses)));
        let handle = thread::spawn(move || {
            let mut seen = Vec::new();
            while let Some((status, body)) = queue.lock().unwrap().pop_front() {
                let (mut stream, _) = listener.accept().unwrap();
                let mut reader = BufReader::new(stream.try_clone().unwrap());
                let mut request_line = String::new();
                reader.read_line(&mut request_line).unwrap();
                let path = request_line
                    .split_whitespace()
                    .nth(1)
                    .unwrap_or_default()
                    .to_string();
                let mut auth = String::new();
                loop {
                    let mut line = String::new();
                    reader.read_line(&mut line).unwrap();
                    if line.trim().is_empty() {
                        break;
                    }
                    if let Some((k, v)) = line.split_once(':')
                        && k.eq_ignore_ascii_case("authorization")
                    {
                        auth = v.trim().to_string();
                    }
                }
                seen.push(path);
                let (code, payload) = if auth != expected_auth {
                    (401, serde_json::json!({"ok": false}))
                } else {
                    (status, body)
                };
                let bytes = serde_json::to_vec(&payload).unwrap();
                let header = format!(
                    "HTTP/1.1 {code} OK\r\nContent-Type: application/json\r\nContent-Length: {}\r\nConnection: close\r\n\r\n",
                    bytes.len()
                );
                stream.write_all(header.as_bytes()).unwrap();
                stream.write_all(&bytes).unwrap();
                stream.flush().unwrap();
            }
            seen
        });
        (addr, handle)
    }

    #[test]
    fn render_toml_empty_emits_disabled_idle_sentinel_and_privacy_flags() {
        let token = "a".repeat(64);
        let spec = sample_spec(Some("127.0.0.1:20123"), Some(&token));
        let rendered = render_toml(&spec, &[]);
        assert!(rendered.contains("beobachten = false\n"));
        assert!(rendered.contains("unknown_dc_file_log_enabled = false\n"));
        assert!(rendered.contains("max_profiles = 10000\n"));
        assert!(rendered.contains("[server.api]\nenabled = true\nlisten = \"127.0.0.1:20123\"\nwhitelist = [\"127.0.0.1/32\"]\ngray_action = \"drop\"\nauth_header = \"Bearer "));
        assert!(rendered.contains("read_only = true\n"));
        assert!(rendered.contains("[access.users]\n_idle = \"00000000000000000000000000000000\"\n\n[access.user_enabled]\n_idle = false\n"));
        assert!(rendered.contains("[web]\nenabled = false\n"));
        assert!(!rendered.contains("[[web.vhosts.profiles]]"));
    }

    #[test]
    fn render_toml_sorts_users_and_disables_api_when_absent() {
        let spec = sample_spec(None, None);
        let users = vec![
            WebProxyUser {
                expires_unix: None,
                user_id: "u-bob".into(),
                secret: "22222222222222222222222222222222".into(),
            },
            WebProxyUser {
                expires_unix: Some(1_800_000_000),
                user_id: "u-alice".into(),
                secret: "11111111111111111111111111111111".into(),
            },
        ];
        let rendered = render_toml(&spec, &users);
        assert!(rendered.contains("[server.api]\nenabled = false\n\n[[server.listeners]]"));
        assert!(rendered.contains("[access.users]\nu-alice = \"11111111111111111111111111111111\"\nu-bob = \"22222222222222222222222222222222\"\n"));
        assert!(!rendered.contains("[access.user_enabled]"));
        assert!(!rendered.contains("_idle"));
        assert!(rendered.contains("[web]\nenabled = true\n"));
        let alice_pos = rendered.find("user = \"u-alice\"").unwrap();
        let bob_pos = rendered.find("user = \"u-bob\"").unwrap();
        assert!(alice_pos < bob_pos);
    }

    #[test]
    fn confirm_reload_polls_until_published_match() {
        let token = "b".repeat(64);
        let (addr, handle) = spawn_api_mock(
            format!("Bearer {token}"),
            vec![
                (
                    200,
                    serde_json::json!({
                        "ok": true,
                        "data": {
                            "desired_status": "valid",
                            "comparison": {"status": "pending_publication"},
                            "watcher": {"phase": "preparing"},
                            "watcher_matches_desired": true
                        }
                    }),
                ),
                (
                    200,
                    serde_json::json!({
                        "ok": true,
                        "data": {
                            "desired_status": "valid",
                            "comparison": {"status": "published_match"},
                            "watcher": {"phase": "published"},
                            "watcher_matches_desired": true
                        }
                    }),
                ),
            ],
        );
        let exec = StubExec::new();
        confirm_reload(&exec, &addr, &token).unwrap();
        let seen = handle.join().unwrap();
        assert_eq!(seen, vec!["/v1/config/state?sections=access,web"; 2]);
    }

    #[test]
    fn confirm_reload_fails_immediately_when_watcher_rejects() {
        let token = "c".repeat(64);
        let (addr, handle) = spawn_api_mock(
            format!("Bearer {token}"),
            vec![(
                200,
                serde_json::json!({
                    "ok": true,
                    "data": {
                        "desired_status": "valid",
                        "comparison": {"status": "pending_publication"},
                        "watcher": {"phase": "rejected", "error_code": "effective_config_invalid"},
                        "watcher_matches_desired": true
                    }
                }),
            )],
        );
        let exec = StubExec::new();
        let err = confirm_reload(&exec, &addr, &token).unwrap_err();
        assert!(err.contains("rejected"), "{err}");
        let seen = handle.join().unwrap();
        assert_eq!(seen.len(), 1);
    }

    #[test]
    fn wait_ready_checks_v1_health_with_bearer_auth() {
        let token = "d".repeat(64);
        let (addr, handle) = spawn_api_mock(
            format!("Bearer {token}"),
            vec![(
                200,
                serde_json::json!({
                    "ok": true,
                    "data": {"status": "ok", "read_only": true}
                }),
            )],
        );
        let exec = StubExec::new();
        wait_ready(&exec, WEB_PROXY_UNIT, &addr, &token).unwrap();
        let seen = handle.join().unwrap();
        assert_eq!(seen, vec!["/v1/health"]);
    }
}
