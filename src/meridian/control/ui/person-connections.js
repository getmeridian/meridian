/* Individual handoff credentials, in canonical subscription order. No requests or storage. */
(function () {
  "use strict";
  var M = (window.M = window.M || {});
  var h = M.h;
  var FORMATS = { "xray-json": "Xray JSON", mihomo: "Mihomo", singbox: "sing-box" };

  M.telegramProxySection = function (share) {
    var telegramProxies = share.telegram_proxies || [];
    if (!telegramProxies.length) return null;
    return h("section", { class: "stack-sm", "data-telegram-proxies": "" },
      h("h3", { text: M.t("person.telegram_web_proxies") }),
      telegramProxies.map(function (proxy) {
        return h("section", { class: "connection-entry stack-sm" },
          h("h4", { class: "connection-remark", dir: "auto", text: proxy.label }),
          h("code", { class: "link-text", dir: "ltr", text: proxy.web_url }),
          h("div", { class: "row-actions" },
            h("a", { class: "btn btn-soft btn-sm", href: proxy.tg_url }, M.icon("link"), M.t("person.open_telegram_proxy")),
            h("button", { class: "btn btn-ghost btn-sm", type: "button",
              onclick: function () { M.copy(proxy.web_url); } }, M.icon("copy"), M.t("person.copy_link")),
            proxy.qr_svg ? h("button", { class: "btn btn-ghost btn-sm", type: "button",
              onclick: function () {
                M.dialog(M.t("person.connection_qr", { name: proxy.label }), function () {
                  return [h("img", { class: "qr connection-qr", src: proxy.qr_svg,
                    width: "280", height: "280", alt: M.t("person.qr_alt") }),
                    M.qrExportActions(proxy.qr_svg, { name: M.displayName(share.username), username: share.username,
                      title: share.profile_title || (M.state.fleet && M.state.fleet.profile_title) || "Meridian" })];
                });
              } }, M.t("person.show_qr")) : null));
      }));
  };

  M.connectionDisclosure = function (share) {
    var entries = share.connections || [];
    var formats = share.formats || [];
    if (!entries.length && !formats.length) return null;
    return h("details", { class: "individual-connections" },
      h("summary", { text: M.t("person.connections") }),
      h("div", { class: "stack-sm" }, entries.map(function (entry) {
        return h("section", { class: "connection-entry stack-sm" },
          h("h3", { class: "connection-remark", dir: "auto", text: entry.remark }),
          h("p", { class: "muted small", text: entry.protocol ? M.t("protocol." + entry.protocol)
            : M.t("person.connection_unavailable") }),
          entry.available ? h("code", { class: "link-text", dir: "ltr", text: entry.uri }) : null,
          h("div", { class: "row-actions" },
            h("button", { class: "btn btn-soft btn-sm", type: "button", disabled: !entry.available,
              "aria-label": M.t("person.copy_connection", { name: entry.remark }),
              onclick: function () { M.copy(entry.uri); } }, M.icon("copy"), M.t("action.copy")),
            h("button", { class: "btn btn-ghost btn-sm", type: "button", disabled: !entry.available,
              onclick: function () {
                M.dialog(M.t("person.connection_qr", { name: entry.remark }), function () {
                  return [h("img", { class: "qr connection-qr", src: entry.qr_svg,
                    width: "280", height: "280", alt: M.t("person.qr_alt") }),
                    M.qrExportActions(entry.qr_svg, { name: M.displayName(share.username), username: share.username,
                      title: share.profile_title || (M.state.fleet && M.state.fleet.profile_title) || "Meridian" })];
                });
              } }, M.t("person.show_qr"))));
      }), formats.length ? [h("h3", { text: M.t("person.connection_formats") }),
        formats.map(function (format) {
          if (!M.has(FORMATS, format.format)) return null;
          return h("div", { class: "stack-sm" },
            h("a", { href: format.url, target: "_blank", rel: "noopener noreferrer", text: FORMATS[format.format] }),
            h("code", { class: "link-text", dir: "ltr", text: format.url }),
            h("button", { class: "btn btn-ghost btn-sm", type: "button",
              onclick: function () { M.copy(format.url); } }, M.icon("copy"), M.t("person.copy_link")));
        })] : null));
  };
})();
