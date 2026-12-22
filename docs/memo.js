/* 회사 메모 — 모든 기업 창과 목록이 같이 쓰는 한 벌(2026-12-22 사용자: 모든 기업 창에 메모). app.js 에 있던 것을 옮김.
   저장 = 이 브라우저 localStorage: es-memo {코드: 글}, 사본 es-memo-hist(최근 200개)·es-memo-bak-날짜(14일). 메모는 절대 사라지면 안 됨(2026-11-17 사용자). */
(function () {
  "use strict";
  var KEY = "es-memo";
  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }
  function load() { try { return JSON.parse(localStorage.getItem(KEY) || "{}") || {}; } catch (e) { return {}; } }
  /* 저장 공간이 모자라면 오래된 사본부터 비우고 다시 — 지금 메모가 먼저다. 그래도 안 되면 false */
  function put(m) {
    var raw = JSON.stringify(m);
    for (var i = 0; i < 12; i++) {
      try { localStorage.setItem(KEY, raw); return true; } catch (e) {
        try {
          var h = JSON.parse(localStorage.getItem("es-memo-hist") || "[]"); if (!h.length) return false;
          h = h.slice(Math.ceil(h.length / 2)); if (h.length) localStorage.setItem("es-memo-hist", JSON.stringify(h)); else localStorage.removeItem("es-memo-hist");
        } catch (x) { return false; }
      }
    }
    return false;
  }
  function hist() {   // 저장할 때마다 사본 — 2분 안 연속 입력은 한 개로
    try {
      var h = JSON.parse(localStorage.getItem("es-memo-hist") || "[]"), now = Date.now(), raw = JSON.stringify(load());
      if (h.length && h[h.length - 1].m === raw) return;
      if (h.length && now - h[h.length - 1].t < 120000) h[h.length - 1] = { t: now, m: raw }; else h.push({ t: now, m: raw });
      while (h.length > 200) h.shift();
      localStorage.setItem("es-memo-hist", JSON.stringify(h));
    } catch (e) {}
  }
  function baks() { var ks = []; for (var i = 0; i < localStorage.length; i++) { var k = localStorage.key(i); if (/^es-memo-bak-/.test(k)) ks.push(k); } return ks.sort(); }
  function all() {   // 지금 메모 + 모든 사본에서 회사마다 가장 최근 글(지운 것도 남김 — 내보내기용)
    var a = {}, add = function (m) { Object.keys(m || {}).forEach(function (c) { if (m[c] && !a[c]) a[c] = m[c]; }); };
    add(load());
    try { JSON.parse(localStorage.getItem("es-memo-hist") || "[]").reverse().forEach(function (x) { add(JSON.parse(x.m)); }); } catch (e) {}
    try { baks().reverse().forEach(function (k) { add(JSON.parse(localStorage.getItem(k))); }); } catch (e) {}
    return a;
  }
  (function merge() {   // 오프라인 스터디 내 코멘트("o:<코드>")를 메모 한 칸으로(2026-11-16 사용자)
    var m = load(), ch = false;
    Object.keys(m).forEach(function (k) { if (k.indexOf("o:") !== 0) return; var c = k.slice(2); m[c] = m[c] ? m[c] + "<br>" + m[k] : m[k]; delete m[k]; ch = true; });
    if (ch) put(m);
  })();
  (function restore() {   // 한 번만: 날짜별 사본에는 있는데 지금 없는 회사 메모를 되살림(2026-11-17)
    try {
      if (localStorage.getItem("es-memo-restored-1117")) return;
      var m = load(), n = 0;
      baks().reverse().forEach(function (k) { var b = {}; try { b = JSON.parse(localStorage.getItem(k)) || {}; } catch (e) {} Object.keys(b).forEach(function (c) { if (!m[c] && b[c]) { m[c] = b[c]; n++; } }); });
      if (n) put(m);
      localStorage.setItem("es-memo-restored-1117", String(n));
    } catch (e) {}
  })();
  (function backup() {   // 날짜별 사본(최근 14일)
    try {
      var raw = localStorage.getItem(KEY); if (!raw || raw === "{}") return;
      var t = new Date(), d = t.getFullYear() + "-" + ("0" + (t.getMonth() + 1)).slice(-2) + "-" + ("0" + t.getDate()).slice(-2);
      if (!localStorage.getItem("es-memo-bak-" + d)) localStorage.setItem("es-memo-bak-" + d, raw);
      var ks = baks(); ks.slice(0, Math.max(0, ks.length - 14)).forEach(function (k) { localStorage.removeItem(k); });
    } catch (e) {}
  })();
  /* 글자 서식은 굵게·줄바꿈만 — 저장은 <b>·<br> 만 남긴 HTML(예전 글자 메모도 그대로 읽힘) */
  function html(v) { v = String(v || ""); return v.indexOf("<") < 0 ? esc(v).replace(/\n/g, "<br>") : v; }
  function clean(el) {
    var out = "";
    (function walk(n) {
      n.childNodes.forEach(function (k) {
        if (k.nodeType === 3) { out += esc(k.nodeValue); return; }
        if (k.nodeType !== 1) return;
        var t = k.tagName, fw = k.style && k.style.fontWeight, bold = t === "B" || t === "STRONG" || fw === "bold" || +fw >= 600;
        if (t === "BR") { out += "<br>"; return; }
        var blk = t === "DIV" || t === "P";
        if (blk && out && !/<br>$/.test(out)) out += "<br>";
        if (bold) out += "<b>"; walk(k); if (bold) out += "</b>";
      });
    })(el);
    return out.replace(/<b><\/b>/g, "").replace(/(<br>)+$/, "");
  }
  function indent(out) {   // 커서가 있는 줄(<br>·줄 칸 사이) 맨 앞에 탭을 넣거나 뺀다 — 여러 줄을 고르면 고른 줄 모두
    var sel = window.getSelection(); if (!sel.rangeCount) return;
    var rg = sel.getRangeAt(0), root = rg.commonAncestorContainer;
    while (root && !(root.nodeType === 1 && root.hasAttribute("data-memo"))) root = root.parentNode;
    if (!root) return;
    var w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT | NodeFilter.SHOW_ELEMENT), n, starts = [], fresh = true;
    while ((n = w.nextNode())) {   // 줄마다 첫 글자 칸(줄의 시작 위치)을 모은다
      if (n.nodeType === 1) { if (n.tagName === "BR" || ((n.tagName === "DIV" || n.tagName === "P") && n !== root)) fresh = true; continue; }
      if (fresh) { starts.push(n); fresh = false; }
    }
    var lines = starts.filter(function (x) { return rg.intersectsNode(x) || x === rg.startContainer; });
    if (!lines.length) {   // 빈 줄·글자 칸 밖 — 커서 자리에 탭만
      if (!out) document.execCommand("insertText", false, "\t"); return;
    }
    var sc = rg.startContainer, so = rg.startOffset, ec = rg.endContainer, eo = rg.endOffset;
    lines.forEach(function (x) {
      if (out) {
        if (x.nodeValue.charAt(0) === "\t") { x.nodeValue = x.nodeValue.slice(1); if (x === sc) so = Math.max(0, so - 1); if (x === ec) eo = Math.max(0, eo - 1); }
      } else { x.nodeValue = "\t" + x.nodeValue; if (x === sc) so++; if (x === ec) eo++; }
    });
    try { var r2 = document.createRange(); r2.setStart(sc, Math.min(so, sc.nodeType === 3 ? sc.nodeValue.length : so)); r2.setEnd(ec, Math.min(eo, ec.nodeType === 3 ? ec.nodeValue.length : eo)); sel.removeAllRanges(); sel.addRange(r2); } catch (er) {}
  }
  function box(c) { return '<div class="memo" contenteditable="true" role="textbox" aria-multiline="true" data-memo="' + esc(c) + '" data-ph="메모 (Ctrl+B 굵게 · Tab 들여쓰기)" aria-label="메모">' + html(load()[c]) + "</div>"; }
  function same(c, not) { return [].filter.call(document.querySelectorAll("[data-memo]"), function (x) { return x !== not && x.dataset.memo === c && x !== document.activeElement; }); }
  function bind(root) {
    root.querySelectorAll("[data-memo]").forEach(function (t) {
      t.onclick = function (e) { e.stopPropagation(); };
      t.onkeydown = function (e) {
        e.stopPropagation();
        if (e.key === "Escape") { t.blur(); return; }
        if ((e.ctrlKey || e.metaKey) && !e.altKey && (e.key === "b" || e.key === "B" || e.code === "KeyB")) { e.preventDefault(); document.execCommand("bold"); t.oninput(); }
        if (e.key === "Tab" && !e.ctrlKey && !e.metaKey && !e.altKey) { e.preventDefault(); indent(e.shiftKey); t.oninput(); }   // 옵시디언처럼 Tab = 들여쓰기, Shift+Tab = 내어쓰기
      };
      t.onpaste = function (e) { e.preventDefault(); document.execCommand("insertText", false, (e.clipboardData || window.clipboardData).getData("text")); };   // 붙여 넣기는 글자만
      t.oninput = function () {
        var c = t.dataset.memo, m = load(), v = clean(t);   // 저장 직전에 최신을 다시 읽고 이 회사 칸만 바꿈 — 다른 탭의 메모를 덮어쓰지 않게
        if (v.replace(/<[^>]+>/g, "").trim()) m[c] = v; else { delete m[c]; if (!t.textContent && !t.querySelector("br,div")) t.innerHTML = ""; }
        var ok = put(m); t.classList.toggle("bad", !ok); t.title = ok ? "" : "저장 공간이 모자라 저장하지 못했습니다. 일본 실적 목록의 「메모 내보내기」로 옮겨 주세요.";
        hist(); same(c, t).forEach(function (x) { x.innerHTML = html(m[c]); });   // 창에서 쓰면 뒤 목록의 같은 회사 칸도
      };
    });
  }
  window.addEventListener("storage", function (e) {   // 다른 탭에서 쓴 메모를 바로 받음(지금 쓰는 칸은 그대로)
    if (e.key !== KEY) return; var m = load();
    document.querySelectorAll("[data-memo]").forEach(function (x) { if (x === document.activeElement) return; var h = html(m[x.dataset.memo]); if (x.innerHTML !== h) x.innerHTML = h; });
  });
  window.MEMOX = { load: load, put: put, hist: hist, all: all, box: box, bind: bind };
})();
