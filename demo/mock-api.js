/*
 * Lớp giả lập API cho bản demo tĩnh.
 *
 * Ứng dụng React được dựng nguyên vẹn từ mã nguồn thật; tệp này chỉ thay
 * window.fetch bằng một bộ định tuyến trả về các phản hồi đã được backend thật
 * sinh sẵn (xem demo/generate_demo_data.py). Nhờ vậy trang chạy được trên một
 * đường link tĩnh, không cần backend, cơ sở dữ liệu hay n8n.
 */
(function () {
  "use strict";

  var DEMO = window.__DEMO_DATA__ || {};
  var LATENCY = { fast: 180, normal: 420, slow: 900, train: 2600 };

  /* ---------- tiện ích ---------- */

  function sleep(ms) {
    return new Promise(function (resolve) { setTimeout(resolve, ms); });
  }

  function json(body, status) {
    return new Response(JSON.stringify(body === undefined ? null : body), {
      status: status || 200,
      headers: { "Content-Type": "application/json" },
    });
  }

  function clone(value) {
    return value == null ? value : JSON.parse(JSON.stringify(value));
  }

  function normalise(text) {
    return String(text || "")
      .toLowerCase()
      .normalize("NFD")
      .replace(new RegExp("[\u0300-\u036f]", "g"), "")
      .replace(/[^a-z0-9\s+]/g, " ")
      .replace(/\s+/g, " ")
      .trim();
  }

  /* ---------- bộ nhớ trình duyệt trong khung nhúng ---------- */

  function shimStorage(name) {
    try {
      var probe = "__demo_probe__";
      window[name].setItem(probe, "1");
      window[name].removeItem(probe);
      return;
    } catch (error) {
      var store = {};
      var memory = {
        getItem: function (key) { return Object.prototype.hasOwnProperty.call(store, key) ? store[key] : null; },
        setItem: function (key, value) { store[key] = String(value); },
        removeItem: function (key) { delete store[key]; },
        clear: function () { store = {}; },
        key: function (index) { return Object.keys(store)[index] || null; },
      };
      Object.defineProperty(memory, "length", { get: function () { return Object.keys(store).length; } });
      try {
        Object.defineProperty(window, name, { value: memory, configurable: true });
      } catch (ignored) {
        /* Không thay được thì thôi; ứng dụng đã bọc try/catch quanh chỗ đọc. */
      }
    }
  }

  shimStorage("localStorage");
  shimStorage("sessionStorage");

  /* ---------- dashboard ---------- */

  var dashboards = DEMO.dashboard || {};

  function dashboardFor(mode, benchmark, from, to) {
    if (benchmark === "wti") return clone(dashboards.emptyWti);
    var base = clone(mode === "replay" ? dashboards.replay : dashboards.live);
    var wide = (mode === "replay" ? dashboards.replayWide : dashboards.liveWide) || base;
    if (!base) return { meta: {}, kpis: {}, series: [], timeline: [], metrics: [], forecast_summary: null, latest_run: null };
    if (from || to) {
      var window_ = (wide.series || []).filter(function (row) {
        return (!from || row.trade_date >= from) && (!to || row.trade_date <= to);
      });
      // Khoảng ngày nằm ngoài dữ liệu demo thì giữ nguyên chuỗi mặc định thay
      // vì trả về biểu đồ rỗng.
      if (window_.length > 1) base.series = clone(window_);
    }
    return base;
  }

  /* ---------- trợ lý ---------- */

  var chatAnswers = DEMO.chat || {};
  var chatIndex = Object.keys(chatAnswers).map(function (question) {
    return { question: question, tokens: normalise(question).split(" ").filter(Boolean) };
  });

  var MENU_ANSWER = [
    "Bản demo tĩnh này lưu sẵn câu trả lời do chính backend của dự án sinh ra cho các câu hỏi mẫu.",
    "",
    "Bạn có thể hỏi về: **giá Brent mới nhất**, **dự báo 5 phiên tới**, **các biến đã trích**, ",
    "**so sánh 3 mô hình**, **đề xuất mô hình để áp dụng**, **kết quả trên tập test**, ",
    "hoặc **nguồn dữ liệu và thời điểm cập nhật**. Ba nút gợi ý và ba kịch bản chiến lược ở trên ",
    "đều có câu trả lời đầy đủ.",
  ].join("");

  function answerFor(question) {
    var exact = chatAnswers[question];
    if (exact) return clone(exact);
    var tokens = normalise(question).split(" ").filter(Boolean);
    var best = null;
    var bestScore = 0;
    chatIndex.forEach(function (entry) {
      var score = entry.tokens.filter(function (token) {
        return token.length > 2 && tokens.indexOf(token) !== -1;
      }).length;
      if (score > bestScore) {
        bestScore = score;
        best = entry.question;
      }
    });
    if (best && bestScore >= 3) return clone(chatAnswers[best]);
    var sample = clone(chatAnswers[Object.keys(chatAnswers)[0]]) || {};
    return {
      answer: MENU_ANSWER,
      citations: [],
      as_of: sample.as_of || null,
      source: "demo_static",
      disclaimer: sample.disclaimer || "Thông tin chỉ nhằm mục đích tham khảo, không phải tư vấn đầu tư.",
      report_sections: [],
      runtime: { route: "demo_static_snapshot", provider: "demo", verified: false },
    };
  }

  /* ---------- tích hợp nhà cung cấp AI ---------- */

  var integrations = DEMO.integrations || {};
  var DEMO_KEY_ERROR = "Bản demo tĩnh không lưu được khóa API. Hãy chạy ứng dụng thật để kết nối nhà cung cấp.";

  function providerStatus(provider) {
    var list = (integrations.ai && integrations.ai.providers) || [];
    var found = list.filter(function (item) { return item.provider === provider; })[0];
    return clone(found || integrations.gemini || {});
  }

  function withDemoError(status) {
    var next = clone(status) || {};
    next.status = "error";
    next.last_error = DEMO_KEY_ERROR;
    return next;
  }

  /* ---------- bộ định tuyến ---------- */

  var workbench = DEMO.workbench || {};

  function routeGet(path, params) {
    if (path === "/api/v1/dashboard") {
      return [dashboardFor(params.get("mode") || "replay", params.get("benchmark") || "brent", params.get("from"), params.get("to")), LATENCY.normal];
    }
    if (path === "/api/v1/workbench/active") {
      var target = params.get("target") || "brent";
      if (target !== "brent") return [{ status: "empty", target: target }, LATENCY.fast];
      return [clone(workbench.active), LATENCY.normal];
    }
    if (path === "/api/v1/integrations/ai") return [clone(integrations.ai), LATENCY.fast];
    if (path.indexOf("/api/v1/integrations/ai/") === 0) {
      return [providerStatus(path.split("/").pop()), LATENCY.fast];
    }
    if (path === "/api/v1/integrations/gemini") return [clone(integrations.gemini), LATENCY.fast];
    if (path === "/api/v1/integrations/direct") return [clone(integrations.direct), LATENCY.fast];
    if (path === "/health") return [{ status: "ok", database: "demo" }, 30];
    return null;
  }

  function routePost(path, body) {
    if (path === "/api/v1/chat") {
      var question = "";
      try { question = JSON.parse(body || "{}").question || ""; } catch (error) { question = ""; }
      return [answerFor(question), LATENCY.slow];
    }
    if (path === "/api/v1/workbench/preview") return [clone(workbench.preview), LATENCY.slow];
    if (path === "/api/v1/workbench/train") return [clone(workbench.active), LATENCY.train];
    if (/^\/api\/v1\/workbench\/runs\/[^/]+\/activate$/.test(path)) {
      return [{ run: clone(workbench.active) }, LATENCY.normal];
    }
    if (/^\/api\/v1\/agent\/actions\/[^/]+\/confirm$/.test(path)) {
      return [{ run: clone(workbench.active) }, LATENCY.normal];
    }
    if (path === "/api/v1/market/refresh") {
      var meta = ((dashboards.live || {}).meta) || {};
      return [{
        status: "completed",
        fetched_at: meta.updated_at || null,
        latest_dates: { brent: meta.as_of_date || null },
        ingest: { rows: 0 },
        forecasts: [{ benchmark: "brent", run_id: (workbench.active || {}).run_id || null, as_of_date: meta.as_of_date || null, horizon: 5 }],
        message: "Bản demo dùng ảnh chụp dữ liệu tĩnh nên không gọi EIA; chuỗi giá và dự báo giữ nguyên.",
      }, LATENCY.slow];
    }
    if (path === "/api/v1/replay") {
      return [{ batch_id: ((dashboards.replay || {}).meta || {}).batch_id || null, status: "completed", message: "Replay 5 phiên đã có sẵn trong bản demo." }, LATENCY.normal];
    }
    if (path.indexOf("/api/v1/integrations/") === 0) {
      var provider = path.replace("/api/v1/integrations/", "").replace("/test", "");
      if (provider === "direct") return [withDemoError(integrations.direct), LATENCY.normal];
      if (provider.indexOf("ai/") === 0) return [withDemoError(providerStatus(provider.slice(3))), LATENCY.normal];
      return [withDemoError(integrations.gemini), LATENCY.normal];
    }
    return null;
  }

  var originalFetch = typeof window.fetch === "function" ? window.fetch.bind(window) : null;

  window.fetch = async function (input, init) {
    var url = typeof input === "string" ? input : (input && input.url) || "";
    var method = ((init && init.method) || (input && input.method) || "GET").toUpperCase();
    var parsed;
    try {
      parsed = new URL(url, window.location.href);
    } catch (error) {
      return originalFetch ? originalFetch(input, init) : json({ detail: "URL không hợp lệ" }, 400);
    }
    if (parsed.pathname.indexOf("/api/") !== 0 && parsed.pathname !== "/health") {
      return originalFetch ? originalFetch(input, init) : json({ detail: "Không có mạng trong bản demo" }, 503);
    }

    var result = method === "GET"
      ? routeGet(parsed.pathname, parsed.searchParams)
      : routePost(parsed.pathname, init && init.body);

    if (!result) {
      await sleep(LATENCY.fast);
      return json({ detail: "Đường dẫn " + parsed.pathname + " không có trong bản demo tĩnh." }, 404);
    }
    await sleep(result[1]);
    return json(result[0]);
  };

  /* ---------- các đường liên kết tải tệp ---------- */

  var TOAST_ID = "demo-toast";

  function toast(message) {
    var node = document.getElementById(TOAST_ID);
    if (!node) {
      node = document.createElement("div");
      node.id = TOAST_ID;
      document.body.appendChild(node);
    }
    node.textContent = message;
    node.classList.add("visible");
    window.clearTimeout(node.hideTimer);
    node.hideTimer = window.setTimeout(function () { node.classList.remove("visible"); }, 5200);
  }

  document.addEventListener("click", function (event) {
    var anchor = event.target && event.target.closest ? event.target.closest("a[href]") : null;
    if (!anchor) return;
    var href = anchor.getAttribute("href") || "";
    if (href.indexOf("/api/") === 0 || href.indexOf("/oil-agent-data-template") === 0) {
      event.preventDefault();
      var reportUrl = window.__DEMO_REPORT_URL__;
      if (reportUrl && href.indexOf("format=html") !== -1) {
        // Bản báo cáo của chính run này được xuất bản thành một trang riêng.
        if (!window.open(reportUrl, "_blank", "noopener")) {
          toast("Trình duyệt chặn cửa sổ mới. Mở báo cáo tại: " + reportUrl);
        }
        return;
      }
      toast("Bản demo tĩnh không kèm dịch vụ xuất tệp. Hãy chạy ứng dụng thật để tải CSV/JSON/báo cáo.");
    }
  }, true);

  /* ---------- nhãn "bản demo" ---------- */

  function mountBadge() {
    if (document.getElementById("demo-badge")) return;
    var badge = document.createElement("div");
    badge.id = "demo-badge";
    badge.innerHTML = ''
      + '<button type="button" id="demo-badge-button" aria-expanded="false">'
      + '<span class="demo-dot" aria-hidden="true"></span>Bản demo · bộ dữ liệu ABCD.xlsx</button>'
      + '<div id="demo-badge-panel" hidden>'
      + '<strong>Đây là bản demo tĩnh của ứng dụng</strong>'
      + '<p>Giao diện được dựng từ chính mã nguồn của dự án. Mọi số liệu hiển thị do backend thật '
      + 'của dự án tính ra (ingest → replay → dự báo → huấn luyện 3 mô hình → trợ lý), chạy trên '
      + '<strong>bộ dữ liệu ABCD.xlsx</strong> — Brent, WTI và sáu biến vĩ mô, 2.194 phiên từ '
      + '02/01/2018 đến 29/05/2026. Ảnh chụp dữ liệu dừng ở phiên cuối cùng của tệp, không cập nhật '
      + 'theo thời gian thực.</p>'
      + '<p>Trang không có backend nên các thao tác ghi (kết nối nhà cung cấp AI, xuất tệp, gọi EIA) '
      + 'chỉ hiển thị thông báo. Trợ lý trả lời từ bộ câu trả lời đã lưu sẵn.</p>'
      + '</div>';
    document.body.appendChild(badge);
    var button = badge.querySelector("#demo-badge-button");
    var panel = badge.querySelector("#demo-badge-panel");
    button.addEventListener("click", function () {
      var open = panel.hasAttribute("hidden");
      if (open) panel.removeAttribute("hidden"); else panel.setAttribute("hidden", "");
      button.setAttribute("aria-expanded", String(open));
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", mountBadge);
  } else {
    mountBadge();
  }
})();
