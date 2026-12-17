/* trd.js — 200억 「트레이딩」 탭(#trd). 2026-12-11 사용자: 한국 테마(로봇·지주사·AI 소프트웨어 + 최근 거래량 튄 테마)를
   밸류체인별로 보고, 오늘 어디가 좋았는지 한눈에, 들어가면 기업·뉴스(시기별), 상대강도로 대장 2개, 매일 추천 테마 카드.
   데이터: data/kr/trade/(tools/build_trade.py, 평일 장 마감 후 tools/kr_trade.bat).
   주소: #trd  ·  #trd/t/<테마>  ·  #trd/t/<테마>/c/<종목>(행 펼침)  ·  #trd/t/<테마>/n/<YYYY-MM>(뉴스 달) */
(function () {
  "use strict";
  var BASE = "data/kr/trade/";
  var D = null, PK = null, MK = null, TR = null, IX = null, KA = null, T = {}, NW = {}, THA = {};
  var V = { heat: "d1", sort: "rs", nf: "all", q: "", tr: 130, bn: 100 };
  var host = null;

  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }
  function getJSON(p) { return fetch(p + "?t=" + Date.now(), { cache: "no-cache" }).then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); }); }
  function cls(v) { return v == null ? "" : v > 0 ? "up" : v < 0 ? "dn" : ""; }
  function pct(v, d) { if (v == null || isNaN(v)) return "—"; return (v > 0 ? "+" : "") + v.toFixed(d == null ? 1 : d) + "%"; }
  function P(v, d) { return '<span class="' + cls(v) + '">' + pct(v, d) + "</span>"; }
  function won(v) { if (v == null) return "—"; return Math.round(v).toLocaleString("ko-KR"); }
  function eok(v, sign) {   // 억원 → "1.2조" / "345억"
    if (v == null || isNaN(v)) return "—";
    var a = Math.abs(v), s = sign && v > 0 ? "+" : v < 0 ? "-" : "";
    if (a >= 10000) return s + (a / 10000).toFixed(a >= 100000 ? 0 : 1) + "조";
    return s + Math.round(a).toLocaleString("ko-KR") + "억";
  }
  function E(v) { return '<span class="' + cls(v) + '">' + eok(v, true) + "</span>"; }
  function ymd(s) { return s ? s.slice(0, 4) + "." + s.slice(4, 6) + "." + s.slice(6, 8) : ""; }
  function dday(n) { var d = new Date(Date.UTC(1970, 0, 1) + n * 864e5); return d; }
  function md(n) { var d = dday(n); return (d.getUTCMonth() + 1) + "/" + d.getUTCDate(); }
  function ymdN(n) { var d = dday(n); return d.getUTCFullYear() + "." + ("0" + (d.getUTCMonth() + 1)).slice(-2) + "." + ("0" + d.getUTCDate()).slice(-2); }
  function th(id) { for (var i = 0; i < D.themes.length; i++) if (D.themes[i].id === id) return D.themes[i]; return null; }
  function heatBg(v, k) {   // 수익률 → 배경 세기(빨강=오름, 파랑=내림 — 한국 관례)
    if (v == null) return "var(--td-h0)";
    var cap = k === "d1" ? 6 : k === "w1" ? 15 : 30, a = Math.min(1, Math.abs(v) / cap);
    return v >= 0 ? "rgba(214,48,64," + (0.08 + a * 0.62).toFixed(3) + ")" : "rgba(52,96,204," + (0.08 + a * 0.62).toFixed(3) + ")";
  }
  function heatTx(v, k) { var cap = k === "d1" ? 6 : k === "w1" ? 15 : 30; return v != null && Math.abs(v) / cap > 0.55 ? "#fff" : "var(--ink)"; }

  /* ---------- 작은 차트 ---------- */
  function spark(vals, w, h, col) { return TA.spark(vals, col); }
  function nice(mn, mx, n) {
    var r = mx - mn || Math.abs(mx) || 1, st = Math.pow(10, Math.floor(Math.log10(r / n))), e = r / n / st;
    st *= e >= 5 ? 10 : e >= 2 ? 5 : e >= 1 ? 2 : 1;
    var out = []; for (var v = Math.ceil(mn / st) * st; v <= mx + 1e-9; v += st) out.push(+v.toFixed(6));
    return out;
  }
  /* 선 차트: series = [{name, col, pts:[[day, v]], w}], opt = {h, unit, hline} */
  function lineChart(series, opt) { return TA.lazy(function (W) { return lineChartW(series, opt, W); }, bindInner); }
  function lineChartW(series, opt, W) {
    opt = opt || {};
    var Hh = opt.h || 240, L = 52, R = Math.min(opt.r || 62, W * 0.28), Tp = 14, B = 26;
    var all = []; series.forEach(function (s) { s.pts.forEach(function (p) { all.push(p); }); });
    if (all.length < 2) return '<div class="td-empty">자료 없음</div>';
    var x0 = Math.min.apply(null, all.map(function (p) { return p[0]; })), x1 = Math.max.apply(null, all.map(function (p) { return p[0]; }));
    var vs = all.map(function (p) { return p[1]; }); if (opt.hline != null) vs.push(opt.hline);
    var y0 = Math.min.apply(null, vs), y1 = Math.max.apply(null, vs), pad = (y1 - y0) * 0.08 || 1; y0 -= pad; y1 += pad;
    function X(d) { return L + (d - x0) / ((x1 - x0) || 1) * (W - L - R); }
    function Y(v) { return Tp + (1 - (v - y0) / (y1 - y0)) * (Hh - Tp - B); }
    var g = "";
    nice(y0, y1, 4).forEach(function (v) { g += '<line class="td-grid" x1="' + L + '" x2="' + (W - R) + '" y1="' + Y(v).toFixed(1) + '" y2="' + Y(v).toFixed(1) + '"/><text class="td-ax" x="' + (L - 6) + '" y="' + (Y(v) + 3.5).toFixed(1) + '" text-anchor="end">' + (opt.afmt ? opt.afmt(v) : opt.fmt ? opt.fmt(v) : v) + "</text>"; });
    if (opt.hline != null) g += '<line class="td-base" x1="' + L + '" x2="' + (W - R) + '" y1="' + Y(opt.hline).toFixed(1) + '" y2="' + Y(opt.hline).toFixed(1) + '"/>';
    var ticks = Math.max(2, Math.min(6, Math.floor((W - L - R) / 96))); for (var i = 0; i <= ticks; i++) { var d = Math.round(x0 + (x1 - x0) * i / ticks); g += '<text class="td-ax" x="' + X(d).toFixed(1) + '" y="' + (Hh - 6) + '" text-anchor="' + (i === 0 ? "start" : i === ticks ? "end" : "middle") + '">' + md(d) + "</text>"; }
    var lab = [];
    series.slice().sort(function (a, b) { return (a.w || 1.6) - (b.w || 1.6); }).forEach(function (s) {
      var d = s.pts.map(function (p, i) { return (i ? "L" : "M") + X(p[0]).toFixed(1) + " " + Y(p[1]).toFixed(1); }).join("");
      g += '<path d="' + d + '" fill="none" stroke="' + s.col + '" stroke-width="' + (s.w || 1.6) + '" stroke-linejoin="round"' + (s.dash ? ' stroke-dasharray="5 4"' : ' class="ta-draw" pathLength="1"') + "/>";
      var lp = s.pts[s.pts.length - 1]; lab.push({ y: Y(lp[1]), t: (opt.names ? (s.short || s.name) + " " : "") + (opt.fmt ? opt.fmt(lp[1]) : lp[1]), c: s.col, x: X(lp[0]), b: s.w >= 2.4 });
      g += '<circle cx="' + X(lp[0]).toFixed(1) + '" cy="' + Y(lp[1]).toFixed(1) + '" r="3" fill="' + s.col + '"/>';
    });
    var gap = opt.names ? 17 : 15; lab.sort(function (a, b) { return a.y - b.y; }); for (var j = 1; j < lab.length; j++) if (lab[j].y - lab[j - 1].y < gap) lab[j].y = lab[j - 1].y + gap;
    var over = lab.length ? lab[lab.length - 1].y - (Hh - B) : 0; if (over > 0) lab.forEach(function (l) { l.y -= over; });
    lab.forEach(function (l) { g += '<text class="td-lv' + (l.b ? " b" : "") + '" x="' + (W - R + 6) + '" y="' + (l.y + 4).toFixed(1) + '" fill="' + l.c + '">' + esc(String(l.t)) + "</text>"; });
    var data = esc(JSON.stringify({ x0: x0, x1: x1, L: L, R: R, W: W, s: series.map(function (s) { return { n: s.name, c: s.col, p: s.pts }; }), u: opt.unit || "" }));
    return '<div class="td-chart" data-ch="' + data + '"><svg viewBox="0 0 ' + W + " " + Hh + '" width="' + W + '" height="' + Hh + '">' + g + '<line class="td-cur" x1="0" x2="0" y1="' + Tp + '" y2="' + (Hh - B) + '" data-st="display:none"/></svg><div class="td-tip" data-st="display:none"></div></div>';
  }
  /* 막대: pts = [[day, a, b]] — a 외국인, b 기관(쌓기, 양·음 따로) */
  function flowBars(pts, opt) { return TA.lazy(function (W) { return flowBarsW(pts, opt, W); }, bindInner); }
  function flowBarsW(pts, opt, W) {
    opt = opt || {};
    var Hh = opt.h || 120, L = 52, R = 66, Tp = 10, B = 22;
    if (!pts || !pts.length) return '<div class="td-empty">수급 자료 없음</div>';
    var mx = 1; pts.forEach(function (p) { mx = Math.max(mx, Math.max(0, p[1]) + Math.max(0, p[2]), -(Math.min(0, p[1]) + Math.min(0, p[2]))); });
    var bw = (W - L - R) / pts.length, mid = Tp + (Hh - Tp - B) / 2, sc = (Hh - Tp - B) / 2 / mx, g = "";
    g += '<line class="td-base" x1="' + L + '" x2="' + (W - R) + '" y1="' + mid + '" y2="' + mid + '"/>';
    g += '<text class="td-ax" x="' + (L - 6) + '" y="' + (Tp + 8) + '" text-anchor="end">' + eok(mx) + '</text><text class="td-ax" x="' + (L - 6) + '" y="' + (Hh - B) + '" text-anchor="end">-' + eok(mx) + "</text>";
    pts.forEach(function (p, i) {
      var x = L + i * bw + bw * 0.15, w = Math.max(1, bw * 0.7), up = mid, dn = mid;
      [[p[1], "var(--td-f)"], [p[2], "var(--td-i)"]].forEach(function (q) {
        var v = q[0] || 0, h = Math.abs(v) * sc;
        if (v >= 0) { up -= h; g += '<rect x="' + x.toFixed(1) + '" y="' + up.toFixed(1) + '" width="' + w.toFixed(1) + '" height="' + h.toFixed(1) + '" fill="' + q[1] + '" class="ta-bar"/>'; }
        else { g += '<rect x="' + x.toFixed(1) + '" y="' + dn.toFixed(1) + '" width="' + w.toFixed(1) + '" height="' + h.toFixed(1) + '" fill="' + q[1] + '"/>'; dn += h; }
      });
    });
    [0, Math.floor(pts.length / 2), pts.length - 1].forEach(function (i, k) { g += '<text class="td-ax" x="' + (L + i * bw + bw / 2).toFixed(1) + '" y="' + (Hh - 5) + '" text-anchor="' + (k === 0 ? "start" : k === 2 ? "end" : "middle") + '">' + md(pts[i][0]) + "</text>"; });
    var s5 = 0, s20 = 0; pts.slice(-5).forEach(function (p) { s5 += (p[1] || 0) + (p[2] || 0); }); pts.slice(-20).forEach(function (p) { s20 += (p[1] || 0) + (p[2] || 0); });
    g += '<text class="td-lv" x="' + (W - R + 6) + '" y="' + (Tp + 12) + '">5일</text><text class="td-lv ' + cls(s5) + '" x="' + (W - R + 6) + '" y="' + (Tp + 26) + '">' + eok(s5, true) + '</text><text class="td-lv" x="' + (W - R + 6) + '" y="' + (Tp + 48) + '">20일</text><text class="td-lv ' + cls(s20) + '" x="' + (W - R + 6) + '" y="' + (Tp + 62) + '">' + eok(s20, true) + "</text>";
    var data = esc(JSON.stringify({ bars: pts, L: L, R: R, W: W }));
    return '<div class="td-chart td-fb" data-fb="' + data + '"><svg viewBox="0 0 ' + W + " " + Hh + '" width="' + W + '" height="' + Hh + '">' + g + '</svg><div class="td-tip" data-st="display:none"></div></div>';
  }
  function st(root) { root.querySelectorAll("[data-st]").forEach(function (e) { e.style.cssText += ";" + e.getAttribute("data-st"); e.removeAttribute("data-st"); }); }   // CSP: style 속성 금지 → CSSOM
  function bindCharts(root) { TA.mount(root); TA.count(root); }   // 차트는 칸 폭을 재서 그림(ta.js) — 글자가 안 찌그러짐
  function bindInner(root) {
    root.querySelectorAll(".td-chart[data-ch]").forEach(function (el) {
      var o = JSON.parse(el.dataset.ch), svg = el.querySelector("svg"), tip = el.querySelector(".td-tip"), cur = el.querySelector(".td-cur");
      el.addEventListener("mousemove", function (ev) {
        var r = svg.getBoundingClientRect(), fx = (ev.clientX - r.left) / r.width * o.W;
        var d = o.x0 + (fx - o.L) / (o.W - o.L - o.R) * (o.x1 - o.x0);
        var rows = o.s.map(function (s) { var b = null; s.p.forEach(function (p) { if (!b || Math.abs(p[0] - d) < Math.abs(b[0] - d)) b = p; }); return { n: s.n, c: s.c, p: b }; });
        if (!rows[0].p) return;
        var dx = rows[0].p[0], px = o.L + (dx - o.x0) / ((o.x1 - o.x0) || 1) * (o.W - o.L - o.R);
        cur.setAttribute("x1", px); cur.setAttribute("x2", px); cur.style.display = "";
        tip.innerHTML = "<b>" + ymdN(dx) + "</b>" + rows.map(function (x) { return '<div><i data-st="background:' + x.c + '"></i>' + esc(x.n) + " <span>" + (x.p ? (+x.p[1]).toLocaleString("ko-KR", { maximumFractionDigits: 1 }) + o.u : "—") + "</span></div>"; }).join(""); st(tip);
        tip.style.display = ""; var lx = px / o.W * r.width; tip.style.left = Math.min(r.width - 170, Math.max(0, lx + 12)) + "px";
      });
      el.addEventListener("mouseleave", function () { tip.style.display = "none"; cur.style.display = "none"; });
    });
    root.querySelectorAll(".td-chart[data-fb]").forEach(function (el) {
      var o = JSON.parse(el.dataset.fb), svg = el.querySelector("svg"), tip = el.querySelector(".td-tip");
      el.addEventListener("mousemove", function (ev) {
        var r = svg.getBoundingClientRect(), fx = (ev.clientX - r.left) / r.width * o.W, bw = (o.W - o.L - o.R) / o.bars.length;
        var i = Math.max(0, Math.min(o.bars.length - 1, Math.floor((fx - o.L) / bw))), b = o.bars[i];
        tip.innerHTML = "<b>" + ymdN(b[0]) + '</b><div><i data-st="background:var(--td-f)"></i>외국인 <span>' + eok(b[1], true) + '</span></div><div><i data-st="background:var(--td-i)"></i>기관 <span>' + eok(b[2], true) + "</span></div>"; st(tip);
        tip.style.display = ""; tip.style.left = Math.min(r.width - 170, Math.max(0, (o.L + i * bw) / o.W * r.width + 12)) + "px";
      });
      el.addEventListener("mouseleave", function () { tip.style.display = "none"; });
    });
  }

  /* ---------- 첫 화면 ---------- */
  function badge(t) {
    return t.core ? '<i class="td-b core">핵심</i>' : t.auto ? '<i class="td-b auto">새 테마</i>' : '<i class="td-b spk">거래량 급증</i>';
  }
  function leadChips(t, n) {
    return (t.lead || []).slice(0, n || 2).map(function (c) { var s = D.stocks[c]; return s ? '<span class="td-lc"><b>' + esc(s.n) + "</b>" + P(s.d1) + (s.nh20 ? '<i class="td-nh">신고가</i>' : "") + "</span>" : ""; }).join("");
  }
  function tA(id) { if (!(id in THA)) THA[id] = D.cmp && D.cmp[id] ? TA.analyze(D.cmp[id]) : null; return THA[id]; }
  function tBadges(t) { var A = tA(t.id); return A && window.IDX ? '<div class="td-ta" title="테마 지수 최근 60거래일 — ' + esc(A.dirT + " · " + A.skT + " · " + A.sig.t) + '">' + IDX.dirB(A) + IDX.skB(A) + "</div>" : ""; }
  function mktCard(name, m) {
    var f = m.flow || {};
    var fl = [["개인", f.p], ["외국인", f.f], ["기관", f.i]].map(function (x) { return '<span><em>' + x[0] + "</em>" + E(x[1]) + "</span>"; }).join("");
    return '<div class="td-mk"><div class="td-mk-h"><span class="td-mk-n">' + name + '</span><b>' + (m.c != null ? m.c.toLocaleString("ko-KR", { maximumFractionDigits: 2 }) : "—") + "</b>" + P(m.d1, 2) +
      '</div><div class="td-mk-s">' + spark(m.spark, 150, 34) + '<div class="td-mk-r"><span>1주 ' + P(m.w1) + "</span><span>1개월 " + P(m.m1) + "</span></div></div>" +
      '<div class="td-mk-f">' + fl + "</div></div>";
  }
  function mktHist() {
    var days = Object.keys((MK && MK.days) || {}).sort().slice(-20);
    if (days.length < 2) return '<div class="td-mk td-mk-hist"><div class="td-mk-h"><span class="td-mk-n">외국인+기관 순매수 기록</span></div><p class="td-note">장 마감 후마다 쌓입니다(오늘부터 기록). 며칠 지나면 날짜별 막대로 보입니다.</p></div>';
    var pts = days.map(function (d) { var x = MK.days[d], k = x.KOSPI || {}, q = x.KOSDAQ || {}; return [Math.round(Date.UTC(+d.slice(0, 4), +d.slice(4, 6) - 1, +d.slice(6, 8)) / 864e5), (k.f || 0) + (q.f || 0), (k.i || 0) + (q.i || 0)]; });
    return '<div class="td-mk td-mk-hist"><div class="td-mk-h"><span class="td-mk-n">코스피+코스닥 외국인·기관 순매수</span></div>' + flowBars(pts, { h: 96 }) + "</div>";
  }
  function pickCard(id, i) {
    var t = th(id); if (!t) return "";
    var st = t.stats;
    return '<a class="td-pk" href="#trd/t/' + t.id + '" data-st="--tc:' + (t.color || "var(--accent)") + '"><div class="td-pk-top"><span class="td-pk-no">' + (i + 1) + "</span>" + badge(t) +
      '<span class="td-pk-sc" title="추천 점수(' + esc(D.rule.pick) + ')">' + Math.round(t.score) + "점</span></div>" +
      '<h3>' + esc(t.name) + "</h3>" + tBadges(t) +
      '<div class="td-pk-ret"><div><em>오늘</em>' + P(st.d1) + "</div><div><em>1주</em>" + P(st.w1) + "</div><div><em>1개월</em>" + P(st.m1) + "</div></div>" +
      spark(t.spark, 300, 46, t.color) +
      '<ul class="td-pk-why">' + (t.reason || []).map(function (r) { return "<li>" + esc(r) + "</li>"; }).join("") + "</ul>" +
      (t.auto && t.why ? '<p class="td-pk-note">' + esc(t.why.length > 150 ? t.why.slice(0, 150) + "…" : t.why) + "</p>" : "") +
      '<div class="td-pk-lead"><em>대장 후보</em>' + leadChips(t) + "</div></a>";
  }
  function heatBoard() {
    var k = V.heat, list = D.themes.slice().sort(function (a, b) { return (b.stats[k] == null ? -99 : b.stats[k]) - (a.stats[k] == null ? -99 : a.stats[k]); });
    var mx = 1; list.forEach(function (t) { mx = Math.max(mx, Math.abs(t.stats.fi || 0)); });
    var rows = list.map(function (t) {
      var tiles = t.chain.filter(function (g) { return g.codes.length; }).map(function (g) {
        var v = g[k];
        var names = g.codes.map(function (c) { var s = D.stocks[c]; return s ? s.n + " " + pct(s[k]) : ""; }).join("\n");
        return '<span class="td-tile" data-st="flex:' + g.codes.length + ";background:" + heatBg(v, k) + ";color:" + heatTx(v, k) + '" title="' + esc(g.name + "\n" + names) + '"><em>' + esc(g.name) + "</em><b>" + pct(v) + "</b></span>";
      }).join("");
      var fi = t.stats.fi || 0, w = Math.min(50, Math.abs(fi) / mx * 50);
      return '<a class="td-hr" href="#trd/t/' + t.id + '"><span class="td-hn"><b>' + esc(t.name) + "</b>" + badge(t) + '</span><span class="td-hv">' + P(t.stats[k]) + '</span><span class="td-tiles">' + tiles + "</span>" +
        '<span class="td-hf" title="5일 외국인+기관 순매수 ' + eok(t.stats.f5, true) + " (5일 거래대금의 " + pct(fi) + ')"><i class="' + (fi >= 0 ? "p" : "n") + '" data-st="width:' + w + '%"></i><em class="' + cls(fi) + '">' + eok(t.stats.f5, true) + "</em></span></a>";
    }).join("");
    var tabs = [["d1", "오늘"], ["w1", "1주"], ["m1", "1개월"]].map(function (x) { return '<button data-heat="' + x[0] + '"' + (k === x[0] ? ' class="on"' : "") + ">" + x[1] + "</button>"; }).join("");
    return '<section class="td-card" id="td-heatcard"><div class="td-ch"><h2>오늘 어디가 좋았나 <small>테마 → 밸류체인, 칸 너비 = 종목 수</small></h2><div class="td-seg">' + tabs + "</div></div>" +
      '<div class="td-heat"><div class="td-hr td-hhead"><span class="td-hn">테마</span><span class="td-hv">평균</span><span class="td-tiles">밸류체인</span><span class="td-hf">외국인+기관 5일</span></div>' + rows + "</div></section>";
  }
  function themeCard(t) {
    var st = t.stats;
    return '<a class="td-tc" href="#trd/t/' + t.id + '" data-st="--tc:' + (t.color || "var(--accent)") + '"><div class="td-tc-h"><b>' + esc(t.name) + "</b>" + badge(t) + "</div>" +
      '<div class="td-tc-m"><span class="td-tc-d ' + cls(st.d1) + '">' + pct(st.d1) + "</span>" + spark(t.spark, 120, 34, t.color) + "</div>" +
      tBadges(t) + '<div class="td-tc-r"><span>1주 ' + P(st.w1) + "</span><span>1개월 " + P(st.m1) + "</span><span>3개월 " + P(st.m3) + "</span></div>" +
      '<div class="td-tc-s"><span title="오늘 오른 종목">상승 <b>' + st.up + "/" + st.n + '</b></span><span title="최근 20거래일 52주 신고가">신고가 <b>' + st.nh20 + '</b></span><span title="거래량 ÷ 20일 평균(중앙값)">거래량 <b>' + (st.vr != null ? st.vr.toFixed(1) + "배" : "—") + '</b></span><span title="5일 외국인+기관">수급 ' + E(st.f5) + "</span></div>" +
      '<div class="td-tc-l">' + leadChips(t) + "</div></a>";
  }
  /* 10일선 눌림 감시(2026-12-17 사용자: 추천 대장주가 10일선 근처·닿음을 계속 알려줘, 사이트에만) — index.json ma10, build_trade.ma10_watch */
  function ma10Board() {
    var M = D.ma10; if (!M || !M.rows || !M.rows.length) return "";
    var md8 = function (s) { return s ? +s.slice(4, 6) + "/" + +s.slice(6, 8) : ""; };
    var G = [["today", "오늘 10일선 닿음 — 산 것으로 봄"], ["near", "10일선 근처 — 3% 안"], ["hold", "닿아서 산 뒤 들고 있는 중"], ["wait", "아직 멀리 — 10거래일 안에 닿기를 기다림"], ["sold", "판 것 — 손절 -7% 또는 20일선 닿음"]];
    var nm = function (o) { return '<td class="td-nm"><b>' + esc(o.n) + "</b><small>" + esc(o.t) + " · 추천 " + md8(o.d) + (o.exact ? "" : " · 대장은 지금 기준") + "</small></td>"; };
    var body = G.map(function (g) {
      var rs = M.rows.filter(function (o) { return o.st === g[0]; }); if (!rs.length) return "";
      var head, row;
      if (g[0] === "near" || g[0] === "wait") {
        head = "<th>종목</th><th class=\"num\">지금가</th><th class=\"num\">내일 10일선</th><th class=\"num\">10일선까지</th><th class=\"num\">오늘 저가 기준</th><th class=\"num\">남은 날</th>";
        row = function (o) { return nm(o) + '<td class="num">' + won(o.cl) + '</td><td class="num">' + won(o.ma) + '</td><td class="num"><b>' + pct(-o.dist) + '</b></td><td class="num">' + pct(-o.low) + '</td><td class="num">' + o.left + "거래일</td>"; };
      } else if (g[0] === "sold") {
        head = "<th>종목</th><th class=\"num\">산 날 · 값</th><th class=\"num\">판 날</th><th class=\"num\">이유</th><th class=\"num\">수익</th><th></th>";
        row = function (o) { return nm(o) + '<td class="num">' + md8(o.bd) + " · " + won(o.buy) + '</td><td class="num">' + md8(o.xd) + '</td><td class="num">' + esc(o.why) + '</td><td class="num">' + P(o.xr) + "</td><td></td>"; };
      } else {
        head = "<th>종목</th><th class=\"num\">산 날 · 값</th><th class=\"num\">지금가</th><th class=\"num\">수익</th><th class=\"num\">20일선까지(팔 자리)</th><th class=\"num\">손절가 -7%</th>";
        row = function (o) { return nm(o) + '<td class="num">' + md8(o.bd) + " · " + won(o.buy) + '</td><td class="num">' + won(o.cl) + '</td><td class="num"><b>' + P(o.ret) + '</b></td><td class="num">' + pct(-o.d20) + " · " + won(o.ma20) + '</td><td class="num">' + won(o.buy * 0.93) + "</td>"; };
      }
      return '<h3 class="td-m10h ' + g[0] + '">' + g[1] + " <small>" + rs.length + "</small></h3><div class=\"td-tw\"><table class=\"td-tb td-m10\"><thead><tr>" + head + "</tr></thead><tbody>" +
        rs.map(function (o) { return '<tr class="td-row" data-code="' + esc(o.c) + '">' + row(o) + "</tr>"; }).join("") + "</tbody></table></div>";
    }).join("");
    return '<section class="td-card td-m10c" id="td-ma10" data-io><div class="td-ch"><h2>10일선 눌림 — 추천 대장주 <small>' + ymd(M.asof) + " 기준 · 장중(13시) 갱신분은 그때까지 가격 · 누르면 기업 창</small></h2></div>" + body +
      '<p class="td-note td-bt-p">' + esc(M.rule) + " 백테스트 결과 탭: 하락장에서는 이 매수법이 무작위 종목보다 못했고, 상승·중간장(2023~)에서만 나았습니다.</p></section>";
  }
  /* 트레이더 기준으로 손본 구성(2026-12-17 사용자: 네이버 테마 ≠ 트레이더 테마) — index.json themes[].fix, tools/trade_theme_fix.json */
  function fixBox(t) {
    var f = t.fix; if (!f) return "";
    var li = function (xs, sign) { return (xs || []).map(function (x) { return '<span class="td-fx ' + sign + '" title="' + esc(x.why || "") + '"><b>' + (sign === "add" ? "+" : "−") + " " + esc(x.n || x.c) + "</b>" + (x.why ? "<small>" + esc(x.why) + "</small>" : "") + "</span>"; }).join(""); };
    return '<div class="td-why td-fix"><em>트레이더 기준 손봄 ' + (f.d ? ymd(f.d) : "") + "</em>" + esc(f.note || "") +
      ((f.add || []).length ? '<div class="td-fxl"><i>넣음</i>' + li(f.add, "add") + "</div>" : "") +
      ((f.del || []).length ? '<div class="td-fxl"><i>뺌</i>' + li(f.del, "del") + "</div>" : "") +
      ((f.lead_view || []).length ? '<div class="td-fxl"><i>트레이더들이 꼽는 대장</i>' + f.lead_view.map(function (x) { return '<span class="td-fx lv" title="' + esc(x.why || "") + '"><b>' + esc(x.n || x.c) + "</b>" + (x.why ? "<small>" + esc(x.why) + "</small>" : "") + "</span>"; }).join("") + "</div>" : "") +
      '<div class="td-fxn">대장 후보(상대강도 상위 2)는 손본 구성 안에서 다시 고른 것입니다.</div></div>';
  }
  function pastPicks() {
    var days = Object.keys((PK && PK.days) || {}).sort().reverse().slice(0, 10);
    if (!days.length) return "";
    return '<section class="td-card"><div class="td-ch"><h2>지난 추천 <small>날짜별 상위 3 테마</small></h2></div><div class="td-past">' + days.map(function (d) {
      return '<div class="td-pd"><span>' + ymd(d) + "</span>" + PK.days[d].map(function (x) { return th(x.id) ? '<a href="#trd/t/' + x.id + '">' + esc(x.name) + " <small>" + Math.round(x.score) + "</small></a>" : '<em>' + esc(x.name) + "</em>"; }).join("") + "</div>";
    }).join("") + "</div></section>";
  }
  /* 범례 — 선이 뭔지(2026-12-11 사용자: 테마 지수는 진하게, 뭐가 뭔지 알려줘야지) */
  function legend(series) {
    return '<div class="td-leg">' + series.map(function (x) { return '<span class="' + (x.w >= 2.4 ? "b" : "") + '"><i class="' + (x.dash ? "d" : "") + '" data-st="' + (x.dash ? "border-top-color:" : "background:") + x.col + '"></i>' + esc(x.name) + "</span>"; }).join("") + "</div>";
  }
  /* 테마 지수 한 번에 비교(2026-12-11 사용자: 첫 화면에 차트 하나로, 핫한 상위 5개) */
  var CP = { 1: "오늘", 5: "1주", 20: "1개월", 60: "3개월" };
  function cmpRet(pts, n) { if (!pts || pts.length < 2) return null; var a = pts[Math.max(0, pts.length - 1 - n)][1], b = pts[pts.length - 1][1]; return a ? (b / a - 1) * 100 : null; }
  function cmpBoard() {
    var C = D.cmp || {}, n = +(V.cmp || 5), pal = ["#e11d48", "#2563eb", "#059669", "#d97706", "#7c3aed"];
    var rows = D.themes.map(function (t) { return { t: t, r: cmpRet(C[t.id], n) }; }).filter(function (x) { return x.r != null; }).sort(function (a, b) { return b.r - a.r; });
    if (!rows.length) return "";
    var top = rows.slice(0, 5), span = Math.max(n, 5);
    var norm = function (pts) { var p = pts.slice(-(span + 1)), b = p[0][1]; return p.map(function (q) { return [q[0], +(q[1] / b * 100).toFixed(2)]; }); };
    var series = top.map(function (x, i) { return { name: x.t.name, short: x.t.name, col: pal[i], pts: norm(C[x.t.id]), w: 2.6 }; });
    if (C.KOSPI) series.push({ name: "코스피", short: "코스피", col: "var(--td-k1)", pts: norm(C.KOSPI), w: 1.3, dash: 1 });
    if (C.KOSDAQ) series.push({ name: "코스닥", short: "코스닥", col: "var(--td-k2)", pts: norm(C.KOSDAQ), w: 1.3, dash: 1 });
    var ki = cmpRet(C.KOSPI, n), kq = cmpRet(C.KOSDAQ, n);
    var mx = Math.max.apply(null, rows.map(function (x) { return Math.abs(x.r); }).concat([Math.abs(ki || 0), Math.abs(kq || 0), 1]));
    var bar = function (name, r, col, href, kc) {
      var w = Math.abs(r) / mx * 50;
      return '<a class="td-cr ' + (kc || "") + '"' + (href ? ' href="' + href + '"' : "") + '><span class="td-cr-n">' + (col ? '<i data-st="background:' + col + '"></i>' : "") + esc(name) + '</span><span class="td-cr-b"><i class="' + (r >= 0 ? "p" : "n") + '" data-st="width:' + w.toFixed(1) + '%"></i></span><b class="' + cls(r) + '">' + pct(r) + "</b></a>";
    };
    var list = rows.map(function (x, i) { return bar(x.t.name, x.r, i < 5 ? pal[i] : null, "#trd/t/" + x.t.id, i < 5 ? "top" : ""); }).join("") +
      (ki != null ? bar("코스피", ki, null, null, "mk") : "") + (kq != null ? bar("코스닥", kq, null, null, "mk") : "");
    var seg = '<div class="td-seg">' + [1, 5, 20, 60].map(function (k) { return '<button data-cmp="' + k + '"' + (k === n ? ' class="on"' : "") + ">" + CP[k] + "</button>"; }).join("") + "</div>";
    return '<section class="td-card" id="td-cmpcard"><div class="td-ch"><h2>테마 지수 한눈에 <small>' + CP[n] + " 수익률 상위 5개 테마 vs 코스피·코스닥 · 시작 = 100" + (n === 1 ? " (선은 최근 1주)" : "") + "</small></h2>" + seg + "</div>" +
      '<div class="td-cmp"><div>' + legend(series) + lineChart(series, { h: 280, hline: 100, r: 120, names: 1, fmt: function (v) { return v.toFixed(1); } }) + "</div>" +
      '<div class="td-crs"><div class="td-cr-h">전체 테마 ' + CP[n] + " 수익률</div>" + list + "</div></div></section>";
  }
  function bindCmp() {
    host.querySelectorAll("[data-cmp]").forEach(function (b) {
      b.addEventListener("click", function () {
        V.cmp = b.dataset.cmp;
        var old = host.querySelector("#td-cmpcard"); if (!old) return;
        old.insertAdjacentHTML("afterend", cmpBoard()); old.remove(); bindCharts(host.querySelector("#td-cmpcard")); bindCmp();
      });
    });
  }
  /* ---------- 시장 추세(2026-12-12 사용자: 지수 추세를 200 EMA 까지 넣어서) — data/kr/all/trend.json(tools/build_kr_all.py) ---------- */
  function gauge(v, col) { var d = "M18 104 A82 82 0 0 1 182 104"; return '<svg class="td-gg" viewBox="0 0 200 116"><path class="bg" d="' + d + '" pathLength="100"/><path class="fg" d="' + d + '" pathLength="100" stroke="' + col + '" data-st="--v:' + Math.max(0.5, v) + '"/></svg>'; }
  function brBox(kind, title, sub, big, delta, body) {
    return '<a class="td-brb" href="#trd/b/' + kind + '"><div class="td-brb-h"><em>' + title + "</em><b>" + big + "</b>" + delta + "</div>" +
      '<p class="td-note">' + sub + "</p>" + body + '<span class="td-go">해당 종목 · 업종별로 보기 ›</span></a>';
  }
  function hlBars(rows, h) { return TA.lazy(function (W) { return hlBarsW(rows, W, h); }, bindInner); }
  function hlBarsW(rows, W, h) {   // 52주 신고가(위) · 신저가(아래) 종목 수
    var Hh = h || 170, L = 52, R = 66, T = 10, B = 22, n = rows.length, mx = 1, g = "";
    rows.forEach(function (r) { mx = Math.max(mx, r[8], r[9]); });
    var mid = T + (Hh - T - B) / 2, sc = (Hh - T - B) / 2 / mx, bw = (W - L - R) / n;
    g += '<line class="td-base" x1="' + L + '" x2="' + (W - R) + '" y1="' + mid + '" y2="' + mid + '"/>';
    g += '<text class="td-ax" x="' + (L - 6) + '" y="' + (T + 8) + '" text-anchor="end">' + mx + '</text><text class="td-ax" x="' + (L - 6) + '" y="' + (Hh - B) + '" text-anchor="end">' + mx + "</text>";
    rows.forEach(function (r, i) {
      var x = L + i * bw + bw * 0.1, w = Math.max(0.8, bw * 0.8);
      g += '<rect x="' + x.toFixed(1) + '" y="' + (mid - r[8] * sc).toFixed(1) + '" width="' + w.toFixed(1) + '" height="' + (r[8] * sc).toFixed(1) + '" fill="var(--up)"><title>' + md(r[0]) + " 신고가 " + r[8] + " · 신저가 " + r[9] + "</title></rect>";
      g += '<rect x="' + x.toFixed(1) + '" y="' + mid.toFixed(1) + '" width="' + w.toFixed(1) + '" height="' + (r[9] * sc).toFixed(1) + '" fill="var(--down)"><title>' + md(r[0]) + " 신고가 " + r[8] + " · 신저가 " + r[9] + "</title></rect>";
    });
    [0, Math.floor(n / 2), n - 1].forEach(function (i, k) { g += '<text class="td-ax" x="' + (L + i * bw + bw / 2).toFixed(1) + '" y="' + (Hh - 5) + '" text-anchor="' + (k === 0 ? "start" : k === 2 ? "end" : "middle") + '">' + md(rows[i][0]) + "</text>"; });
    var l = rows[n - 1];
    g += '<text class="td-lv up" x="' + (W - R + 6) + '" y="' + (T + 14) + '">고 ' + l[8] + '</text><text class="td-lv dn" x="' + (W - R + 6) + '" y="' + (Hh - B) + '">저 ' + l[9] + "</text>";
    return '<svg class="td-hl" viewBox="0 0 ' + W + " " + Hh + '" width="' + W + '" height="' + Hh + '">' + g + "</svg>";
  }
  function trendBoard() {
    if (!TR || !TR.breadth) return "";
    var n = +V.tr, br = TR.breadth.slice(-n), last = br[br.length - 1], wk = br[br.length - 6] || br[0];
    var scC = TR.score >= 55 ? "var(--up)" : TR.score >= 35 ? "var(--x-amber)" : "var(--down)";
    var hist = (TR.hist || []).slice(-n);
    var items = TR.items.map(function (x) { var r = x[1] ? x[2] / x[1] * 100 : 0; return '<div class="td-sci' + (r >= 99 ? " ok" : r <= 1 ? " no" : "") + '"><span>' + esc(x[0]) + '</span><i><i data-st="width:' + r.toFixed(0) + '%"></i></i><b>' + (Math.round(x[2] * 10) / 10) + "<small>/" + x[1] + "</small></b></div>"; }).join("");
    var seg = '<div class="td-seg">' + [[130, "6개월"], [260, "1년"]].map(function (k) { return '<button data-trn="' + k[0] + '"' + (k[0] === n ? ' class="on"' : "") + ">" + k[1] + "</button>"; }).join("") + "</div>";
    var b200 = [{ name: "200일선(EMA) 위 종목", short: "200일선", col: "var(--x-amber)", pts: br.map(function (r) { return [r[0], r[2]]; }), w: 2.6 },
      { name: "50일선(EMA) 위 종목", short: "50일선", col: "var(--x-violet)", pts: br.map(function (r) { return [r[0], r[3]]; }), w: 1.4 }];
    var bal = [{ name: "5·10·20·60·120일선 정배열", short: "장기", col: "var(--x-mint)", pts: br.map(function (r) { return [r[0], r[4]]; }), w: 2.6 },
      { name: "5·10·20일선 정배열", short: "단기", col: "var(--x-violet)", pts: br.map(function (r) { return [r[0], r[5]]; }), w: 1.4 }];
    var dl = function (c, p) { var d = c - p; return '<span class="' + cls(d) + '">1주 전보다 ' + (d > 0 ? "+" : "") + d.toFixed(1) + "%p</span>"; };
    return '<section class="td-card td-trend" id="td-trendcard" data-io><div class="td-ch"><h2>시장 체력 <small>코스피·코스닥 보통주 ' + last[1].toLocaleString("ko-KR") + "곳 · " + ymd(TR.asof) + " 마감 · 카드를 누르면 해당 종목과 업종</small></h2>" + seg + "</div>" +
      '<div class="td-tr-grid"><div class="td-sc"><div class="td-gw">' + gauge(TR.score, scC) + '<div class="td-gn"><b data-cnt="' + TR.score + '" data-st="color:' + scC + '">' + TR.score + "</b><small>/ 100</small><em data-st=\"color:" + scC + '\">' + esc(TR.label) + "</em></div></div>" +
      (hist.length > 1 ? '<div class="td-dt">추세 점수 흐름</div>' + lineChart([{ name: "추세 점수", short: "", col: scC, pts: hist, w: 2.2 }], { h: 110, r: 40, fmt: function (v) { return Math.round(v); } }) : "") +
      '<div class="td-scis">' + items + '</div><p class="td-note">75↑ 강한 상승 · 55↑ 상승 · 35↑ 중립·혼조 · 그 아래 하락 추세</p></div>' +
      brBox("a200", "200일선 위 종목", "종가가 자기 200일 지수이동평균 위에 있는 종목 비율. 50% 위면 시장 절반 이상이 장기 상승 추세.", last[2].toFixed(1) + "%", dl(last[2], wk[2]), legend(b200) + lineChart(b200, { h: 210, r: 96, hline: 50, names: 1, fmt: function (v) { return v.toFixed(0) + "%"; } })) +
      brBox("al5", "정배열 종목", "5>10>20>60>120일선이 차례로 놓인 종목 = 장기 상승 추세 완성. 5>10>20 = 단기 상승.", last[4].toFixed(1) + "%", dl(last[4], wk[4]), legend(bal) + lineChart(bal, { h: 210, r: 84, names: 1, fmt: function (v) { return v.toFixed(0) + "%"; } })) +
      brBox("hl", "52주 신고가 · 신저가", "그날 52주 최고가를 새로 쓴 종목(위, 빨강)과 최저가를 새로 쓴 종목(아래, 파랑) 수.", '<span class="up">' + last[8] + '</span> <i>/</i> <span class="dn">' + last[9] + "</span>", "<span>오른 " + last[6] + " · 내린 " + last[7] + "</span>", hlBars(br, 190)) +
      '</div><p class="td-foot">' + esc(TR.rule) + " 갱신 " + esc(TR.updated) + " KST · 자료 네이버 증권 일봉.</p></section>";
  }
  function bindTrend() {
    host.querySelectorAll("[data-trn]").forEach(function (b) {
      b.addEventListener("click", function () {
        V.tr = +b.dataset.trn;
        var old = host.querySelector("#td-trendcard"); if (!old) return;
        old.insertAdjacentHTML("afterend", trendBoard()); old.remove(); bindCharts(host.querySelector("#td-trendcard")); bindTrend();
      });
    });
  }
  function bindHeat() {   // 기간 버튼 = 그 칸만 다시 그림(2026-12-11 사용자: 누르면 위로 올라가지 말고 그 자리에서)
    host.querySelectorAll("[data-heat]").forEach(function (b) {
      b.addEventListener("click", function () {
        V.heat = b.dataset.heat;
        var old = host.querySelector("#td-heatcard"); if (!old) return;
        old.insertAdjacentHTML("afterend", heatBoard()); old.remove(); bindCharts(host.querySelector("#td-heatcard")); bindHeat();
      });
    });
  }
  function idxBlock() {
    if (!IX || !window.IDX) return "";
    return '<div class="td-sh"><h2>대표 지수</h2><span class="td-note">한국 · 미국 · 일본 — 누르면 지수 탭의 그 차트로</span><a class="x-btn sm" href="#trd/idx">지수 ' + Object.keys(IX.items).length + "개 전부 보기 ›</a></div>" +
      IDX.tiles() + IDX.consensus(null, "여러 지수 합의 — 하나만 보지 말고 같이") +
      '<div class="td-sh"><h2>코스피 · 코스닥 읽기</h2><span class="td-note">① 방향 → ② 고점·저점 → ③ 매물대·추세선 → ④ 뚫었나 막혔나</span></div>' + IDX.row("KOSPI") + IDX.row("KOSDAQ");
  }
  function tabs(on) { return '<nav class="x-tabs">' + [["", "테마 · 시장"], ["idx", "지수"], ["bt", "백테스트 결과"]].map(function (t) { return '<a href="#trd' + (t[0] ? "/" + t[0] : "") + '"' + (t[0] === on ? ' class="on"' : "") + ">" + t[1] + "</a>"; }).join("") + "</nav>"; }
  var RY = null;   // 뒤로가기로 돌아왔을 때 보던 위치(ta.js navEnter)
  function fin(def) { var y = RY; RY = null; TA.navDone(y, def); }
  function renderHome() {
    var core = D.themes.filter(function (t) { return t.core; }), rest = D.themes.filter(function (t) { return !t.core; }).sort(function (a, b) { return b.score - a.score; });
    var tone = !TR ? "neu" : TR.score >= 55 ? "up" : TR.score >= 35 ? "neu" : "dn";
    host.innerHTML = tabs("") + '<header class="x-hero" data-io><div><div class="x-eyebrow">KRX · Theme Trading</div><h1>트레이딩</h1><p>한국 테마 · 밸류체인 · 수급 · 기준일 ' + ymd(D.asof) + ' <span class="x-live"><i></i>갱신 ' + esc(D.updated) + " KST</span></p></div>" +
      (TR ? '<div class="x-verdict ' + tone + '"><em>지금 시장</em><b>' + esc(TR.label) + "</b><span>추세 점수 " + TR.score + " / 100</span></div>" : "") + "</header>" +
      idxBlock() +
      trendBoard() +
      '<div class="td-sh"><h2>수급</h2><span class="td-note">투자자별 순매수 · 장 마감 기준</span></div><div class="td-mks">' + mktCard("코스피", D.market.KOSPI) + mktCard("코스닥", D.market.KOSDAQ) + mktHist() + "</div>" +
      '<section class="td-sec"><div class="td-sh"><h2>오늘의 추천 테마</h2><span class="td-note">수급·거래량·뉴스·주가로 매긴 점수 상위 3 — 장 마감 후 갱신</span></div><div class="td-pks">' + D.picks.map(pickCard).join("") + "</div></section>" +
      ma10Board() +
      cmpBoard() +
      heatBoard() +
      '<section class="td-sec"><div class="td-sh"><h2>핵심 테마</h2></div><div class="td-tcs">' + core.map(themeCard).join("") + "</div></section>" +
      '<section class="td-sec"><div class="td-sh"><h2>최근 거래량 튄 테마</h2><span class="td-note">테마 스캔(평일 09:40)에서 최근 5일 잡힌 테마 포함 · 점수 순</span></div><div class="td-tcs">' + rest.map(themeCard).join("") + "</div></section>" +
      pastPicks() +
      '<p class="td-foot">상대강도: ' + esc(D.rule.rs) + "<br>추천 점수: " + esc(D.rule.pick) + "<br>자료: 네이버 증권(일봉·투자자별 매매·종목 뉴스). 수급은 외국인·기관 순매수 수량 × 그날 종가로 계산한 억원. 테마 카드의 방향·고점저점 표시는 테마 지수 최근 60거래일 기준.</p>";
    host.querySelectorAll("#td-ma10 .td-row").forEach(function (tr) { tr.onclick = function () { if (window.KROpen) KROpen(tr.dataset.code); }; });
    bindHeat();
    bindCmp();
    bindTrend();
    if (window.IDX) IDX.bind(host);
    bindCharts(host);
  }
  /* ---------- 시장 체력 상세(2026-12-13 사용자: 카드를 누르면 내용을 제대로) — #trd/b/a200 · al5 · hl ---------- */
  var BK = {
    a200: { t: "200일선 위 종목", col: 2, f: function (o) { return o.e200 != null && o.e200 > 0; }, d: "종가가 자기 200일 지수이동평균(EMA) 위에 있는 종목입니다. 비율이 50%를 넘으면 시장 절반 이상이 장기 상승 추세에 있다는 뜻." },
    al5: { t: "정배열 종목", col: 4, f: function (o) { return o.al5; }, d: "5 > 10 > 20 > 60 > 120일선(단순이동평균)이 차례로 놓인 종목 = 장기 상승 추세가 완성된 종목입니다." },
    hl: { t: "52주 신고가 · 신저가", f: function (o) { return o.nh; }, f2: function (o) { return o.nl; }, d: "최근 5거래일 안에 52주 최고가를 새로 쓴 종목(신고가)과 최저가를 새로 쓴 종목(신저가)입니다. 차트는 날마다 그날 새로 쓴 종목 수." }
  };
  function stockTable(list, title, id) {
    list = list.slice().sort(function (a, b) { return (b.mc || 0) - (a.mc || 0); });
    var n = V.bn, rows = list.slice(0, n).map(function (o) {
      return '<tr class="td-row" data-code="' + o.code + '"><td class="td-nm"><b>' + esc(o.n) + "</b><small>" + o.code + " · " + (o.m === "KQ" ? "코스닥" : "코스피") + '</small></td><td class="td-sx">' + esc(o.s || "—") + '</td><td class="num">' + eok(o.mc) + '</td><td class="num">' + P(o.d1) + '</td><td class="num">' + P(o.m1) + '</td><td class="num">' + P(o.ytd) + '</td><td class="num">' + P(o.e200) + '</td><td class="num">' + P(o.off) + "</td></tr>";
    }).join("");
    return '<section class="td-card" id="' + id + '" data-io><div class="td-ch"><h2>' + title + " <small>" + list.length.toLocaleString("ko-KR") + "곳 · 시가총액 큰 순 · 누르면 기업 창</small></h2></div>" +
      (list.length ? '<div class="td-tw"><table class="td-tb td-bt"><thead><tr><th>종목</th><th>업종</th><th class="num">시가총액</th><th class="num">오늘</th><th class="num">1개월</th><th class="num">연초 대비</th><th class="num">200일선 대비</th><th class="num">52주 고점 대비</th></tr></thead><tbody>' + rows + "</tbody></table></div>" +
        (list.length > n ? '<button class="x-btn wide" data-more="1">' + Math.min(200, list.length - n) + "곳 더 보기 (" + n + " / " + list.length.toLocaleString("ko-KR") + ")</button>" : "") : '<div class="td-empty">해당 종목이 없습니다.</div>') + "</section>";
  }
  function renderBreadth(kind, keep) {
    var K = BK[kind];
    if (!K || !TR) { host.innerHTML = '<div class="td-empty">자료가 없습니다. <a href="#trd">트레이딩으로</a></div>'; return; }
    var go = function () {
      var all = Object.keys(KA.items).map(function (c) { var o = KA.items[c]; o.code = c; return o; });
      var hit = all.filter(K.f), hit2 = K.f2 ? all.filter(K.f2) : null, hasNl = all.some(function (o) { return o.nl != null; });
      var br = TR.breadth.slice(-260), last = br[br.length - 1], hl = kind === "hl";
      var dl = function (lab, k) { var p = br[br.length - 1 - k]; if (!p || hl) return ""; var d = last[K.col] - p[K.col]; return "<span>" + lab + ' <b class="' + cls(d) + '">' + (d > 0 ? "+" : "") + d.toFixed(1) + "%p</b></span>"; };
      var big = hl ? '<b class="up" data-cnt="' + last[8] + '">' + last[8] + '</b><i>/</i><b class="dn" data-cnt="' + last[9] + '">' + last[9] + "</b>" : '<b data-cnt="' + last[K.col] + '" data-dec="1">' + last[K.col].toFixed(1) + "</b><i>%</i>";
      var ser = hl ? null : [{ name: K.t, short: kind === "a200" ? "200일선" : "장기", col: "var(--x-amber)", pts: br.map(function (r) { return [r[0], r[K.col]]; }), w: 2.8 }]
        .concat(kind === "a200" ? [{ name: "50일선(EMA) 위 종목", short: "50일선", col: "var(--x-violet)", pts: br.map(function (r) { return [r[0], r[3]]; }), w: 1.4 }] : [{ name: "5·10·20일선 정배열(단기)", short: "단기", col: "var(--x-violet)", pts: br.map(function (r) { return [r[0], r[5]]; }), w: 1.4 }]);
      var mk = [["KS", "코스피"], ["KQ", "코스닥"]].map(function (m) {
        var l = all.filter(function (o) { return o.m === m[0]; }), a = l.filter(K.f).length, b = K.f2 ? l.filter(K.f2).length : 0, r = l.length ? a / l.length * 100 : 0;
        return '<div class="td-bm"><em>' + m[1] + "</em>" + (hl ? '<b><span class="up">' + a + '</span> / <span class="dn">' + b + "</span></b><small>신고가 / 신저가 · 전체 " + l.length + "곳</small>" : '<div><i data-st="width:' + r.toFixed(1) + '%"></i></div><b>' + r.toFixed(1) + "%</b><small>" + a + " / " + l.length + "곳</small>") + "</div>";
      }).join("");
      var S = {}; all.forEach(function (o) { if (!o.s) return; var g = S[o.s] || (S[o.s] = { n: 0, a: 0, b: 0 }); g.n++; if (K.f(o)) g.a++; if (K.f2 && K.f2(o)) g.b++; });
      var sl = Object.keys(S).filter(function (x) { return S[x].n >= 8; }).sort(function (a, b) { return hl ? (S[b].a - S[b].b) - (S[a].a - S[a].b) || S[b].a - S[a].a : S[b].a / S[b].n - S[a].a / S[a].n; });
      var smx = 1; if (hl) sl.forEach(function (x) { smx = Math.max(smx, S[x].a, S[x].b); });
      var sec = sl.map(function (x) {
        var g = S[x], r = g.a / g.n * 100;
        return '<div class="td-bs"><em>' + esc(x) + "</em>" + (hl ? '<div class="two"><i class="u" data-st="width:' + (g.a / smx * 50).toFixed(1) + '%"></i><i class="d" data-st="width:' + (g.b / smx * 50).toFixed(1) + '%"></i></div><b><span class="up">' + g.a + '</span> / <span class="dn">' + g.b + "</span></b>" : '<div><i data-st="width:' + r.toFixed(1) + '%"></i></div><b>' + r.toFixed(0) + "%</b>") + "<small>" + (hl ? g.n + "곳" : g.a + " / " + g.n) + "</small></div>";
      }).join("");
      var tabs = '<nav class="x-chips">' + Object.keys(BK).map(function (k) { return '<a href="#trd/b/' + k + '"' + (k === kind ? ' class="on"' : "") + ">" + BK[k].t + "</a>"; }).join("") + "</nav>";
      host.innerHTML = '<header class="x-hero" data-io><div><a class="td-back" href="#trd">‹ 트레이딩</a><div class="x-eyebrow">Market Breadth · 시장 체력</div><h1>' + K.t + "</h1><p>" + K.d + ' <span class="x-live"><i></i>' + ymd(TR.asof) + " 마감 · 갱신 " + esc(TR.updated) + ' KST</span></p></div><div class="x-bignum">' + big + '<div class="x-bigd">' + dl("1주 전보다", 5) + dl("1개월 전보다", 21) + dl("3개월 전보다", 63) + "</div></div></header>" + tabs +
        '<section class="td-card" data-io><div class="td-ch"><h2>1년 흐름 <small>' + (hl ? "위 빨강 = 그날 신고가 종목 수 · 아래 파랑 = 신저가 종목 수" : "코스피·코스닥 보통주 가운데 비율") + "</small></h2></div>" + (hl ? hlBars(br, 300) : legend(ser) + lineChart(ser, { h: 320, r: 100, names: 1, hline: kind === "a200" ? 50 : null, fmt: function (v) { return v.toFixed(0) + "%"; } })) + "</section>" +
        '<div class="td-g2 even"><section class="td-card" data-io><div class="td-ch"><h2>시장별</h2></div><div class="td-bms">' + mk + '</div></section><section class="td-card" data-io><div class="td-ch"><h2>읽는 법</h2></div><p class="td-read">' +
        (kind === "a200" ? "비율이 <b>오르는 중</b>이면 상승에 동참하는 종목이 늘고 있다는 뜻입니다. 지수는 오르는데 이 비율이 내려가면 소수 대형주만 끄는 장이라 주의. 20% 아래는 과매도권, 80% 위는 과열권으로 봅니다." : kind === "al5" ? "정배열 비율은 <b>추세가 완성된 종목이 얼마나 되나</b>를 봅니다. 단기 정배열(5·10·20)이 먼저 늘고 장기 정배열이 뒤따라 늘면 추세가 넓어지는 중. 단기는 꺾였는데 장기만 높으면 추세가 늙어가는 신호." : "신고가가 신저가보다 꾸준히 많으면 건강한 상승, 지수가 오르는데 신저가가 늘면 속이 약해지는 중입니다. 신저가가 폭발했다가 줄어드는 날이 바닥 근처에서 자주 나옵니다.") + "</p></section></div>" +
        '<section class="td-card" data-io><div class="td-ch"><h2>업종별 <small>종목 8곳 이상인 업종 · ' + (hl ? "신고가 − 신저가 많은 순" : "비율 높은 순") + '</small></h2></div><div class="td-bss">' + sec + "</div></section>" +
        (hl ? stockTable(hit, "신고가 종목", "td-bl1") + (hasNl ? stockTable(hit2, "신저가 종목", "td-bl2") : "") : stockTable(hit, K.t, "td-bl1"));
      bindCharts(host);
      host.querySelectorAll(".td-row").forEach(function (tr) { tr.onclick = function () { if (window.KROpen) KROpen(tr.dataset.code); }; });
      host.querySelectorAll("[data-more]").forEach(function (b) { b.onclick = function () { V.bn += 200; var y = window.scrollY; renderBreadth(kind, 1); window.scrollTo(0, y); }; });
      if (!keep) fin(function () { window.scrollTo(0, 0); });
    };
    if (KA) return go();
    host.innerHTML = '<div class="loading">불러오는 중…</div>';
    getJSON("data/kr/all/index.json").then(function (d) { KA = d; go(); }).catch(function (e) { host.innerHTML = '<div class="td-empty">종목 자료를 못 불러왔습니다(' + esc(e.message) + ")</div>"; });
  }
  /* 테마 화면 탭 — 「로봇」 | 「로봇 현재 상황」(note.js). 지금 트레이딩에 없는 테마(지난 테마 스캔)는 현재 상황만 */
  function ttabs(id, name, on) {
    var u = "#trd/t/" + encodeURIComponent(id);
    return '<nav class="x-tabs nt-ttabs">' + (th(id) ? '<a href="' + u + '"' + (on === "" ? ' class="on"' : "") + ">" + esc(name) + "</a>" : "") + '<a href="' + u + '/s"' + (on === "s" ? ' class="on"' : "") + ">" + esc(name) + " 현재 상황</a></nav>";
  }
  function head(kanji, title, eyebrow, sub, back) {
    return '<header class="x-hero" data-io><div>' + (back || "") + '<div class="x-eyebrow">' + eyebrow + "</div><h1>" + title + "</h1><p>" + sub + "</p></div></header>";
  }

  /* ---------- 테마 화면 ---------- */
  function rsBar(v, lab, tip) { v = v == null ? 0 : v; return '<div class="td-rsb" title="' + esc(tip) + '"><em>' + lab + '</em><span><i data-st="width:' + v + '%"></i></span><b>' + v + "</b></div>"; }
  function leaderCard(t, c, i, rs) {
    var s = D.stocks[c], r = rs[c] || {}; if (!s) return "";
    var why = [];
    if (r.down != null) why.push("테마가 빠진 날 평균 " + (r.down >= 0 ? r.down.toFixed(2) + "%p 덜 빠짐" : Math.abs(r.down).toFixed(2) + "%p 더 빠짐"));
    if (r.up != null) why.push("테마가 오른 날 평균 " + (r.up >= 0 ? r.up.toFixed(2) + "%p 더 오름" : Math.abs(r.up).toFixed(2) + "%p 덜 오름"));
    why.push(s.nh ? "오늘 52주 신고가 돌파" : s.nh20 ? "최근 20일 안 52주 신고가 (" + s.nhd + "일 전)" : "52주 최고가 대비 " + pct(s.off));
    return '<div class="td-ld" data-code="' + c + '"><div class="td-ld-h"><span class="td-ld-no">' + (i + 1) + '</span><div><b>' + esc(s.n) + "</b><small>" + c + "</small></div>" +
      '<span class="td-ld-sc" title="테마 안 상대강도 점수(0~100)">상대강도 <b>' + (r.sc != null ? r.sc : "—") + "</b></span></div>" +
      '<div class="td-ld-p"><b>' + won(s.c) + "</b>" + P(s.d1) + '<span>1주 ' + P(s.w1) + "</span><span>1개월 " + P(s.m1) + "</span></div>" +
      rsBar(r.pd, "하락일 방어", "테마 하락일 " + (r.down != null ? r.down + "%p" : "") + " — 테마 안 백분위") + rsBar(r.pu, "상승일 탄력", "테마 상승일 " + (r.up != null ? r.up + "%p" : "") + " — 테마 안 백분위") + rsBar(r.hs, "신고가", "52주 최고가 위치 + 최근 20일 신고가 가산") +
      '<ul class="td-ld-why">' + why.map(function (w) { return "<li>" + esc(w) + "</li>"; }).join("") + "</ul></div>";
  }
  function scatter(t, rs) {
    var cs = Object.keys(rs); if (cs.length < 3) return "";
    var W = 820, Hh = 400, L = 46, R = 16, Tp = 14, B = 34;
    var xs = cs.map(function (c) { return rs[c].down; }), ys = cs.map(function (c) { return rs[c].up; });
    var x0 = Math.min(0, Math.min.apply(null, xs)), x1 = Math.max(0, Math.max.apply(null, xs)), y0 = Math.min(0, Math.min.apply(null, ys)), y1 = Math.max(0, Math.max.apply(null, ys));
    var px = (x1 - x0) * 0.12 || 0.2, py = (y1 - y0) * 0.12 || 0.2; x0 -= px; x1 += px; y0 -= py; y1 += py;
    function X(v) { return L + (v - x0) / (x1 - x0) * (W - L - R); } function Y(v) { return Tp + (1 - (v - y0) / (y1 - y0)) * (Hh - Tp - B); }
    var g = '<rect x="' + X(0) + '" y="' + Tp + '" width="' + (W - R - X(0)) + '" height="' + (Y(0) - Tp) + '" class="td-q1"/>';
    g += '<line class="td-base" x1="' + L + '" x2="' + (W - R) + '" y1="' + Y(0) + '" y2="' + Y(0) + '"/><line class="td-base" x1="' + X(0) + '" x2="' + X(0) + '" y1="' + Tp + '" y2="' + (Hh - B) + '"/>';
    g += '<text class="td-ax" x="' + (W - R - 4) + '" y="' + (Tp + 12) + '" text-anchor="end">대장 자리 — 덜 빠지고 더 오름</text>';
    g += '<text class="td-ax" x="' + ((L + W - R) / 2) + '" y="' + (Hh - 6) + '" text-anchor="middle">← 더 빠짐 · 하락일 방어(%p) · 덜 빠짐 →</text>';
    g += '<text class="td-ax" transform="translate(12 ' + ((Tp + Hh - B) / 2) + ') rotate(-90)" text-anchor="middle">상승일 탄력(%p)</text>';
    var lead = t.lead || [], top = cs.slice().sort(function (a, b) { return rs[b].sc - rs[a].sc; }).slice(0, 8);
    cs.sort(function (a, b) { return rs[a].sc - rs[b].sc; }).forEach(function (c) {
      var s = D.stocks[c], r = rs[c], isL = lead.indexOf(c) >= 0, rad = 4 + r.sc / 100 * 6;
      g += '<g class="td-dot' + (isL ? " L" : "") + (top.indexOf(c) < 0 ? " nl" : "") + '" data-code="' + c + '"><circle cx="' + X(r.down).toFixed(1) + '" cy="' + Y(r.up).toFixed(1) + '" r="' + rad.toFixed(1) + '"' + (s && s.nh20 ? ' class="nh"' : "") + '><title>' + esc((s ? s.n : c) + " · 상대강도 " + r.sc + " · 하락일 " + r.down + "%p · 상승일 " + r.up + "%p") + "</title></circle>" +
        '<text x="' + (X(r.down) + rad + 3).toFixed(1) + '" y="' + (Y(r.up) + 3.5).toFixed(1) + '">' + esc(s ? s.n : c) + "</text></g>";
    });
    return '<svg class="td-sc" viewBox="0 0 ' + W + " " + Hh + '">' + g + "</svg>";
  }
  var COLS = [["rs", "상대강도"], ["d1", "오늘"], ["w1", "1주"], ["m1", "1개월"], ["m3", "3개월"], ["off", "52주 고가 대비"], ["vr", "거래량"], ["f5", "외국인 5일"], ["i5", "기관 5일"]];
  function sval(c, k, tid) { var s = D.stocks[c]; if (!s) return -1e9; if (k === "rs") return s.rs && s.rs[tid] ? s.rs[tid].sc : -1; var v = s[k]; return v == null ? -1e9 : v; }
  function stockRow(t, c, det) {
    var s = D.stocks[c]; if (!s) return "";
    var r = (s.rs || {})[t.id], L = (t.lead || []).indexOf(c);
    var px = det && det.px[c] ? det.px[c].slice(-60).map(function (p) { return p[1]; }) : null;
    return '<tr class="td-row' + (L >= 0 ? " lead" : "") + '" data-code="' + c + '"><td class="td-nm">' + (L >= 0 ? '<i class="td-crown">대장 ' + (L + 1) + "</i>" : "") + "<b>" + esc(s.n) + "</b><small>" + c + "</small></td>" +
      '<td class="td-rs" title="눌러서 상대강도 자세히">' + (r ? '<span class="td-rsm"><i data-st="width:' + r.sc + '%"></i></span><b>' + r.sc + "</b>" : "—") + "</td>" +
      '<td class="num">' + won(s.c) + "</td><td class=\"num\">" + P(s.d1) + '</td><td class="num">' + P(s.w1) + '</td><td class="num">' + P(s.m1) + '</td><td class="num">' + P(s.m3) + "</td>" +
      '<td class="num">' + (s.nh ? '<i class="td-nh on">신고가 돌파</i>' : s.nh20 ? '<i class="td-nh">' + s.nhd + "일 전 신고가</i>" : '<span class="' + (s.off > -10 ? "td-near" : "td-mute") + '">' + pct(s.off) + "</span>") + "</td>" +
      '<td class="num">' + (s.vr != null ? '<span class="' + (s.vr >= 2 ? "td-hot" : "") + '">' + s.vr.toFixed(1) + "배</span>" : "—") + "</td>" +
      '<td class="num">' + E(s.f5) + '</td><td class="num">' + E(s.i5) + "</td>" +
      '<td class="td-spc">' + (px ? spark(px, 90, 26) : "") + "</td></tr>";
  }
  function chainTable(t, det) {
    var k = V.sort, sorted = function (cs) { return cs.slice().sort(function (a, b) { return sval(b, k, t.id) - sval(a, k, t.id); }); };
    var thc = function (x) { return '<th class="' + (x[0] === "rs" ? "" : "num") + (k === x[0] ? " on" : "") + '" data-sort="' + x[0] + '">' + x[1] + (k === x[0] ? " ▾" : "") + "</th>"; };
    var hd = "<tr><th>종목</th>" + thc(COLS[0]) + '<th class="num">종가</th>' + COLS.slice(1).map(thc).join("") + "<th>60일</th></tr>";
    var body = t.chain.filter(function (g) { return g.codes.length; }).map(function (g, gi) {
      return '<tr class="td-gap"><td colspan="12"></td></tr><tr class="td-grp"><td colspan="12" data-st="border-left-color:' + (t.color || "var(--accent)") + '"><i class="td-gno">' + (gi + 1) + "</i><b>" + esc(g.name) + "</b><span>" + g.codes.length + "곳</span><span>오늘 " + P(g.d1) + "</span><span>1주 " + P(g.w1) + "</span><span>1개월 " + P(g.m1) + "</span></td></tr>" +
        sorted(g.codes).map(function (c) { return stockRow(t, c, det); }).join("");
    }).join("");
    return '<div class="td-tw"><table class="td-tb"><thead>' + hd + "</thead><tbody>" + body + "</tbody></table></div>";
  }
  function newsSection(t, det, mo) {
    var months = t.months || [];
    if (!months.length) return '<section class="td-card"><div class="td-ch"><h2>뉴스</h2></div><p class="td-note">아직 모인 뉴스가 없습니다.</p></section>';
    mo = mo && months.indexOf(mo) >= 0 ? mo : months[0];
    var nc = (det && det.nc) || [], tl = "";
    if (nc.length) {
      var last = nc[nc.length - 1][0], first = Math.max(nc[0][0], last - 200), map = {}; nc.forEach(function (x) { map[x[0]] = x; });
      var mx = 1; nc.forEach(function (x) { if (x[0] >= first) mx = Math.max(mx, x[1]); });
      tl = '<div class="td-tl">' + TA.lazy(function (W) {
      var Hh = 84, n = last - first + 1, bw = W / n, g = "";
      for (var d = first; d <= last; d++) {
        var x = map[d]; if (!x) continue;
        var h = Math.max(1.5, x[1] / mx * (Hh - 16)), dt = dday(d), mk = dt.getUTCFullYear() + "-" + ("0" + (dt.getUTCMonth() + 1)).slice(-2);
        g += '<rect class="td-nb' + (mk === mo ? " on" : "") + (x[2] ? " ft" : "") + '" data-mo="' + mk + '" x="' + ((d - first) * bw).toFixed(1) + '" y="' + (Hh - 14 - h).toFixed(1) + '" width="' + Math.max(1, bw - 0.6).toFixed(1) + '" height="' + h.toFixed(1) + '"><title>' + ymdN(d) + " 기사 " + x[1] + "건" + (x[2] ? " · 특징주 " + x[2] : "") + "</title></rect>";
      }
      for (var dd = first; dd <= last; dd++) { var t2 = dday(dd); if (t2.getUTCDate() === 1) g += '<text class="td-ax" x="' + ((dd - first) * bw).toFixed(1) + '" y="' + (Hh - 2) + '">' + (t2.getUTCMonth() + 1) + "월</text>"; }
      return '<svg viewBox="0 0 ' + W + " " + Hh + '" width="' + W + '" height="' + Hh + '">' + g + "</svg>"; }, function (el) { el.querySelectorAll(".td-nb").forEach(function (b) { b.addEventListener("click", function () { location.hash = "trd/t/" + t.id + "/n/" + b.dataset.mo; }); }); }) + '<p class="td-note">날짜별 기사 수(진한 막대 = 특징주 기사가 있던 날). 막대를 누르면 그 달 뉴스로 갑니다.</p></div>';
    }
    var tabs = months.map(function (m) { return '<a href="#trd/t/' + t.id + "/n/" + m + '"' + (m === mo ? ' class="on"' : "") + ">" + m.replace("-", ".") + "</a>"; }).join("");
    var f = [["all", "전체"], ["feat", "특징주"], ["lead", "대장 후보"]].map(function (x) { return '<button data-nf="' + x[0] + '"' + (V.nf === x[0] ? ' class="on"' : "") + ">" + x[1] + "</button>"; }).join("");
    return '<section class="td-card" id="td-news"><div class="td-ch"><h2>뉴스 아카이브 <small>테마 종목 뉴스 · 쌓이는 기록</small></h2><div class="td-seg">' + f + '</div><input class="td-q" placeholder="제목 검색" value="' + esc(V.q) + '"></div>' + tl +
      '<div class="td-mt">' + tabs + '</div><div class="td-nl" data-mo="' + mo + '"><div class="td-empty">불러오는 중…</div></div></section>';
  }
  function fillNews(t) {
    var box = host.querySelector(".td-nl"); if (!box) return;
    var mo = box.dataset.mo, key = t.id + "/" + mo;
    var go = function (d) {
      var nm = function (c) { var s = D.stocks[c]; return s ? s.n : c; };
      var items = (d.items || []).filter(function (x) {
        if (V.nf === "feat" && x.t.indexOf("특징주") < 0) return false;
        if (V.nf === "lead" && !(x.c || []).some(function (c) { return (t.lead || []).indexOf(c) >= 0; })) return false;
        if (V.q && x.t.indexOf(V.q) < 0) return false;
        return true;
      });
      if (!items.length) { box.innerHTML = '<div class="td-empty">조건에 맞는 뉴스가 없습니다.</div>'; return; }
      var by = {}, ord = [];
      items.forEach(function (x) { var k = x.d.slice(0, 8); if (!by[k]) { by[k] = []; ord.push(k); } by[k].push(x); });
      box.innerHTML = ord.map(function (k) {
        return '<div class="td-nd"><div class="td-ndh">' + ymd(k) + " <span>" + by[k].length + "건</span></div>" + by[k].slice(0, 40).map(function (x) {
          var ft = x.t.indexOf("특징주") >= 0;
          return '<a class="td-ni' + (ft ? " ft" : "") + '" href="' + esc(x.u) + '" target="_blank" rel="noopener"><span class="td-nt">' + x.d.slice(8, 10) + ":" + x.d.slice(10, 12) + '</span><span class="td-nb2"><b>' + esc(x.t) + "</b>" +
            (x.b ? "<small>" + esc(x.b) + "</small>" : "") + '</span><span class="td-ns">' + (x.c || []).slice(0, 4).map(function (c) { return "<i>" + esc(nm(c)) + "</i>"; }).join("") + "<em>" + esc(x.o || "") + "</em></span></a>";
        }).join("") + (by[k].length > 40 ? '<div class="td-more">그 밖 ' + (by[k].length - 40) + "건</div>" : "") + "</div>";
      }).join("");
    };
    if (NW[key]) go(NW[key]); else getJSON(BASE + "news/" + t.id + "/" + mo + ".json").then(function (d) { NW[key] = d; go(d); }).catch(function () { box.innerHTML = '<div class="td-empty">뉴스를 못 불러왔습니다.</div>'; });
  }
  function drawer(t, c, det) {
    var s = D.stocks[c]; if (!s || !det) return "";
    var px = det.px[c] || [], fl = det.fl[c] || [];
    var hiLine = px.length ? [{ name: "52주 최고가", col: "var(--ink-mute)", dash: true, w: 1, pts: [[px[0][0], s.hi], [px[px.length - 1][0], s.hi]] }] : [];
    return '<tr class="td-drw"><td colspan="12"><div class="td-dg"><div><div class="td-dt">' + esc(s.n) + ' 1년 주가 <small>점선 = 52주 최고가 ' + won(s.hi) + "</small></div>" +
      lineChart([{ name: s.n, col: t.color || "var(--accent)", pts: px, w: 1.8 }].concat(hiLine), { h: 220, fmt: function (v) { return Math.round(v).toLocaleString("ko-KR"); }, afmt: function (v) { return v >= 1e4 ? +(v / 1e4).toFixed(v >= 1e5 ? 0 : 1) + "만" : Math.round(v).toLocaleString("ko-KR"); }, unit: "원" }) + "</div>" +
      '<div><div class="td-dt">외국인·기관 순매수 60일 <small><i class="td-lg f"></i>외국인 <i class="td-lg i"></i>기관</small></div>' + flowBars(fl, { h: 150 }) +
      '<div class="td-kv"><span>외국인 20일 ' + E(s.f20) + "</span><span>기관 20일 " + E(s.i20) + "</span><span>연초 대비 " + P(s.ytd) + "</span><span>거래대금 " + eok(s.amt) + '</span><a href="https://m.stock.naver.com/domestic/stock/' + c + '/total" target="_blank" rel="noopener">네이버 증권 ›</a></div></div></div></td></tr>';
  }
  function renderTheme(id, sub, arg) {
    var t = th(id);
    if (!t) { host.innerHTML = '<div class="td-empty">테마를 찾을 수 없습니다. <a href="#trd">트레이딩으로</a></div>'; return; }
    var go = function (det) {
      var st = t.stats, rs = det.rs || {};
      var chips = ['<span class="chip">' + st.n + "곳</span>", '<span class="chip">오늘 ' + P(st.d1) + "</span>", '<span class="chip">1주 ' + P(st.w1) + "</span>", '<span class="chip">1개월 ' + P(st.m1) + "</span>",
        '<span class="chip">외국인+기관 5일 ' + E(st.f5) + "</span>", '<span class="chip">신고가(20일) ' + st.nh20 + "곳</span>", '<span class="chip">추천 점수 ' + Math.round(t.score) + "</span>"].join("");
      var series = [{ name: t.name + " 테마 지수", short: t.name, col: t.color || "var(--accent)", pts: det.idx, w: 3 }];
      if (det.kospi) series.push({ name: "코스피", short: "코스피", col: "var(--td-k1)", pts: det.kospi.filter(function (p) { return p[0] >= det.idx[0][0]; }), w: 1.3, dash: 1 });
      if (det.kosdaq) series.push({ name: "코스닥", short: "코스닥", col: "var(--td-k2)", pts: det.kosdaq.filter(function (p) { return p[0] >= det.idx[0][0]; }), w: 1.3, dash: 1 });
      // 지수 시작을 같은 날 100으로 맞춤
      series.slice(1).forEach(function (s) { if (s.pts.length) { var b = s.pts[0][1]; s.pts = s.pts.map(function (p) { return [p[0], +(p[1] / b * 100).toFixed(2)]; }); } });
      var back = '<a class="td-back" href="#trd">‹ 트레이딩</a>' + ttabs(t.id, t.name, "");
      host.innerHTML = head("勢", esc(t.name) + " " + badge(t), "Theme · Value Chain", esc(t.desc || ""), back) +
        '<div class="chips td-chips">' + chips + "</div>" +
        (t.auto && t.why ? '<div class="td-why"><em>테마 스캔 ' + esc(t.since || "") + "</em>" + esc(t.why) + "</div>" : t.spike ? '<div class="td-why"><em>왜 넣었나</em>' + esc(t.spike) + "</div>" : "") +
        fixBox(t) +
        '<div class="td-g2"><section class="td-card"><div class="td-ch"><h2>테마 지수 vs 코스피·코스닥 <small>최근 120거래일 · 시작 = 100</small></h2></div>' +
        legend(series) + lineChart(series, { h: 230, hline: 100, r: 92, names: 1, fmt: function (v) { return v.toFixed(0); } }) +
        '<p class="td-note">테마 지수 = 이 테마 종목들의 하루 등락률 평균을 이어 붙인 것(동일가중). 세 선 모두 첫날 = 100 이라 110 이면 그동안 +10%.</p>' +
        '<div class="td-dt" data-st="margin-top:6px">테마 전체 외국인·기관 순매수 <small><i class="td-lg f"></i>외국인 <i class="td-lg i"></i>기관 · 하루씩</small></div>' + flowBars(det.flow.slice(-60), { h: 120 }) + "</section>" +
        '<section class="td-card"><div class="td-ch"><h2>대장 후보 <small>상대강도 상위 2</small></h2></div><div class="td-lds">' + (t.lead || []).map(function (c, i) { return leaderCard(t, c, i, rs); }).join("") + "</div></section></div>" +
        (function () { var A = TA.analyze(det.idx, { dec: 1 }); return A && window.IDX ? '<div class="td-sh"><h2>테마 지수 읽기</h2><span class="td-note">① 방향 → ② 고점·저점 → ③ 매물대·추세선 → ④ 뚫었나 막혔나 · 지수와 같은 방법</span></div>' + IDX.row("th_" + t.id, { n: t.name + " 테마 지수", sub: "동일가중 · 최근 " + det.idx.length + "거래일 · 매물대는 머문 날 수 기준", d: 1, u: "", g: "테마" }, A) : ""; })() +
        '<section class="td-card"><div class="td-ch"><h2>상대강도 지도 <small>최근 60거래일 · 오른쪽 위일수록 대장 · 원 크기 = 상대강도 점수 · 테두리 = 20일 신고가</small></h2></div><div class="td-scw">' + scatter(t, rs) + '<div class="td-rsx"><b>어떻게 고르나</b><ol><li><b>하락일 방어</b> — 테마(동일가중)가 빠진 날, 그 종목 수익률 − 테마 수익률의 평균. 클수록 덜 빠짐.</li><li><b>상승일 탄력</b> — 테마가 오른 날 같은 계산. 클수록 더 오름.</li><li><b>신고가</b> — 52주 최고가에 얼마나 붙어 있나 + 최근 20일 안 신고가 돌파 가산.</li></ol><p>세 항목을 테마 안 백분위로 바꿔 35 · 35 · 30 으로 더한 것이 상대강도 점수(RS = Relative Strength, 0~100). 상위 2곳이 대장 후보. 종목 점을 누르면 그 종목 상대강도 자세히.</p></div></div></section>' +
        '<section class="td-card"><div class="td-ch"><h2>밸류체인 <small>종목을 누르면 기업 창 · 상대강도 점수를 누르면 상대강도 자세히</small></h2><div class="td-seg"><span class="td-note">정렬</span>' + COLS.map(function (x) { return '<button data-sort="' + x[0] + '"' + (V.sort === x[0] ? ' class="on"' : "") + ">" + x[1] + "</button>"; }).join("") + "</div></div>" + chainTable(t, det) + "</section>" +
        newsSection(t, det, sub === "n" ? arg : null);
      if (window.IDX) IDX.bind(host);
      bindCharts(host);
      // 정렬 = 표만 다시 그림(그 자리에서 바뀜)
      var bindTable = function () {
        host.querySelectorAll("[data-sort]").forEach(function (b) {
          b.onclick = function () {
            V.sort = b.dataset.sort;
            host.querySelectorAll(".td-seg [data-sort]").forEach(function (x) { x.classList.toggle("on", x.dataset.sort === V.sort); });
            var tw = host.querySelector(".td-tw"); tw.insertAdjacentHTML("afterend", chainTable(t, det)); tw.remove(); bindCharts(host.querySelector(".td-tw")); bindTable();
          };
        });
        // 종목 = 일본 스크리닝 같은 기업 창(app.js openKr). 상대강도 칸을 누르면 창의 상대강도로 바로
        host.querySelectorAll(".td-row").forEach(function (tr) {
          tr.onclick = function (e) { if (window.KROpen) KROpen(tr.dataset.code, t.id, !!(e.target.closest && e.target.closest(".td-rs"))); };
        });
      };
      bindTable();
      host.querySelectorAll(".td-ld, .td-dot").forEach(function (el) {
        el.addEventListener("click", function () { if (window.KROpen) KROpen(el.dataset.code, t.id, true); });
      });
      host.querySelectorAll("[data-nf]").forEach(function (b) { b.addEventListener("click", function () { V.nf = b.dataset.nf; host.querySelectorAll("[data-nf]").forEach(function (x) { x.classList.toggle("on", x === b); }); fillNews(t); }); });
      var q = host.querySelector(".td-q"); if (q) q.addEventListener("input", function () { V.q = q.value.trim(); fillNews(t); });
      fillNews(t);
      if (sub === "c" && arg && window.KROpen) KROpen(arg, t.id);
      fin(function () { if (sub === "n") { var nn = host.querySelector("#td-news"); if (nn) nn.scrollIntoView({ block: "start" }); } else window.scrollTo(0, 0); });
    };
    if (T[id]) go(T[id]);
    else { host.innerHTML = '<div class="loading">불러오는 중…</div>'; getJSON(BASE + "t/" + id + ".json").then(function (d) { T[id] = d; go(d); }).catch(function (e) { host.innerHTML = '<div class="td-empty">테마 자료를 못 불러왔습니다(' + esc(e.message) + ")</div>"; }); }
  }

  /* ---------- 백테스트 결과(2026-12-16 사용자: 안쪽 탭, 계속 고침) — #trd/bt · 내용은 data/kr/trade/bt.json 하나 ---------- */
  function sgn(v) { var t = String(v == null ? "" : v).trim(); return /^\+\d/.test(t) ? "up" : /^-\d/.test(t) ? "dn" : ""; }
  function renderBt() {
    host.innerHTML = tabs("bt") + '<div class="loading">불러오는 중…</div>';
    getJSON(BASE + "bt.json").then(function (B) {
      var sec = (B.sections || []).map(function (x) {
        var h = '<section class="td-card td-bt"><div class="td-ch"><h2>' + esc(x.h) + (x.note ? " <small>" + esc(x.note) + "</small>" : "") + "</h2></div>";
        if (x.list) h += '<ul class="td-bt-ul">' + x.list.map(function (r) { return "<li>" + esc(r) + "</li>"; }).join("") + "</ul>";
        if (x.table) {
          var T = x.table;
          h += '<div class="td-bt-sc"><table class="td-tb td-bt-tb"><thead><tr>' + T.cols.map(function (c, i) { return "<th" + (i ? ' class="num"' : "") + ">" + esc(c) + "</th>"; }).join("") + "</tr></thead><tbody>" +
            T.rows.map(function (r, k) { return "<tr" + (k === T.hl ? ' class="hl"' : "") + ">" + r.map(function (v, i) { return i ? '<td class="num ' + sgn(v) + '">' + esc(v) + "</td>" : "<td>" + esc(v) + "</td>"; }).join("") + "</tr>"; }).join("") + "</tbody></table></div>";
        }
        if (x.p) h += x.p.map(function (t) { return '<p class="td-note td-bt-p">' + esc(t) + "</p>"; }).join("");
        return h + "</section>";
      }).join("");
      host.innerHTML = tabs("bt") + '<header class="x-hero" data-io><div><div class="x-eyebrow">Backtest · 2008 ~ 지금</div><h1>' + esc(B.title || "백테스트 결과") + "</h1><p>" + esc(B.lead || "") + ' <span class="x-live"><i></i>고친 날 ' + esc(B.updated || "") + "</span></p></div>" +
        (B.verdict ? '<div class="x-verdict dn"><em>결론</em><b>' + esc(B.verdict.label) + "</b><span>" + esc(B.verdict.sub || "") + "</span></div>" : "") + "</header>" + sec;
      st(host); bindCharts(host);
      fin(function () { window.scrollTo(0, 0); });
    }).catch(function (e) { host.innerHTML = tabs("bt") + '<div class="td-empty">백테스트 결과를 못 불러왔습니다(' + esc(e.message) + ")</div>"; });
  }
  function route(h, app) {
    var root = app.querySelector("#td-root");
    if (!root) { app.innerHTML = '<div class="wrap xv2 td-wrap" id="view"><div id="td-root"></div></div>'; root = app.querySelector("#td-root"); }
    host = root; RY = TA.navEnter();
    if (h[1] === "note") { location.replace("#trd"); return; }
    if (h[1] === "idx") { if (window.IDX) IDX.show(host, h[2], fin, tabs("idx")); return; }
    if (h[1] === "bt") { renderBt(); return; }
    var run = function () {
      if (h[1] === "b" && h[2]) renderBreadth(h[2]);
      else if (h[1] === "t" && h[2] && h[3] === "s") { var tid = decodeURIComponent(h[2]); if (window.NOTE) NOTE.theme(host, tid, h[4], fin, function (nm) { return ttabs(tid, nm, "s"); }, !!th(tid)); }
      else if (h[1] === "t" && h[2]) renderTheme(decodeURIComponent(h[2]), h[3], h[4] ? decodeURIComponent(h[4]) : null);
      else { renderHome(); fin(function () { window.scrollTo(0, 0); }); }
    };
    if (D) return run();
    host.innerHTML = '<div class="loading">불러오는 중…</div>';
    Promise.all([getJSON(BASE + "index.json"), getJSON(BASE + "picks.json").catch(function () { return { days: {} }; }), getJSON(BASE + "mkt.json").catch(function () { return { days: {} }; }),
      getJSON("data/kr/all/trend.json").catch(function () { return null; }), window.IDX ? IDX.load().catch(function () { return null; }) : null])
      .then(function (r) { D = r[0]; PK = r[1]; MK = r[2]; TR = r[3]; IX = r[4]; run(); })
      .catch(function (e) { host.innerHTML = '<div class="td-empty">트레이딩 자료를 못 불러왔습니다(' + esc(e.message) + ")</div>"; });
  }
  // ESC = 한 단계 뒤로(2026-12-11 사용자): 검색칸 → 칸에서 빠짐, 펼친 종목 → 접음, 테마 화면 → 트레이딩 첫 화면
  document.addEventListener("keydown", function (e) {
    if (e.key !== "Escape" || !/^#trd(\/|$)/.test(location.hash) || !host) return;
    var pn = document.getElementById("panel"); if (pn && pn.classList.contains("on")) return;   // 기업 창은 app.js 가 닫음
    var a = document.activeElement;
    if (a && (a.tagName === "INPUT" || a.tagName === "TEXTAREA")) { a.blur(); return; }
    var dr = host.querySelector(".td-drw");
    if (dr) { var row = dr.previousElementSibling; dr.remove(); if (row) row.classList.remove("open"); e.preventDefault(); return; }
    if (/^#trd\/(t|b)\//.test(location.hash)) { location.hash = "trd"; e.preventDefault(); }
  });
  window.TRD = { route: route, flowBars: flowBars, bind: bindCharts };
})();
