/* wl.js — 트레이딩 → 「관심종목」 탭(#trd/wl). 2026-12-17 사용자:
   - 종목 = 사이트가 최근 10거래일 추천 상위 3에 올린 테마의 대장 2개(자동) + 내가 추가한 종목(이 기기에 저장)
   - 위: 큰 차트(최대 5년, 접기), 트레이딩뷰처럼 추세선·수평선을 직접 그음(종목마다 이 기기에 자동 저장)
   - 아래: 테마(줄)별 종목명·현재가·대비·등락률·10일선·10일선까지 %·RS. 테마 줄 누르면 그 테마로, 종목 누르면 위 차트
   - 맨 아래: 테마 스크리닝 기준(접었다 폄)
   데이터: data/kr/watch/index.json + c/<코드>.json(일봉 5년) — tools/build_watch.py, 평일 10·13·15·16시 GitHub Actions(:20). 장중엔 live.js(20분 지연)로 덮어씀.
   추가 종목은 data/kr/all(한국 전 종목, 평일 08·13·16시)의 종가로 계산 — 차트는 1년 종가 선. */
(function () {
  "use strict";
  var W = null, host = null, sel = null, ALL = null, RC = {}, AD = {}, LS = window.localStorage;
  var FMT = 2;   // 이 화면이 읽는 자료 형식(build_watch.py 의 "fmt") — 자료가 더 새 형식이면 한 번 새로고침
  var V = { n: 120, fold: false, tool: "cur" };
  function lsGet(k, d) { try { var v = LS.getItem(k); return v == null ? d : JSON.parse(v); } catch (e) { return d; } }
  function lsSet(k, v) { try { LS.setItem(k, JSON.stringify(v)); } catch (e) { } }
  V.n = lsGet("wl-n", 120); V.fold = lsGet("wl-fold", false); sel = lsGet("wl-sel", null);
  var ADD = lsGet("wl-add", []), DRAW = lsGet("wl-draw", {}), OFF = lsGet("wl-off", []);   // OFF = 우클릭으로 비활성화한 테마 id

  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }
  function cls(v) { return v == null ? "" : v > 0 ? "up" : v < 0 ? "dn" : ""; }
  function num(v, d) { if (v == null || isNaN(v)) return "—"; return (+v).toLocaleString("ko-KR", { minimumFractionDigits: d || 0, maximumFractionDigits: d || 0 }); }
  function pct(v, d) { if (v == null || isNaN(v)) return "—"; return (v > 0 ? "+" : v < 0 ? "−" : "") + Math.abs(+v).toFixed(d == null ? 2 : d) + "%"; }
  function md(d) { d = String(d || ""); return d.length >= 8 ? +d.slice(4, 6) + "/" + +d.slice(6, 8) : "—"; }
  function arrow(v) { return v > 0 ? "▲" : v < 0 ? "▼" : ""; }
  function st(root) { root.querySelectorAll("[data-st]").forEach(function (e) { e.style.cssText += ";" + e.getAttribute("data-st"); e.removeAttribute("data-st"); }); }
  function getJSON(p) { return fetch(p + "?t=" + Date.now(), { cache: "no-cache" }).then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); }); }
  function d2y(n) { var d = new Date(n * 864e5); return d.getUTCFullYear() * 10000 + (d.getUTCMonth() + 1) * 100 + d.getUTCDate(); }

  function togo(s) {   // 10일선까지 남은 % = 10일선 ÷ 지금가 − 1
    if (!s || s.ma10 == null) return "—"; var g = (s.ma10 / s.c - 1) * 100;
    return '<em class="wl-st ' + s.st + '">' + (s.st === "tch" ? "닿음" : s.st === "brk" ? "깨짐 " + pct(g, 1) : pct(g, 1)) + "</em>";
  }
  function SO(c) { return W.stocks[c] || AD[c]; }
  function rsOf(c, tid) { var s = W.stocks[c], r = s && s.rs || {}; if (tid && r[tid] != null) return r[tid]; var k = Object.keys(r); return k.length ? Math.max.apply(null, k.map(function (x) { return r[x]; })) : null; }
  function grpOf(c) { return W.groups.filter(function (g) { return g.codes.indexOf(c) >= 0; }); }
  function tlink(g) { return "#trd/t/" + encodeURIComponent(g.tid) + (g.live ? "" : "/s"); }

  /* ---------- 명령줄 + 시세 띠 ---------- */
  function topBar() {
    var m = W.market || {}, tr = W.trend || {};
    var tk = function (k, nm) { var x = m[k]; return x ? '<span class="wl-tk" data-wk="' + k + '"><em>' + nm + "</em><b>" + num(x.c, 2) + '</b><i class="' + cls(x.pct) + '">' + arrow(x.pct) + " " + pct(x.pct) + "</i></span>" : ""; };
    return '<div class="wl-cmd"><span class="wl-fn">WATCH</span><span class="wl-ti">KRX 관심종목 <small>추천 테마 대장 · 10일선</small></span><span class="wl-go">&lt;GO&gt;</span>' +
      '<span class="wl-stat ' + (W.live ? "live" : "") + '"><i></i>' + (W.live ? "장중 " : "종가 ") + esc(W.updated.slice(5).replace("-", "/")) + (W.live ? "" : " 받음") + '</span><span class="wl-lv" data-lvb>' + (window.KRLIVE ? KRLIVE.badge() : "") + "</span></div>" +
      '<div class="wl-tape">' + tk("KOSPI", "KOSPI") + tk("KOSDAQ", "KOSDAQ") +
      '<span class="wl-tk"><em>시장 추세</em><b class="' + (tr.score >= 55 ? "up" : tr.score < 35 ? "dn" : "") + '">' + (tr.score == null ? "—" : tr.score) + '</b><i>/100 ' + esc(tr.label || "") + "</i></span>" +
      '<span class="wl-tk"><em>테마 자료</em><b>' + esc((W.trade_upd || "").slice(5).replace("-", "/")) + "</b></span>" +
      '<span class="wl-tk"><em>다음 갱신</em><b>' + nextRun() + "</b><i>평일 10·13·15·16시</i></span></div>";
  }
  function nextRun() {
    var d = new Date(Date.now() + 9 * 3600e3), h = d.getUTCHours() + d.getUTCMinutes() / 60, wd = d.getUTCDay(), S = [10, 13, 15, 16];
    for (var i = 0; i < S.length; i++) if (wd >= 1 && wd <= 5 && h < S[i] + 0.4) return S[i] + ":20";
    return (wd === 5 || wd === 6 ? "월 " : "내일 ") + "10:00";
  }

  /* ---------- 위: 큰 차트 + 직접 긋는 선 ---------- */
  function sma(C, k) { var o = [], s = 0; for (var i = 0; i < C.length; i++) { s += C[i]; if (i >= k) s -= C[i - k]; o.push(i >= k - 1 ? s / k : null); } return o; }
  function nice(lo, hi, n) { var r = hi - lo || 1, stp = Math.pow(10, Math.floor(Math.log10(r / n))), e = r / n / stp; stp *= e >= 5 ? 10 : e >= 2 ? 5 : e >= 1 ? 2 : 1; var o = []; for (var v = Math.ceil(lo / stp) * stp; v <= hi + 1e-9; v += stp) o.push(v); return o; }
  function bars(R) {   // 1년 넘게 보면 주봉으로 묶음(이동평균은 일봉 값)
    var C = R.map(function (r) { return r[4]; }), M = { m10: sma(C, 10), m20: sma(C, 20), m60: sma(C, 60) };
    if (V.n <= 300) return { B: R.map(function (r, i) { return { d: r[0], o: r[1], h: r[2], l: r[3], c: r[4], v: r[5], m10: M.m10[i], m20: M.m20[i], m60: M.m60[i] }; }), wk: false };
    var B = [], key = function (d) { var y = Math.floor(d / 1e4), m = Math.floor(d / 100) % 100, dd = d % 100; return Math.floor((Date.UTC(y, m - 1, dd) / 864e5 + 3) / 7); };
    R.forEach(function (r, i) { var k = key(r[0]), b = B[B.length - 1];
      if (!b || b.k !== k) B.push({ k: k, d: r[0], o: r[1], h: r[2], l: r[3], c: r[4], v: r[5], m10: M.m10[i], m20: M.m20[i], m60: M.m60[i] });
      else { b.d = r[0]; b.h = Math.max(b.h, r[2]); b.l = Math.min(b.l, r[3]); b.c = r[4]; b.v += r[5]; b.m10 = M.m10[i]; b.m20 = M.m20[i]; b.m60 = M.m60[i]; } });
    return { B: B, wk: true };
  }
  var CH = null;   // 지금 그린 차트의 좌표 변환
  function paint() {
    var box = host && host.querySelector(".wl-cv"); if (!box || !RC[sel]) return;
    var R = RC[sel].rows, line = RC[sel].line, BB = bars(R), B = BB.B, n = B.length, Wd = Math.max(320, Math.floor(box.clientWidth));
    if (!n) { box.innerHTML = '<div class="wl-empty">일봉이 없습니다</div>'; return; }
    var N = Math.min(BB.wk ? Math.ceil(V.n / 5) : V.n, n), s0 = n - N, Hh = Wd < 560 ? 360 : Math.min(580, Math.max(420, Math.round(Wd * 0.4))), L = 6, Rr = Wd < 560 ? 62 : 74, T = 14, Bt = 22, VH = line ? 0 : Math.round(Hh * 0.14), pw = Wd - L - Rr, ph = Hh - T - Bt - VH - (VH ? 8 : 0), i;
    var lo = Infinity, hi = -Infinity;
    for (i = s0; i < n; i++) { lo = Math.min(lo, B[i].l); hi = Math.max(hi, B[i].h); ["m10", "m20", "m60"].forEach(function (k) { var v = B[i][k]; if (v != null) { lo = Math.min(lo, v); hi = Math.max(hi, v); } }); }
    var pad = (hi - lo) * 0.06 || 1; lo -= pad; hi += pad;
    var bw = pw / N, X = function (k) { return L + (k - s0 + 0.5) * bw; }, Y = function (v) { return T + (1 - (v - lo) / (hi - lo)) * ph; };
    var vmx = 1; for (i = s0; i < n; i++) vmx = Math.max(vmx, B[i].v); var vy0 = Hh - Bt, VY = function (v) { return vy0 - v / vmx * VH; };
    var idx = function (d) { if (d <= B[0].d) return 0; if (d >= B[n - 1].d) return n - 1; var a = 0, b = n - 1; while (a < b) { var m = (a + b) >> 1; if (B[m].d < d) a = m + 1; else b = m; } return a; };
    CH = { B: B, wk: BB.wk, n: n, s0: s0, L: L, T: T, pw: pw, ph: ph, Hh: Hh, Wd: Wd, Rr: Rr, bw: bw, X: X, Y: Y, lo: lo, hi: hi, idx: idx, vy0: vy0 };
    var g = "";
    nice(lo, hi, 7).forEach(function (v) { var y = Y(v).toFixed(1); g += '<line class="wl-gl" x1="' + L + '" x2="' + (Wd - Rr) + '" y1="' + y + '" y2="' + y + '"/><text class="wl-ax" x="' + (Wd - Rr + 7) + '" y="' + (+y + 4) + '">' + num(v) + "</text>"; });
    var lm = -1, ly = -1, every = N > 700 ? 12 : N > 200 ? 3 : 1;
    for (i = s0; i < n; i++) { var d = String(B[i].d), mo = +d.slice(4, 6), yr = +d.slice(0, 4); if (mo !== lm && i > s0 && (mo - 1) % every === 0) { var x = X(i).toFixed(1); g += '<line class="wl-gl v" x1="' + x + '" x2="' + x + '" y1="' + T + '" y2="' + vy0 + '"/><text class="wl-ax" x="' + (+x + 3) + '" y="' + (Hh - 6) + '">' + (yr !== ly || mo === 1 ? String(yr).slice(2) + "." : "") + mo + "월</text>"; ly = yr; } lm = mo; }
    var vb = "", cd = "", bwd = Math.max(1, Math.min(16, bw * 0.68));
    if (line) { var lp = ""; for (i = s0; i < n; i++) lp += (i === s0 ? "M" : "L") + X(i).toFixed(1) + " " + Y(B[i].c).toFixed(1); cd = '<path class="wl-cl" d="' + lp + '"/>'; }
    else for (i = s0; i < n; i++) {
      var r = B[i], c2 = r.c >= r.o ? "u" : "d", x0 = X(i);
      vb += '<rect class="wl-v ' + c2 + '" x="' + (x0 - bwd / 2).toFixed(1) + '" y="' + VY(r.v).toFixed(1) + '" width="' + bwd.toFixed(1) + '" height="' + Math.max(0.5, vy0 - VY(r.v)).toFixed(1) + '"/>';
      cd += '<line class="wl-wk ' + c2 + '" x1="' + x0.toFixed(1) + '" x2="' + x0.toFixed(1) + '" y1="' + Y(r.h).toFixed(1) + '" y2="' + Y(r.l).toFixed(1) + '"/>' +
        '<rect class="wl-cd ' + c2 + '" x="' + (x0 - bwd / 2).toFixed(1) + '" y="' + Y(Math.max(r.o, r.c)).toFixed(1) + '" width="' + bwd.toFixed(1) + '" height="' + Math.max(0.8, Math.abs(Y(r.o) - Y(r.c))).toFixed(1) + '"/>';
    }
    var path = function (k) { var p = "", on = false; for (var j = s0; j < n; j++) { var v = B[j][k]; if (v == null) { on = false; continue; } p += (on ? "L" : "M") + X(j).toFixed(1) + " " + Y(v).toFixed(1); on = true; } return p; };
    var tag = function (v, c) { if (v == null) return ""; var y = Y(v); if (y < T || y > T + ph) return ""; return '<rect class="wl-tg ' + c + '" x="' + (Wd - Rr + 1) + '" y="' + (y - 8).toFixed(1) + '" width="' + (Rr - 2) + '" height="16" rx="2"/><text class="wl-tt" x="' + (Wd - Rr + 7) + '" y="' + (y + 4).toFixed(1) + '">' + num(v) + "</text>"; };
    box.innerHTML = '<svg class="wl-svg t-' + V.tool + '" viewBox="0 0 ' + Wd + " " + Hh + '" width="' + Wd + '" height="' + Hh + '"><defs><clipPath id="wl-clip"><rect x="' + L + '" y="' + T + '" width="' + pw + '" height="' + ph + '"/></clipPath></defs>' +
      g + (VH ? '<line class="wl-gl base" x1="' + L + '" x2="' + (Wd - Rr) + '" y1="' + vy0 + '" y2="' + vy0 + '"/>' : "") + vb + cd +
      '<path class="wl-ma m60" d="' + path("m60") + '"/><path class="wl-ma m20" d="' + path("m20") + '"/><path class="wl-ma m10" d="' + path("m10") + '"/>' +
      tag(B[n - 1].m10, "m10") + tag(B[n - 1].c, "px") +
      '<g class="wl-x" visibility="hidden"><line class="wl-xv" y1="' + T + '" y2="' + vy0 + '"/><line class="wl-xh" x1="' + L + '" x2="' + (Wd - Rr) + '"/><rect class="wl-xb" x="' + (Wd - Rr + 1) + '" width="' + (Rr - 2) + '" height="16" rx="2"/><text class="wl-xt" x="' + (Wd - Rr + 7) + '"></text></g>' +
      '<rect class="wl-hit" x="' + L + '" y="' + T + '" width="' + pw + '" height="' + (vy0 - T) + '"/><g class="wl-dr" clip-path="url(#wl-clip)"></g></svg>';
    drawLines(); bindChart(box);
  }
  function drawLines(tmp) {   // 사용자가 그은 선(종목마다, 이 기기에 저장)
    var gEl = host.querySelector(".wl-dr"); if (!gEl || !CH) return;
    var h = "", ls = (DRAW[sel] || []).slice(); if (tmp) ls.push(tmp);
    ls.forEach(function (o, k) {
      var cl = o === tmp ? " tmp" : "";
      if (o.t === "hl") { var y = CH.Y(o.p).toFixed(1); h += '<g class="wl-ul' + cl + '" data-i="' + k + '"><line class="hit" x1="' + CH.L + '" x2="' + (CH.L + CH.pw) + '" y1="' + y + '" y2="' + y + '"/><line class="ln" x1="' + CH.L + '" x2="' + (CH.L + CH.pw) + '" y1="' + y + '" y2="' + y + '"/><text x="' + (CH.L + 6) + '" y="' + (y - 4) + '">' + num(o.p) + "</text></g>"; }
      else { var x1 = CH.X(CH.idx(o.a[0])), y1 = CH.Y(o.a[1]), x2 = CH.X(CH.idx(o.b[0])), y2 = CH.Y(o.b[1]), xe = x2, ye = y2;
        if (o.x && x2 !== x1) { xe = x2 > x1 ? CH.L + CH.pw : CH.L; ye = y1 + (y2 - y1) * (xe - x1) / (x2 - x1); }
        h += '<g class="wl-ul' + cl + '" data-i="' + k + '"><line class="hit" x1="' + x1.toFixed(1) + '" y1="' + y1.toFixed(1) + '" x2="' + xe.toFixed(1) + '" y2="' + ye.toFixed(1) + '"/><line class="ln" x1="' + x1.toFixed(1) + '" y1="' + y1.toFixed(1) + '" x2="' + xe.toFixed(1) + '" y2="' + ye.toFixed(1) + '"/>' +
          '<circle cx="' + x1.toFixed(1) + '" cy="' + y1.toFixed(1) + '" r="2.5"/><circle cx="' + x2.toFixed(1) + '" cy="' + y2.toFixed(1) + '" r="2.5"/></g>'; }
    });
    gEl.innerHTML = h;
    gEl.querySelectorAll(".wl-ul:not(.tmp)").forEach(function (u) { u.addEventListener("pointerdown", function (e) { if (V.tool !== "er") return; e.stopPropagation(); e.preventDefault(); DRAW[sel].splice(+u.dataset.i, 1); saveDraw(); drawLines(); }); });
  }
  function saveDraw() { if (DRAW[sel] && !DRAW[sel].length) delete DRAW[sel]; lsSet("wl-draw", DRAW); var c = host.querySelector(".wl-dcnt"); if (c) c.textContent = (DRAW[sel] || []).length ? "선 " + DRAW[sel].length + "개 · 자동 저장" : "선 없음"; }
  function bindChart(box) {
    var svg = box.querySelector("svg"), x = svg.querySelector(".wl-x"), rd = host.querySelector(".wl-rd"), B = CH.B, start = null;
    var P = function (e) { var b = svg.getBoundingClientRect(), px = (e.clientX - b.left) * (CH.Wd / b.width), py = (e.clientY - b.top) * (CH.Hh / b.height);
      var i = Math.max(0, Math.min(CH.n - 1, CH.s0 + Math.floor((px - CH.L) / CH.bw))); return { i: i, px: px, py: py, d: B[i].d, p: CH.lo + (1 - (py - CH.T) / CH.ph) * (CH.hi - CH.lo) }; };
    var show = function (i) { var r = B[i]; if (!r || !rd) return; var pc = i > 0 ? (r.c / B[i - 1].c - 1) * 100 : null, ln = RC[sel].line;
      rd.innerHTML = "<b>" + md(r.d) + (CH.wk ? " 주봉" : "") + "</b>" + (ln ? "" : " 시 " + num(r.o) + " 고 " + num(r.h) + " 저 " + num(r.l)) + ' 종 <em class="' + cls(pc) + '">' + num(r.c) + " " + pct(pc) + "</em>" + (r.v ? " 량 " + num(r.v) : "") +
        ' <span class="m10">10일 ' + num(r.m10) + '</span> <span class="m20">20일 ' + num(r.m20) + '</span> <span class="m60">60일 ' + num(r.m60) + "</span>"; };
    show(CH.n - 1);
    var hair = function (q) { var xx = CH.X(q.i).toFixed(1), inP = q.py >= CH.T && q.py <= CH.T + CH.ph;
      x.setAttribute("visibility", "visible"); x.querySelector(".wl-xv").setAttribute("x1", xx); x.querySelector(".wl-xv").setAttribute("x2", xx);
      [".wl-xh", ".wl-xb", ".wl-xt"].forEach(function (s) { x.querySelector(s).setAttribute("visibility", inP ? "visible" : "hidden"); });
      if (inP) { x.querySelector(".wl-xh").setAttribute("y1", q.py); x.querySelector(".wl-xh").setAttribute("y2", q.py); x.querySelector(".wl-xb").setAttribute("y", q.py - 8); x.querySelector(".wl-xt").setAttribute("y", q.py + 4); x.querySelector(".wl-xt").textContent = num(q.p); }
      show(q.i); };
    svg.addEventListener("pointermove", function (e) { var q = P(e); hair(q); if (start) drawLines({ t: "tl", a: [start.d, start.p], b: [q.d, q.p], x: V.tool === "ray" }); });
    svg.addEventListener("pointerleave", function () { if (start) return; x.setAttribute("visibility", "hidden"); show(CH.n - 1); });
    svg.querySelector(".wl-hit").addEventListener("pointerdown", function (e) {
      if (V.tool === "cur" || V.tool === "er") return; e.preventDefault(); var q = P(e);
      if (V.tool === "hl") { (DRAW[sel] = DRAW[sel] || []).push({ t: "hl", p: +q.p.toPrecision(6) }); saveDraw(); drawLines(); return; }
      start = q; try { svg.setPointerCapture(e.pointerId); } catch (er) { }
    });
    svg.addEventListener("pointerup", function (e) {
      if (!start) return; var q = P(e), s = start; start = null;
      if (Math.abs(q.px - s.px) + Math.abs(q.py - s.py) > 6 && q.d !== s.d) { (DRAW[sel] = DRAW[sel] || []).push({ t: "tl", a: [s.d, +s.p.toPrecision(6)], b: [q.d, +q.p.toPrecision(6)], x: V.tool === "ray" }); saveDraw(); }
      drawLines();
    });
  }
  var TOOLS = [["cur", "십자선"], ["tl", "추세선"], ["ray", "연장선"], ["hl", "수평선"], ["er", "지우개"]];
  function chartPanel() {
    var s = SO(sel); if (!s) return '<div class="wl-empty">아래에서 종목을 고르세요</div>';
    var gs = grpOf(sel);
    return '<div class="wl-ph"><div class="wl-pn"><b>' + esc(s.n) + "</b><small>" + sel + " · " + (s.m === "KQ" ? "코스닥" : "코스피") + "</small>" +
      gs.map(function (g) { return '<a class="wl-pg" href="' + tlink(g) + '">' + esc(g.name) + " ›</a>"; }).join("") + (!W.stocks[sel] ? '<span class="wl-pg mine">내가 추가</span>' : "") +
      '<button class="wl-co" type="button" data-c="' + sel + '">기업 창</button></div>' +
      '<div class="wl-pp"><b class="' + cls(s.chg) + '">' + num(s.c) + '</b><span class="' + cls(s.chg) + '">' + arrow(s.chg) + " " + num(Math.abs(s.chg)) + "  " + pct(s.pct) + '</span><span class="wl-p10">10일선 <b>' + num(s.ma10) + "</b> " + togo(s) + "</span>" +
      '<button class="wl-fold" type="button">' + (V.fold ? "차트 펴기 ▾" : "차트 접기 ▴") + "</button></div></div>" +
      (V.fold ? "" : '<div class="wl-cbar"><div class="wl-tools">' + TOOLS.map(function (t) { return '<button type="button" data-tool="' + t[0] + '"' + (V.tool === t[0] ? ' class="on"' : "") + ">" + t[1] + "</button>"; }).join("") +
        '<button type="button" class="wl-clr">모두 지우기</button><span class="wl-dcnt">' + ((DRAW[sel] || []).length ? "선 " + DRAW[sel].length + "개 · 자동 저장" : "선 없음") + "</span></div>" +
        '<div class="wl-lg"><span class="m10">10일선</span><span class="m20">20일선</span><span class="m60">60일선</span></div><div class="wl-rg">' +
        [[60, "3M"], [120, "6M"], [250, "1Y"], [750, "3Y"], [1250, "5Y"]].map(function (x) { return '<button type="button" data-n="' + x[0] + '"' + (V.n === x[0] ? ' class="on"' : "") + ">" + x[1] + "</button>"; }).join("") + "</div></div>" +
        '<div class="wl-rd"></div><div class="wl-cv"><div class="loading">차트 불러오는 중…</div></div>' + (!W.stocks[sel] ? '<p class="wl-cn">추가한 종목은 한국 전 종목 자료(평일 08·13·16시)의 1년 종가 선으로 그립니다.</p>' : ""));
  }
  function loadRows(c) {
    if (RC[c]) return Promise.resolve(RC[c]);
    if (W.stocks[c]) return getJSON("data/kr/watch/c/" + c + ".json").then(function (d) { return (RC[c] = { rows: d.rows }); });
    return getJSON("data/kr/all/co/" + c + ".json").then(function (d) { return (RC[c] = { line: true, rows: (d.px || []).map(function (p) { return [d2y(p[0]), p[1], p[1], p[1], p[1], 0]; }) }); });
  }
  function showChart() {
    var pn = host.querySelector(".wl-top"); if (!pn) return;
    pn.innerHTML = chartPanel(); st(pn);
    var fb = pn.querySelector(".wl-fold"); if (fb) fb.onclick = function () { V.fold = !V.fold; lsSet("wl-fold", V.fold); showChart(); };
    var co = pn.querySelector(".wl-co"); if (co) co.onclick = function () { if (window.KROpen) KROpen(co.dataset.c); };
    pn.querySelectorAll(".wl-rg button").forEach(function (b) { b.onclick = function () { V.n = +b.dataset.n; lsSet("wl-n", V.n); pn.querySelectorAll(".wl-rg button").forEach(function (x) { x.classList.toggle("on", x === b); }); paint(); }; });
    pn.querySelectorAll(".wl-tools [data-tool]").forEach(function (b) { b.onclick = function () { V.tool = b.dataset.tool; pn.querySelectorAll(".wl-tools [data-tool]").forEach(function (x) { x.classList.toggle("on", x === b); }); var sv = pn.querySelector(".wl-svg"); if (sv) sv.setAttribute("class", "wl-svg t-" + V.tool); }; });
    var clr = pn.querySelector(".wl-clr"); if (clr) clr.onclick = function () { if (!(DRAW[sel] || []).length || !confirm(SO(sel).n + "에 그은 선 " + DRAW[sel].length + "개를 모두 지울까요?")) return; delete DRAW[sel]; saveDraw(); drawLines(); };
    if (V.fold) return;
    var c = sel; loadRows(c).then(function () { if (c === sel) paint(); }).catch(function (e) { var b = pn.querySelector(".wl-cv"); if (b) b.innerHTML = '<div class="wl-empty">차트 자료를 못 불러왔습니다(' + esc(e.message) + ")</div>"; });
  }

  /* ---------- 아래: 테마별 종목 ---------- */
  function row(c, tid, mine) {
    var s = SO(c); if (!s) return "";
    var rs = mine ? null : rsOf(c, tid);
    return '<div class="wl-r' + (c === sel ? " on" : "") + '" data-c="' + c + '"' + (tid ? ' data-tid="' + esc(tid) + '"' : "") + (mine ? ' data-mine="1"' : "") + ' tabindex="0"><span class="wl-nm"><b>' + esc(s.n) + "</b><small>" + (s.m === "KQ" ? "KQ" : "KS") + "</small>" + (mine ? '<button class="wl-del" type="button" data-c="' + c + '" title="목록에서 빼기">×</button>' : "") + "</span>" +
      '<span class="' + cls(s.chg) + '">' + num(s.c) + '</span><span class="' + cls(s.chg) + '">' + arrow(s.chg) + " " + num(Math.abs(s.chg)) + '</span><span class="' + cls(s.pct) + '">' + pct(s.pct) + "</span>" +
      '<span class="wl-m10">' + num(s.ma10) + "</span><span>" + togo(s) + "</span>" +
      '<span class="wl-rs">' + (rs == null ? "—" : '<i data-st="--w:' + rs + '%"></i><b>' + rs + "</b>") + "</span></div>";
  }
  function list() {
    var h = '<div class="wl-lh"><span>종목명</span><span>현재가</span><span>대비</span><span>등락률</span><span>10일선</span><span>10일선까지</span><span>RS</span></div>';
    h += '<div class="wl-g mine"><span class="wl-gn">내가 추가</span><form class="wl-add"><input list="wl-dl" placeholder="종목명·코드 입력 후 Enter" autocomplete="off"><datalist id="wl-dl"></datalist><button type="submit">＋ 추가</button></form><span class="wl-gs">이 기기에 저장</span></div>';
    ADD.forEach(function (c) { h += row(c, null, true); });
    if (!ADD.length) h += '<div class="wl-none">아직 없음 — 위 칸에 종목을 넣으면 여기에 쌓입니다</div>';
    var grp = function (g, off) {
      var fresh = g.first && g.first >= W.mon;
      h += '<a class="wl-g' + (off ? " off" : "") + '" data-tid="' + esc(g.tid) + '" href="' + tlink(g) + '" title="' + esc(g.tname) + " 테마로 — 밸류체인·뉴스·현재 상황" + (g.exact ? "" : " · 대장은 지금 기준") + '"><span class="wl-gn">' + esc(g.name) + "</span>" +
        (fresh ? '<span class="wl-memo">이번 주 첫 테마</span>' : "") + (g.pick ? '<span class="wl-memo pk">오늘 추천 ' + g.pick + "</span>" : "") +
        '<span class="wl-gs">추천 ' + (g.pk || []).length + "회 · 최근 " + md((g.pk || []).slice(-1)[0]) + " · 이번 주 상위6 " + g.wk + "회" + (g.d1 != null ? ' · <b class="' + cls(g.d1) + '">' + pct(g.d1, 1) + "</b>" : "") + " <i>›</i></span></a>";
      g.codes.forEach(function (c) { h += row(c, g.tid); });
    };
    W.groups.forEach(function (g) { if (OFF.indexOf(g.tid) < 0) grp(g); });
    var offs = W.groups.filter(function (g) { return OFF.indexOf(g.tid) >= 0; });
    var main = '<div class="wl-list">' + h + "</div>"; h = "";
    offs.forEach(function (g) { grp(g, true); });
    return main + '<details class="wl-offs"' + (lsGet("wl-offo", false) ? " open" : "") + '><summary>비활성화한 테마 <b>' + offs.length + "</b>개 <small>우클릭 → 활성화하면 위로 돌아감</small></summary>" +
      (offs.length ? '<div class="wl-list">' + h + "</div>" : '<div class="wl-none">없음 — 위 테마 줄을 우클릭해 「비활성화」하면 여기로 옵니다</div>') + "</details>";
  }
  function addStock(q) {
    q = String(q || "").trim(); if (!q || !ALL) return null;
    var c = ALL[q] ? q : null, m = q.match(/\(([0-9A-Z]{6})\)\s*$/);
    if (!c && m && ALL[m[1]]) c = m[1];
    if (!c) { var ks = Object.keys(ALL), hit = ks.filter(function (k) { return ALL[k].n === q; }); if (!hit.length) hit = ks.filter(function (k) { return ALL[k].n.indexOf(q) >= 0; }); if (hit.length === 1) c = hit[0]; }
    if (!c) { alert("「" + q + "」 종목을 못 찾았습니다. 아래로 뜨는 목록에서 골라 주세요."); return null; }
    if (ADD.indexOf(c) < 0) ADD.unshift(c); lsSet("wl-add", ADD); sel = c; lsSet("wl-sel", c);
    return loadAdded().then(redraw);
  }
  function loadAll() { return ALL ? Promise.resolve(ALL) : getJSON("data/kr/all/index.json").then(function (d) { return (ALL = d.items || {}); }); }
  function loadAdded() {   // 추가 종목 = 한국 전 종목 자료로 지금가·10일선 계산
    var need = ADD.filter(function (c) { return !W.stocks[c] && !AD[c]; });
    if (!need.length) return Promise.resolve();
    return loadAll().then(function () { return Promise.all(need.map(function (c) {
      var it = ALL[c]; if (!it) return null;
      var base = { n: it.n, m: it.m, c: it.c, pct: it.d1, chg: it.d1 != null ? it.c - it.c / (1 + it.d1 / 100) : null, ma10: null, st: "na" };
      return loadRows(c).then(function (rc) {
        var C = rc.rows.map(function (r) { return r[4]; }), m10 = C.length >= 10 ? C.slice(-10).reduce(function (a, b) { return a + b; }, 0) / 10 : null, d10 = m10 ? (base.c / m10 - 1) * 100 : null;
        if (C.length >= 2) { base.c = C[C.length - 1]; base.chg = C[C.length - 1] - C[C.length - 2]; base.pct = (C[C.length - 1] / C[C.length - 2] - 1) * 100; d10 = m10 ? (base.c / m10 - 1) * 100 : null; }
        base.d = String(rc.rows[rc.rows.length - 1][0]); if (C.length >= 10) { base.s9 = C.slice(-9).reduce(function (a, b) { return a + b; }, 0); base.p9 = C.slice(-10, -1).reduce(function (a, b) { return a + b; }, 0); }
        base.ma10 = m10; base.d10 = d10; base.st = m10 == null ? "na" : base.c < m10 ? "brk" : d10 <= 3 ? "near" : "up"; AD[c] = base;
      }).catch(function () { AD[c] = base; });
    })); });
  }

  /* ---------- 맨 아래: 사용법(접었다 폄). 고르는 기준(규칙)은 사이트에 안 올림 — 2026-12-21 사용자 ---------- */
  function rules() {
    var it = [
      ["비활성화", "테마 줄을 우클릭(폰은 길게 누름) → 비활성화하면 맨 아래 「비활성화한 테마」 칸으로 내려감. 거기서 우클릭 → 활성화하면 되돌아옴. 이 기기에 저장."],
      ["갱신", "장중(평일 09:00~15:50)에는 TradingView 20분 지연 시세로 1분마다 현재가·대비·등락률·10일선 상태를 다시 계산(지수는 실시간). 일봉·차트·테마·대장 자료는 평일 10·13·15·16시(16시 = 종가). 내가 추가한 종목·차트에 그은 선은 이 기기(브라우저)에만 저장."]
    ];
    return '<details class="wl-sec wl-ref"' + (lsGet("wl-rule", false) ? " open" : "") + '><summary class="wl-sh"><span class="wl-fn">HELP</span><h2>사용법</h2><small>누르면 펼침</small></summary><dl>' +
      it.map(function (x) { return "<dt>" + esc(x[0]) + "</dt><dd>" + esc(x[1]) + "</dd>"; }).join("") + "</dl></details>";
  }

  /* ---------- 장중 시세(2026-12-22 사용자: 20분 지연이라도, 위에 표시) — live.js ---------- */
  function codesAll() { return Object.keys(W.stocks).concat(ADD); }
  function lv(c) {   // 사이트 자료(_b) 위에 지금 값을 얹음 — 10일선 = 앞 9거래일 종가 합(s9·p9) + 지금가
    var s = SO(c); if (!s) return;
    var b = s._b || (s._b = { c: s.c, chg: s.chg, pct: s.pct, ma10: s.ma10, d10: s.d10, st: s.st });
    var q = KRLIVE.q(c, { c: b.c, pct: b.pct, d: s.d || W.bar });
    if (!q) { s.c = b.c; s.chg = b.chg; s.pct = b.pct; s.ma10 = b.ma10; s.d10 = b.d10; s.st = b.st; return; }
    var m = q.nd ? (s.s9 != null ? (s.s9 + q.c) / 10 : null) : (s.p9 != null ? (s.p9 + q.c) / 10 : null);
    if (m == null) m = b.ma10;
    s.c = q.c; s.chg = q.chg; s.pct = q.pct; s.ma10 = m;
    if (m) { s.d10 = (q.c / m - 1) * 100; s.st = q.c < m ? "brk" : q.l != null && q.l <= m * 1.003 ? "tch" : s.d10 <= 3 ? "near" : "up"; }
  }
  function liveApply() {
    if (!window.KRLIVE || !W || !host) return;
    host.querySelectorAll("[data-lvb]").forEach(function (e) { e.innerHTML = KRLIVE.badge(); });
    codesAll().forEach(lv);
    host.querySelectorAll(".wl-r").forEach(function (r) {
      var t = document.createElement("div"); t.innerHTML = row(r.dataset.c, r.dataset.tid || null, r.dataset.mine === "1"); var n = t.firstElementChild; if (!n) return;
      for (var i = 1; i <= 5; i++) if (r.children[i] && n.children[i]) r.replaceChild(n.children[i].cloneNode(true), r.children[i]);
    });
    var pp = host.querySelector(".wl-pp");
    if (pp && SO(sel)) { var t = document.createElement("div"); t.innerHTML = chartPanel(); var np = t.querySelector(".wl-pp"); if (np) for (var i = 0; i < 3; i++) if (pp.children[i] && np.children[i]) pp.replaceChild(np.children[i].cloneNode(true), pp.children[i]); }
    ["KOSPI", "KOSDAQ"].forEach(function (k) { var q = KRLIVE.idx(k), e = host.querySelector('[data-wk="' + k + '"]'); if (!q || !e) return; e.querySelector("b").textContent = num(q.c, 2); var i = e.querySelector("i"); i.className = cls(q.pct); i.textContent = arrow(q.pct) + " " + pct(q.pct); });
  }
  function liveRun() { if (window.KRLIVE && W) KRLIVE.load(codesAll()).then(liveApply, liveApply); }

  /* ---------- 그리기·고르기 ---------- */
  var TABS = "";
  function pick(c, scroll) {
    if (!SO(c)) return; sel = c; lsSet("wl-sel", c);
    host.querySelectorAll(".wl-r").forEach(function (r) { r.classList.toggle("on", r.dataset.c === c); });
    showChart();
    if (scroll) { var t = host.querySelector(".wl-top"), b = t && t.getBoundingClientRect(); if (b && (b.top < 0 || b.top > innerHeight * 0.6)) t.scrollIntoView({ block: "start", behavior: "smooth" }); }
  }
  function redraw() {
    var y = window.scrollY;
    if (!sel || !SO(sel)) sel = ((W.groups[0] || { codes: [] }).codes[0]) || ADD[0];
    host.innerHTML = TABS + '<div class="wl">' + topBar() + '<div class="wl-top"></div>' + list() + rules() + "</div>";
    st(host);
    host.querySelectorAll(".wl-r").forEach(function (r) { r.onclick = function (e) { if (e.target.closest(".wl-del")) return; pick(r.dataset.c, true); }; r.onkeydown = function (e) { if (e.key === "Enter") pick(r.dataset.c, true); }; });
    host.querySelectorAll(".wl-del").forEach(function (b) { b.onclick = function () { ADD = ADD.filter(function (c) { return c !== b.dataset.c; }); delete AD[b.dataset.c]; lsSet("wl-add", ADD); redraw(); }; });
    host.querySelectorAll(".wl-g[data-tid]").forEach(function (a) { a.addEventListener("contextmenu", function (e) { e.preventDefault(); menu(e, a.dataset.tid, a.classList.contains("off")); }); });
    var oo = host.querySelector(".wl-offs"); if (oo) oo.addEventListener("toggle", function () { lsSet("wl-offo", oo.open); });
    var dt = host.querySelector(".wl-ref"); if (dt) dt.addEventListener("toggle", function () { lsSet("wl-rule", dt.open); });
    var f = host.querySelector(".wl-add"), inp = f.querySelector("input");
    inp.addEventListener("focus", function () { loadAll().then(function () { var dl = host.querySelector("#wl-dl"); if (dl && !dl.childElementCount) dl.innerHTML = Object.keys(ALL).map(function (k) { return '<option value="' + esc(ALL[k].n) + " (" + k + ')">'; }).join(""); }); }, { once: true });
    f.onsubmit = function (e) { e.preventDefault(); var v = inp.value; loadAll().then(function () { if (addStock(v)) inp.value = ""; }); };
    showChart();
    window.scrollTo(0, y);
    if (window.KRLIVE) { liveApply(); liveRun(); KRLIVE.every(liveRun); }
  }
  function menu(e, tid, off) {   // 테마 줄 우클릭 = 비활성화 / 활성화(이 기기에 저장)
    closeMenu(); var g = W.groups.filter(function (x) { return x.tid === tid; })[0]; if (!g) return;
    var m = document.createElement("div"); m.className = "wl-menu"; m.id = "wl-menu";
    m.innerHTML = "<em>" + esc(g.name) + '</em><button type="button" data-a="t">' + (off ? "활성화 — 목록으로 되돌리기" : "비활성화 — 아래 칸으로 내리기") + '</button><a href="' + tlink(g) + '">테마 화면으로 ›</a>';
    document.body.appendChild(m);
    var x = Math.min(e.clientX, innerWidth - m.offsetWidth - 8), y = Math.min(e.clientY, innerHeight - m.offsetHeight - 8);
    m.style.left = x + "px"; m.style.top = y + "px";
    m.querySelector("button").onclick = function () { OFF = off ? OFF.filter(function (t) { return t !== tid; }) : OFF.concat([tid]); lsSet("wl-off", OFF); closeMenu(); redraw(); };
    setTimeout(function () { document.addEventListener("pointerdown", outside, true); }, 0);
  }
  function outside(e) { var m = document.getElementById("wl-menu"); if (m && !m.contains(e.target)) closeMenu(); }
  function closeMenu() { var m = document.getElementById("wl-menu"); if (m) m.remove(); document.removeEventListener("pointerdown", outside, true); }
  window.addEventListener("hashchange", closeMenu); window.addEventListener("scroll", closeMenu, { passive: true });
  document.addEventListener("keydown", function (e) {   // ↑↓ = 위아래 종목, Esc = 그리기 도구 끄기
    if (!/^#trd\/wl/.test(location.hash) || !host || !W) return;
    var a = document.activeElement; if (a && (a.tagName === "INPUT" || a.tagName === "TEXTAREA")) return;
    if (e.key === "Escape" && document.getElementById("wl-menu")) { closeMenu(); return; }
    if (e.key === "Escape" && V.tool !== "cur") { V.tool = "cur"; showChart(); return; }
    if (e.key !== "ArrowDown" && e.key !== "ArrowUp") return;
    var rs = [].slice.call(host.querySelectorAll(".wl-r")), i = rs.findIndex(function (r) { return r.classList.contains("on"); });
    var j = Math.max(0, Math.min(rs.length - 1, i + (e.key === "ArrowDown" ? 1 : -1))); if (j === i) return;
    e.preventDefault(); pick(rs[j].dataset.c); rs[j].focus({ preventScroll: true });
  });
  var rt = null; window.addEventListener("resize", function () { clearTimeout(rt); rt = setTimeout(function () { if (W && host && host.querySelector(".wl-cv svg")) paint(); }, 150); });

  function show(h, fin, tabs) {
    host = h; TABS = tabs;
    host.innerHTML = tabs + '<div class="loading">불러오는 중…</div>';
    getJSON("data/kr/watch/index.json").then(function (d) { if ((d.fmt || 1) > FMT && !sessionStorage.getItem("wl-rl")) { sessionStorage.setItem("wl-rl", 1); location.reload(); return new Promise(function () { }); } W = d; return loadAdded().catch(function () { }); })
      .then(function () { redraw(); fin(function () { window.scrollTo(0, 0); }); })
      .catch(function (e) { host.innerHTML = tabs + '<div class="td-empty">관심종목 자료를 못 불러왔습니다(' + esc(e.message) + ") — Ctrl+Shift+R 로 새로고침해 보세요</div>"; });
  }
  window.WL = { show: show };
})();
