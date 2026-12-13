//! A held, signed deadline protects this host without another response from the service.
use super::*;
use meridian_agent::timeutil::now_unix;

fn guarded_users(deadline: u64) -> Vec<Value> {
    let mut res = supported();
    res[1] = xray_config(&["pin:xray"], None);
    res[1]["config"]["api"] =
        json!({"services":["HandlerService","StatsService","RoutingService"]});
    res[1]["config"]["outbounds"] =
        json!([{"tag":"direct","protocol":"freedom"},{"tag":"deny","protocol":"blackhole"}]);
    res[1]["config"]["routing"] = json!({"rules":[]});
    let other = "4f0c8a52-6c1d-4e8b-9a7f-2b5d4c3e1f00";
    res[2] = vless_users(&[("u-a", UUID_A, ""), ("u-b", other, "")]);
    let mut hy = hy2_users(&[("u-a", UUID_A), ("u-b", other)]);
    res[2]["users"][0]["expires_unix"] = json!(deadline);
    hy["users"][0]["expires_unix"] = json!(deadline);
    res.insert(3, hy);
    res
}

fn accounts(node: &Node) -> Vec<usize> {
    let file: Value = serde_json::from_slice(
        &std::fs::read(node.root.path().join("etc/netagent/core.json")).unwrap(),
    )
    .unwrap();
    file["inbounds"]
        .as_array()
        .unwrap()
        .iter()
        .filter_map(|i| i.pointer("/settings/clients")?.as_array().map(Vec::len))
        .collect()
}

#[test]
fn offline_restart_expiry_and_renewal_change_only_new_connections() {
    let pki = TestPki::new();
    let service = service(&pki);
    // Retain a correct service clock even when the restarted node cannot say hello.
    service.state.lock().unwrap().clock_offset = 90;
    let due = now_unix() + 93;
    let before = guarded_users(due);
    service.push(document(1, 1, &before, &pki));
    let node = Node::new(&service.url(), &pki);
    let exec = FakeExec::default();
    let mut agent = Agent::new(node.options(), &exec).unwrap();
    agent.poll_once().unwrap();
    assert_eq!(accounts(&node), [2, 2]);
    drop(agent);
    let requests = service.endpoints();
    std::thread::sleep(Duration::from_secs(3));
    exec.clear();
    let mut restarted = Agent::new(node.options(), &exec).unwrap();
    // Even if the live API fails during expiry, no other stream may be cut off.
    *exec.api_down.lock().unwrap() = true;
    restarted.apply_held().unwrap();
    assert!(
        restarted
            .observations()
            .iter()
            .any(|o| o.status == "failed")
    );
    assert!(!exec.calls().iter().any(|s| s.contains("systemctl restart")));
    exec.clear();
    *exec.api_down.lock().unwrap() = false;
    restarted.apply_held().unwrap(); // no session and not even a hello
    assert_eq!(requests, service.endpoints());
    assert_eq!(accounts(&node), [1, 1]);
    let calls = exec.calls();
    assert!(
        calls.iter().any(|s| s.contains(" api adrules ")),
        "{calls:?}"
    );
    assert_eq!(calls.iter().filter(|s| s.contains(" api rmu ")).count(), 2);
    assert!(
        !calls
            .iter()
            .any(|s| s.contains("systemctl restart") || s.contains(" api rmi "))
    );
    assert_eq!(restarted.state.held_ref(), restarted.state.applied);
    restarted.apply_held().unwrap();
    assert_eq!(accounts(&node), [1, 1]);
    let mut renewal = guarded_users(due + 3600);
    // This document adds the renewed person AND carries another expired identity.
    // Absent removals cannot stand in for a successful addition in a mixed apply.
    let other_key = "5f0c8a52-6c1d-4e8b-9a7f-2b5d4c3e1f00";
    renewal[2]["users"]
        .as_array_mut()
        .unwrap()
        .push(json!({"user_id":"u-c","uuid":other_key,"flow":"","expires_unix":due}));
    renewal[3]["users"]
        .as_array_mut()
        .unwrap()
        .push(json!({"user_id":"u-c","auth":other_key,"expires_unix":due}));
    *exec.api_down.lock().unwrap() = true;
    service.push(document(1, 2, &renewal, &pki));
    restarted.poll_once().unwrap();
    assert_ne!(restarted.state.held_ref(), restarted.state.applied);
    assert_eq!(accounts(&node), [1, 1]);
    *exec.api_down.lock().unwrap() = false;
    restarted.apply_held().unwrap();
    assert_eq!(restarted.state.held_ref(), restarted.state.applied);
    assert_eq!(accounts(&node), [2, 2]);
}

#[test]
fn offline_web_proxy_expiry_reloads_retries_handles_zero_users_and_renews() {
    let pki = TestPki::new();
    let service = service(&pki);
    {
        let mut st = service.state.lock().unwrap();
        st.clock_offset = 90;
        st.capabilities
            .extend(["web_proxy_config", "web_proxy_users", "offline_user_expiry"]);
    }
    let token = "e".repeat(64);
    let expected_auth = format!("Bearer {token}");
    let api = MockServer::start(Box::new(move |req| {
        if req.authorization.as_deref() != Some(expected_auth.as_str()) {
            return (401, serde_json::to_vec(&json!({"ok": false})).unwrap());
        }
        if req.path == "/v1/health" {
            return (
                200,
                serde_json::to_vec(
                    &json!({"ok": true, "data": {"status": "ok", "read_only": true}}),
                )
                .unwrap(),
            );
        }
        (
            200,
            serde_json::to_vec(&json!({
                "ok": true,
                "data": {
                    "desired_status": "valid",
                    "comparison": {"status": "published_match"},
                    "watcher": {"phase": "published"},
                    "watcher_matches_desired": true
                }
            }))
            .unwrap(),
        )
    }));
    let api_addr = api.url.strip_prefix("http://").unwrap().to_string();

    let sec_a = "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa";
    let sec_b = "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb";
    let due_a = now_unix() + 92;
    let due_b = now_unix() + 95;
    let make_doc = |users: &[(&str, &str, Option<u64>)]| {
        vec![
            web_proxy_config("dd", Some(&api_addr), Some(&token)),
            web_proxy_users(users),
            web_proxy_unit(),
        ]
    };

    service.push(document(
        1,
        1,
        &make_doc(&[("u-a", sec_a, Some(due_a)), ("u-b", sec_b, Some(due_b))]),
        &pki,
    ));
    let node = Node::new(&service.url(), &pki);
    let exec = FakeExec::default();
    let mut agent = Agent::new(node.options(), &exec).unwrap();
    agent.poll_once().unwrap();
    let read_toml =
        || std::fs::read_to_string(node.root.path().join("etc/netagent/netweb.toml")).unwrap();
    assert!(read_toml().contains(sec_a) && read_toml().contains(sec_b));
    assert_eq!(agent.state.held_ref(), agent.state.applied);
    drop(agent);

    let requests_before_offline = service.endpoints();
    std::thread::sleep(Duration::from_secs(3));
    exec.clear();

    // Restart agent offline; simulate reload failure -> offline_expiry_pending without restart!
    let mut restarted = Agent::new(node.options(), &exec).unwrap();
    *exec.reload_down.lock().unwrap() = true;
    restarted.apply_held().unwrap();
    assert!(restarted.observations().iter().any(|o| {
        o.error
            .as_ref()
            .is_some_and(|e| e.code == "offline_expiry_pending")
    }));
    assert_eq!(exec.count("systemctl restart netweb.service"), 0);

    // Reload recovers -> removes expired u-a via hot reload only, keeps u-b, applied == held.
    exec.clear();
    *exec.reload_down.lock().unwrap() = false;
    restarted.apply_held().unwrap();
    assert_eq!(requests_before_offline, service.endpoints());
    assert_eq!(exec.count("systemctl reload netweb.service"), 1);
    assert_eq!(exec.count("systemctl restart netweb.service"), 0);
    let toml = read_toml();
    assert!(!toml.contains(sec_a) && toml.contains(sec_b));
    assert_eq!(restarted.state.held_ref(), restarted.state.applied);

    // Wait for u-b to expire (1 -> 0 users) -> hot reload only, _idle sentinel + web.enabled = false.
    std::thread::sleep(Duration::from_secs(3));
    exec.clear();
    restarted.apply_held().unwrap();
    assert_eq!(requests_before_offline, service.endpoints());
    assert_eq!(exec.count("systemctl reload netweb.service"), 1);
    assert_eq!(exec.count("systemctl restart netweb.service"), 0);
    let toml = read_toml();
    assert!(!toml.contains(sec_a) && !toml.contains(sec_b));
    assert!(toml.contains("_idle = \"00000000000000000000000000000000\""));
    assert!(toml.contains("[access.user_enabled]\n_idle = false"));
    assert!(toml.contains("[web]\nenabled = false"));
    assert_eq!(restarted.state.held_ref(), restarted.state.applied);

    // Reconnect and receive a renewed signed document -> restores u-a via hot reload, no restart.
    exec.clear();
    service.push(document(
        1,
        2,
        &make_doc(&[("u-a", sec_a, Some(due_b + 3600))]),
        &pki,
    ));
    restarted.poll_once().unwrap();
    assert_eq!(exec.count("systemctl reload netweb.service"), 1);
    assert_eq!(exec.count("systemctl restart netweb.service"), 0);
    let toml = read_toml();
    assert!(toml.contains(sec_a) && toml.contains("[web]\nenabled = true"));
    assert!(!toml.contains("_idle"));
    assert_eq!(restarted.state.held_ref(), restarted.state.applied);
}
