/* wl.js — 트레이딩 → 「관심종목」 탭(#trd/wl). 2026-12-17 사용자:
   첫 테마가 시장일 때 고른 대장들을 HTS 관심종목처럼(블룸버그 느낌) — 테마(노란 줄)별 종목명·현재가·대비·등락률·10일선·상대강도.
   노란 줄 누르면 그 테마로, 종목 누르면 일봉 차트(10·20·60일선, 손절가). 아래엔 스크리닝 기준을 작은 표로.
   매매 규칙 = 10일선 닿으면 사고, 10일선 깨지거나 -7%면 손절.
   데이터: data/kr/watch/index.json (tools/build_watch.py, 평일 08·10·14·16시 GitHub Actions). 종목 목록 = tools/watch_list.json */
(function () {
  "use strict";
  var W = null, host = null, sel = null, V = { n: 120 };
  try { V.n = +sessionStorage.getItem("wl-n") || 120; sel = sessionStorage.getItem("wl-sel"); } catch (e) { }

  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }
  function cls(v) { return v == null ? "" : v > 0 ? "up" : v < 0 ? "dn" : ""; }
  function num(v, d) { if (v == null || isNaN(v)) return "—"; return (+v).toLocaleString("ko-KR", { minimumFractionDigits: d || 0, maximumFractionDigits: d || 0 }); }
  function pct(v, d) { if (v == null || isNaN(v)) return "—"; return (v > 0 ? "+" : "") + (+v).toFixed(d == null ? 2 : d) + "%"; }
  function sg(v, d) { if (v == null || isNaN(v)) return "—"; return (v > 0 ? "+" : "") + num(v, d); }
  function eok(v) { if (v == null || isNaN(v)) return "—"; var a = Math.abs(v); return (v > 0 ? "+" : v < 0 ? "-" : "") + (a >= 1e4 ? (a / 1e4).toFixed(1) + "조" : a >= 100 ? Math.round(a) + "억" : a.toFixed(1) + "억"); }
  function md(d) { d = String(d || ""); return d.length >= 8 ? +d.slice(4, 6) + "/" + +d.slice(6, 8) : "—"; }
  function arrow(v) { return v > 0 ? "▲" : v < 0 ? "▼" : ""; }
  function st(root) { root.querySelectorAll("[data-st]").forEach(function (e) { e.style.cssText += ";" + e.getAttribute("data-st"); e.removeAttribute("data-st"); }); }
  function getJSON(p) { return fetch(p + "?t=" + Date.now(), { cache: "no-cache" }).then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); }); }
  function narrow() { return window.innerWidth < 980; }

  function togo(s) {   // 10일선까지 남은 % = 10일선 ÷ 지금가 − 1 (2026-12-17 사용자)
    if (s.ma10 == null) return "—"; var g = (s.ma10 / s.c - 1) * 100;
    return '<em class="wl-st ' + s.st + '">' + (s.st === "tch" ? "닿음" : s.st === "brk" ? "깨짐 " + pct(g, 1) : pct(g, 1)) + "</em>";
  }
  var STL = { tch: "닿음", near: "근처", up: "위", brk: "깨짐", na: "—" };
  function rsOf(c, tid) { var s = W.stocks[c], r = s && s.rs || {}; if (tid && r[tid] != null) return r[tid]; var k = Object.keys(r); return k.length ? Math.max.apply(null, k.map(function (x) { return r[x]; })) : null; }
  function grpOf(c) { return W.groups.filter(function (g) { return g.codes.indexOf(c) >= 0; }); }
  function tlink(g) { return "#trd/t/" + encodeURIComponent(g.tid) + (g.live ? "" : "/s"); }

  /* ---------- 위: 명령줄 + 시세 띠 ---------- */
  function topBar() {
    var m = W.market || {}, tr = W.trend || {};
    var tk = function (k, nm) { var x = m[k]; return x ? '<span class="wl-tk"><em>' + nm + "</em><b>" + num(x.c, 2) + '</b><i class="' + cls(x.pct) + '">' + arrow(x.pct) + " " + pct(x.pct) + "</i></span>" : ""; };
    var nx = nextRun();
    return '<div class="wl-cmd"><span class="wl-fn">WATCH</span><span class="wl-ti">KRX 관심종목 <small>첫 테마 · 대장 · 10일선</small></span><span class="wl-go">&lt;GO&gt;</span>' +
      '<span class="wl-stat ' + (W.live ? "live" : "") + '"><i></i>' + (W.live ? "장중 " : "종가 ") + esc(W.updated.slice(5).replace("-", "/")) + "</span></div>" +
      '<div class="wl-tape">' + tk("KOSPI", "KOSPI") + tk("KOSDAQ", "KOSDAQ") +
      '<span class="wl-tk"><em>시장 추세</em><b class="' + (tr.score >= 55 ? "up" : tr.score < 35 ? "dn" : "") + '">' + (tr.score == null ? "—" : tr.score) + '</b><i>/100 ' + esc(tr.label || "") + "</i></span>" +
      '<span class="wl-tk"><em>테마 자료</em><b>' + esc((W.trade_upd || "").slice(5).replace("-", "/")) + "</b></span>" +
      '<span class="wl-tk"><em>다음 갱신</em><b>' + esc(nx) + "</b><i>평일 08·10·14·16시</i></span></div>";
  }
  function nextRun() {
    var d = new Date(Date.now() + 9 * 3600e3), h = d.getUTCHours() + d.getUTCMinutes() / 60, wd = d.getUTCDay(), S = [8, 10, 14, 16];
    for (var i = 0; i < S.length; i++) if (wd >= 1 && wd <= 5 && h < S[i] + 0.25) return S[i] + ":00";
    return (wd === 5 || wd === 6 ? "월 " : "내일 ") + "08:00";
  }

  /* ---------- 왼쪽: 관심종목(HTS 처럼) ---------- */
  function list() {
    var h = '<div class="wl-lh"><span>종목명</span><span>현재가</span><span>대비</span><span>등락률</span><span>10일선</span><span>10일선까지</span><span>RS</span></div>';
    W.groups.forEach(function (g) {
      h += '<a class="wl-g" href="' + tlink(g) + '" title="' + esc(g.tname) + ' 테마로 — 밸류체인·뉴스·현재 상황"><span class="wl-gn">' + esc(g.name) + "</span>" +
        (g.memo ? '<span class="wl-memo">' + esc(g.memo) + "</span>" : "") + (g.star ? '<span class="wl-star">' + "★★★★★".slice(0, g.star) + "</span>" : "") +
        '<span class="wl-gs">' + (g.top6 ? "오늘 " + g.top6 + "위 · " : "") + "이번 주 " + g.wk + "회" + (g.d1 != null ? ' · <b class="' + cls(g.d1) + '">' + pct(g.d1, 1) + "</b>" : "") + ' <i>›</i></span></a>';
      g.codes.forEach(function (c) {
        var s = W.stocks[c]; if (!s) return;
        var rs = rsOf(c, g.tid), lead = g.lead && g.lead.indexOf(c) >= 0;
        h += '<div class="wl-r' + (c === sel ? " on" : "") + '" data-c="' + c + '" tabindex="0"><span class="wl-nm"><b>' + esc(s.n) + "</b><small>" + (s.m === "KQ" ? "KQ" : "KS") + "</small>" + (lead ? '<i class="wl-ld" title="지금 테마 대장(상대강도 상위 2)">대장</i>' : "") + "</span>" +
          '<span class="' + cls(s.chg) + '">' + num(s.c) + '</span><span class="' + cls(s.chg) + '">' + arrow(s.chg) + " " + num(Math.abs(s.chg)) + '</span><span class="' + cls(s.pct) + '">' + pct(s.pct) + "</span>" +
          '<span class="wl-m10">' + num(s.ma10) + "</span>" + '<span>' + togo(s) + "</span>" +
          '<span class="wl-rs">' + (rs == null ? "—" : '<i data-st="--w:' + rs + '%"></i><b>' + rs + "</b>") + "</span></div>";
      });
    });
    return '<div class="wl-list" role="listbox">' + h + "</div>";
  }

  /* ---------- 오른쪽: 차트 ---------- */
  function sma(C, k) { var o = [], s = 0; for (var i = 0; i < C.length; i++) { s += C[i]; if (i >= k) s -= C[i - k]; o.push(i >= k - 1 ? s / k : null); } return o; }
  function nice(lo, hi, n) { var r = hi - lo || 1, stp = Math.pow(10, Math.floor(Math.log10(r / n))), e = r / n / stp; stp *= e >= 5 ? 10 : e >= 2 ? 5 : e >= 1 ? 2 : 1; var o = []; for (var v = Math.ceil(lo / stp) * stp; v <= hi + 1e-9; v += stp) o.push(v); return o; }
  function chart(s) {
    var R = s.rows, n = R.length, C = R.map(function (r) { return r[4]; }), M = { m10: sma(C, 10), m20: sma(C, 20), m60: sma(C, 60) }, G = {};
    var draw = function (Wd) {
      var N = Math.min(V.n, n), s0 = n - N, Hh = Wd < 560 ? 320 : 420, L = 4, Rr = Wd < 560 ? 60 : 70, T = 12, B = 20, VH = Wd < 560 ? 46 : 62, pw = Wd - L - Rr, ph = Hh - T - B - VH - 8, i;
      var lo = Infinity, hi = -Infinity;
      for (i = s0; i < n; i++) { lo = Math.min(lo, R[i][3]); hi = Math.max(hi, R[i][2]); ["m10", "m20", "m60"].forEach(function (k) { var v = M[k][i]; if (v != null) { lo = Math.min(lo, v); hi = Math.max(hi, v); } }); }
      var stop = s.stop; if (stop && stop > lo - (hi - lo) * 0.25) lo = Math.min(lo, stop);
      var pad = (hi - lo) * 0.05 || 1; lo -= pad; hi += pad;
      var bw = pw / N, X = function (k) { return L + (k - s0 + 0.5) * bw; }, Y = function (v) { return T + (1 - (v - lo) / (hi - lo)) * ph; };
      var vmx = 1; for (i = s0; i < n; i++) vmx = Math.max(vmx, R[i][5]); var vy0 = Hh - B, VY = function (v) { return vy0 - v / vmx * VH; };
      G = { lo: lo, hi: hi, s0: s0, N: N, L: L, pw: pw, bw: bw, X: X, Y: Y, T: T, ph: ph, Hh: Hh, B: B, Wd: Wd, Rr: Rr };
      var g = "";
      nice(lo, hi, 6).forEach(function (v) { var y = Y(v).toFixed(1); g += '<line class="wl-gl" x1="' + L + '" x2="' + (Wd - Rr) + '" y1="' + y + '" y2="' + y + '"/><text class="wl-ax" x="' + (Wd - Rr + 6) + '" y="' + (+y + 4) + '">' + num(v) + "</text>"; });
      var lm = -1; for (i = s0; i < n; i++) { var d = String(R[i][0]), mo = +d.slice(4, 6); if (mo !== lm && i > s0) { var x = X(i).toFixed(1); g += '<line class="wl-gl v" x1="' + x + '" x2="' + x + '" y1="' + T + '" y2="' + vy0 + '"/><text class="wl-ax" x="' + (+x + 3) + '" y="' + (Hh - 5) + '">' + (mo === 1 ? d.slice(2, 4) + "." : "") + mo + "월</text>"; } lm = mo; }
      var vb = "", cd = "", bwd = Math.max(1, Math.min(14, bw * 0.66));
      for (i = s0; i < n; i++) {
        var r = R[i], up = r[4] >= r[1], x0 = X(i), c2 = up ? "u" : "d";
        vb += '<rect class="wl-v ' + c2 + '" x="' + (x0 - bwd / 2).toFixed(1) + '" y="' + VY(r[5]).toFixed(1) + '" width="' + bwd.toFixed(1) + '" height="' + Math.max(0.5, vy0 - VY(r[5])).toFixed(1) + '"/>';
        cd += '<line class="wl-wk ' + c2 + '" x1="' + x0.toFixed(1) + '" x2="' + x0.toFixed(1) + '" y1="' + Y(r[2]).toFixed(1) + '" y2="' + Y(r[3]).toFixed(1) + '"/>' +
          '<rect class="wl-cd ' + c2 + '" x="' + (x0 - bwd / 2).toFixed(1) + '" y="' + Y(Math.max(r[1], r[4])).toFixed(1) + '" width="' + bwd.toFixed(1) + '" height="' + Math.max(0.8, Math.abs(Y(r[1]) - Y(r[4]))).toFixed(1) + '"/>';
      }
      var path = function (a) { var p = "", on = false; for (var k = s0; k < n; k++) { if (a[k] == null) { on = false; continue; } p += (on ? "L" : "M") + X(k).toFixed(1) + " " + Y(a[k]).toFixed(1); on = true; } return p; };
      var lines = '<path class="wl-ma m60" d="' + path(M.m60) + '"/><path class="wl-ma m20" d="' + path(M.m20) + '"/><path class="wl-ma m10" d="' + path(M.m10) + '"/>';
      var tag = function (v, c, t) { var y = Y(v); if (y < T || y > T + ph) return ""; return '<rect class="wl-tg ' + c + '" x="' + (Wd - Rr + 1) + '" y="' + (y - 8).toFixed(1) + '" width="' + (Rr - 2) + '" height="16" rx="2"/><text class="wl-tt ' + c + '" x="' + (Wd - Rr + 6) + '" y="' + (y + 4).toFixed(1) + '">' + (t || num(v)) + "</text>"; };
      var stopL = stop ? '<line class="wl-stop" x1="' + L + '" x2="' + (Wd - Rr) + '" y1="' + Y(stop).toFixed(1) + '" y2="' + Y(stop).toFixed(1) + '"/><text class="wl-stt" x="' + (L + 6) + '" y="' + (Y(stop) - 5).toFixed(1) + '">손절가(10일선 −7%) ' + num(stop) + "</text>" : "";
      return '<svg class="wl-svg" viewBox="0 0 ' + Wd + " " + Hh + '" width="' + Wd + '" height="' + Hh + '">' + g + '<line class="wl-gl base" x1="' + L + '" x2="' + (Wd - Rr) + '" y1="' + vy0 + '" y2="' + vy0 + '"/>' + vb + cd + lines + stopL +
        tag(M.m10[n - 1], "m10") + tag(C[n - 1], "px") +
        '<g class="wl-x" visibility="hidden"><line class="wl-xv" y1="' + T + '" y2="' + vy0 + '"/><line class="wl-xh" x1="' + L + '" x2="' + (Wd - Rr) + '"/><rect class="wl-xb" x="' + (Wd - Rr + 1) + '" width="' + (Rr - 2) + '" height="16" rx="2"/><text class="wl-xt" x="' + (Wd - Rr + 6) + '"></text></g>' +
        '<rect class="wl-hit" x="' + L + '" y="' + T + '" width="' + pw + '" height="' + (vy0 - T) + '"/></svg>';
    };
    var bind = function (el) {
      var svg = el.querySelector("svg"), x = svg.querySelector(".wl-x"), rd = host.querySelector(".wl-rd");
      var show = function (i) {
        var r = R[i]; if (!r || !rd) return; var pc = i > 0 ? (r[4] / R[i - 1][4] - 1) * 100 : null;
        rd.innerHTML = "<b>" + md(r[0]) + "</b> 시 " + num(r[1]) + " 고 " + num(r[2]) + " 저 " + num(r[3]) + ' 종 <em class="' + cls(pc) + '">' + num(r[4]) + " " + pct(pc) + "</em> 량 " + num(r[5]) +
          ' <span class="m10">10일 ' + num(M.m10[i]) + '</span> <span class="m20">20일 ' + num(M.m20[i]) + '</span> <span class="m60">60일 ' + num(M.m60[i]) + "</span>";
      };
      show(n - 1);
      svg.addEventListener("mousemove", function (e) {
        var b = svg.getBoundingClientRect(), px = (e.clientX - b.left) * (G.Wd / b.width), py = (e.clientY - b.top) * (G.Hh / b.height);
        var i = Math.max(G.s0, Math.min(n - 1, G.s0 + Math.floor((px - G.L) / G.bw))); var xx = G.X(i).toFixed(1);
        x.setAttribute("visibility", "visible"); x.querySelector(".wl-xv").setAttribute("x1", xx); x.querySelector(".wl-xv").setAttribute("x2", xx);
        var inP = py >= G.T && py <= G.T + G.ph; x.querySelector(".wl-xh").setAttribute("visibility", inP ? "visible" : "hidden"); x.querySelector(".wl-xb").setAttribute("visibility", inP ? "visible" : "hidden"); x.querySelector(".wl-xt").setAttribute("visibility", inP ? "visible" : "hidden");
        if (inP) { x.querySelector(".wl-xh").setAttribute("y1", py); x.querySelector(".wl-xh").setAttribute("y2", py); x.querySelector(".wl-xb").setAttribute("y", py - 8); x.querySelector(".wl-xt").setAttribute("y", py + 4); x.querySelector(".wl-xt").textContent = num(yinv(py)); }
        show(i);
      });
      svg.addEventListener("mouseleave", function () { x.setAttribute("visibility", "hidden"); show(n - 1); });
    };
    function yinv(py) { return G.lo + (1 - (py - G.T) / G.ph) * (G.hi - G.lo); }
    return TA.lazy(draw, bind);
  }
  function panel(c) {
    var s = W.stocks[c]; if (!s) return '<div class="wl-empty">왼쪽에서 종목을 고르세요</div>';
    var gs = grpOf(c), kv = function (k, v, c2) { return '<div class="wl-kv"><em>' + k + "</em><b" + (c2 ? ' class="' + c2 + '"' : "") + ">" + v + "</b></div>"; };
    return '<div class="wl-ph"><div class="wl-pn"><b>' + esc(s.n) + "</b><small>" + c + " · " + (s.m === "KQ" ? "코스닥" : "코스피") + "</small>" +
      gs.map(function (g) { return '<a class="wl-pg" href="' + tlink(g) + '">' + esc(g.name) + " ›</a>"; }).join("") + '<button class="wl-co" type="button" data-c="' + c + '">기업 창</button></div>' +
      '<div class="wl-pp"><b class="' + cls(s.chg) + '">' + num(s.c) + '</b><span class="' + cls(s.chg) + '">' + arrow(s.chg) + " " + num(Math.abs(s.chg)) + "  " + pct(s.pct) + "</span><small>" + md(s.d) + (W.live ? " 장중" : " 종가") + "</small></div></div>" +
      '<div class="wl-kvs">' + kv("상태", '<em class="wl-st ' + s.st + '">' + STL[s.st] + "</em>") + kv("10일선 · 까지", num(s.ma10) + " " + togo(s)) + kv("20일선", num(s.ma20) + ' <i class="' + cls(s.d20) + '">' + pct(s.d20, 1) + "</i>") +
      kv("손절가 −7%", num(s.stop), "dn") + kv("최근 10일선 닿음", md(s.lt)) + kv("52주 고가", num(s.hi) + ' <i class="' + cls(s.off) + '">' + pct(s.off, 1) + "</i>") +
      kv("거래량 배수", s.vr == null ? "—" : s.vr.toFixed(2) + "×", s.vr >= 2 ? "up" : "") + kv("거래대금", eok(s.amt).replace("+", "")) + kv("외국인 5일", eok(s.f5), cls(s.f5)) + kv("기관 5일", eok(s.i5), cls(s.i5)) +
      kv("20일 수익률", pct(s.r20, 1), cls(s.r20)) + kv("지수 대비 20일", (s.rsx == null ? "—" : (s.rsx > 0 ? "+" : "") + s.rsx.toFixed(1) + "%p"), cls(s.rsx)) + "</div>" +
      '<div class="wl-cbar"><div class="wl-lg"><span class="m10">10일선</span><span class="m20">20일선</span><span class="m60">60일선</span><span class="stp">손절가</span></div><div class="wl-rg">' +
      [[60, "3M"], [120, "6M"], [250, "1Y"]].map(function (x) { return '<button type="button" data-n="' + x[0] + '"' + (V.n === x[0] ? ' class="on"' : "") + ">" + x[1] + "</button>"; }).join("") + "</div></div>" +
      '<div class="wl-rd"></div>' + chart(s);
  }

  /* ---------- 아래: 기준 표(DB) ---------- */
  function checks(c) {
    var s = W.stocks[c], gs = grpOf(c), rs = rsOf(c);
    var alive = gs.some(function (g) { return g.top6 || g.pick || g.wk >= 2; }), lead = gs.some(function (g) { return g.lead && g.lead.indexOf(c) >= 0; }) || rs >= 60;
    return [alive, lead, s.st !== "brk" && s.st !== "na", s.st === "tch" || s.st === "near", s.d20 > 0, s.nh20, (s.f5 || 0) + (s.i5 || 0) > 0, s.rsx > 0];
  }
  var CK = ["테마 살아있음", "대장", "10일선 위", "매수 자리", "20일선 위", "20일 신고가", "외인+기관 5일 +", "지수보다 강함"];
  function db() {
    var seen = {}, rows = "";
    W.groups.forEach(function (g) { g.codes.forEach(function (c) { if (seen[c] || !W.stocks[c]) return; seen[c] = 1; var s = W.stocks[c], k = checks(c), ok = k.filter(Boolean).length;
      rows += '<tr data-c="' + c + '"><td class="nm">' + esc(s.n) + "</td><td>" + grpOf(c).map(function (x) { return esc(x.name); }).join(" · ") + '</td><td class="ok"><b data-st="--w:' + Math.round(ok / k.length * 100) + '%">' + ok + "/" + k.length + "</b></td>" +
        k.map(function (v) { return '<td class="ck ' + (v ? "y" : "n") + '">' + (v ? "●" : "·") + "</td>"; }).join("") +
        '<td class="num"><em class="wl-st ' + s.st + '">' + STL[s.st] + '</em></td><td class="num">' + num(s.ma10) + '</td><td class="num">' + togo(s) + '</td><td class="num ' + cls(s.d20) + '">' + pct(s.d20, 1) + '</td><td class="num">' + num(s.stop) + '</td><td class="num">' + md(s.lt) + "</td>" +
        '<td class="num ' + cls(s.off) + '">' + pct(s.off, 1) + '</td><td class="num">' + (s.nh20 ? s.nhd + "일 전" : "—") + '</td><td class="num">' + (s.vr == null ? "—" : s.vr.toFixed(2) + "×") + '</td><td class="num">' + eok(s.amt).replace("+", "") + "</td>" +
        '<td class="num ' + cls(s.f5) + '">' + eok(s.f5) + '</td><td class="num ' + cls(s.i5) + '">' + eok(s.i5) + '</td><td class="num ' + cls(s.r5) + '">' + pct(s.r5, 1) + '</td><td class="num ' + cls(s.r20) + '">' + pct(s.r20, 1) + '</td><td class="num ' + cls(s.rsx) + '">' + (s.rsx == null ? "—" : (s.rsx > 0 ? "+" : "") + s.rsx.toFixed(1)) + '</td><td class="num">' + (rsOf(c) == null ? "—" : rsOf(c)) + "</td></tr>";
    }); });
    var th = ["종목", "테마", "통과"].concat(CK).concat(["상태", "10일선", "10일선까지", "20일선", "손절가", "10일선 닿은 날", "52주고 대비", "20일 신고가", "거래량×", "거래대금", "외국인 5일", "기관 5일", "5일", "20일", "지수 대비 %p", "RS"]);
    var trs = W.groups.map(function (g) {
      return "<tr><td class=\"nm\"><a href=\"" + tlink(g) + "\">" + esc(g.name) + "</a></td><td>" + esc(g.tname) + (g.live ? "" : " <small>(트레이딩 테마 밖 · 현재 상황만)</small>") + '</td><td class="num">' + (g.score == null ? "—" : g.score) + '</td><td class="num">' + (g.rank ? g.rank + "/" + g.nth : "—") + '</td><td class="num">' + (g.top6 || "—") + '</td><td class="num">' + (g.pick || "—") + '</td><td class="num">' + g.wk + "회</td>" +
        '<td class="num">' + md(g.first) + '</td><td class="num ' + cls(g.d1) + '">' + pct(g.d1, 1) + '</td><td class="num ' + cls(g.w1) + '">' + pct(g.w1, 1) + "</td><td>" + (g.lead || []).map(function (c) { return esc((W.stocks[c] || {}).n || c); }).join(" · ") + "</td><td>" + esc(g.memo || "") + "</td></tr>";
    }).join("");
    var R = W.rules || {};
    var crit = [["테마 살아있음", "오늘 상위 6에 있거나 오늘 추천 3에 들었거나 이번 주(월~금) 상위 6에 2번 이상"], ["대장", "지금 테마 대장(상대강도 상위 2)이거나 테마 안 RS 60 이상"], ["10일선 위", "지금가가 10일선 위 — 아래면 규칙상 손절"],
      ["매수 자리", "오늘 10일선에 닿았거나 10일선 위 3% 안"], ["20일선 위", "지금가가 20일선 위"], ["20일 신고가", "최근 20거래일 안에 52주 신고가를 넘은 날이 있음"], ["외인+기관 5일 +", "외국인+기관 최근 5일 순매수 합이 플러스(억원, 종가 환산)"], ["지수보다 강함", "20일 수익률이 코스피/코스닥보다 높음"]];
    return '<section class="wl-sec"><div class="wl-sh"><span class="wl-fn">SCRN</span><h2>기준 체크</h2><small>종목마다 스크리닝 기준 통과 여부 · ● 통과 · 숫자는 ' + esc(W.updated.slice(5)) + " 기준 · 행을 누르면 위 차트</small></div>" +
      '<div class="wl-tw"><table class="wl-db"><thead><tr>' + th.map(function (t, i) { return "<th" + (i > 2 ? ' class="num"' : "") + ">" + esc(t) + "</th>"; }).join("") + "</tr></thead><tbody>" + rows + "</tbody></table></div></section>" +
      '<section class="wl-sec"><div class="wl-sh"><span class="wl-fn">THME</span><h2>테마 상태</h2><small>노란 줄 테마 · 점수·순위는 트레이딩 추천 점수(' + esc((W.trade_upd || "").slice(5)) + ")</small></div>" +
      '<div class="wl-tw"><table class="wl-db"><thead><tr>' + ["테마", "트레이딩 테마", "점수", "순위", "오늘 상위 6", "오늘 추천", "이번 주 상위 6", "처음 든 날(최근 20일)", "오늘", "1주", "대장(지금 기준)", "메모"].map(function (t, i) { return "<th" + (i > 1 && i < 10 ? ' class="num"' : "") + ">" + t + "</th>"; }).join("") + "</tr></thead><tbody>" + trs + "</tbody></table></div></section>" +
      '<section class="wl-sec wl-ref"><div class="wl-sh"><span class="wl-fn">RULE</span><h2>규칙 · 기준 정의</h2></div><dl>' +
      '<dt class="hl">내 매매 규칙</dt><dd class="hl">' + esc(R.my) + "</dd><dt>10일선</dt><dd>" + esc(R.ma) + "</dd><dt>손절가</dt><dd>" + esc(R.stop) + "</dd><dt>상태</dt><dd>" + esc(R.st) + "</dd>" +
      crit.map(function (x) { return "<dt>" + x[0] + "</dt><dd>" + x[1] + "</dd>"; }).join("") +
      "<dt>RS</dt><dd>" + esc(R.rs) + "</dd><dt>지수 대비</dt><dd>" + esc(R.rsx) + "</dd><dt>추천 점수</dt><dd>" + esc(R.pick) + "</dd><dt>상위 6</dt><dd>" + esc(R.top6) + "</dd><dt>시장 추세</dt><dd>" + esc(R.trend) + "</dd><dt>백테스트</dt><dd>" + esc(R.bt) + ' <a href="#trd/bt">백테스트 결과 ›</a></dd>' +
      "<dt>갱신</dt><dd>평일 08·10·14·16시(한국 시간)에 주가를 다시 받음. 08시는 전날 종가, 10·14시는 그 시각 장중 가격, 16시는 오늘 종가. 테마 점수·상대강도는 08·13·16시 트레이딩 갱신분. 종목 목록은 tools/watch_list.json — 바꾸려면 말해 주세요.</dd></dl></section>";
  }

  /* ---------- 그리기·고르기 ---------- */
  function pick(c, scroll) {
    if (!W.stocks[c]) return; sel = c; try { sessionStorage.setItem("wl-sel", c); } catch (e) { }
    host.querySelectorAll(".wl-r").forEach(function (r) { r.classList.toggle("on", r.dataset.c === c); });
    var pn = host.querySelector(".wl-pnl"); pn.innerHTML = panel(c); st(pn);
    var row = host.querySelector('.wl-r[data-c="' + c + '"]');
    if (narrow() && row) row.after(pn); else host.querySelector(".wl-right").appendChild(pn);
    TA.mount(pn); bindPanel(pn);
    if (scroll && narrow() && row) row.scrollIntoView({ block: "start", behavior: "smooth" });
  }
  function bindPanel(pn) {
    pn.querySelectorAll(".wl-rg button").forEach(function (b) { b.onclick = function () { V.n = +b.dataset.n; try { sessionStorage.setItem("wl-n", V.n); } catch (e) { } pick(sel); }; });
    var co = pn.querySelector(".wl-co"); if (co) co.onclick = function () { if (window.KROpen) KROpen(co.dataset.c); };
  }
  function render(fin, tabs) {
    var first = W.groups.length && W.groups[0].codes[0];
    if (!sel || !W.stocks[sel]) sel = first;
    host.innerHTML = tabs + '<div class="wl">' + topBar() + '<div class="wl-main"><div class="wl-left">' + list() + '</div><div class="wl-right"><div class="wl-pnl"></div></div></div>' + db() + "</div>";
    st(host);
    host.querySelectorAll(".wl-r").forEach(function (r) { r.onclick = function () { pick(r.dataset.c, true); }; r.onkeydown = function (e) { if (e.key === "Enter") pick(r.dataset.c, true); }; });
    host.querySelectorAll(".wl-db tr[data-c]").forEach(function (r) { r.onclick = function () { pick(r.dataset.c); var p = host.querySelector(".wl-pnl"); if (p) p.scrollIntoView({ block: "start", behavior: "smooth" }); }; });
    pick(sel);
    fin(function () { window.scrollTo(0, 0); });
  }
  // ↑↓ = 위아래 종목(HTS 처럼)
  document.addEventListener("keydown", function (e) {
    if (!/^#trd\/wl/.test(location.hash) || !host || !W || (e.key !== "ArrowDown" && e.key !== "ArrowUp")) return;
    var a = document.activeElement; if (a && (a.tagName === "INPUT" || a.tagName === "TEXTAREA")) return;
    var rs = [].slice.call(host.querySelectorAll(".wl-r")), i = rs.findIndex(function (r) { return r.classList.contains("on"); });
    var j = Math.max(0, Math.min(rs.length - 1, i + (e.key === "ArrowDown" ? 1 : -1))); if (j === i) return;
    e.preventDefault(); pick(rs[j].dataset.c); rs[j].focus({ preventScroll: true });
  });
  var lw = narrow(); window.addEventListener("resize", function () { if (W && host && host.querySelector(".wl") && narrow() !== lw) { lw = narrow(); pick(sel); } });

  function show(h, fin, tabs) {
    host = h;
    host.innerHTML = tabs + '<div class="loading">불러오는 중…</div>';
    getJSON("data/kr/watch/index.json").then(function (d) { W = d; render(fin, tabs); })
      .catch(function (e) { host.innerHTML = tabs + '<div class="td-empty">관심종목 자료를 못 불러왔습니다(' + esc(e.message) + ")</div>"; });
  }
  window.WL = { show: show };
})();
