/* note.js — 트레이딩 안의 「시황」 탭(#trd/note/YYYYMMDD/테마id) (2026-12-13 사용자)
   위: 달력 — 거래일마다 그날 추천 점수 상위 6 테마를 색 칩으로(전날에 없던 테마는 NEW). 날짜·칩을 누르면 그날 노트.
   아래: 요약 노트 — 상위 6 테마만, 테마마다 국내 뉴스 · X · 섭스택/해외 얘기. 노트는 평일 장 마감 후 예약 작업이 씀(tools/notes_spec.md). */
(function () {
  "use strict";
  var IX = null, NT = {}, host = null, PRE = "", V = { mo: null };
  var esc = function (s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); };
  var cls = function (v) { return v == null ? "na" : v > 0 ? "up" : v < 0 ? "dn" : "na"; };
  var P = function (v, d) { return v == null ? "—" : '<span class="' + cls(v) + '">' + (v > 0 ? "+" : "") + v.toFixed(d == null ? 1 : d) + "%</span>"; };
  var WD = ["일", "월", "화", "수", "목", "금", "토"];
  function dd(s) { return new Date(+s.slice(0, 4), +s.slice(4, 6) - 1, +s.slice(6, 8)); }
  function lab(s) { var d = dd(s); return (d.getMonth() + 1) + "/" + d.getDate() + " (" + WD[d.getDay()] + ")"; }
  function long(s) { var d = dd(s); return d.getFullYear() + "년 " + (d.getMonth() + 1) + "월 " + d.getDate() + "일 (" + WD[d.getDay()] + ")"; }
  function tm(s) { return s && s.length >= 12 ? s.slice(4, 6) + "/" + s.slice(6, 8) + " " + s.slice(8, 10) + ":" + s.slice(10, 12) : ""; }
  function get(u) { return fetch(u, { cache: "no-cache" }).then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); }); }
  function st(root) { root.querySelectorAll("[data-st]").forEach(function (e) { e.style.cssText += ";" + e.getAttribute("data-st"); e.removeAttribute("data-st"); }); }
  function safe(u) { return /^https?:\/\//.test(u || "") ? esc(u) : "#"; }
  function A(u, inner) { return /^https?:\/\//.test(u || "") ? '<a href="' + esc(u) + '" target="_blank" rel="noopener">' + inner + "</a>" : '<div class="nl">' + inner + "</div>"; }   // 링크 없는 항목(위키 원문 등)은 글자만
  var days = function () { return Object.keys(IX.days).sort(); };

  /* ---------- 달력 ---------- */
  function cal(sel) {
    var ks = days(), mo = V.mo || sel.slice(0, 6), y = +mo.slice(0, 4), m = +mo.slice(4, 6);
    var months = Array.from(new Set(ks.map(function (k) { return k.slice(0, 6); }))).sort(), mi = months.indexOf(mo);
    var first = new Date(y, m - 1, 1), last = new Date(y, m, 0), cells = [], prevTop = {};
    var before = ks.filter(function (k) { return k < mo + "01"; }); if (before.length) IX.days[before[before.length - 1]].top.forEach(function (t) { prevTop[t.id] = 1; });
    var lead = (first.getDay() + 6) % 7; if (lead > 4) lead = 0;
    for (var i = 0; i < lead; i++) cells.push('<div class="nt-c off"></div>');
    var seen = {};
    for (var d = 1; d <= last.getDate(); d++) {
      var dt = new Date(y, m - 1, d), wd = dt.getDay(); if (wd === 0 || wd === 6) continue;
      var k = mo + (d < 10 ? "0" : "") + d, e = IX.days[k];
      if (!e) { cells.push('<div class="nt-c empty"><b>' + d + "</b>" + (k > ks[ks.length - 1] ? "" : "<small>휴장 · 자료 없음</small>") + "</div>"); continue; }
      var cur = {};
      var chips = e.top.map(function (t, j) {
        cur[t.id] = 1; seen[t.id] = seen[t.id] || { n: t.name, c: t.color, k: 0 }; seen[t.id].k++;
        return '<a class="nt-chip' + (prevTop[t.id] ? "" : " new") + '" href="#trd/note/' + k + "/" + encodeURIComponent(t.id) + '" data-st="--tc:' + esc(t.color) + '" title="' + esc((j + 1) + "위 " + t.name + " · 점수 " + t.score) + '"><i>' + (j + 1) + "</i>" + esc(t.name) + "</a>";
      }).join("");
      prevTop = cur;
      cells.push('<div class="nt-c' + (k === sel ? " on" : "") + (e.note ? " has" : "") + '"><a class="nt-ch" href="#trd/note/' + k + '"><b>' + d + "</b>" + (e.note ? "<em>노트</em>" : "") + "</a>" + chips + "</div>");
    }
    var leg = Object.keys(seen).sort(function (a, b) { return seen[b].k - seen[a].k; }).map(function (id) { return '<span data-st="--tc:' + esc(seen[id].c) + '"><i></i>' + esc(seen[id].n) + "<b>" + seen[id].k + "일</b></span>"; }).join("");
    return '<section class="x-card nt-cal" data-io><div class="x-ch"><h2>' + y + "년 " + m + "월 <small>거래일마다 그날 상위 6 테마 · NEW = 전날엔 없던 테마 · 누르면 그날 노트</small></h2>" +
      '<div class="x-seg"><button data-mo="' + (months[mi - 1] || "") + '"' + (mi > 0 ? "" : " disabled") + '>‹ 이전 달</button><button data-mo="' + (months[mi + 1] || "") + '"' + (mi >= 0 && mi < months.length - 1 ? "" : " disabled") + ">다음 달 ›</button></div></div>" +
      '<div class="nt-wd">' + ["월", "화", "수", "목", "금"].map(function (w) { return "<span>" + w + "</span>"; }).join("") + '</div><div class="nt-grid">' + cells.join("") + "</div>" +
      '<div class="nt-leg"><em>이 달에 상위 6에 든 날 수</em>' + leg + "</div></section>";
  }

  /* ---------- 노트 ---------- */
  function links(arr, kind) {
    if (!arr || !arr.length) return "";
    var t = { news: "국내 뉴스", x: "X", global: "섭스택 · 해외" }[kind];
    return '<div class="nt-src ' + kind + '"><h4>' + t + " <small>" + arr.length + "</small></h4><ul>" + arr.map(function (a) {
      if (kind === "news") return "<li>" + A(a.u, "<span>" + esc(a.t) + "</span><small>" + esc(a.o || "") + (a.d ? " · " + tm(a.d) : "") + "</small>") + "</li>";
      if (kind === "x") return "<li>" + A(a.u, "<b>" + esc(a.who || "") + "</b><span>" + esc(a.t) + "</span>") + "</li>";
      return "<li>" + A(a.u, "<b>" + esc(a.src || "") + "</b><span>" + esc(a.t) + "</span>") + "</li>";
    }).join("") + "</ul></div>";
  }
  function themeSec(t, col) {
    var stocks = (t.stocks || []).map(function (s) { return '<button class="nt-stk' + (s.code ? "" : " nc") + '" data-code="' + esc(s.code || "") + '"><b>' + esc(s.n) + "</b>" + (s.note ? "<span>" + esc(s.note) + "</span>" : "") + "</button>"; }).join("");
    return '<section class="x-card nt-th" id="nt-' + esc(t.id) + '" data-io data-st="--tc:' + esc(col || "#888") + '"><div class="nt-th-h"><i>' + t.rank + "</i><div><h3>" + esc(t.name) + "</h3><p>점수 " + (t.score == null ? "—" : t.score) + " · 오늘 " + P(t.d1) + " · 1주 " + P(t.w1) + '</p></div><a class="x-btn sm" href="#trd/t/' + encodeURIComponent(t.id) + '">테마 화면 ›</a></div>' +
      '<p class="nt-why">' + esc(t.why || "") + "</p>" + (t.points && t.points.length ? '<ul class="nt-pts">' + t.points.map(function (p) { return "<li>" + esc(p) + "</li>"; }).join("") + "</ul>" : "") +
      (stocks ? '<div class="nt-stks">' + stocks + "</div>" : "") +
      '<div class="nt-srcs">' + links(t.news, "news") + links(t.x, "x") + links(t.global, "global") + "</div>" +
      (t.watch ? '<p class="nt-watch"><em>다음에 볼 것</em>' + esc(t.watch) + "</p>" : "") + "</section>";
  }
  function noteHtml(k, n) {
    var e = IX.days[k], col = {}; e.top.forEach(function (t) { col[t.id] = t.color; });
    var strip = '<nav class="nt-strip">' + e.top.map(function (t, j) { return '<a href="#trd/note/' + k + "/" + encodeURIComponent(t.id) + '" data-st="--tc:' + esc(t.color) + '"><i>' + (j + 1) + "</i>" + esc(t.name) + " " + P(t.d1) + "</a>"; }).join("") + "</nav>";
    if (!n) return '<section class="x-card nt-head" data-io><div class="x-eyebrow">' + long(k) + "</div><h2>이날 상위 6 테마</h2>" + strip + '<p class="x-empty">이날 요약 노트는 없습니다 — 노트는 2026-12-07 부터 거래일마다 씁니다.</p></section>';
    var mk = n.market || {};
    var mkn = function (nm, o) { return o ? '<span><em>' + nm + "</em><b>" + (o.c != null ? o.c.toLocaleString("ko-KR", { maximumFractionDigits: 2 }) : "—") + "</b>" + P(o.d1, 2) + "</span>" : ""; };
    return '<section class="x-card nt-head" data-io><div class="x-eyebrow">' + long(k) + " · 장 마감 시황</div><h2>" + esc(n.headline || "") + "</h2>" +
      '<div class="nt-mk">' + mkn("코스피", mk.kospi) + mkn("코스닥", mk.kosdaq) + "</div>" +
      (n.summary && n.summary.length ? '<ul class="nt-sum">' + n.summary.map(function (s) { return "<li>" + esc(s) + "</li>"; }).join("") + "</ul>" : "") +
      (mk.text ? '<p class="nt-mkt">' + esc(mk.text) + "</p>" : "") + strip + "</section>" +
      (n.themes || []).map(function (t) { return themeSec(t, col[t.id]); }).join("") +
      (n.global && n.global.length ? '<section class="x-card" data-io><div class="x-ch"><h2>그날 시장에 영향 준 해외 얘기</h2></div>' + links(n.global, "global") + "</section>" : "") +
      '<p class="x-foot">' + esc(n.sources || "") + (n.written ? " · 작성 " + esc(n.written) : "") + "<br>" + esc(IX.rule || "") + "</p>";
  }

  function render(k, tid) {
    var e = IX.days[k];
    var go = function (n) {
      host.innerHTML = PRE + '<header class="x-hero" data-io><div><div class="x-eyebrow">Daily Note · KRX Close</div><h1>시황 노트</h1><p>거래일마다 장 마감 후, 그날 추천 점수 상위 6 테마를 뉴스 · X · 섭스택 · 해외 얘기로 정리합니다. <span class="x-live"><i></i>' + lab(k) + " 보는 중</span></p></div></header>" +
        cal(k) + '<div id="nt-note">' + noteHtml(k, n) + "</div>";
      st(host); if (window.TA) { TA.mount(host); }
      host.querySelectorAll("[data-mo]").forEach(function (b) { b.onclick = function () { if (!b.dataset.mo) return; V.mo = b.dataset.mo; var y = window.scrollY; render(k, null); window.scrollTo(0, y); }; });
      host.querySelectorAll(".nt-stk").forEach(function (b) { b.onclick = function () { if (b.dataset.code && window.KROpen) KROpen(b.dataset.code); }; });
    };
    if (!e) { host.innerHTML = PRE + '<div class="x-empty">' + esc(k) + " 자료가 없습니다.</div>"; return Promise.resolve(); }
    if (!e.note) { go(null); return Promise.resolve(); }
    if (NT[k]) { go(NT[k]); return Promise.resolve(); }
    host.innerHTML = PRE + '<div class="loading">불러오는 중…</div>';
    return get("data/kr/trade/notes/" + k + ".json").then(function (n) { NT[k] = n; go(n); }).catch(function () { go(null); });
  }
  function show(el, date, tid, fin, pre) {
    host = el; PRE = pre || ""; fin = fin || function (d) { d(); };
    var run = function () {
      var ks = days(); if (!ks.length) { host.innerHTML = PRE + '<div class="x-empty">아직 자료가 없습니다.</div>'; return; }
      var withNote = ks.filter(function (k) { return IX.days[k].note; });
      var k = date && IX.days[date] ? date : (withNote[withNote.length - 1] || ks[ks.length - 1]);
      if (!V.mo || date) V.mo = k.slice(0, 6);
      render(k, tid).then(function () { fin(function () { var t = tid && document.getElementById("nt-" + decodeURIComponent(tid)); if (t) { window.scrollTo(0, t.getBoundingClientRect().top + window.scrollY - 80); t.classList.add("flash"); setTimeout(function () { t.classList.remove("flash"); }, 1400); } else if (date) { var n = document.getElementById("nt-note"); if (n) window.scrollTo(0, n.getBoundingClientRect().top + window.scrollY - 80); } else window.scrollTo(0, 0); }); });
    };
    if (IX) return run();
    host.innerHTML = PRE + '<div class="loading">불러오는 중…</div>';
    get("data/kr/trade/notes/index.json").then(function (d) { IX = d; run(); }).catch(function (e) { host.innerHTML = PRE + '<div class="x-empty">시황 자료를 못 불러왔습니다(' + esc(e.message) + ")</div>"; });
  }
  window.NOTE = { show: show };
})();
