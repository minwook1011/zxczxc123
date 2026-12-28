/* 일본 스몰캡 스크리닝(#jpsm) — PER·시총 상한으로 거른 회사를 실적 흐름이 한눈에 보이게(2026-12-22 사용자: 가독성).
 * 자료 data/jp/small/index.json(tools/build_small.py). 줄을 누르면 기업 창, 머리칸을 누르면 정렬. 모양은 list.css */
(function () {
  "use strict";
  var D = null, host = null, opt = {}, rows = [], cols = [], N = 120;
  var V = { f: "all", s: "", mc: "", q: "", k: "ld", d: -1, n: N };
  try { Object.assign(V, JSON.parse(sessionStorage.getItem("jpsm-view") || "{}")); } catch (e) {}
  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }
  function cq(lab) {   // "26.06-08" → 끝나는 달의 달력 분기 "26.3Q"
    var m = /^(\d\d)\.(\d\d)-(\d\d)$/.exec(lab || ""); if (!m) return "";
    return ("0" + (+m[1] + (+m[2] > +m[3] ? 1 : 0))).slice(-2) + "." + Math.ceil(+m[3] / 3) + "Q";
  }
  function pc(v, st, d) {   // 글자색만
    if (st) return '<span class="' + (st === "흑전" ? "up" : "dn") + '">' + st + "</span>";
    if (v == null) return '<span class="z">–</span>';
    var a = Math.abs(v), t = a.toFixed(d == null ? 0 : d), z = +t === 0;
    return '<span class="' + (z ? "" : v > 0 ? "up" : "dn") + '"' + (a >= 1000 ? ' title="' + (v > 0 ? "+" : "−") + Math.round(a).toLocaleString("ko-KR") + '%"' : "") + ">" + (z ? "" : v > 0 ? "+" : "−") + (a >= 1000 ? "999↑" : t) + "</span>";
  }
  function qc(v, st, a, b) {   // 분기 칸 — 흐름 물결 + 흰 숫자(2026-12-28). a·b = 앞뒤 분기의 물결 높이
    var m = COFIN.wm(v == null ? null : Math.round(v), st), t = st;
    if (m == null) return '<span class="z yq">–</span>';
    if (!st) { var r = (v < 0 ? -1 : 1) * Math.round(Math.abs(v)), n = Math.abs(r); t = (r > 0 ? "+" : r < 0 ? "−" : "") + (n >= 1000 ? "999↑" : n + "%"); }
    return '<span class="yq"' + (!st && n >= 1000 ? ' title="' + (r > 0 ? "+" : "−") + n.toLocaleString("ko-KR") + '%"' : "") + ">" + COFIN.wv(a, m, b, .5) + "<b>" + t + "</b></span>";
  }
  function spark(a, up) {
    if (!a || a.length < 5) return '<span class="z">—</span>';
    var lo = Math.min.apply(null, a), hi = Math.max.apply(null, a), sp = hi - lo || 1;
    var ey = 1 + Math.round((28 - (a[a.length - 1] - lo) / sp * 26) / 30 * 10); return '<span class="spw y' + ey + '"><svg class="sp" viewBox="0 0 100 30" preserveAspectRatio="none" aria-hidden="true"><path d="' + a.map(function (v, i) { return (i ? "L" : "M") + (i / (a.length - 1) * 100).toFixed(1) + " " + (28 - (v - lo) / sp * 26).toFixed(1); }).join("") + '"/></svg><i class="spd ' + (up == null ? "" : up >= 0 ? "up" : "dn") + '"></i></span>';
  }
  function prep() {
    var seen = {};
    rows = Object.keys(D.items).map(function (c) {
      var o = D.items[c], x = Object.assign({ c: c, by: {} }, o), q = o.q || [], L = q[q.length - 1];
      q.forEach(function (r) { var k = cq(r[0]); if (k) { x.by[k] = r; seen[k] = (seen[k] || 0) + 1; } });
      if (L) { x.lq = cq(L[0]); x.r = L[2]; x.o = L[5]; x.ot = L[6]; x.opm = L[4]; var p = q.length >= 5 ? q[q.length - 5][4] : null; x.dm = p != null && L[4] != null ? L[4] - p : null; }
      return x;
    });
    cols = Object.keys(seen).sort().slice(-6);
  }
  var FL = [["all", "전체", function () { return true; }], ["both", "매출·이익 모두 증가", function (x) { return x.r > 0 && (x.o > 0 || x.ot === "흑전"); }],
    ["fast", "매출 10%↑ · 이익 30%↑", function (x) { return x.r >= 10 && (x.o >= 30 || x.ot === "흑전"); }], ["turn", "흑자 전환", function (x) { return x.tb || x.ot === "흑전"; }],
    ["fav", "★", function (x) { return opt.fav(x.c); }]];
  var MC = [["", "시총 전체"], ["100", "100억 엔 미만"], ["300", "100~300억 엔"], ["1000", "300억 엔 이상"]];
  var KEY = { n: function (x) { return x.n; }, mc: function (x) { return x.mc; }, per: function (x) { return x.per; }, r: function (x) { return x.r; }, o: function (x) { return x.ot === "흑전" ? 1e6 : x.ot ? -1e6 : x.o; },
    opm: function (x) { return x.opm; }, tm: function (x) { return x.tm; }, t3m: function (x) { return x.t3m; }, ty: function (x) { return x.ty != null ? x.ty : x.ytd; }, c3: function (x) { return x.c3; }, ld: function (x) { return x.ld; } };
  function pick(skip) {
    var q = V.q.trim().toLowerCase(), f = FL.filter(function (z) { return z[0] === (skip || V.f); })[0][2];
    return rows.filter(function (x) {
      return f(x) && (!V.s || x.s === V.s) && (!V.mc || (V.mc === "100" ? x.mc < 100 : V.mc === "300" ? x.mc >= 100 && x.mc < 300 : x.mc >= 300)) && (!q || (x.n + " " + x.c + " " + x.s).toLowerCase().indexOf(q) >= 0);
    });
  }
  var SEQ = [];   // 지금 걸러진 순서 전부 — 기업 창 이전·다음(cobar.js)
  function table() {
    var g = KEY[V.k], L = pick().sort(function (a, b) {
      var u = g(a), v = g(b); if (u == null || v == null) return (u == null) - (v == null);
      return (typeof u === "string" ? u.localeCompare(v) : u - v) * V.d || (b.mc || 0) - (a.mc || 0);
    });
    host.querySelector(".ls-n").innerHTML = "<b>" + L.length.toLocaleString("ko-KR") + "</b>곳";
    host.querySelectorAll("[data-f]").forEach(function (b) { b.setAttribute("aria-pressed", b.dataset.f === V.f); b.querySelector("i").textContent = pick(b.dataset.f).length; });
    var h = function (k, t, cls, rs) { return "<th" + (rs ? ' rowspan="2"' : "") + ' class="' + (cls || "") + '"' + (V.k === k ? ' aria-sort="' + (V.d < 0 ? "descending" : "ascending") + '"' : "") + '><button type="button" data-k="' + k + '">' + t + "</button></th>"; };
    var head = '<tr><th rowspan="2" class="st"></th>' + h("n", "종목", "l", 1) + h("mc", "시총<br>억엔", "", 1) + h("per", "PER<br>배", "", 1) +
      '<th class="g ge" colspan="3">최근 분기 <small>전년 대비 %</small></th><th class="g ge" colspan="' + (cols.length + 1) + '">분기 흐름 <small>전년 대비 %</small></th><th class="g gp" colspan="4">주가 <small>%</small></th>' + h("ld", "발표일", "v", 1) + "</tr>" +
      "<tr>" + h("r", "매출", "v") + h("o", "영업이익") + h("opm", "이익률") + '<th class="v"></th>' + cols.map(function (k) { return '<th class="c">' + k + "</th>"; }).join("") + h("tm", "1개월", "v") + h("ty", "연초") + h("c3", "3년") + "<th>흐름</th></tr>";
    SEQ = L.map(function (x) { return x.c; });
    var body = L.slice(0, V.n).map(function (x) {
      var on = opt.fav(x.c);
      return '<tr data-c="' + esc(x.c) + '"><td class="st"><button type="button" class="ls-star' + (on ? " on" : "") + '" data-s="' + esc(x.c) + '" aria-pressed="' + on + '" aria-label="즐겨찾기">' + (on ? "★" : "☆") + "</button></td>" +
        '<td class="l nm"><b><a class="ls-a" href="#jpsm/c/' + encodeURIComponent(x.c) + '">' + esc(x.n) + "</a></b><small>" + esc(x.c) + " · " + esc(x.s) + "</small></td>" +
        "<td>" + (x.mc == null ? "—" : Math.round(x.mc).toLocaleString("ko-KR")) + "</td><td>" + (x.per == null ? "—" : x.per.toFixed(1)) + "</td>" +
        '<td class="v kn">' + pc(x.r, null, 1) + '</td><td class="kn">' + pc(x.o, x.ot, 1) + "</td><td>" + (x.opm == null ? "—" : (x.opm < 0 ? "−" : "") + Math.abs(x.opm).toFixed(1) + "%") + (x.dm == null ? "" : '<small class="' + (x.dm >= 1 ? "up" : x.dm <= -1 ? "dn" : "") + '">' + (x.dm > 0 ? "+" : x.dm < 0 ? "−" : "") + Math.abs(x.dm).toFixed(1) + "%p</small>") + "</td>" +
        '<td class="v l ls-two ls-lab zw"><span>매출</span><span>이익</span></td>' +
        cols.map(function (k, i) { var r = x.by[k], w = function (j, a, b) { var q = x.by[cols[j]]; return q ? COFIN.wm(q[a] == null ? null : Math.round(q[a]), b ? q[b] : null) : null; }; return '<td class="ls-two zw' + (k === x.lq ? " last" : "") + '"><span>' + (r ? qc(r[2], null, w(i - 1, 2), w(i + 1, 2)) : "&nbsp;") + "</span><span>" + (r ? qc(r[5], r[6], w(i - 1, 5, 6), w(i + 1, 5, 6)) : "&nbsp;") + "</span></td>"; }).join("") +
        '<td class="v">' + pc(x.tm, null, 1) + "</td><td>" + pc(KEY.ty(x), null, 1) + "</td><td>" + pc(x.c3, null, 0) + "</td><td>" + spark(x.sp, x.c3) + "</td>" +
        '<td class="v">' + (x.ld ? (+x.ld.slice(5, 7)) + "/" + (+x.ld.slice(8)) : "—") + "<small>" + esc(x.lq || "") + "</small></td></tr>";
    }).join("");
    host.querySelector(".ls-x").innerHTML = L.length ? '<table class="ls-t"><thead>' + head + "</thead><tbody>" + body + "</tbody></table>" + (L.length > V.n ? '<button type="button" class="ls-more">' + (L.length - V.n) + "곳 더 보기</button>" : "") : '<p class="ls-e">조건에 맞는 회사가 없습니다.</p>';
    try { sessionStorage.setItem("jpsm-view", JSON.stringify(V)); } catch (e) {}
    top();
  }
  function top() { var f = host.querySelector(".ls-f"); if (f) host.querySelector(".ls-x").style.setProperty("--ls-top", (document.getElementById("topnav") || {}).offsetHeight + f.offsetHeight + "px"); }
  function draw() {
    var secs = {}; rows.forEach(function (x) { secs[x.s] = (secs[x.s] || 0) + 1; });
    var tb = rows.filter(FL[3][2]).length, R = D.rule;
    host.innerHTML = '<div class="ls"><header class="ls-h"><div><h1>일본 스몰캡 스크리닝</h1><p>PER ' + R.per_max + "배 미만, 시가총액 " + R.mc_max.toLocaleString("ko-KR") + "억 엔 미만인 일본 상장사. 주가 " + esc(D.asof || D.updated) + (D.fin_updated ? " · 실적 " + esc(D.fin_updated.slice(0, 10)) : "") + ' 기준</p></div><div class="ls-k"><div><b>' + rows.length + "</b><span>해당 종목</span></div><div><b>" + rows.filter(FL[1][2]).length + "</b><span>매출·이익 모두 증가</span></div><div><b>" + tb + "</b><span>흑자 전환</span></div></div></header>" +
      '<div class="ls-f"><div class="ls-seg">' + FL.map(function (f) { return '<button type="button" data-f="' + f[0] + '">' + f[1] + "<i></i></button>"; }).join("") + "</div>" +
      '<select data-v="s" aria-label="업종"><option value="">업종 전체</option>' + Object.keys(secs).sort(function (a, b) { return secs[b] - secs[a]; }).map(function (s) { return '<option value="' + esc(s) + '"' + (V.s === s ? " selected" : "") + ">" + esc(s) + " " + secs[s] + "</option>"; }).join("") + "</select>" +
      '<select data-v="mc" aria-label="시가총액">' + MC.map(function (m) { return '<option value="' + m[0] + '"' + (V.mc === m[0] ? " selected" : "") + ">" + m[1] + "</option>"; }).join("") + "</select>" +
      '<input type="search" placeholder="종목명 · 코드" aria-label="검색" value="' + esc(V.q) + '"><span class="ls-n"></span></div><div class="ls-x"></div>' +
      '<p class="ls-note">분기는 결산이 끝난 달을 달력 분기에 맞췄습니다(6~8월 결산 → 26.3Q). 영업이익 전년 대비는 카부탄 무료 구간인 최근 4개 분기까지만 나옵니다. –는 자료 없음. 원천: 카부탄 3개월 실적, 야후 주가.</p></div>';
    host.querySelectorAll("select[data-v]").forEach(function (s) { s.onchange = function () { V[s.dataset.v] = s.value; V.n = N; table(); }; });
    host.querySelector("input").oninput = function () { V.q = this.value; V.n = N; table(); };
    host.querySelector(".ls").onclick = function (e) {
      var t = e.target, b = t.closest("button,a");
      if (b && b.dataset.f) { V.f = b.dataset.f; V.n = N; table(); }
      else if (b && b.dataset.k) { if (V.k === b.dataset.k) V.d = -V.d; else { V.k = b.dataset.k; V.d = V.k === "n" || V.k === "per" ? 1 : -1; } table(); }
      else if (b && b.dataset.s) { var on = opt.toggle(b.dataset.s); b.classList.toggle("on", on); b.textContent = on ? "★" : "☆"; b.setAttribute("aria-pressed", on); }
      else if (b && b.classList.contains("ls-more")) { V.n += 200; table(); }
      else if (!b) { var r = t.closest("tr[data-c]"); if (r) location.hash = "jpsm/c/" + r.dataset.c; }
    };
    table();
  }
  window.addEventListener("resize", function () { if (host && host.querySelector(".ls-f") && window.JPSM.on) top(); });
  window.JPSM = { seq: function () { return SEQ; }, mount: function (el, data, o) { host = el; opt = o; if (D !== data) { D = data; prep(); } draw(); } };
})();
