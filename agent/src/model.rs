//! Typed `meridian.agent/v1` bodies and resources the agent speaks.
//!
//! Desired state is verified as a `serde_json::Value` first (see `verify`);
//! these structs are filled only afterwards. Every outgoing field is always
//! serialized, `null` included.

use crate::capacity_models::NodeCapacity;
use serde::{Deserialize, Serialize};
use serde_json::Value;

pub const PROTOCOL: &str = "meridian.agent/v1";

#[derive(Serialize, Deserialize, Clone, Debug, PartialEq, Eq)]
#[serde(deny_unknown_fields)]
pub struct NodeStateRef {
    pub fleet_epoch: u64,
    pub revision: u64,
    pub sha256: String,
}

#[derive(Deserialize, Clone, Debug)]
#[serde(deny_unknown_fields)]
pub struct ServiceSignature {
    pub key_id: String,
    pub signature: String,
}

/// The typed envelope of a desired-state document; resources stay raw JSON.
#[derive(Deserialize, Clone, Debug)]
#[serde(deny_unknown_fields)]
pub struct DesiredDocument {
    pub protocol: String,
    pub fleet_id: String,
    pub node_id: String,
    pub fleet_epoch: u64,
    pub revision: u64,
    pub sha256: String,
    pub issued_at: String,
    pub resources: Vec<Value>,
    pub signature: ServiceSignature,
}

#[derive(Serialize, Debug)]
pub struct PollRequest {
    #[serde(rename = "type")]
    pub kind: &'static str,
    pub have: Option<NodeStateRef>,
    pub wait_seconds: u64,
}

#[derive(Deserialize, Debug)]
#[serde(deny_unknown_fields)]
pub struct PollResponse {
    #[serde(rename = "type")]
    pub kind: String,
    pub fleet_epoch: u64,
    pub desired: Option<Value>,
    pub commands: Vec<Value>,
    pub poll_after_seconds: u64,
}

#[derive(Serialize, Deserialize, Clone, Debug, PartialEq, Eq)]
pub struct ResourceError {
    pub code: String,
    pub message: String,
    pub retryable: bool,
}

#[derive(Serialize, Deserialize, Clone, Debug, PartialEq, Eq)]
pub struct ResourceObservation {
    pub id: String,
    pub kind: String,
    pub status: String,
    pub applied_sha256: Option<String>,
    pub error: Option<ResourceError>,
    pub changed_at: String,
}

#[derive(Serialize, Clone, Debug)]
pub struct HealthCheck {
    pub name: String,
    pub status: &'static str,
    pub message: String,
}

#[derive(Serialize, Clone, Debug)]
pub struct NodeHealth {
    pub status: &'static str,
    pub checks: Vec<HealthCheck>,
    pub uptime_seconds: u64,
    pub load1_milli: u64,
    pub memory_available_bytes: u64,
    pub disk_free_bytes: u64,
}

#[derive(Serialize, Clone, Debug)]
pub struct NodeVersions {
    pub agent: String,
    pub xray: Option<String>,
    pub realm: Option<String>,
    pub nginx: Option<String>,
    pub os_id: String,
    pub os_version: String,
    pub kernel: String,
}

#[derive(Serialize, Clone, Debug)]
pub struct ObservedStateReport {
    #[serde(rename = "type")]
    pub kind: &'static str,
    pub fleet_id: String,
    pub node_id: String,
    pub applied: Option<NodeStateRef>,
    pub target: Option<NodeStateRef>,
    pub resources: Vec<ResourceObservation>,
    pub health: NodeHealth,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub capacity: Option<NodeCapacity>,
    pub versions: NodeVersions,
    pub observed_at: String,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub user_flow_blocking: Option<UserFlowBlocking>,
}

#[derive(Serialize, Clone, Debug)]
pub struct UserFlowBlocking {
    pub document: NodeStateRef,
    pub status: &'static str,
    pub error: Option<ResourceError>,
}

#[derive(Deserialize, Debug)]
#[serde(deny_unknown_fields)]
pub struct ReportAck {
    #[serde(rename = "type")]
    pub kind: String,
    pub applied_revision: Option<u64>,
}

#[derive(Deserialize, Debug, Clone)]
pub struct AgentError {
    pub code: String,
    pub message: String,
    pub retryable: bool,
    pub retry_after_seconds: Option<u64>,
    pub server_time: String,
}

#[derive(Deserialize, Debug, Clone)]
pub struct AgentErrorResponse {
    #[serde(rename = "type")]
    pub kind: String,
    pub protocol: String,
    pub error: AgentError,
}

// ---- Resources --------------------------------------------------------------

/// The fields every resource carries, read before the kind is known.
#[derive(Deserialize, Clone, Debug)]
pub struct ResourceHeader {
    pub id: String,
    pub kind: String,
    pub depends_on: Vec<String>,
}

#[derive(Deserialize, Clone, Debug)]
#[serde(deny_unknown_fields)]
pub struct FileSpec {
    pub id: String,
    pub kind: String,
    pub depends_on: Vec<String>,
    pub path: String,
    pub mode: String,
    pub owner: String,
    pub group: String,
    pub size: u64,
    pub sha256: String,
    pub content_b64: Option<String>,
    pub sensitive: bool,
}

#[derive(Deserialize, Clone, Debug)]
#[serde(deny_unknown_fields)]
pub struct UnitSpec {
    pub id: String,
    pub kind: String,
    pub depends_on: Vec<String>,
    pub name: String,
    pub content: String,
    pub enabled: bool,
    pub state: String,
    pub restart_on: Vec<String>,
}

#[derive(Deserialize, Clone, Debug)]
#[serde(deny_unknown_fields)]
pub struct XrayConfigSpec {
    pub id: String,
    pub kind: String,
    pub depends_on: Vec<String>,
    pub path: String,
    pub config: Value,
    pub api_address: String,
}

#[derive(Deserialize, Clone, Debug)]
#[serde(deny_unknown_fields)]
pub struct VlessUser {
    pub expires_unix: Option<u64>,
    pub user_id: String,
    pub uuid: String,
    pub flow: String,
}

#[derive(Deserialize, Clone, Debug)]
#[serde(deny_unknown_fields)]
pub struct XrayUsersSpec {
    pub id: String,
    pub kind: String,
    pub depends_on: Vec<String>,
    pub inbound_tag: String,
    pub users: Vec<VlessUser>,
}

#[derive(Deserialize, Clone, Debug)]
#[serde(deny_unknown_fields)]
pub struct Hysteria2User {
    pub expires_unix: Option<u64>,
    pub user_id: String,
    pub auth: String,
}

#[derive(Deserialize, Clone, Debug)]
#[serde(deny_unknown_fields)]
pub struct Hysteria2UsersSpec {
    pub id: String,
    pub kind: String,
    pub depends_on: Vec<String>,
    pub inbound_tag: String,
    pub users: Vec<Hysteria2User>,
}

#[derive(Deserialize, Clone, Debug)]
#[serde(deny_unknown_fields)]
pub struct WebProxyConfigSpec {
    pub id: String,
    pub kind: String,
    pub depends_on: Vec<String>,
    pub path: String,
    pub hostname: String,
    pub base_path: String,
    pub public_addr: String,
    pub listen_port: u16,
    pub decoy_port: u16,
    pub carrier: String,
    pub padding_mode: String,
    #[serde(default)]
    pub api_address: Option<String>,
    #[serde(default)]
    pub api_token: Option<String>,
}

#[derive(Deserialize, Clone, Debug)]
#[serde(deny_unknown_fields)]
pub struct WebProxyUser {
    pub expires_unix: Option<u64>,
    pub user_id: String,
    pub secret: String,
}

#[derive(Deserialize, Clone, Debug)]
#[serde(deny_unknown_fields)]
pub struct WebProxyUsersSpec {
    pub id: String,
    pub kind: String,
    pub depends_on: Vec<String>,
    pub users: Vec<WebProxyUser>,
}

#[derive(Deserialize, Clone, Debug)]
#[serde(deny_unknown_fields)]
pub struct BinaryPinSpec {
    pub id: String,
    pub kind: String,
    pub depends_on: Vec<String>,
    pub name: String,
    pub version: String,
    pub sources: Vec<String>,
    pub size: u64,
    pub sha256: String,
    pub archive: String,
    pub member: Option<String>,
    pub install_path: String,
    pub mode: String,
}

#[derive(Clone, Debug)]
pub enum Spec {
    File(FileSpec),
    Unit(UnitSpec),
    XrayConfig(XrayConfigSpec),
    XrayUsers(XrayUsersSpec),
    Hysteria2Users(Hysteria2UsersSpec),
    WebProxyConfig(WebProxyConfigSpec),
    WebProxyUsers(WebProxyUsersSpec),
    BinaryPin(BinaryPinSpec),
    /// A contract kind this skeleton does not implement.
    Unsupported,
    /// A supported kind whose fields do not parse or validate.
    Invalid(String),
}

/// One resource of a verified document.
#[derive(Clone, Debug)]
pub struct Resource {
    pub id: String,
    pub kind: String,
    pub depends_on: Vec<String>,
    /// The resource object as received.
    pub raw: Value,
    /// This effective resource lacks accounts removed by a signed local deadline.
    pub expiry_filtered: bool,
    /// Protocol hash of `raw` (the observation's `applied_sha256`).
    pub hash: String,
    pub spec: Spec,
}

impl Resource {
    pub fn parse(raw: &Value) -> Result<Resource, String> {
        let header: ResourceHeader =
            serde_json::from_value(raw.clone()).map_err(|err| format!("resource header: {err}"))?;
        let hash = crate::jcs::canonical_sha256(raw)?;
        let spec = parse_spec(&header.kind, raw);
        Ok(Resource {
            id: header.id,
            kind: header.kind,
            depends_on: header.depends_on,
            raw: raw.clone(),
            expiry_filtered: false,
            hash,
            spec,
        })
    }
}

fn typed<T: serde::de::DeserializeOwned>(raw: &Value) -> Result<T, String> {
    serde_json::from_value(raw.clone()).map_err(|err| err.to_string())
}

fn parse_spec(kind: &str, raw: &Value) -> Spec {
    let parsed = match kind {
        "file" => typed::<FileSpec>(raw).and_then(|s| {
            check_mode(&s.mode)?;
            check_hash(&s.sha256)?;
            Ok(Spec::File(s))
        }),
        "systemd_unit" => typed::<UnitSpec>(raw).and_then(|s| {
            if s.state != "started" && s.state != "stopped" {
                return Err(format!("unknown unit state {:?}", s.state));
            }
            if !s.restart_on.iter().all(|id| s.depends_on.contains(id)) {
                return Err("restart_on must be a subset of depends_on".into());
            }
            Ok(Spec::Unit(s))
        }),
        "xray_config" => typed::<XrayConfigSpec>(raw).and_then(|s| {
            if !s.config.is_object() {
                return Err("config must be an object".into());
            }
            check_loopback(&s.api_address)?;
            Ok(Spec::XrayConfig(s))
        }),
        "xray_users" => typed::<XrayUsersSpec>(raw).and_then(|s| {
            check_tag(&s.inbound_tag)?;
            s.users.iter().try_for_each(|u| check_user_id(&u.user_id))?;
            if s.users
                .iter()
                .any(|u| !u.flow.is_empty() && u.flow != "xtls-rprx-vision")
            {
                return Err("unknown VLESS flow".into());
            }
            Ok(Spec::XrayUsers(s))
        }),
        "hysteria2_users" => typed::<Hysteria2UsersSpec>(raw).and_then(|s| {
            check_tag(&s.inbound_tag)?;
            s.users.iter().try_for_each(|u| check_user_id(&u.user_id))?;
            Ok(Spec::Hysteria2Users(s))
        }),
        "web_proxy_config" => typed::<WebProxyConfigSpec>(raw).and_then(|s| {
            crate::fsutil::check_path(&s.path)?;
            check_web_proxy_hostname(&s.hostname)?;
            check_web_proxy_base_path(&s.base_path)?;
            check_web_proxy_public_addr(&s.public_addr)?;
            if s.listen_port == 0 || s.decoy_port == 0 {
                return Err("listen_port and decoy_port must be nonzero".into());
            }
            if !["https", "https-lanes", "websocket", "websocket-lanes"]
                .contains(&s.carrier.as_str())
            {
                return Err(format!("unknown carrier {:?}", s.carrier));
            }
            if !["plain", "dd"].contains(&s.padding_mode.as_str()) {
                return Err(format!("unknown padding_mode {:?}", s.padding_mode));
            }
            if s.api_address.is_some() != s.api_token.is_some() {
                return Err("api_address and api_token must both be set or both be null".into());
            }
            if let Some(addr) = &s.api_address {
                check_loopback(addr)?;
            }
            if let Some(token) = &s.api_token {
                check_hash(token)?;
            }
            Ok(Spec::WebProxyConfig(s))
        }),
        "web_proxy_users" => typed::<WebProxyUsersSpec>(raw).and_then(|s| {
            if s.users.len() > crate::web_proxy::MAX_WEB_PROXY_PROFILES {
                return Err("web_proxy_users exceeds maximum user count".into());
            }
            let mut ids = std::collections::HashSet::with_capacity(s.users.len());
            let mut secrets = std::collections::HashSet::with_capacity(s.users.len());
            for user in &s.users {
                check_user_id(&user.user_id)?;
                check_web_proxy_secret(&user.secret)?;
                if !ids.insert(user.user_id.as_str()) {
                    return Err(format!("duplicate user_id {:?}", user.user_id));
                }
                if !secrets.insert(user.secret.as_str()) {
                    return Err("duplicate web proxy secret".into());
                }
            }
            Ok(Spec::WebProxyUsers(s))
        }),
        "binary_pin" => typed::<BinaryPinSpec>(raw).and_then(|s| {
            check_mode(&s.mode)?;
            check_hash(&s.sha256)?;
            if !["xray", "realm", "geoip", "geosite"].contains(&s.name.as_str()) {
                return Err(format!("unknown binary name {:?}", s.name));
            }
            if !["none", "zip", "tar.gz"].contains(&s.archive.as_str()) {
                return Err(format!("unknown archive {:?}", s.archive));
            }
            if s.member.is_none() != (s.archive == "none") {
                return Err("member is required for an archive and forbidden otherwise".into());
            }
            if s.sources.is_empty() {
                return Err("no sources".into());
            }
            Ok(Spec::BinaryPin(s))
        }),
        _ => return Spec::Unsupported,
    };
    parsed.unwrap_or_else(Spec::Invalid)
}

/// Parse a four-digit octal mode such as `0644`.
pub fn parse_mode(mode: &str) -> Result<u32, String> {
    check_mode(mode)?;
    u32::from_str_radix(mode, 8).map_err(|err| err.to_string())
}

fn check_mode(mode: &str) -> Result<(), String> {
    if mode.len() == 4 && mode.bytes().all(|b| (b'0'..=b'7').contains(&b)) {
        Ok(())
    } else {
        Err(format!("invalid mode {mode:?}"))
    }
}

/// `InboundTag` in `meridian.core.agent_types`: it names a cache file and an `xray api` argument.
pub(crate) fn check_tag(tag: &str) -> Result<(), String> {
    let mut bytes = tag.bytes();
    let first = bytes.next().is_some_and(|b| b.is_ascii_alphanumeric());
    if first && tag.len() <= 64 && bytes.all(|b| b.is_ascii_alphanumeric() || b"._-".contains(&b)) {
        Ok(())
    } else {
        Err(format!("invalid inbound tag {tag:?}"))
    }
}

/// `UserId` in `meridian.core.agent_types`.
pub(crate) fn check_user_id(user_id: &str) -> Result<(), String> {
    let allowed = |b: u8| b.is_ascii_lowercase() || b.is_ascii_digit();
    let mut bytes = user_id.bytes();
    let first = bytes.next().is_some_and(allowed);
    if first && user_id.len() <= 64 && bytes.all(|b| allowed(b) || b"_-".contains(&b)) {
        Ok(())
    } else {
        Err(format!("invalid user id {user_id:?}"))
    }
}

/// The Xray API speaks plaintext gRPC, so it may only listen on loopback.
pub(crate) fn check_loopback(address: &str) -> Result<(), String> {
    let port = address
        .strip_prefix("127.0.0.1:")
        .and_then(|p| p.parse::<u16>().ok());
    match port {
        Some(port) if port > 0 => Ok(()),
        _ => Err(format!("api_address {address:?} is not 127.0.0.1:PORT")),
    }
}

fn check_hash(hash: &str) -> Result<(), String> {
    if crate::jcs::is_sha256_hex(hash) {
        Ok(())
    } else {
        Err("sha256 is not lowercase hex".into())
    }
}

fn check_web_proxy_secret(secret: &str) -> Result<(), String> {
    if secret.len() == 32
        && secret
            .bytes()
            .all(|b| matches!(b, b'0'..=b'9' | b'a'..=b'f'))
    {
        Ok(())
    } else {
        Err("web proxy secret must be 32 lowercase hex characters".into())
    }
}

fn check_web_proxy_hostname(hostname: &str) -> Result<(), String> {
    if hostname.is_empty()
        || hostname.len() > 253
        || !hostname.contains('.')
        || hostname.parse::<std::net::IpAddr>().is_ok()
        || !hostname.is_ascii()
    {
        return Err(format!("invalid web proxy hostname {hostname:?}"));
    }
    for label in hostname.split('.') {
        if label.is_empty()
            || label.len() > 63
            || label.starts_with('-')
            || label.ends_with('-')
            || !label
                .bytes()
                .all(|b| b.is_ascii_lowercase() || b.is_ascii_digit() || b == b'-')
        {
            return Err(format!("invalid web proxy hostname {hostname:?}"));
        }
    }
    Ok(())
}

fn check_web_proxy_base_path(base_path: &str) -> Result<(), String> {
    if base_path.is_empty()
        || base_path.len() > 128
        || !base_path.is_ascii()
        || base_path.starts_with('/')
        || base_path.ends_with('/')
    {
        return Err("invalid web proxy base_path".into());
    }
    for segment in base_path.split('/') {
        let mut bytes = segment.bytes();
        let valid = bytes.next().is_some_and(|b| b.is_ascii_alphanumeric())
            && bytes.all(|b| b.is_ascii_alphanumeric() || matches!(b, b'-' | b'_'));
        if !valid {
            return Err("invalid web proxy base_path segment".into());
        }
    }
    Ok(())
}

fn check_web_proxy_public_addr(addr: &str) -> Result<(), String> {
    let parsed: std::net::SocketAddr = addr
        .parse()
        .map_err(|_| format!("invalid web proxy public_addr {addr:?}"))?;
    if parsed.port() != 443 || parsed.ip().is_unspecified() {
        return Err(format!(
            "web proxy public_addr {addr:?} must be a concrete IP on port 443"
        ));
    }
    Ok(())
}

// ---- Enrollment, sessions, and stats ---------------------------------------------

#[derive(Serialize, Debug)]
pub struct EnrollRequest {
    #[serde(rename = "type")]
    pub kind: &'static str,
    pub protocol: &'static str,
    pub fleet_id: String,
    pub node_id: String,
    pub enrollment_token: String,
    pub csr_pem: String,
    pub agent_version: &'static str,
    pub arch: &'static str,
}

#[derive(Deserialize, Debug)]
#[serde(deny_unknown_fields)]
pub struct EnrollResponse {
    #[serde(rename = "type")]
    pub kind: String,
    pub protocol: String,
    pub fleet_id: String,
    pub node_id: String,
    pub fleet_epoch: u64,
    pub certificate_pem: String,
    pub certificate_expires_at: String,
    pub ca_certificate_pem: String,
    pub service_certificate_pem: String,
}

#[derive(Deserialize, Debug, Clone)]
#[serde(deny_unknown_fields)]
pub struct PollSettings {
    pub max_wait_seconds: u64,
    pub report_interval_seconds: u64,
    pub stats_interval_seconds: u64,
}

#[derive(Deserialize, Debug)]
#[serde(deny_unknown_fields)]
pub struct HelloResponse {
    #[serde(rename = "type")]
    pub kind: String,
    pub protocol: String,
    pub fleet_epoch: u64,
    pub capabilities: Vec<String>,
    pub session_token: String,
    pub session_expires_at: String,
    pub server_time: String,
    pub poll: PollSettings,
    pub renew_after: String,
    pub service_certificate_pem: String,
}

#[derive(Serialize, Debug)]
pub struct RenewRequest {
    #[serde(rename = "type")]
    pub kind: &'static str,
    pub csr_pem: String,
}

#[derive(Deserialize, Debug)]
#[serde(deny_unknown_fields)]
pub struct RenewResponse {
    #[serde(rename = "type")]
    pub kind: String,
    pub certificate_pem: String,
    pub certificate_expires_at: String,
}

#[derive(Serialize, Deserialize, Clone, Debug, PartialEq, Eq)]
#[serde(deny_unknown_fields)]
pub struct UserTraffic {
    pub user_id: String,
    pub uplink_bytes: u64,
    pub downlink_bytes: u64,
}

#[derive(Serialize, Clone, Debug)]
pub struct StatsReport {
    #[serde(rename = "type")]
    pub kind: &'static str,
    pub counter_epoch: String,
    pub seq: u64,
    pub collected_at: String,
    pub users: Vec<UserTraffic>,
}

#[derive(Deserialize, Debug)]
#[serde(deny_unknown_fields)]
pub struct StatsAck {
    #[serde(rename = "type")]
    pub kind: String,
    pub counter_epoch: String,
    pub acked_seq: u64,
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;

    fn users(tag: &str, user_id: &str) -> Value {
        json!({
            "id": "users", "kind": "xray_users", "depends_on": [], "inbound_tag": tag,
            "users": [{"user_id": user_id, "uuid": "00000000-0000-4000-8000-000000000000", "flow": ""}],
        })
    }

    #[test]
    fn names_that_reach_paths_or_xray_arguments_are_refused() {
        assert!(matches!(
            Resource::parse(&users("vless-reality", "u1a"))
                .unwrap()
                .spec,
            Spec::XrayUsers(_)
        ));
        for (tag, user_id) in [
            ("x/../../etc/cron.d/pwn", "u1a"),
            ("-server=198.51.100.9:80", "u1a"),
            ("vless-reality", "--server=198.51.100.9:80"),
            ("vless-reality", "U1A"),
        ] {
            let spec = Resource::parse(&users(tag, user_id)).unwrap().spec;
            assert!(matches!(spec, Spec::Invalid(_)), "{tag} / {user_id}");
        }
    }

    #[test]
    fn the_xray_api_listens_only_on_loopback() {
        for (address, valid) in [
            ("127.0.0.1:10085", true),
            ("198.51.100.9:10085", false),
            ("127.0.0.1:0", false),
            ("127.0.0.1:", false),
        ] {
            let raw = json!({
                "id": "core", "kind": "xray_config", "depends_on": [], "path": "/etc/netagent/core.json",
                "config": {}, "api_address": address,
            });
            let spec = Resource::parse(&raw).unwrap().spec;
            assert_eq!(matches!(spec, Spec::XrayConfig(_)), valid, "{address}");
        }
    }

    #[test]
    fn web_proxy_config_and_users_validation() {
        let base_cfg = || {
            json!({
                "id": "webproxy-config",
                "kind": "web_proxy_config",
                "depends_on": [],
                "path": "/etc/netagent/netweb.toml",
                "hostname": "tg.example.com",
                "base_path": "secretpath99",
                "public_addr": "198.51.100.10:443",
                "listen_port": 19123,
                "decoy_port": 19512,
                "carrier": "https",
                "padding_mode": "dd",
                "api_address": "127.0.0.1:20123",
                "api_token": "a".repeat(64),
            })
        };
        assert!(matches!(
            Resource::parse(&base_cfg()).unwrap().spec,
            Spec::WebProxyConfig(_)
        ));
        let mut no_api = base_cfg();
        no_api["api_address"] = Value::Null;
        no_api["api_token"] = Value::Null;
        assert!(matches!(
            Resource::parse(&no_api).unwrap().spec,
            Spec::WebProxyConfig(_)
        ));

        for (field, value) in [
            ("path", json!("/etc/passwd")),
            ("hostname", json!("198.51.100.10")),
            ("base_path", json!("/leading")),
            ("public_addr", json!("198.51.100.10:8443")),
            ("listen_port", json!(0)),
            ("decoy_port", json!(0)),
            ("carrier", json!("grpc")),
            ("padding_mode", json!("tls")),
            ("api_address", json!("0.0.0.0:20123")),
            ("api_token", json!("not-hex")),
            ("api_address", Value::Null),
        ] {
            let mut bad = base_cfg();
            bad[field] = value;
            assert!(
                matches!(Resource::parse(&bad).unwrap().spec, Spec::Invalid(_)),
                "expected invalid for {field}"
            );
        }

        let sec1 = "11111111111111111111111111111111";
        let sec2 = "22222222222222222222222222222222";
        let good_users = json!({
            "id": "webproxy-users",
            "kind": "web_proxy_users",
            "depends_on": ["webproxy-config"],
            "users": [
                {"user_id": "u-a", "secret": sec1},
                {"user_id": "u-b", "secret": sec2, "expires_unix": 1800000000}
            ]
        });
        assert!(matches!(
            Resource::parse(&good_users).unwrap().spec,
            Spec::WebProxyUsers(_)
        ));

        for bad_users in [
            json!([{"user_id": "_idle", "secret": sec1}]),
            json!([{"user_id": "u-a", "secret": "ABCD1111111111111111111111111111"}]),
            json!([{"user_id": "u-a", "secret": "short"}]),
            json!([{"user_id": "u-a", "secret": sec1}, {"user_id": "u-a", "secret": sec2}]),
            json!([{"user_id": "u-a", "secret": sec1}, {"user_id": "u-b", "secret": sec1}]),
        ] {
            let raw = json!({
                "id": "webproxy-users",
                "kind": "web_proxy_users",
                "depends_on": ["webproxy-config"],
                "users": bad_users,
            });
            assert!(
                matches!(Resource::parse(&raw).unwrap().spec, Spec::Invalid(_)),
                "expected invalid for {raw}"
            );
        }
    }
}
