//! The Rust agent against the real Python control service: enroll → hello → poll →
//! apply → report → stats, then the service's own traffic totals.
//!
//! Needs `uv` and the repository's Python environment; skipped (with a note) without them.

mod common;

use std::io::{BufRead, BufReader, Write};
use std::path::Path;
use std::process::{Child, ChildStdin, ChildStdout, Command, Stdio};
use std::time::Duration;

use common::*;
use meridian_agent::agent::{Agent, Options, PollOutcome};
use serde_json::{Value, json};

const XRAY: &[u8] = b"\x7fELF fake xray";

struct PythonService {
    child: Child,
    stdin: Option<ChildStdin>,
    stdout: BufReader<ChildStdout>,
    hello: Value,
}

impl PythonService {
    fn start(workdir: &Path) -> Option<PythonService> {
        let repo = Path::new(env!("CARGO_MANIFEST_DIR")).parent().unwrap();
        let python = std::env::var_os("MERIDIAN_TEST_PYTHON");
        let mut command = Command::new(python.as_deref().unwrap_or(std::ffi::OsStr::new("uv")));
        if python.is_none() {
            command.args(["run", "--quiet", "python"]);
        }
        let spawned = command
            .arg(repo.join("agent/tests/fixtures/control_server.py"))
            .arg(workdir)
            .current_dir(repo)
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .spawn();
        let mut child = match spawned {
            Ok(child) => child,
            Err(err) => {
                eprintln!("skipping the Python round trip: cannot run uv ({err})");
                return None;
            }
        };
        let stdin = child.stdin.take();
        let mut stdout = BufReader::new(child.stdout.take().unwrap());
        let mut line = String::new();
        stdout.read_line(&mut line).unwrap();
        let hello = serde_json::from_str(&line)
            .unwrap_or_else(|err| panic!("control_server.py printed {line:?}: {err}"));
        Some(PythonService {
            child,
            stdin,
            stdout,
            hello,
        })
    }

    fn ask(&mut self, command: &str) -> Value {
        let stdin = self.stdin.as_mut().unwrap();
        writeln!(stdin, "{command}").unwrap();
        stdin.flush().unwrap();
        let mut line = String::new();
        self.stdout.read_line(&mut line).unwrap();
        serde_json::from_str(&line).unwrap()
    }
}

impl Drop for PythonService {
    fn drop(&mut self) {
        drop(self.stdin.take());
        let _ = self.child.wait();
    }
}

#[test]
fn the_rust_agent_enrolls_applies_and_counts_traffic_against_the_python_service() {
    let work = TempDir::new("python-service");
    let Some(mut service) = PythonService::start(work.path()) else {
        return;
    };
    let root = host_root();
    let state = TempDir::new("state");
    let bootstrap = work.path().join("bootstrap.json");
    std::fs::write(
        &bootstrap,
        serde_json::to_vec(&service.hello["bootstrap"]).unwrap(),
    )
    .unwrap();

    let exec = FakeExec::default();
    let options = Options {
        bootstrap: bootstrap.clone(),
        state_dir: state.path().to_path_buf(),
        root: root.path().to_path_buf(),
        allow_http: true,
        settle: Duration::ZERO,
        wait_seconds: 0,
        tls_ca_file: None,
    };
    let mut agent = Agent::new(options, &exec).unwrap();
    let outcome = agent.poll_once().unwrap();
    assert_eq!(outcome, PollOutcome::Applied(Duration::ZERO));
    assert!(agent.is_enrolled());
    let spent: Value = serde_json::from_slice(&std::fs::read(&bootstrap).unwrap()).unwrap();
    assert_eq!(spent["enrollment_token"], Value::Null);

    // The Python CA certified the Rust CSR, the Rust agent verified the Python signature,
    // and the document carries the service-composed user.
    let user_id = service.hello["user_id"].as_str().unwrap().to_string();
    let config: Value =
        serde_json::from_slice(&std::fs::read(root.path().join("etc/netagent/core.json")).unwrap())
            .unwrap();
    assert_eq!(
        config["inbounds"][0]["settings"]["clients"][0]["email"],
        user_id
    );
    let installed = root.path().join("usr/local/lib/netagent/netcore");
    assert_eq!(std::fs::read(installed).unwrap(), XRAY);
    let node = service.ask("node");
    assert_eq!(node["agent_version"], meridian_agent::VERSION);
    assert_eq!(node["applied"]["revision"], 1, "{node}");

    // A new user reaches the running Xray through its API, without a restart.
    let bob = service.ask("user bob");
    exec.clear();
    assert_eq!(
        agent.poll_once().unwrap(),
        PollOutcome::Applied(Duration::ZERO)
    );
    assert_eq!(exec.count("systemctl restart netcore.service"), 0);
    let added = exec.added.lock().unwrap().clone();
    assert_eq!(
        added[0]["inbounds"][0]["settings"]["clients"][0]["email"],
        bob["user_id"]
    );
    assert_eq!(service.ask("node")["applied"]["revision"], 2);

    *exec.stats_output.lock().unwrap() = json!({"stat": [
        {"name": format!("user>>>{user_id}>>>traffic>>>uplink"), "value": "1200"},
        {"name": format!("user>>>{user_id}>>>traffic>>>downlink"), "value": "34000"},
    ]})
    .to_string();
    assert!(agent.send_stats().unwrap());
    // A resend of the same totals under a new seq adds nothing.
    assert!(agent.send_stats().unwrap());

    let traffic = service.ask("traffic");
    let alice = &traffic["users"][0];
    assert_eq!(alice["username"], "alice");
    assert_eq!(alice["uplink_bytes"], 1200);
    assert_eq!(alice["downlink_bytes"], 34000);
    assert!(alice["last_seen_at"].is_string());

    // The Rust verifier accepts Python-signed commands, and the service stores their typed results.
    let restart = service.ask(r#"command {"kind":"restart_unit","resource_id":"unit:netcore"}"#);
    exec.clear();
    agent.poll_once().unwrap();
    assert_eq!(exec.count("systemctl restart netcore.service"), 1);
    let id = restart["command"]["command_id"].as_str().unwrap();
    assert_eq!(
        service.ask(&format!("command-result {id}"))["status"],
        "succeeded"
    );

    let person = service.ask("user person-a");
    agent.poll_once().unwrap();
    let person_id = person["user_id"].as_str().unwrap();
    exec.live_sessions.lock().unwrap().insert(
        "vless-reality".into(),
        [person_id.into(), user_id.clone()].into(),
    );
    let reissued = service.ask("reissue-cut-off person-a");
    assert_eq!(reissued["commands"][0]["status"], "waiting");
    exec.clear();
    agent.poll_once().unwrap();
    assert!(
        exec.live_sessions
            .lock()
            .unwrap()
            .contains_key("vless-reality")
    );
    assert_eq!(exec.count("systemctl restart netcore.service"), 0);
    agent.poll_once().unwrap();
    assert!(
        !exec
            .live_sessions
            .lock()
            .unwrap()
            .contains_key("vless-reality")
    );
    let id = reissued["commands"][0]["command"]["command_id"]
        .as_str()
        .unwrap();
    let finished = service.ask(&format!("command-result {id}"));
    assert_eq!(finished["status"], "succeeded");
    assert_eq!(finished["result"]["effect"], "core_restart");
    assert_eq!(exec.count("systemctl restart netcore.service"), 1);

    let removed = service.ask("remove-cut-off person-a");
    agent.poll_once().unwrap(); // the revision without the old credentials must apply first
    *exec.api_down.lock().unwrap() = true;
    exec.clear();
    agent.poll_once().unwrap();
    let id = removed["commands"][0]["command"]["command_id"]
        .as_str()
        .unwrap();
    let finished = service.ask(&format!("command-result {id}"));
    assert_eq!(finished["status"], "succeeded");
    assert_eq!(finished["result"]["effect"], "core_restart");
    assert_eq!(exec.count("systemctl restart netcore.service"), 1);
}

#[test]
fn python_and_rust_web_proxy_toml_match_byte_for_byte() {
    let repo = Path::new(env!("CARGO_MANIFEST_DIR")).parent().unwrap();
    let python = std::env::var_os("MERIDIAN_TEST_PYTHON");
    let mut command = Command::new(python.as_deref().unwrap_or(std::ffi::OsStr::new("uv")));
    if python.is_none() {
        command.args(["run", "--quiet", "python"]);
    }
    let script = r#"
import json, sys
sys.path.insert(0, "src")
from meridian.control.models import UserRecord
from meridian.control.web_proxy_config import render_telemt_toml, web_proxy_resources
from meridian.core.telegram_web_proxy import TelegramWebProxySpec

cases = [
    (
        TelegramWebProxySpec(
            exit_ref="main", hostname="tg.example.com", base_path="secretpath99",
            public_addr="198.51.100.10:443", listen_port=19123, decoy_port=19512,
            api_port=20123, carrier="https", padding_mode="dd",
        ),
        [],
    ),
    (
        TelegramWebProxySpec(
            exit_ref="main", hostname="tg.example.com", base_path="secretpath99",
            public_addr="198.51.100.10:443", listen_port=19123, decoy_port=19512,
            api_port=None, carrier="https", padding_mode="dd",
        ),
        [],
    ),
    (
        TelegramWebProxySpec(
            exit_ref="main", hostname="tg.example.com", base_path="AbC/def_99",
            public_addr="198.51.100.10:443", listen_port=19123, decoy_port=19512,
            api_port=20123, carrier="https", padding_mode="dd",
        ),
        [
            UserRecord(username="bob", user_id="u-bob", uuid="22222222-2222-4222-8222-222222222222", sub_token="tok2", status="active", created_at="2026-01-01T00:00:00Z"),
            UserRecord(username="alice", user_id="u-alice", uuid="11111111-1111-4111-8111-111111111111", sub_token="tok1", status="active", created_at="2026-01-01T00:00:00Z"),
        ],
    ),
    (
        TelegramWebProxySpec(
            exit_ref="main", hostname="tg2.example.com", base_path="slug1234",
            public_addr="198.51.100.20:443", listen_port=19200, decoy_port=19600,
            api_port=None, carrier="websocket", padding_mode="plain",
        ),
        [
            UserRecord(username="carol", user_id="u-carol", uuid="33333333-3333-4333-8333-333333333333", sub_token="tok3", status="active", created_at="2026-01-01T00:00:00Z"),
        ],
    ),
]
out = []
for spec, users in cases:
    resources = web_proxy_resources(spec, users, typed=True)
    out.append({
        "config": resources[0],
        "users": resources[1],
        "toml": render_telemt_toml(spec, users),
    })
print(json.dumps(out))
"#;
    let Ok(output) = command.args(["-c", script]).current_dir(repo).output() else {
        eprintln!("skipping Python/Rust TOML parity check: cannot run uv");
        return;
    };
    assert!(
        output.status.success(),
        "python parity helper failed: {}",
        String::from_utf8_lossy(&output.stderr)
    );
    let cases: Vec<Value> = serde_json::from_slice(&output.stdout).unwrap();
    assert_eq!(cases.len(), 4);
    for (idx, case) in cases.iter().enumerate() {
        let cfg_res = meridian_agent::model::Resource::parse(&case["config"]).unwrap();
        let users_res = meridian_agent::model::Resource::parse(&case["users"]).unwrap();
        let meridian_agent::model::Spec::WebProxyConfig(cfg) = cfg_res.spec else {
            panic!(
                "case {idx}: expected WebProxyConfig, got {:?}",
                cfg_res.spec
            );
        };
        let meridian_agent::model::Spec::WebProxyUsers(users) = users_res.spec else {
            panic!(
                "case {idx}: expected WebProxyUsers, got {:?}",
                users_res.spec
            );
        };
        let rust_toml = meridian_agent::web_proxy::render_toml(&cfg, &users.users);
        let py_toml = case["toml"].as_str().unwrap();
        assert_eq!(
            rust_toml, py_toml,
            "TOML mismatch between Rust and Python in case {idx}"
        );
    }
}
