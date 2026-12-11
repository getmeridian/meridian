/* Meridian console: shared building blocks.
 *
 * Security model: every element is built with createElement and textContent (`M.h`);
 * nothing is ever parsed as HTML, so data from the service can never become markup. Images take only `data:image/svg+xml` URIs the service rendered. Requests
 * are same-origin, never cached, and every one carries the X-Meridian-Request header
 * the service requires of writes (a cross-site page cannot send it). */
(function () {
  "use strict";
  var M = (window.M = window.M || {});
  M.state = { auth: null, fleet: null };

  // -- elements -------------------------------------------------------------------------

  /* h("button", {class: "btn", onclick: fn, type: "button"}, "Text", child, [more]) */
  M.h = function (tag, attrs) {
    var svgTags = ["svg", "g", "path", "rect", "line", "text", "title", "desc", "circle", "polyline"];
    var el = svgTags.indexOf(tag) >= 0 ? document.createElementNS("http://www.w3.org/2000/svg", tag)
      : document.createElement(tag);
    if (attrs) {
      Object.keys(attrs).forEach(function (name) {
        var value = attrs[name];
        if (value === null || value === undefined || value === false) return;
        if (name === "class") el.setAttribute("class", value);
        else if (name === "text") el.textContent = value;
        else if (name.slice(0, 2) === "on" && typeof value === "function") el.addEventListener(name.slice(2), value);
        else if (name === "dataset") Object.keys(value).forEach(function (k) { el.dataset[k] = value[k]; });
        else if (name === "src" && tag === "img" && !/^data:image\/svg\+xml[;,]/.test(value) && !/^ui\//.test(value)) {
          return; // only the service's own SVG QR codes and shipped icons
        } else if (name === "href" && !/^(https:\/\/|tg:\/\/webproxy\?|#|ui\/)/.test(value)) {
          return; // links open only HTTPS pages, Telegram WEB proxy handoffs, or in-app routes
        } else if (value === true) el.setAttribute(name, "");
        else el.setAttribute(name, String(value));
      });
    }
    for (var i = 2; i < arguments.length; i++) append(el, arguments[i]);
    return el;
  };

  function append(el, child) {
    if (child === null || child === undefined || child === false) return;
    if (Array.isArray(child)) { child.forEach(function (c) { append(el, c); }); return; }
    el.appendChild(child instanceof Node ? child : document.createTextNode(String(child)));
  }

  M.clear = function (el) { while (el.firstChild) el.removeChild(el.firstChild); return el; };
  M.mount = function (el, child) { M.clear(el); append(el, child); return el; };

  /* A command the operator runs on their own computer, rendered as code with a copy button. */
  M.command = function (text) {
    return M.h("span", { class: "cmd" }, M.h("code", { text: text }),
      M.h("button", { class: "cmd-copy", type: "button", "aria-label": M.t("action.copy"),
        onclick: function () { M.copy(text); } }, M.icon("copy")));
  };

  var ICONS = {
    copy: "M9 9h10v10H9zM5 15V5h10",
    check: "M5 12l5 5L20 7",
    plus: "M12 5v14M5 12h14",
    out: "M15 4h4v16h-4M10 8l-4 4 4 4M6 12h10",
    overview: "M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z",
    people: "M16 20v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2M10 10a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7zM17 4a3.5 3.5 0 0 1 0 6.5M20 20v-2a4 4 0 0 0-2.5-3.7",
    servers: "M3 4h18v6H3zM3 14h18v6H3zM6.5 7h1M6.5 17h1",
    revisions: "M3 7v5h5M3.4 11a8.5 8.5 0 1 1 2 6M12 7v5l3 2",
    tokens: "M14.5 3.5a5.5 5.5 0 1 1-3.7 9.6L5 19v2H2v-4l7.5-7.5a5.5 5.5 0 0 1 5-6zM16 7h.01",
    settings: "M3 6h5m4 0h9M3 12h11m4 0h3M3 18h3m4 0h11M8 4v4m6 2v4m-8 2v4",
    back: "M15 6l-6 6 6 6",
    link: "M10 14a4 4 0 0 0 5.66 0l3-3a4 4 0 0 0-5.66-5.66l-1 1M14 10a4 4 0 0 0-5.66 0l-3 3a4 4 0 0 0 5.66 5.66l1-1",
    terminal: "M4 6l5 5-5 5M11 17h9",
    shield: "M12 3l7 3v6c0 4.5-3 7.5-7 9-4-1.5-7-4.5-7-9V6z",
    x: "M6 6l12 12M18 6L6 18",
    info: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM12 11v5M12 8h.01",
  };
  M.icon = function (name) {
    return M.h("svg", { viewBox: "0 0 24 24", "aria-hidden": "true", class: "icon" },
      M.h("path", { d: ICONS[name] || "" }));
  };

  // -- requests ---------------------------------------------------------------------------

  function ApiError(status, code, message, retryAfter, uncertain) {
    this.status = status;
    this.code = code;
    this.message = message;
    this.retryAfter = retryAfter;
    this.uncertain = !!uncertain;
  }
  ApiError.prototype = Object.create(Error.prototype);
  M.ApiError = ApiError;

  function request(method, path, body, settings) {
    var controller = new AbortController();
    var writing = method !== "GET" && method !== "HEAD";
    var binary = settings && settings.binary;
    var options = {
      method: method,
      credentials: "same-origin",
      cache: "no-store",
      redirect: "error",
      headers: { "X-Meridian-Request": "1", Accept: binary ? "application/octet-stream" : "application/json" },
      signal: controller.signal,
    };
    if (!writing && settings && settings.passive) options.headers["X-Meridian-Passive"] = "1";
    if (body !== undefined) {
      options.headers["Content-Type"] = "application/json";
      options.body = JSON.stringify(body);
    }
    var expired = false;
    var timer;
    var deadline = new Promise(function (resolve, reject) {
      timer = setTimeout(function () {
        expired = true;
        controller.abort();
        reject(new ApiError(0, "timeout", "", 0, writing));
      }, binary ? 60000 : 15000);
    });
    var work = Promise.resolve().then(function () { return fetch(path, options); }).then(function (response) {
      if (binary && response.ok) {
        if ((response.headers.get("Content-Type") || "").split(";")[0] !== "application/octet-stream")
          throw new ApiError(0, "backup_invalid", "", 0, false);
        return response.blob();
      }
      return response.text().then(function (text) {
        var data = null;
        try { data = text ? JSON.parse(text) : null; } catch (e) { data = null; }
        if (response.ok) return data;
        var error = (data && data.error) || {};
        var failure = new ApiError(response.status, error.code || "http_" + response.status, error.message || "",
          Number(response.headers.get("Retry-After")) || 0, writing && response.status >= 500);
        failure.subjects = Array.isArray(error.subjects) ? error.subjects : [];
        throw failure;
      });
    }).catch(function (error) {
      if (error instanceof ApiError) throw error;
      throw new ApiError(0, expired ? "timeout" : "network", "", 0, writing);
    });
    return Promise.race([work, deadline]).finally(function () { clearTimeout(timer); });
  }

  /* Call the service; a 401 returns to sign-in, a 403 `reauth_required` asks for the
   * password (and code) once, then repeats the request. */
  M.api = function (method, path, body, settings) {
    return request(method, path, body, settings).catch(function (error) {
      if (error.status === 401 && M.onSignedOut) M.onSignedOut();
      if (error.code === "reauth_required" && M.confirmIdentity) {
        return M.confirmIdentity().then(function () { return request(method, path, body, settings); });
      }
      throw error;
    });
  };
  M.rawApi = request;

  M.errorText = function (error) {
    if (!error || !error.code) return M.t("error.generic");
    if (error.code === "rate_limited") {
      return M.t("error.rate_limited", { wait: M.duration(error.retryAfter || 60) });
    }
    var key = "error." + error.code;
    var text = M.t(key);
    return text === key ? (error.message || M.t("error.generic")) : text;
  };

  // -- formatting --------------------------------------------------------------------------

  M.bytes = function (n) {
    n = Number(n) || 0;
    var units = ["B", "KiB", "MiB", "GiB", "TiB", "PiB"];
    var i = 0;
    while (n >= 1024 && i < units.length - 1) { n /= 1024; i++; }
    var digits = n < 10 && i > 0 ? 1 : 0;
    // Isolated (FSI…PDI), so "64 GB" keeps its order inside Farsi sentences.
    return "\u2068" + new Intl.NumberFormat(M.i18n.locale(), { maximumFractionDigits: digits }).format(n) + " " +
      M.t("unit." + units[i].toLowerCase()) + "\u2069";
  };

  M.count = function (n) {
    return n === null || n === undefined ? "—" : new Intl.NumberFormat(M.i18n.locale()).format(n);
  };

  M.percent = function (n, digits) {
    if (n === null || n === undefined) return "—";
    return "\u2068" + new Intl.NumberFormat(M.i18n.locale(), { style: "percent",
      maximumFractionDigits: digits === undefined ? 0 : digits }).format(n / 100) + "\u2069";
  };

  M.date = function (value, withTime) {
    if (!value) return "";
    var d = typeof value === "number" ? new Date(value * 1000) : new Date(value);
    var options = withTime ? { dateStyle: "medium", timeStyle: "short" } : { dateStyle: "medium" };
    return new Intl.DateTimeFormat(M.i18n.locale(), options).format(d);
  };

  M.ago = function (value) {
    if (!value) return M.t("time.never");
    var d = typeof value === "number" ? new Date(value * 1000) : new Date(value);
    var seconds = Math.round((d.getTime() - Date.now()) / 1000);
    var rtf = new Intl.RelativeTimeFormat(M.i18n.locale(), { numeric: "auto" });
    var steps = [[60, "second"], [3600, "minute"], [86400, "hour"], [2592000, "day"], [31536000, "month"]];
    var abs = Math.abs(seconds);
    if (abs < 45) return M.t("time.just_now");
    for (var i = 1; i < steps.length; i++) {
      if (abs < steps[i][0]) return rtf.format(Math.round(seconds / steps[i - 1][0]), steps[i][1]);
    }
    return rtf.format(Math.round(seconds / 31536000), "year");
  };

  M.duration = function (seconds) {
    var minutes = Math.max(1, Math.ceil(seconds / 60));
    return new Intl.NumberFormat(M.i18n.locale(), { style: "unit", unit: "minute", unitDisplay: "long" })
      .format(minutes);
  };

  M.uptime = function (seconds) {
    var remaining = Math.max(0, Math.floor(Number(seconds) || 0));
    var parts = [];
    [[86400, "day"], [3600, "hour"], [60, "minute"], [1, "second"]].forEach(function (step) {
      var value = Math.floor(remaining / step[0]);
      remaining %= step[0];
      if (value || (!parts.length && step[0] === 1)) {
        parts.push(new Intl.NumberFormat(M.i18n.locale(), { style: "unit", unit: step[1], unitDisplay: "short" }).format(value));
      }
    });
    return "\u2068" + parts.slice(0, 2).join(" ") + "\u2069";
  };

  // -- feedback ----------------------------------------------------------------------------

  var toastTimer = null;
  /* `action` ({label, run}) adds one button, such as Undo; the toast then stays longer and waits
   * while the pointer or focus is on it. */
  M.toast = function (text, kind, action) {
    var host = document.getElementById("toast") || document.body.appendChild(M.h("div", { id: "toast", role: "status" }));
    var delay = action ? 8000 : kind === "error" ? 6000 : 2600;
    function hide() {
      clearTimeout(toastTimer); host.classList.remove("show", "has-action");
      host.onmouseenter = host.onfocusin = host.onmouseleave = host.onfocusout = null;
    }
    function wait() { clearTimeout(toastTimer); toastTimer = setTimeout(hide, delay); }
    var button = action ? M.h("button", { class: "toast-action", type: "button", onclick: function () {
      if (button.disabled) return;
      button.disabled = true; hide(); action.run();
    } }, action.label) : null;
    M.mount(host, M.h("div", { class: "toast " + (kind === "error" ? "toast-error" : "toast-ok") }, M.h("span", { text: text }), button));
    host.classList.add("show");
    host.classList.toggle("has-action", !!action);
    host.onmouseenter = host.onfocusin = action ? function () { clearTimeout(toastTimer); } : null;
    host.onmouseleave = host.onfocusout = action ? wait : null;
    wait();
  };

  M.copy = function (text) {
    var done = function () { M.toast(M.t("toast.copied")); };
    if (navigator.clipboard && window.isSecureContext) {
      navigator.clipboard.writeText(text).then(done, function () { M.toast(M.t("error.copy"), "error"); });
    } else {
      M.toast(M.t("error.copy"), "error");
    }
  };

  /* A modal <dialog>; `build(close)` returns its body. Resolves with what close() was given. */
  var dialogSequence = 0;
  M.dialog = function (title, build, options) {
    return new Promise(function (resolve) {
      var titleId = "dialog-title-" + (++dialogSequence);
      var dialog = M.h("dialog", { class: "dialog" + (options && options.wide ? " dialog-wide" : ""),
        "aria-labelledby": titleId });
      var settled = false;
      var dismissalLocked = false;
      function settle(value) {
        if (settled || dismissalLocked) return;
        settled = true;
        dialog.close();
        if (M.discardDrafts) M.discardDrafts(dialog);
        dialog.remove();
        resolve(value);
      }
      function close(value) {
        if (settled || dismissalLocked) return;
        if ((value === undefined || value === false) && M.hasUnsavedEdits && M.hasUnsavedEdits(dialog)) {
          M.tryLeave(dialog).then(function (leave) { if (leave) settle(value); });
        } else settle(value);
      }
      var dismiss = M.h("button", { class: "btn-icon", type: "button", "aria-label": M.t("action.close"),
        onclick: function () { close(undefined); } }, M.icon("x"));
      close.lock = function (locked) {
        dismissalLocked = !!locked;
        dismiss.disabled = dismissalLocked;
        dialog.setAttribute("aria-busy", dismissalLocked ? "true" : "false");
      };
      dialog.addEventListener("cancel", function (e) { e.preventDefault(); close(undefined); });
      dialog.appendChild(M.h("div", { class: "dialog-head" },
        M.h("h2", { id: titleId, text: title }),
        dismiss));
      var body = M.h("div", { class: "dialog-body" }, build(close));
      var actions = body.querySelectorAll(".actions, .row-actions");
      if (actions.length) {
        var footer = actions[actions.length - 1];
        footer.classList.add("dialog-footer");
        body.addEventListener("focusin", function (event) {
          var target = event.target;
          if (footer.contains(target)) return;
          requestAnimationFrame(function () {
            if (!dialog.isConnected) return;
            var edge = footer.getBoundingClientRect();
            var bottom = target.getBoundingClientRect().bottom;
            if (edge.height && bottom + 8 > edge.top) body.scrollTop += bottom + 8 - edge.top;
          });
        });
      }
      dialog.appendChild(body);
      document.body.appendChild(dialog);
      dialog.showModal();
      var first = dialog.querySelector("[autofocus], input, select, textarea");
      if (first) first.focus();
    });
  };

  /* Ask before a change that cannot be undone. */
  M.confirm = function (title, text, actionLabel, danger) {
    return M.dialog(title, function (close) {
      return [
        M.h("p", { class: "muted", text: text }),
        M.h("div", { class: "actions" },
          M.h("button", { class: "btn btn-ghost", type: "button", onclick: function () { close(false); } },
            M.t("action.cancel")),
          M.h("button", { class: "btn " + (danger ? "btn-danger" : "btn-primary"), type: "button",
            onclick: function () { close(true); } }, actionLabel)),
      ];
    }).then(Boolean);
  };

  /* A labelled form field. An optional tip sits beside the label, never inside it (a label may hold
   * no other control). */
  M.field = function (label, input, hint, tip) {
    var id = "f" + Math.random().toString(36).slice(2, 9);
    input.id = id;
    var caption = M.h("label", { for: id, text: label });
    return M.h("div", { class: "field" },
      tip && M.tip ? M.h("div", { class: "title-row" }, caption, M.tip(label, tip)) : caption,
      input, hint ? M.h("p", { class: "hint", text: hint }) : null);
  };

  /* Disable a form's buttons while `work` runs; show its error under the form. */
  M.busy = function (form, work) {
    var buttons = form.querySelectorAll("button");
    var error = form.querySelector(".form-error");
    buttons.forEach(function (b) { b.disabled = true; });
    if (error) error.textContent = "";
    return Promise.resolve().then(work).catch(function (e) {
      if (e && e.code === "cancelled") throw e; // the owner closed the password check: nothing failed
      if (error) error.textContent = M.errorText(e);
      else M.toast(M.errorText(e), "error");
      throw e;
    }).finally(function () {
      buttons.forEach(function (b) { b.disabled = false; });
    });
  };

  M.pill = function (kind, text) {
    var status = { ok: "success", warn: "warn", err: "danger", info: "neutral", muted: "neutral" }[kind] || "neutral";
    return M.h("span", { class: "pill pill-" + kind + " status-chip status-chip-" + status, text: text });
  };

  /* Only the newest request may settle: superseded data and errors cannot replace current state. */
  M.latestOnly = function () {
    var turn = 0;
    return function (request) {
      var mine = ++turn;
      var never = new Promise(function () {});
      return request.then(function (value) { return mine === turn ? value : never; },
        function (error) { if (mine === turn) throw error; return never; });
    };
  };

  /* A visible screen's read refreshes: keep data on failure, label its age, and stop on disposal. */
  M.liveView = function (view, options) {
    if (view.meridianLiveStop) view.meridianLiveStop();
    var latest = M.latestOnly();
    var stopped = false, failures = 0, updatedAt = null, pollTimer = null, ageTimer = null;
    var updated = M.h("span", { class: "live-updated muted small" });
    var trouble = M.h("span", { class: "live-trouble small", role: "status" });
    var retry = M.h("button", { class: "btn btn-ghost btn-sm live-retry", type: "button", hidden: true,
      onclick: function () { refresh(false); } }, M.t("action.retry"));
    M.mount(options.status, [updated, trouble, retry]);
    function active() { return !stopped && view.isConnected; }
    function age() {
      clearTimeout(ageTimer);
      if (!active()) return stop();
      updated.textContent = updatedAt === null ? M.t("live.never") : M.t("live.updated", {
        seconds: "\u2068" + M.count(Math.max(0, Math.floor((Date.now() - updatedAt) / 1000))) + "\u2069" });
      if (!document.hidden) ageTimer = setTimeout(age, 1000);
    }
    function schedule() {
      clearTimeout(pollTimer);
      if (active() && !document.hidden) {
        var delay = Math.min(120000, options.interval * Math.pow(2, Math.min(failures, 8)));
        pollTimer = setTimeout(function () { refresh(true); }, delay);
      }
    }
    function showTrouble(error) {
      view.classList.add("view-stale");
      M.mount(trouble, [M.pill("warn", M.t("live.stale")), " ", M.errorText(error)]);
      retry.hidden = false;
    }
    function refresh(passive) {
      clearTimeout(pollTimer);
      if (!active() || document.hidden) return;
      view.setAttribute("aria-busy", "true");
      latest(Promise.resolve().then(function () { return options.load(passive); })).then(function (data) {
        if (!active()) return;
        if (options.accept && !options.accept(data)) { view.setAttribute("aria-busy", "false"); schedule(); return; }
        options.draw(data);
        updatedAt = Date.now();
        var warning = options.warning && options.warning(data);
        if (warning) { failures++; showTrouble(warning); }
        else {
          failures = 0;
          view.classList.remove("view-stale");
          M.clear(trouble);
          retry.hidden = true;
        }
        view.setAttribute("aria-busy", "false");
        age();
        schedule();
      }, function (error) {
        if (!active()) return;
        failures++;
        showTrouble(error);
        view.setAttribute("aria-busy", "false");
        if (updatedAt === null && options.empty) options.empty();
        age();
        schedule();
      });
    }
    function visibility() {
      clearTimeout(pollTimer);
      clearTimeout(ageTimer);
      if (!document.hidden && active()) { age(); refresh(true); }
    }
    function stop() {
      stopped = true;
      clearTimeout(pollTimer);
      clearTimeout(ageTimer);
      document.removeEventListener("visibilitychange", visibility);
    }
    view.meridianLiveStop = stop;
    document.addEventListener("visibilitychange", visibility);
    age();
    refresh(false);
    stop.refresh = refresh;
    return stop;
  };

  // -- routing -------------------------------------------------------------------------------

  function decodePart(part) {
    try { return decodeURIComponent(part); } catch (e) { return ""; } // "%" alone: no such route, not a crash
  }

  /* Own properties only: a person named "toString" must not read Object.prototype. */
  M.has = function (object, key) { return Object.prototype.hasOwnProperty.call(object, key); };

  M.route = function () {
    var hash = location.hash.replace(/^#\/?/, ""), queryAt = hash.indexOf("?");
    var parts = (queryAt < 0 ? hash : hash.slice(0, queryAt)).split("/").map(decodePart);
    var route = { name: parts[0] || "overview", arg: parts[1] || "", extra: parts[2] || "" };
    if (queryAt >= 0) route.query = hash.slice(queryAt + 1);
    return route;
  };
  M.go = function (name, arg) {
    var hash = "#/" + name + (arg ? "/" + encodeURIComponent(arg) : "");
    if (name === "people" && !arg && M.peopleHash) hash = M.peopleHash;
    if (M.navigate) return M.navigate(hash);
    if (location.hash === hash && M.render) M.render();
    else location.hash = hash;
  };
})();
