/* Meridian console: server runtime, revisions, and API tokens.
 * Topology changes stay in the CLI on the deployer's computer: SSH keys never live on
 * the control server, so this console shows servers and history but cannot change them. */
(function () {
  "use strict";
  var M = (window.M = window.M || {});
  var h = M.h;

  M.cliHint = function () {
    return h("p", { class: "cli-hint muted small" }, M.icon("terminal"),
      h("span", { text: M.t("cli.title") }),
      M.command("meridian setup"),
      M.docsLink("how-blocking-works", "docs.how_blocking_works"));
  };

  function country(code) {
    if (!code) return "";
    try {
      return new Intl.DisplayNames([M.i18n.locale()], { type: "region" }).of(code.toUpperCase()) || code;
    } catch (e) { return code.toUpperCase(); }
  }

  function loading(view) { M.mount(view, h("div", { class: "empty" }, h("span", { class: "spinner" }))); }
  function failed(view, e) { M.mount(view, h("div", { class: "notice notice-err", text: M.errorText(e) })); }

  // -- servers --------------------------------------------------------------------------------

  M.renderServers = function (view, selectedServer, selectedSection) {
    var disclosureState = new Map(), firstDraw = true;
    var pendingBillingFocus = null;
    function billingChanged(ref) {
      pendingBillingFocus = ref;
      if (view.meridianLiveStop) view.meridianLiveStop.refresh(false);
    }
    var status = h("div", { class: "live-status" });
    var cards = h("div", { class: "live-data" }, h("div", { class: "empty" }, h("span", { class: "spinner" })));
    M.mount(view, [
        h("div", { class: "page-head" }, h("div", {}, M.titled("h1", M.t("nav.servers"), M.t("tip.servers")),
          h("p", { class: "muted", text: M.t("servers.lede") }))),
        status, cards, M.cliHint(), M.fleetHistory(),
    ]);
    return M.liveView(view, {
      status: status, interval: 10000,
      load: function (passive) { return M.api("GET", "ui/api/fleet", undefined, { passive: passive }); },
      draw: function (fleet) {
        var active = document.activeElement;
        var focusedCard = active && active.closest("[data-server]");
        var summary = active && active.tagName === "SUMMARY" && active.parentElement;
        var reading = active && active.getAttribute("data-reading"), restart = active && active.hasAttribute("data-node-restart");
        var tip = active && active.closest(".tip-button"), tipOpen = tip && tip.getAttribute("aria-expanded") === "true";
        var focusRef = active && (active.dataset.billingEdit || (active === document.body && pendingBillingFocus));
        pendingBillingFocus = null;
        M.state.fleet = fleet;
        if (M.updateFleetTitle) M.updateFleetTitle();
        cards.querySelectorAll("[data-server]").forEach(function (card) {
          var states = {};
          card.querySelectorAll("[data-mode-section], .capacity-history, .secondary-actions").forEach(function (detail) {
            states[detail.dataset.modeSection || (detail.classList.contains("capacity-history") ? "history" : "actions")] = detail.open;
          });
          disclosureState.set(card.dataset.server, states);
        });
        var servers = fleet.servers || [];
        var usage = fleet.server_usage || [];
        var attention = fleet.server_attention || [];
        function reasons(item) {
          var finding = attention.find(function (row) { return row.server_ref === item.server_ref; });
          return finding ? finding.reasons : [];
        }
        var all = servers.map(function (server) {
          var item = usage.find(function (row) { return row.node_id === server.node_id; });
          return serverCard(server, item, item ? reasons(item) : [], billingChanged);
        });
        usage.filter(function (item) {
          return !item.node_id || !servers.some(function (server) { return server.node_id === item.node_id; });
        }).forEach(function (item) { all.push(billingCard(item, reasons(item), billingChanged)); });
        all.forEach(function (card) {
          var states = disclosureState.get(card.dataset.server);
          if (states) card.querySelectorAll("[data-mode-section], .capacity-history, .secondary-actions").forEach(function (detail) {
            var key = detail.dataset.modeSection || (detail.classList.contains("capacity-history") ? "history" : "actions");
            if (M.has(states, key)) detail.open = states[key];
          });
          if (selectedServer === card.dataset.server) {
            card.classList.add("server-focused");
            card.tabIndex = -1;
            if (firstDraw) {
              var detail = selectedSection === "allowance" ? card.querySelector('[data-mode-section="allowance"]') : null;
              if (detail) detail.open = true;
              var target = detail || card, focus = detail ? detail.querySelector("summary") : card;
              requestAnimationFrame(function () {
                if (!target.isConnected) return;
                focus.focus({ preventScroll: true }); target.scrollIntoView({ block: "start" });
              });
            }
          }
        });
        M.mount(cards, all.length ? h("div", { class: "cards" }, all)
          : h("div", { class: "empty" }, h("p", { text: M.t("servers.empty") })));
        if (focusRef) {
          var trigger = Array.from(cards.querySelectorAll("[data-billing-edit]")).find(function (b) {
            return b.dataset.billingEdit === focusRef;
          });
          if (trigger) trigger.focus({ preventScroll: true });
        }
        if (focusedCard && (active === focusedCard || summary || tip || reading || restart)) {
          var replacement = all.find(function (card) { return card.dataset.server === focusedCard.dataset.server; });
          if (replacement && summary) {
            var detail = Array.from(replacement.querySelectorAll("details")).find(function (item) {
              return summary.dataset.modeSection ? item.dataset.modeSection === summary.dataset.modeSection
                : item.className === summary.className;
            });
            replacement = detail && detail.querySelector("summary");
          } else if (replacement && tip) {
            replacement = Array.from(replacement.querySelectorAll(".tip-button")).find(function (button) {
              return button.getAttribute("aria-label") === tip.getAttribute("aria-label");
            });
            if (replacement && tipOpen) replacement.click();
          }
          if (replacement && reading) {
            replacement = Array.from(replacement.querySelectorAll("[data-reading]")).find(function (bar) {
              return bar.dataset.reading === reading;
            }) || replacement.querySelector(".capacity-history summary");
          } else if (replacement && restart) replacement = replacement.querySelector("[data-node-restart]");
          if (replacement) replacement.focus({ preventScroll: true });
        }
        firstDraw = false;
      },
      empty: function () { M.clear(cards); },
    });
  };

  function term(label, tip) { return h("dt", { class: "has-tip" }, h("span", { text: label }), M.tip(label, tip)); }

  function placeHostFacts(card) {
    var host = card.querySelector("[data-server-host-facts]");
    if (!host) return;
    var facts = card.querySelector("[data-server-facts]"), more = card.querySelector(".secondary-actions");
    if (M.mode() === "detailed") card.insertBefore(host, facts.nextSibling);
    else more.insertBefore(host, more.querySelector(".row-actions"));
  }

  M.applyServerMode = function (root) {
    root.querySelectorAll(".server").forEach(placeHostFacts);
  };

  function serverCard(server, usage, attention, billingChanged) {
    var sync = !server.runtime_available ? M.pill("muted", M.t("servers.convergence_unavailable"))
      : server.failed && server.failed.length ? M.pill("err", M.t("servers.failed_badge")) : server.in_sync
      ? M.pill("ok", M.t("servers.in_sync"))
      : server.applied_revision ? M.pill("warn", M.t("servers.applying")) : M.pill("muted", M.t("servers.waiting"));
    var runtime = server.runtime_available ? server.runtime : null;
    var health = runtime && runtime.health;
    var checks = health ? health.checks || [] : [];
    var faults = checks.filter(function (check) { return check.status !== "pass"; });
    var healthStatus = health ? health.status : "unavailable";
    if (healthStatus === "healthy" && faults.length) healthStatus = "degraded";
    var coreUptime = checks.find(function (check) { return check.name === "xray.uptime"; });
    var up = coreUptime && /^up (\d+)\s*s$/.exec(coreUptime.message);
    var hostFacts = h("dl", { class: "facts", "data-server-host-facts": "" },
      h("dt", { text: M.t("servers.version") }), h("dd", { class: "mono", dir: "ltr", text: server.agent_version || "—" }),
      health && (!server.capacity || server.capacity.status === "not_reported") ? [
        h("dt", { text: M.t("servers.memory") }), h("dd", { text: M.bytes(health.memory_available_bytes) }),
        h("dt", { text: M.t("servers.load") }), h("dd", { dir: "ltr", text: M.count(health.load1_milli / 1000) }),
      ] : null,
      health ? [
        h("dt", { text: M.t("servers.disk") }), h("dd", { text: M.bytes(health.disk_free_bytes) }),
        h("dt", { text: M.t("servers.uptime") }), h("dd", { text: M.uptime(health.uptime_seconds) }),
        coreUptime ? [h("dt", { text: M.t("servers.core_uptime") }),
          h("dd", { text: up ? M.uptime(Number(up[1])) : coreUptime.message })] : null,
        h("dt", { text: M.t("servers.core_version") }),
        h("dd", { class: "mono", dir: "ltr", text: "Xray " + (runtime.versions.xray || "—") }),
      ] : null);
    var card = h("section", { class: "card server", "data-server": server.node_id },
      h("div", { class: "card-head" },
        h("div", { class: "server-name" },
          h("span", { class: "dot " + (server.live ? "dot-ok" : "dot-err"), "aria-hidden": "true" }),
          h("h2", { class: "mono", text: server.name || server.node_id })),
        h("span", { class: "title-row" }, M.pill("muted", M.t("role." + server.role)), M.tip(M.t("role." + server.role), M.t("tip.server_role")))),
      h("div", { class: "server-badges" },
        M.pill(server.live ? "ok" : "muted", M.t(server.live ? "servers.online" : "servers.offline")),
        M.pill({ healthy: "ok", degraded: "warn", unhealthy: "err", unavailable: "muted" }[healthStatus],
          M.t("servers.health_" + healthStatus)), sync),
      !runtime ? h("p", { class: "notice notice-warn small", text: M.t("servers.health_unavailable") }) : null,
      faults.length ? h("ul", { class: "notice notice-warn health-checks" }, faults.map(function (check) {
        return h("li", {}, h("strong", { text: check.name === "stats" ? M.t("servers.stats_stalled") + " (stats)" : check.name }),
          " · ", h("span", { text: check.message }));
      })) : null,
      runtime && server.failed && server.failed.length ? h("div", { class: "notice notice-err" },
        h("p", { class: "strong", text: M.t("servers.failed") }),
        h("ul", {}, (server.errors && server.errors.length ? server.errors : server.failed).map(function (line) {
          return h("li", { class: "mono small", text: line });
        })))
        : null,
      h("dl", { class: "facts", "data-server-facts": "" },
        server.region ? [h("dt", { text: M.t("servers.country") }), h("dd", { text: country(server.region) })] : null,
        h("dt", { text: M.t("servers.agent") }),
        h("dd", {}, M.t(server.live ? "servers.online" : "servers.offline"), " · ",
          M.t("servers.seen", { when: M.ago(server.last_seen_at) })),
        term(M.t("servers.revision"), M.t("tip.server_revision")),
        h("dd", {}, M.t("servers.revisions", {
          applied: M.count(server.applied_revision), current: M.count(server.revision) })),
        term(M.t("servers.traffic"), M.t("tip.server_traffic")), h("dd", { text: M.bytes(server.traffic_bytes) }),
        server.web_proxy ? [
          h("dt", { text: M.t("servers.telegram_proxy") }),
          h("dd", { class: "stack-sm", "data-server-web-proxy": "" },
            h("span", { class: "mono", dir: "ltr" },
              server.web_proxy.hostname + " (" + server.web_proxy.carrier + ")",
              M.isReflectorHost(server.web_proxy.hostname)
                ? [" ", M.pill("warn", M.t("settings.telegram_proxy_quick_badge"))]
                : null),
            M.isReflectorHost(server.web_proxy.hostname)
              ? h("span", { class: "muted small" }, M.t("servers.telegram_proxy_quick_note"), " ",
                M.docsLink("telegram-proxy", "docs.telegram_proxy"))
              : null),
        ] : null),
      M.detailedSection(M.t("capacity.title"), M.serverCapacity(server.capacity), "capacity"),
      usage ? M.detailedSection(M.t("server_allowance.title"), allowanceDetails(usage, attention, billingChanged), "allowance")
        : h("p", { class: "muted small", text: M.t("server_allowance.approximate") }),
      h("details", { class: "secondary-actions" }, h("summary", { text: M.t("action.more") }),
        hostFacts,
        h("div", { class: "row-actions" }, h("button", { class: "btn btn-ghost btn-sm", type: "button",
          "data-node-restart": "", onclick: function () { M.restartNode(server.node_id); } }, M.t("commands.restart")))));
    placeHostFacts(card);
    return card;
  }

  function billingDate(value) { return "\u2066" + String(value || "").slice(0, 10) + "\u2069"; }

  function billingCard(usage, attention, billingChanged) {
    return h("section", { class: "card server", "data-server": usage.server_ref },
      h("div", { class: "card-head" }, h("h2", { class: "mono", text: usage.server_ref })),
      M.detailedSection(M.t("server_allowance.title"), allowanceDetails(usage, attention, billingChanged), "allowance"));
  }

  function allowanceDetails(usage, attention, billingChanged) {
    var metadata = usage.metadata || {};
    var measured = usage.measurement === "accepted_user_traffic";
    var repeats = { month: "server_allowance.month", year: "server_allowance.year", none: "server_allowance.one_off" };
    var labels = {
      allowance_near: "server_allowance.allowance_near", allowance_exceeded: "server_allowance.allowance_exceeded",
      payment_due: "server_allowance.payment_due", payment_overdue: "server_allowance.payment_overdue",
    };
    return h("div", { class: "stack" },
      h("p", { class: "muted small", text: M.t("tip.allowance") }),
      h("dl", { class: "facts" },
        metadata.provider ? [h("dt", { text: M.t("server_allowance.provider") }),
          h("dd", { text: metadata.provider })] : null,
        h("dt", { text: M.t("server_allowance.allowance") }),
        h("dd", { text: metadata.allowance_bytes != null ? M.bytes(metadata.allowance_bytes) : M.t("server_allowance.not_set") }),
        metadata.allowance_bytes != null ? [h("dt", { text: M.t("server_allowance.reset_day") }),
          h("dd", { text: "\u2068" + M.count(metadata.reset_day) + "\u2069" })] : null,
        measured && usage.used_bytes != null ? [h("dt", { text: M.t("server_allowance.used") }),
          h("dd", { text: metadata.allowance_bytes != null ? M.t("people.used_of", {
            used: M.bytes(usage.used_bytes), limit: M.bytes(metadata.allowance_bytes) }) : M.bytes(usage.used_bytes) }),
          h("dt", { text: M.t("server_allowance.period") }),
          h("dd", {}, h("bdi", { dir: "ltr", text: billingDate(usage.period_start) + " → " + billingDate(usage.period_end) }))] : null,
        metadata.pay_on ? [h("dt", { text: M.t("server_allowance.payment_anchor") }),
          h("dd", { text: billingDate(metadata.pay_on) }),
          h("dt", { text: M.t("server_allowance.repeat") }),
          h("dd", { text: M.t(repeats[metadata.pay_every || "none"]) })] : null,
        usage.next_payment_on ? [h("dt", { text: M.t("server_allowance.next_payment") }),
          h("dd", { text: billingDate(usage.next_payment_on) })] : null),
      h("p", { class: "muted small", text: M.t(measured ? "server_allowance.approximate" : "server_allowance.not_measured") }),
      metadata.allowance_bytes != null ? h("p", { class: "muted small", text: M.t("server_allowance.short_month") }) : null,
      usage.counting_since && usage.counting_since !== usage.period_start ? h("p", { class: "notice notice-warn small",
        text: M.t("server_allowance.since", { date: billingDate(usage.counting_since) }) }) : null,
      (attention || []).map(function (reason) {
        return M.has(labels, reason) ? h("p", { class: "notice " +
          (reason === "allowance_exceeded" || reason === "payment_overdue" ? "notice-err" : "notice-warn"),
          text: M.t(labels[reason]) }) : null;
      }),
      h("div", { class: "row-actions" }, h("button", { type: "button", class: "btn btn-ghost btn-sm", "data-billing-edit": usage.server_ref,
        onclick: function () {
          M.editPresentation(usage.server_ref).then(function (result) {
            if (result && typeof result === "object") billingChanged(usage.server_ref);
          });
        } }, M.t("presentation.billing_edit"))));
  }

  // -- revisions --------------------------------------------------------------------------------

  M.renderRevisions = function (view, number) {
    if (number) return renderRevision(view, Number(number));
    var list = h("div", {}, h("span", { class: "spinner" }));
    M.mount(view, [h("div", { class: "page-head" }, h("div", {}, M.titled("h1", M.t("nav.revisions"), M.t("tip.revisions")),
      h("p", { class: "muted small", text: M.t("revisions.lede") }))), list]);
    M.api("GET", "api/revisions").then(function (data) {
      if (!view.isConnected) return;
      var revisions = data.revisions || [];
      M.mount(list, revisions.length ? h("ul", { class: "list record-list" }, revisions.map(function (revision) {
        var name = "#" + M.count(revision.number), href = "#/revisions/" + revision.number;
        return h("li", { class: "row record-row", "data-record": String(revision.number) },
          h("a", { class: "record-main", href: href },
            h("div", { class: "row-title" }, h("bdi", { class: "record-name name mono", dir: "ltr", text: name }), revisionPill(revision.status)),
            h("div", { class: "record-facts row-sub" },
              h("span", { text: M.t("revisions.by", { name: "\u2068" + revision.author.name + "\u2069" }) }),
              h("bdi", { text: M.date(revision.created_at, true) }),
              revision.detail ? h("span", { text: revision.detail }) : null)),
          M.rowMenu(name, h("a", { class: "btn btn-ghost", href: href, "data-record-action": "changes", text: M.t("revisions.view_changes") })));
      })) : M.emptyState(M.t("revisions.empty"), M.t("revisions.empty_hint")));
    }, function (e) { failed(list, e); });
  };

  function revisionPill(status) {
    var kinds = { applied: "success", approved: "neutral", proposed: "neutral", failed: "danger" };
    return M.statusChip(kinds[status] || "neutral", M.t("revision." + status));
  }

  function renderRevision(view, number) {
    loading(view);
    Promise.all([M.api("GET", "api/revisions/" + number), M.api("GET", "api/revisions")]).then(function (results) {
      var revision = results[0];
      var others = (results[1].revisions || []).filter(function (r) { return r.number !== number; });
      var compare = h("select", { "aria-label": M.t("revisions.compare") },
        others.map(function (r) {
          return h("option", { value: String(r.number), selected: r.number === number - 1,
            text: "#" + r.number + " · " + M.t("revision." + r.status) });
        }));
      var diffBox = h("div", { class: "diff" });
      var latest = M.latestOnly();
      function showDiff() {
        if (!compare.value) { M.mount(diffBox, h("p", { class: "muted", text: M.t("revisions.first") })); return; }
        var chosen = Number(compare.value);
        latest(M.api("GET", "api/revisions/" + chosen)).then(function (other) {
          var older = chosen < number;
          renderDiff(diffBox, older ? other.intent : revision.intent, older ? revision.intent : other.intent,
            older ? chosen : number, older ? number : chosen);
        }, function (e) { failed(diffBox, e); });
      }
      compare.addEventListener("change", showDiff);
      M.mount(view, [
        h("a", { class: "back", href: "#/revisions" }, M.icon("back"), M.t("nav.revisions")),
        h("div", { class: "page-head" }, h("h1", { class: "mono", text: "#" + revision.number }),
          revisionPill(revision.status)),
        h("section", { class: "card" }, h("dl", { class: "facts" },
          h("dt", { text: M.t("revisions.proposed") }),
          h("dd", { text: M.t("revisions.by_at", { name: revision.author.name, when: M.date(revision.created_at, true) }) }),
          revision.approved_by ? [h("dt", { text: M.t("revisions.approved") }),
            h("dd", { text: M.t("revisions.by_at", { name: revision.approved_by.name,
              when: M.date(revision.approved_at, true) }) })] : null,
          revision.finished_at ? [h("dt", { text: M.t("revisions.finished") }),
            h("dd", { text: M.date(revision.finished_at, true) })] : null,
          revision.detail ? [h("dt", { text: M.t("revisions.detail") }), h("dd", { text: revision.detail })] : null,
          h("dt", { text: M.t("revisions.plan_hash") }), h("dd", { class: "mono small hash", text: revision.plan_hash }))),
        h("section", { class: "card" },
          h("div", { class: "card-head" }, h("h2", { text: M.t("revisions.changes") }),
            others.length ? M.field(M.t("revisions.compare"), compare) : null),
          diffBox),
      ]);
      showDiff();
    }, function (e) { failed(view, e); });
  }

  /* Flatten an intent to path -> JSON text, so two snapshots compare leaf by leaf. */
  function flatten(value, prefix, out) {
    if (value !== null && typeof value === "object") {
      var keys = Object.keys(value);
      if (!keys.length) out[prefix || "·"] = Array.isArray(value) ? "[]" : "{}";
      keys.forEach(function (key) {
        // A key that is not a plain name is quoted, so {"a.b": 1} and {"a": {"b": 1}} never share a path.
        var next = Array.isArray(value) ? prefix + "[" + key + "]"
          : /^[A-Za-z_][A-Za-z0-9_-]*$/.test(key) ? (prefix ? prefix + "." : "") + key
          : prefix + "[" + JSON.stringify(key) + "]";
        flatten(value[key], next, out);
      });
    } else {
      out[prefix || "·"] = JSON.stringify(value);
    }
    return out;
  }

  M.intentDiff = function (older, newer) {
    // Null-prototype maps: a key named like a built-in (toString, __proto__) must read as absent, not inherited.
    var a = flatten(older || {}, "", Object.create(null));
    var b = flatten(newer || {}, "", Object.create(null));
    var paths = Object.keys(a).concat(Object.keys(b).filter(function (k) { return !M.has(a, k); })).sort();
    return paths.filter(function (p) { return a[p] !== b[p]; }).map(function (p) {
      return { path: p, before: a[p], after: b[p] };
    });
  };

  function renderDiff(box, older, newer, olderNumber, newerNumber) {
    var changes = M.intentDiff(older, newer);
    if (!changes.length) {
      M.mount(box, h("p", { class: "muted", text: M.t("revisions.same", { a: olderNumber, b: newerNumber }) }));
      return;
    }
    M.mount(box, [
      h("p", { class: "muted small", text: M.t("revisions.diff_of", { a: olderNumber, b: newerNumber }) }),
      h("ul", { class: "diff-list" }, changes.map(function (c) {
        var kind = c.before === undefined ? "add" : c.after === undefined ? "del" : "mod";
        return h("li", { class: "diff-" + kind, dir: "ltr" },
          h("span", { class: "diff-mark", "aria-hidden": "true", text: kind === "add" ? "+" : kind === "del" ? "−" : "~" }),
          h("span", { class: "diff-path", text: c.path }),
          kind !== "add" ? h("span", { class: "diff-before", text: c.before }) : null,
          kind === "mod" ? h("span", { class: "diff-arrow", "aria-hidden": "true", text: "→" }) : null,
          kind !== "del" ? h("span", { class: "diff-after", text: c.after }) : null);
      })),
    ]);
  }

})();
