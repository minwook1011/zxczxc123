/* flow.js — 미국 「흐름」 화면(#flow). 2026-12-27 사용자: 한국 트레이딩 화면처럼 거래량·주가 상승을 보고 초기에 좋은 섹터를 잡게, 이름은 「흐름」.
   데이터 data/us/flow/(tools/build_us_flow.py, 미국장 마감 뒤 tools/us_flow.bat). 이유 글 규칙 tools/us_flow_notes.md.
   주소: #flow · #flow/early[/YYYYMMDD] · #flow/cmp · #flow/t/<흐름>[/YYYYMMDD]
   고르는 기준 숫자는 사이트에 안 올림. 밖에 내놓는 것은 window.FLOW.show(host, sub) 하나 — host 는 app.js 가 만들어 줌. */
(function () {
  "use strict";
  var BASE = "data/us/flow/";
  var D = null, E = null, Y = null, DET = {}, NT = {}, host = null;
  var V = { day: null, heat: "d1", all: false, cmp: 5, cs: "rk", cd: 1, mo: null, open: null, sort: "rs", allm: {} };
  var WD = ["일", "월", "화", "수", "목", "금", "토"];

  /* ---------- 글자·숫자 ---------- */
  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }
  function rich(s) { return esc(s).replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>"); }
  function cls(v) { return v == null ? "" : v > 0 ? "up" : v < 0 ? "dn" : ""; }
  function sg(v, d, u) { if (v == null || isNaN(v)) return "—"; var t = Math.abs(v).toFixed(d == null ? 1 : d); if (+t === 0) return t + u; return (v > 0 ? "+" : "−") + (+t).toLocaleString("en-US", { minimumFractionDigits: d == null ? 1 : d, maximumFractionDigits: d == null ? 1 : d }) + u; }
  function pct(v, d) { return sg(v, d, "%"); }
  function P(v, d) { return '<span class="' + cls(v) + '">' + pct(v, d) + "</span>"; }
  function PP(v, d) { return '<span class="' + cls(v) + '">' + sg(v, d, "%p") + "</span>"; }
  function X(v) { return v == null ? "—" : (+v).toFixed(1) + "배"; }
  function usd(v) { return v == null ? "—" : "$" + (+v).toLocaleString("en-US", { minimumFractionDigits: v < 1 ? 3 : 2, maximumFractionDigits: v < 1 ? 3 : 2 }); }
  function amt(v) { if (v == null) return "—"; if (v < .1) return "$" + Math.round(v * 1e6).toLocaleString("en-US"); return v >= 100 ? "$" + (v / 100).toLocaleString("en-US", { maximumFractionDigits: v >= 10000 ? 0 : 1 }) + "억" : "$" + Math.round(v * 100).toLocaleString("en-US") + "만"; }   // 백만달러 → 억·만 달러
  function cap(v) { return v == null ? "—" : v >= 10000 ? "$" + (v / 10000).toFixed(1) + "조" : "$" + Math.round(v).toLocaleString("en-US") + "억"; }
  function dt(s) { return new Date(+s.slice(0, 4), +s.slice(4, 6) - 1, +s.slice(6, 8)); }
  function md(s) { return +s.slice(4, 6) + "/" + +s.slice(6, 8); }
  function mdw(s) { return md(s) + "(" + WD[dt(s).getDay()] + ")"; }
  function long(s) { return s.slice(0, 4) + "년 " + +s.slice(4, 6) + "월 " + +s.slice(6, 8) + "일(" + WD[dt(s).getDay()] + ")"; }
  function ym(s) { return s.slice(2, 4) + "." + +s.slice(4, 6) + "." + +s.slice(6, 8); }
  function nday(n) { return new Date(Date.UTC(1970, 0, 1) + n * 864e5); }
  function nmd(n) { var d = nday(n); return (d.getUTCMonth() + 1) + "/" + d.getUTCDate(); }
  function nymd(n) { var d = nday(n); return d.getUTCFullYear() + "." + (d.getUTCMonth() + 1) + "." + d.getUTCDate(); }
  function th(id) { for (var i = 0; i < D.themes.length; i++) if (D.themes[i].id === id) return D.themes[i]; return null; }
  function nm(c) { var s = D.stocks[c]; return s ? s.n : (E && E.names[c]) || c; }
  function get(p) { return fetch(BASE + p + "?t=" + Date.now(), { cache: "no-cache" }).then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); }); }
  function ok(u) { return /^https?:\/\//.test(u || ""); }
  function on(sel, ev, f, root) { (root || host).querySelectorAll(sel).forEach(function (e) { e.addEventListener(ev, function (x) { f(e, x); }); }); }
  function mount(root) { TA.mount(root); TA.count(root); }

  var GR = { s: ["강", "거래가 크게 몰리고 여러 종목이 같이 뛴 날"], w: ["관찰", "아직 작지만 여러 종목이 같이 움직이기 시작한 날"] };
  var TY = { slow: "조금씩 오르다 터짐", low: "바닥에서 터짐", late: "이미 많이 오른 뒤" };
  function gp(g) { return '<em class="fl-g fl-g-' + g + '">' + GR[g][0] + "</em>"; }
  function ty(t) { return '<em class="fl-ty fl-ty-' + t + '">' + TY[t] + "</em>"; }
  function ago(d) { var ks = Object.keys(E.days).sort(), a = ks.indexOf(d), b = ks.length - 1; return a < 0 ? md(d) : b === a ? "오늘" : b - a + "거래일 전"; }

  /* ---------- 종목 한 칸: 회사 화면이 있으면 거기로, 없으면 주가만 크게 ---------- */
  function link(c, inner, k) {
    var s = D.stocks[c];
    return s && s.co ? '<a class="' + k + '" href="#usa/c/' + encodeURIComponent(c) + '">' + inner + "</a>" : '<button type="button" class="' + k + '" data-px="' + esc(c) + '">' + inner + "</button>";
  }
  function chip(c, v, lab) { return link(c, "<b>" + esc(nm(c)) + "</b><small>" + esc(c) + "</small>" + P(v) + (lab ? "<i>" + lab + "</i>" : ""), "fl-chip"); }
  function leadNames(cs) { return cs.map(function (c) { var s = D.stocks[c]; return "<span><b>" + esc(nm(c)) + "</b> " + P(s ? s.d1 : null) + "</span>"; }).join(""); }

  /* ---------- 그래프 ---------- */
  function lines(ser, o) { return TA.lazy(function (W) { return linesW(ser, o, W); }, hover); }
  function short(s) { var n = s.s || s.n; return n.length > 9 ? n.slice(0, 9) + "…" : n; }
  function endw(ser, o) {   // 선 끝에 적는 「이름 값」이 잘리지 않을 오른쪽 여백
    return Math.min(230, Math.max.apply(null, ser.map(function (s) {
      var q = s.p.filter(function (x) { return x[1] != null; }).pop(), t = short(s) + " " + (q ? o.f ? o.f(q[1]) : q[1].toFixed(1) : ""), w = 0;
      for (var i = 0; i < t.length; i++) w += t.charCodeAt(i) > 255 ? 14 : 8.6;
      return w + 14;
    })));
  }
  function linesW(ser, o, W) {   // ser = [{n 이름, s 짧은 이름, c 색, p [[일수, 값]], w 굵기, dash}]
    var sm = W < 560, H = sm ? Math.min(o.h, 260) : o.h, L = 46, R = o.names && !sm ? endw(ser, o) : 60, T = 14, B = 26, all = [];
    ser.forEach(function (s) { s.p = s.p.filter(function (q) { return q[1] != null; }); s.p.forEach(function (q) { all.push(q); }); });
    if (all.length < 2) return '<div class="td-empty">자료 없음</div>';
    var xs = all.map(function (q) { return q[0]; }), vs = all.map(function (q) { return q[1]; }); if (o.base != null) vs.push(o.base);
    var x0 = Math.min.apply(null, xs), x1 = Math.max.apply(null, xs), y0 = Math.min.apply(null, vs), y1 = Math.max.apply(null, vs), pad = (y1 - y0) * .08 || 1; y0 -= pad; y1 += pad;
    if (o.lo != null) y0 = Math.max(o.lo, y0); if (o.hi != null) y1 = Math.min(o.hi, y1);
    var x = function (d) { return L + (d - x0) / ((x1 - x0) || 1) * (W - L - R); }, y = function (v) { return T + (1 - (v - y0) / (y1 - y0)) * (H - T - B); }, g = "";
    TA.nice(y0, y1, 4).forEach(function (v) { g += '<line class="td-grid" x1="' + L + '" x2="' + (W - R) + '" y1="' + y(v).toFixed(1) + '" y2="' + y(v).toFixed(1) + '"/><text class="td-ax" x="' + (L - 6) + '" y="' + (y(v) + 4).toFixed(1) + '" text-anchor="end">' + v + (o.u || "") + "</text>"; });
    if (o.base != null) g += '<line class="td-base" x1="' + L + '" x2="' + (W - R) + '" y1="' + y(o.base).toFixed(1) + '" y2="' + y(o.base).toFixed(1) + '"/>';
    var n = Math.max(2, Math.min(6, Math.floor((W - L - R) / 90)));
    for (var i = 0; i <= n; i++) { var d = Math.round(x0 + (x1 - x0) * i / n); g += '<text class="td-ax" x="' + x(d).toFixed(1) + '" y="' + (H - 6) + '" text-anchor="' + (i ? i === n ? "end" : "middle" : "start") + '">' + nmd(d) + "</text>"; }
    (o.marks || []).forEach(function (m) { if (m[0] < x0 || m[0] > x1) return; g += '<line class="fl-mk" x1="' + x(m[0]).toFixed(1) + '" x2="' + x(m[0]).toFixed(1) + '" y1="' + T + '" y2="' + (H - B) + '"><title>' + esc(m[1]) + "</title></line>"; });
    var lab = [];
    ser.slice().sort(function (a, b) { return (a.w || 1.6) - (b.w || 1.6); }).forEach(function (s) {
      if (!s.p.length) return;
      g += '<path d="' + s.p.map(function (q, i) { return (i ? "L" : "M") + x(q[0]).toFixed(1) + " " + y(q[1]).toFixed(1); }).join("") + '" fill="none" stroke="' + s.c + '" stroke-width="' + (s.w || 1.6) + '" stroke-linejoin="round"' + (s.dash ? ' stroke-dasharray="5 4"' : "") + "/>";
      var q = s.p[s.p.length - 1], v = o.f ? o.f(q[1]) : q[1].toFixed(1); g += '<circle cx="' + x(q[0]).toFixed(1) + '" cy="' + y(q[1]).toFixed(1) + '" r="' + (s.now ? 4.5 : 3) + '" fill="' + (s.now ? "var(--k-y)" : s.c) + '"/>';
      var nn = short(s);   // 휴대폰 폭에서는 값만(이름은 위 범례)
      lab.push({ y: y(q[1]), t: o.names && !sm ? nn + " " + v : v, c: s.now ? "var(--k-y)" : s.c });
    });
    lab.sort(function (a, b) { return a.y - b.y; }); for (var j = 1; j < lab.length; j++) if (lab[j].y - lab[j - 1].y < 17) lab[j].y = lab[j - 1].y + 17;
    var ov = lab.length ? lab[lab.length - 1].y - (H - B) : 0; if (ov > 0) { lab[lab.length - 1].y -= ov; for (j = lab.length - 2; j >= 0; j--) if (lab[j + 1].y - lab[j].y < 17) lab[j].y = lab[j + 1].y - 17; }
    lab.forEach(function (l) { g += '<text class="td-lv" x="' + (W - R + 8) + '" y="' + (l.y + 4).toFixed(1) + '" fill="' + l.c + '">' + esc(l.t) + "</text>"; });
    var data = { x0: x0, x1: x1, L: L, R: R, W: W, u: o.tu || "", s: ser.map(function (s) { return { n: s.n, c: s.c, p: s.p }; }) };
    return '<div class="td-chart" data-ch="' + esc(JSON.stringify(data)) + '"><svg viewBox="0 0 ' + W + " " + H + '" width="' + W + '" height="' + H + '">' + g + '<line class="td-cur" y1="' + T + '" y2="' + (H - B) + '" data-st="display:none"/></svg><div class="td-tip" data-st="display:none"></div></div>';
  }
  function hover(root) {
    root.querySelectorAll(".td-chart[data-ch]").forEach(function (el) {
      var o = JSON.parse(el.dataset.ch), svg = el.querySelector("svg"), tip = el.querySelector(".td-tip"), cur = el.querySelector(".td-cur");
      var mv = function (ev) {
        var r = svg.getBoundingClientRect(), d = o.x0 + ((ev.clientX - r.left) / r.width * o.W - o.L) / (o.W - o.L - o.R) * (o.x1 - o.x0);
        var rows = o.s.map(function (s) { var b = null; s.p.forEach(function (p) { if (!b || Math.abs(p[0] - d) < Math.abs(b[0] - d)) b = p; }); return { n: s.n, c: s.c, p: b }; }).filter(function (q) { return q.p; });
        if (!rows.length) return; var dx = rows[0].p[0], px = o.L + (dx - o.x0) / ((o.x1 - o.x0) || 1) * (o.W - o.L - o.R);
        cur.setAttribute("x1", px); cur.setAttribute("x2", px); cur.style.display = "";
        tip.innerHTML = "<b>" + nymd(dx) + "</b>" + rows.map(function (q) { return '<div><i data-st="background:' + q.c + '"></i>' + esc(q.n) + " <span>" + (+q.p[1]).toLocaleString("en-US", { maximumFractionDigits: 2 }) + o.u + "</span></div>"; }).join("");
        tip.querySelectorAll("[data-st]").forEach(function (e) { e.style.cssText = e.getAttribute("data-st"); });
        tip.style.display = ""; tip.style.left = Math.max(0, Math.min(r.width - tip.offsetWidth - 4, px / o.W * r.width + 12)) + "px";
      };
      el.addEventListener("pointermove", mv); el.addEventListener("pointerdown", mv);
      el.addEventListener("pointerleave", function () { tip.style.display = "none"; cur.style.display = "none"; });
    });
  }
  function bars(days, vals, o) {   // 거래대금 비중 막대 — 마지막 날만 노랑
    return TA.lazy(function (W) {
      var H = o.h, L = 46, R = 58, T = 12, B = 24, mx = Math.max.apply(null, vals.map(function (v) { return v || 0; })) * 1.08 || 1, n = vals.length, bw = (W - L - R) / n, g = "";
      TA.nice(0, mx, 3).forEach(function (v) { var y = T + (1 - v / mx) * (H - T - B); g += '<line class="td-grid" x1="' + L + '" x2="' + (W - R) + '" y1="' + y.toFixed(1) + '" y2="' + y.toFixed(1) + '"/><text class="td-ax" x="' + (L - 6) + '" y="' + (y + 4).toFixed(1) + '" text-anchor="end">' + v + "%</text>"; });
      vals.forEach(function (v, i) { if (v == null) return; var h = v / mx * (H - T - B); g += '<rect x="' + (L + i * bw + bw * .12).toFixed(1) + '" y="' + (H - B - h).toFixed(1) + '" width="' + Math.max(1, bw * .76).toFixed(1) + '" height="' + h.toFixed(1) + '" fill="' + (i === n - 1 ? "var(--k-y)" : "var(--k-rev)") + '"><title>' + nymd(days[i]) + " · " + v.toFixed(3) + "%</title></rect>"; });
      [0, Math.floor(n / 2), n - 1].forEach(function (i, k) { g += '<text class="td-ax" x="' + (L + i * bw + bw / 2).toFixed(1) + '" y="' + (H - 6) + '" text-anchor="' + (k ? k === 2 ? "end" : "middle" : "start") + '">' + nmd(days[i]) + "</text>"; });
      var lv = vals[n - 1]; g += '<text class="td-lv" x="' + (W - R + 6) + '" y="' + (T + (1 - lv / mx) * (H - T - B) + 4).toFixed(1) + '" fill="var(--k-y)">' + lv.toFixed(2) + "%</text>";
      return '<svg viewBox="0 0 ' + W + " " + H + '" width="' + W + '" height="' + H + '">' + g + "</svg>";
    });
  }
  function hilo(rows) {   // 52주 신고가(위)·신저가(아래)
    return TA.lazy(function (W) {
      var H = 190, L = 40, R = 58, T = 10, B = 22, n = rows.length, mx = 1, g = ""; rows.forEach(function (r) { mx = Math.max(mx, r[8], r[9]); });
      var mid = T + (H - T - B) / 2, sc = (H - T - B) / 2 / mx, bw = (W - L - R) / n, l = rows[n - 1];
      g += '<line class="td-base" x1="' + L + '" x2="' + (W - R) + '" y1="' + mid + '" y2="' + mid + '"/><text class="td-ax" x="' + (L - 6) + '" y="' + (T + 8) + '" text-anchor="end">' + mx + '</text><text class="td-ax" x="' + (L - 6) + '" y="' + (H - B) + '" text-anchor="end">' + mx + "</text>";
      rows.forEach(function (r, i) { var x = (L + i * bw).toFixed(1), w = Math.max(.8, bw * .8).toFixed(1), t = "<title>" + nymd(r[0]) + " 신고가 " + r[8] + " · 신저가 " + r[9] + "</title>"; g += '<rect x="' + x + '" y="' + (mid - r[8] * sc).toFixed(1) + '" width="' + w + '" height="' + (r[8] * sc).toFixed(1) + '" fill="var(--up)">' + t + '</rect><rect x="' + x + '" y="' + mid + '" width="' + w + '" height="' + (r[9] * sc).toFixed(1) + '" fill="var(--down)">' + t + "</rect>"; });
      [0, Math.floor(n / 2), n - 1].forEach(function (i, k) { g += '<text class="td-ax" x="' + (L + i * bw).toFixed(1) + '" y="' + (H - 5) + '" text-anchor="' + (k ? k === 2 ? "end" : "middle" : "start") + '">' + nmd(rows[i][0]) + "</text>"; });
      g += '<text class="td-lv up" x="' + (W - R + 6) + '" y="' + (T + 14) + '">고 ' + l[8] + '</text><text class="td-lv dn" x="' + (W - R + 6) + '" y="' + (H - B) + '">저 ' + l[9] + "</text>";
      return '<svg viewBox="0 0 ' + W + " " + H + '" width="' + W + '" height="' + H + '">' + g + "</svg>";
    });
  }
  function legend(ser) { return '<div class="td-leg">' + ser.map(function (s) { return '<span class="' + (s.w >= 2.4 ? "b" : "") + '"><i class="' + (s.dash ? "d" : "") + '" data-st="' + (s.dash ? "border-top-color:" : "background:") + s.c + '"></i>' + esc(s.n) + "</span>"; }).join("") + "</div>"; }
  function zoomBtn(k) { return '<button type="button" class="fl-zoom" data-zoom="' + k + '">확대</button>'; }
  var ZM = {};
  function zoomable(k, t, draw) { ZM[k] = { t: t, draw: draw }; }
  function openZoom(k) { var z = ZM[k]; if (!z || !window.ZOOM) return; window.ZOOM.open([{ t: z.t, cls: "xv2 fl-zf", html: function () { return z.draw(Math.max(320, Math.min(620, window.innerHeight - 220))); }, after: function (f) { TA.mount(f); } }], 0); }
  /* 종목 주가 크게 — 상세 자료(t/<흐름>.json)의 130일 종가 */
  function openPx(c, id) {
    var t = id ? th(id) : D.themes.filter(function (x) { return x.rank.indexOf(c) >= 0; })[0]; if (!t || !window.ZOOM) return;
    det(t.id).then(function (d) {
      var L = t.rank.filter(function (k) { return d.px[k]; }), i = Math.max(0, L.indexOf(c));
      window.ZOOM.open(L.map(function (k) {
        var s = D.stocks[k] || {}, p = d.px[k];
        return { t: nm(k) + " (" + k + ")", sub: t.name + " · 1개월 " + pct(s.m1) + " · 52주 고점 대비 " + pct(s.off), cls: "xv2 fl-zf", after: function (f) { TA.mount(f); },
          html: function () { return lines([{ n: nm(k) + " 종가", c: t.color, p: d.d.map(function (x, j) { return [x, p[j]]; }), w: 2.6, now: 1 }], { h: Math.max(300, Math.min(560, window.innerHeight - 250)), tu: "달러", f: function (v) { return usd(v); } }) + '<p class="td-note">종가 기준 최근 130거래일(달러). <a class="fl-a" href="https://finance.yahoo.com/quote/' + encodeURIComponent(k) + '" target="_blank" rel="noopener">야후에서 보기 ›</a></p>'; } };
      }), i);
    }).catch(function () {});
  }
  function det(id) { return DET[id] ? Promise.resolve(DET[id]) : get("t/" + encodeURIComponent(id) + ".json").then(function (d) { DET[id] = d; return d; }); }
  function note(day) { if (NT[day] !== undefined) return Promise.resolve(NT[day]); if (!Y.days[day] || !Object.keys(Y.days[day].arts || {}).length) return Promise.resolve(null); return get("notes/" + day + ".json").then(function (n) { NT[day] = n; return n; }, function () { NT[day] = null; return null; }); }

  /* ---------- 공통 머리 ---------- */
  function tabs(o) { return '<nav class="x-tabs fl-tabs">' + [["", "오늘의 흐름"], ["early", "초기 흐름"], ["cmp", "흐름 비교"]].map(function (t) { return '<a href="#flow' + (t[0] ? "/" + t[0] : "") + '"' + (t[0] === o ? ' class="on"' : "") + ">" + t[1] + "</a>"; }).join("") + "</nav>"; }
  function hero(t, p, side, back) { return '<header class="x-hero" data-io><div>' + (back || "") + '<div class="x-eyebrow">US · Market Flow</div><h1>' + t + "</h1><p>" + p + "</p></div>" + (side || "") + "</header>"; }
  function stamp() { return '<span class="x-live"><i></i>' + mdw(D.asof) + " 미국장 마감 · 갱신 " + esc(D.updated) + " 한국시간</span>"; }
  function thin() { return D.thin != null && D.thin < 65 ? '<p class="fl-thin"><b>거래가 얇은 날입니다.</b> ' + mdw(D.asof) + " 시장 전체 거래대금이 최근 20일 평균의 " + Math.round(D.thin) + "%였습니다. 그래서 거래량은 그대로 견주지 않고 「시장 전체 거래대금에서 차지하는 몫」으로 봅니다.</p>" : ""; }

  /* ---------- 오늘의 흐름 ---------- */
  function fresh() {   // 맨 위: 지금 막 시작된 흐름
    var N = D.new;
    var body = !N.length ? '<div class="td-empty">최근 한 달 사이 새로 켜진 흐름이 없습니다.</div>' : N.map(function (x, i) {
      var t = th(x.id); if (!t) return "";
      return '<a class="fl-new' + (i ? "" : " first") + '" href="#flow/t/' + x.id + '" data-st="--tc:' + t.color + '"><div class="fl-new-t">' + gp(x.g) + ty(x.ty) + "<span>" + mdw(x.d) + " · " + ago(x.d) + "</span></div><h3>" + esc(t.name) + "</h3>" + '<p class="fl-new-d">' + esc(t.desc) + "</p>" +
        '<div class="fl-new-k"><div><em>켜진 날 평균</em>' + P(x.d1) + "</div><div><em>거래 몫</em><span>평소의 " + X(x.tb) + "</span></div><div><em>같이 뛴 종목</em><span>" + x.nb + " / " + x.nm + '</span></div><div><em>그 뒤 지금까지</em>' + (x.d === D.asof ? "<span>오늘 켜짐</span>" : P(x.aft)) + "</div></div>" +
        '<div class="fl-new-l"><em>먼저 움직인 종목</em>' + x.ld.map(function (c) { return "<b>" + esc(nm(c)) + "</b>"; }).join("") + "</div></a>";
    }).join("");
    return '<section data-io><div class="td-sh"><h2 class="fl-h">지금 막 시작된 흐름</h2><span class="td-note">최근 한 달 안에, 한동안 조용하다가 거래와 주가가 처음 같이 터진 것</span><a class="x-btn sm" href="#flow/early">초기 흐름 달력 ›</a></div><div class="fl-news n' + Math.min(4, N.length) + '">' + body + "</div>" + perfLine() + "</section>";
  }
  function pf(h, p, g) { return E.perf.rows.filter(function (r) { return r.h === h && r.p === p && r.g === g; })[0]; }
  /* 성적 한 문장 — 숫자는 자료에서 그대로(갱신돼도 말이 숫자와 어긋나지 않게 크기에 따라 말을 고름) */
  function verdict(b, c) {
    var d = b.avg - b.base, e = c.avg - c.base, w = function (x) { return x >= 1 ? "높았습니다" : x <= -1 ? "낮았습니다" : "비슷했습니다"; };
    return "1개월 뒤에는 S&amp;P 500보다 평균 <b>" + sg(b.avg, 1, "%p") + "</b>로 아무 날이나 골랐을 때(" + sg(b.base, 1, "%p") + ")보다 " + w(d) + ". 하지만 " + b.n + "번 가운데 <b>" + Math.round(100 - b.win) + "%는 시장보다 못했고</b>, 3개월 뒤에는 " + sg(c.avg, 1, "%p") + "로 평소(" + sg(c.base, 1, "%p") + ")" + (Math.abs(e) < 1 ? "와 " : "보다 ") + w(e) + ".";
  }
  function perfLine() {
    var b = pf("1개월", "out", "all"), c = pf("3개월", "out", "all"); if (!b || !c) return "";
    return '<p class="fl-perfl"><b>이 표시의 지난 성적(2025년부터)</b> ' + verdict(b, c) + ' 살 때를 알려 주는 표시가 아니라 <b>들여다볼 때</b>를 알려 주는 표시입니다. <a class="fl-a" href="#flow/early" data-perf="1">성적표 보기 ›</a></p>';
  }
  function pick(id, i) {
    var t = th(id); if (!t) return ""; var s = t.st;
    return '<a class="td-pk" href="#flow/t/' + id + '" data-st="--tc:' + t.color + '"><div class="td-pk-top"><span class="td-pk-no fl-no">' + (i + 1) + "</span>" + sigTag(id) + "</div><h3>" + esc(t.name) + '</h3><div class="td-pk-ret"><div><em>오늘</em>' + P(s.d1) + "</div><div><em>1주</em>" + P(s.w1) + "</div><div><em>1개월</em>" + P(s.m1) + "</div></div>" + TA.spark(t.idx, t.color) +
      '<ul class="td-pk-why">' + t.reason.map(function (r) { return "<li>" + esc(r) + "</li>"; }).join("") + '</ul><div class="td-pk-lead"><em>대장 후보</em><span class="fl-lds">' + leadNames(t.lead) + "</span></div></a>";
  }
  function sigTag(id) { var x = D.new.filter(function (q) { return q.id === id; })[0]; return x ? gp(x.g) + '<span class="fl-sig">' + md(x.d) + " 켜짐</span>" : ""; }
  function whyBoard() {   // 날짜별 상위 6과 이유
    var ks = Object.keys(Y.days).sort(), k = V.day && Y.days[V.day] ? V.day : ks[ks.length - 1], i = ks.indexOf(k), e = Y.days[k], n = NT[k];
    var chips = ks.slice(-5).map(function (d) { return '<button type="button" data-day="' + d + '"' + (d === k ? ' class="on"' : "") + ">" + mdw(d) + "</button>"; }).join("");
    var cards = e.top.map(function (x, j) {
      var t = th(x.id); if (!t) return ""; var a = n && n.themes.filter(function (q) { return q.id === x.id; })[0], s = a && a.story, first = a && a.kind === "first";
      return '<article class="fl-why" data-st="--tc:' + t.color + '"><header><i class="fl-no">' + (j + 1) + '</i><a href="#flow/t/' + x.id + '"><h3>' + esc(t.name) + "</h3></a><span>" + P(x.d1) + "<small>그날</small></span><span>" + P(x.w1) + "<small>1주</small></span></header>" +
        '<p class="fl-nth">' + (x.nth === 1 ? '<b class="fl-nw">처음 상위 6</b>' : md(x.st) + "부터 상위 6에 " + x.nth + "일째") + "</p>" +
        (s ? "<h4>" + esc(s.title) + '</h4><p class="fl-lead">' + rich(s.lead) + '</p><a class="fl-more" href="#flow/t/' + x.id + "/" + k + '">' + (first ? "왜 떴는지 자세히 ›" : "오늘 바뀐 것 ›") + "</a>" : n ? '<p class="fl-lead fl-dim">이유 글이 없습니다.</p>' : '<p class="fl-lead fl-dim">이 날짜는 이유 글을 쓰지 않았습니다. 순위와 숫자만 남아 있습니다.</p>') +
        '<div class="fl-chips">' + x.lead.map(function (c) { return '<span class="fl-ln">' + esc(nm(c)) + "</span>"; }).join("") + "</div></article>";
    }).join("");
    return '<section id="fl-why" data-io><div class="td-sh"><h2>왜 떴나 <small class="fl-sm">' + long(k) + " 상위 6 흐름</small></h2></div>" +
      '<div class="fl-days"><div class="x-seg"><button type="button" data-day="' + (ks[i - 1] || "") + '"' + (i > 0 ? "" : " disabled") + ' aria-label="하루 앞">‹</button>' + chips + '<button type="button" data-day="' + (ks[i + 1] || "") + '"' + (i < ks.length - 1 ? "" : " disabled") + ' aria-label="하루 뒤">›</button></div><span>S&amp;P 500 ' + P(e.spx, 2) + "</span><span>나스닥 " + P(e.ndq, 2) + "</span></div>" +
      (n && n.headline ? '<p class="fl-head">' + rich(n.headline) + "</p>" : "") + '<div class="fl-whys">' + cards + "</div></section>";
  }
  function bindWhy() {
    var b = document.getElementById("fl-why"); if (!b) return;
    on("[data-day]", "click", function (e) {
      if (!e.dataset.day) return; V.day = e.dataset.day;
      note(V.day).then(function () { var o = document.getElementById("fl-why"); if (!o) return; o.insertAdjacentHTML("afterend", whyBoard()); o.remove(); var q = document.getElementById("fl-why"); q.classList.add("io-in"); mount(q); bindWhy(); });
    }, b);
  }
  function heat() {
    var k = V.heat, L = D.themes.slice().sort(function (a, b) { return (b.st[k] == null ? -999 : b.st[k]) - (a.st[k] == null ? -999 : a.st[k]); }), capv = { d1: 5, w1: 12, m1: 25 }[k];
    var bg = function (v) { if (v == null) return "var(--td-h0)"; var a = (.1 + Math.min(1, Math.abs(v) / capv) * .62).toFixed(3); return v >= 0 ? "rgba(214,48,64," + a + ")" : "rgba(52,96,204," + a + ")"; };
    var row = function (t) {
      return '<a class="fl-hr" href="#flow/t/' + t.id + '"><b data-st="--tc:' + t.color + '">' + esc(t.name) + "</b><strong>" + P(t.st[k]) + '</strong><span class="td-tiles">' + t.chain.map(function (g) { return '<span class="td-tile" data-st="flex:' + g.codes.length + ";background:" + bg(g[k]) + ';color:#fff" title="' + esc(g.name + " " + pct(g[k]) + "\n" + g.codes.map(function (c) { return nm(c) + " " + pct((D.stocks[c] || {})[k]); }).join("\n")) + '"><em>' + esc(g.name) + "</em><b>" + pct(g[k]) + "</b></span>"; }).join("") + "</span></a>";
    };
    var body = V.all ? L.map(row).join("") : L.slice(0, 12).map(row).join("") + '<div class="fl-gap">가장 약했던 다섯</div>' + L.slice(-5).map(row).join("");
    return '<section class="td-card" id="fl-heat" data-io><div class="td-ch"><h2>어디가 좋았나 <small>흐름 → 밸류체인 · 칸 너비 = 종목 수</small></h2><div class="td-seg">' + [["d1", "오늘"], ["w1", "1주"], ["m1", "1개월"]].map(function (x) { return '<button type="button" data-heat="' + x[0] + '"' + (k === x[0] ? ' class="on"' : "") + ">" + x[1] + "</button>"; }).join("") + '</div></div><div class="td-heat">' + body + '</div><button type="button" class="x-btn wide" data-all="1">' + (V.all ? "접기" : "흐름 " + L.length + "개 모두 보기") + "</button></section>";
  }
  function bindHeat() {
    var b = document.getElementById("fl-heat"); if (!b) return;
    var re = function () { var o = document.getElementById("fl-heat"); o.insertAdjacentHTML("afterend", heat()); o.remove(); var q = document.getElementById("fl-heat"); q.classList.add("io-in"); mount(q); bindHeat(); };
    on("[data-heat]", "click", function (e) { V.heat = e.dataset.heat; re(); }, b); on("[data-all]", "click", function () { V.all = !V.all; re(); }, b);
  }
  function market() {
    var h = D.health, B = h.breadth.slice(-130), l = B[B.length - 1], w = B[B.length - 6] || B[0], col = h.score >= 55 ? "var(--up)" : h.score >= 35 ? "var(--k-px)" : "var(--down)", arc = "M18 104 A82 82 0 0 1 182 104";
    var s1 = [{ n: "200일선 위 종목", s: "200일선", c: "#FFFFFF", p: B.map(function (r) { return [r[0], r[2]]; }), w: 2.6 }, { n: "50일선 위 종목", s: "50일선", c: "#3D8BFF", p: B.map(function (r) { return [r[0], r[3]]; }), w: 1.6 }];
    var s2 = [{ n: "5·10·20·60·120일선 정배열", s: "장기", c: "#FFFFFF", p: B.map(function (r) { return [r[0], r[4]]; }), w: 2.6 }, { n: "5·10·20일선 정배열", s: "단기", c: "#3D8BFF", p: B.map(function (r) { return [r[0], r[5]]; }), w: 1.6 }];
    var f = function (v) { return v.toFixed(0) + "%"; }, o = { h: 200, names: 1, r: 96, u: "%", tu: "%", f: f };
    var box = function (t, sub, big, d, body, k) { return '<div class="td-brb"><div class="td-brb-h"><em>' + t + "</em><b>" + big + "</b>" + d + "</div>" + '<p class="td-note">' + sub + "</p>" + body + "</div>"; };
    var dl = function (a, b) { return "<span>1주 전보다 " + PP(a - b) + "</span>"; };
    return '<section class="td-card td-trend" data-io><div class="td-ch"><h2>시장 체력 <small>거래가 있는 미국 종목 ' + l[1].toLocaleString("en-US") + "곳 · 최근 6개월</small></h2></div><div class=\"td-tr-grid\"><div class=\"td-sc\"><div class=\"td-gw\"><svg class=\"td-gg\" viewBox=\"0 0 200 116\"><path class=\"bg\" d=\"" + arc + '" pathLength="100"/><path class="fg" d="' + arc + '" pathLength="100" stroke="' + col + '" data-st="--v:' + Math.max(.5, h.score) + '"/></svg><div class="td-gn"><b data-cnt="' + h.score + '" data-st="color:' + col + '">' + h.score + '</b><small>/ 100</small><em data-st="color:' + col + '">' + esc(h.label) + '</em></div></div><div class="td-scis">' +
      h.items.map(function (x) { return '<div class="td-sci' + (x[1] >= 99 ? " ok" : x[1] <= 1 ? " no" : "") + '"><span>' + esc(x[0]) + '</span><i><i data-st="width:' + x[1] + '%"></i></i><b>' + Math.round(x[1]) + "<small>%</small></b></div>"; }).join("") + "</div></div>" +
      box("200일선 위 종목", "종가가 자기 200일 평균선 위에 있는 종목 비율. 절반이 넘으면 시장의 절반 이상이 오르는 추세.", l[2].toFixed(1) + "%", dl(l[2], w[2]), legend(s1) + lines(s1, Object.assign({ base: 50 }, o))) +
      box("정배열 종목", "짧은 평균선이 긴 평균선 위에 차례로 놓인 종목 = 오르는 추세가 자리 잡은 종목.", l[4].toFixed(1) + "%", dl(l[4], w[4]), legend(s2) + lines(s2, o)) +
      '<div class="td-brb fl-w2"><div class="td-brb-h"><em>52주 신고가 · 신저가</em><b><span class="up">' + l[8] + '</span> <i>/</i> <span class="dn">' + l[9] + "</span></b><span>오른 " + l[6] + " · 내린 " + l[7] + '</span></div><p class="td-note">그날 52주 최고가를 새로 쓴 종목(위, 빨강)과 최저가를 새로 쓴 종목(아래, 파랑) 수.</p>' + hilo(B) + "</div></div></section>";
  }
  function indices() {
    return '<div class="fl-mks" data-io>' + ["GSPC", "IXIC", "RUT"].map(function (k) { var m = D.market[k]; return m ? '<div class="td-mk"><div class="td-mk-h"><span class="td-mk-n">' + esc(m.n) + "</span><b>" + m.c.toLocaleString("en-US", { maximumFractionDigits: 2 }) + "</b>" + P(m.d1, 2) + '</div><div class="td-mk-s">' + TA.spark(m.idx) + '<div class="td-mk-r"><span>1주 ' + P(m.w1) + "</span><span>1개월 " + P(m.m1) + "</span><span>3개월 " + P(m.m3) + "</span></div></div></div>" : ""; }).join("") + "</div>";
  }
  function home() {
    var h = D.health, tone = h.score >= 55 ? "up" : h.score >= 35 ? "neu" : "dn";
    host.innerHTML = tabs("") + hero("흐름", "거래와 주가가 어디로 몰리는지, 미국 종목 " + Object.keys(D.stocks).length + "개를 " + D.themes.length + "개 흐름으로 묶어 봅니다. " + stamp(), '<div class="x-verdict ' + tone + '"><em>지금 미국 시장</em><b>' + esc(h.label) + "</b><span>체력 점수 " + h.score + " / 100</span></div>") + thin() +
      fresh() +
      '<section data-io><div class="td-sh"><h2>오늘의 추천 흐름</h2><span class="td-note">시장보다 강하고, 거래가 늘고, 여러 종목이 같이 오르는 순서로 셋</span></div><div class="td-pks">' + D.picks.map(pick).join("") + "</div></section>" +
      whyBoard() + heat() + '<div class="td-sh"><h2>시장</h2><span class="td-note">흐름이 좋아도 시장이 무너지면 같이 밀립니다</span></div>' + indices() + market() + foot();
    bindWhy(); bindHeat(); on("[data-perf]", "click", function () { V.goPerf = 1; }); mount(host);
  }
  function foot() { return '<p class="td-foot">자료: 야후 파이낸스 일봉, 시가총액은 트레이딩뷰. 흐름의 등락은 묶인 종목의 단순 평균입니다. 흐름 목록과 종목 구성은 직접 묶은 것이라 다른 곳의 분류와 다를 수 있습니다. 미국은 외국인·기관 순매수를 날마다 공개하지 않아 넣지 않았습니다. 투자 권유가 아닙니다.</p>'; }

  /* ---------- 초기 흐름 ---------- */
  function cal(sel) {
    var ks = Object.keys(E.days).sort(), mo = V.mo || sel.slice(0, 6), y = +mo.slice(0, 4), m = +mo.slice(4, 6), ms = [];
    ks.forEach(function (k) { if (ms.indexOf(k.slice(0, 6)) < 0) ms.push(k.slice(0, 6)); }); var mi = ms.indexOf(mo);
    var lead = (new Date(y, m - 1, 1).getDay() + 6) % 7, last = new Date(y, m, 0).getDate(), c = []; if (lead > 4) lead = 0;
    for (var i = 0; i < lead; i++) c.push('<div class="nt-c off"></div>');
    for (var d = 1; d <= last; d++) {
      var wd = new Date(y, m - 1, d).getDay(); if (!wd || wd === 6) continue;
      var k = mo + (d < 10 ? "0" : "") + d, e = E.days[k];
      if (!e) { c.push('<div class="nt-c empty"><b>' + d + "</b>" + (k > ks[ks.length - 1] || k < ks[0] ? "" : "<small>휴장</small>") + "</div>"); continue; }
      c.push('<div class="nt-c fl-c' + (k === sel ? " on" : "") + (e.length ? " has" : "") + '"><a class="nt-ch" href="#flow/early/' + k + '"><b>' + d + "</b>" + (e.length ? "<em>" + e.length + "</em>" : "") + "</a>" + (e.map(function (x) { var t = th(x.id); return '<a class="nt-chip fl-cc" data-id="' + esc(x.id) + '" data-k="' + k + '" data-st="--tc:' + (t ? t.color : "var(--accent)") + '" href="#flow/early/' + k + '" title="' + esc(x.n + " · " + GR[x.g][0] + " · " + TY[x.ty] + " · 같이 뛴 " + x.nb + "종목") + '">' + gp(x.g) + "<span>" + esc(x.n) + "</span></a>"; }).join("") || '<small class="ea-none">없음</small>') + "</div>");
    }
    return '<section class="x-card nt-cal" id="fl-cal" data-io><div class="x-ch"><h2>' + y + "년 " + m + '월 <small>칸마다 그날 처음 켜진 흐름 · 누르면 아래에 종목이 열림</small></h2><div class="x-seg"><button type="button" data-mo="' + (ms[mi - 1] || "") + '"' + (mi > 0 ? "" : " disabled") + '>‹ 이전 달</button><button type="button" data-mo="' + (ms[mi + 1] || "") + '"' + (mi < ms.length - 1 ? "" : " disabled") + '>다음 달 ›</button></div></div><div class="fl-lg"><span>' + gp("s") + GR.s[1] + "</span><span>" + gp("w") + GR.w[1] + "</span></div>" +
      '<div class="nt-wd fl-cg">' + ["월", "화", "수", "목", "금"].map(function (w) { return "<span>" + w + "</span>"; }).join("") + '</div><div class="nt-grid fl-cg">' + c.join("") + "</div></section>";
  }
  function sigBox(x, k, open) {
    var t = th(x.id), past = k !== E.asof, key = k + x.id, allm = V.allm[key], hot = x.mem.filter(function (r) { return r.b || r.ld; }), rest = x.mem.filter(function (r) { return !r.b && !r.ld; });
    var row = function (r) { return '<tr class="td-row' + (r.b ? " hot" : "") + '" data-go="' + esc(r.c) + '" data-th="' + esc(x.id) + '" tabindex="0"><td class="td-nm"><b class="fl-co">' + esc(nm(r.c)) + "</b>" + (r.ld ? '<em class="fl-tag ld">먼저 움직임</em>' : "") + (r.b ? '<em class="fl-tag pop">터짐</em>' : "") + "<small>" + esc(r.c) + '</small></td><td class="num">' + P(r.d1, 2) + '</td><td class="num">' + amt(r.amt) + '</td><td class="num">' + X(r.x) + '</td><td class="num">' + P(r.r60) + '</td><td class="num">' + P(r.off) + "</td>" + (past ? '<td class="num">' + P(r.aft) + "</td>" : "") + "</tr>"; };
    var kv = function (a, b) { return "<span><em>" + a + "</em><b>" + b + "</b></span>"; };
    return '<details class="x-card fl-t" id="fl-t-' + esc(x.id) + '" data-id="' + esc(x.id) + '" data-st="--tc:' + (t ? t.color : "var(--accent)") + '"' + (open ? " open" : "") + "><summary><div class=\"fl-t1\">" + gp(x.g) + "<h3>" + esc(x.n) + "</h3>" + ty(x.ty) + '</div><div class="fl-kv">' + kv("그날 평균", P(x.d1, 2)) + kv("S&amp;P 500보다", PP(x.x1, 2)) + kv("거래 몫", "평소의 " + X(x.tb)) + kv("같이 뛴 종목", x.nb + " / " + x.nm) + kv("켜지기 전 60일", P(x.r0)) + (past ? kv("그 뒤 지금까지", P(x.aft)) + kv("그 뒤 S&amp;P 500보다", PP(x.xaft)) : "") + "</div>" +
      (x.prev ? '<p class="fl-pv">앞서 <a href="#flow/early/' + x.prev.d + '">' + ym(x.prev.d) + "</a>에도 " + gp(x.prev.g) + "로 켜졌던 흐름</p>" : "") + '</summary><div class="td-tw"><table class="td-tb fl-etb"><thead><tr><th>종목</th><th class="num">그날</th><th class="num">거래대금</th><th class="num">거래 몫<br><small>평소의 몇 배</small></th><th class="num">60일</th><th class="num">52주 고점 대비</th>' + (past ? '<th class="num">그 뒤<br><small>지금까지</small></th>' : "") + "</tr></thead><tbody>" + hot.concat(allm ? rest : []).map(row).join("") + '</tbody></table></div><div class="fl-btns">' + (rest.length ? '<button type="button" class="x-btn" data-rest="' + key + '">' + (allm ? "접기" : "아직 조용한 종목 " + rest.length + "개 보기") + "</button>" : "") + '<a class="x-btn" href="#flow/t/' + esc(x.id) + '">' + esc(x.n) + " 흐름 전체 ›</a></div></details>";
  }
  function dayList(k) {
    var e = E.days[k] || [], op = e.some(function (x) { return x.id === V.open; }) ? V.open : e[0] && e[0].id;
    return '<div id="fl-list"><div class="td-sh"><h2>' + long(k) + '</h2><span class="td-note">' + (e.length ? "켜진 흐름 " + e.length + "개 · 제목을 누르면 접고 펴기 · 종목을 누르면 회사 화면" : "처음 켜진 흐름이 없는 날입니다") + "</span></div>" + (e.map(function (x) { return sigBox(x, k, x.id === op); }).join("") || '<div class="x-card td-empty">이날은 조용했습니다. 달력에서 색이 들어간 날을 눌러 보세요.</div>') + "</div>";
  }
  function perf() {
    var G = [["all", "켜진 신호 전부"], ["s", "강"], ["w", "관찰"], ["low", "바닥에서 터짐"], ["slow", "조금씩 오르다 터짐"], ["late", "이미 많이 오른 뒤"]], hs = ["1주", "1개월", "3개월"];
    var cell = function (r) { return !r || !r.n ? '<td class="num fl-dim">—</td>' : '<td class="num fl-pc"><b class="' + cls(r.avg) + '">' + sg(r.avg, 1, "%p") + "</b><small>평소 " + sg(r.base, 1, "%p") + " · 이긴 비율 " + Math.round(r.win) + "% · " + r.n + "번</small></td>"; };
    var tb = function (p, t, sub) { return '<h4 class="fl-pt">' + t + "<small>" + sub + '</small></h4><div class="td-tw"><table class="td-tb fl-ptb"><thead><tr><th>신호</th>' + hs.map(function (h) { return '<th class="num">' + h + " 뒤</th>"; }).join("") + "</tr></thead><tbody>" + G.map(function (g) { return "<tr" + (g[0] === "all" ? ' class="all"' : "") + "><td><b>" + g[1] + "</b></td>" + hs.map(function (h) { return cell(pf(h, p, g[0])); }).join("") + "</tr>"; }).join("") + "</tbody></table></div>"; };
    var a = pf("1개월", "in", "s"), b = pf("1개월", "out", "s"), all = pf("1개월", "out", "all"), a3 = pf("3개월", "out", "all");
    return '<section class="x-card" id="fl-perf" data-io><div class="x-ch"><h2>이 표시, 정말 맞았나 <small>S&amp;P 500보다 얼마나 더 올랐나 — 켜진 다음 거래일부터 잰 평균</small></h2></div>' +
      '<div class="fl-say"><p><b>솔직한 결론</b> ' + (all && a3 ? "2025년부터 켜진 흐름은 " + verdict(all, a3) : "") + "</p>" + (a && b ? "<p>「강」만 보면 기준을 고를 때 본 2022~24년에 1개월 뒤 " + sg(a.avg, 1, "%p") + "(평소 " + sg(a.base, 1, "%p") + ")였고, 그 뒤 2025년부터 다시 재니 " + sg(b.avg, 1, "%p") + "(평소 " + sg(b.base, 1, "%p") + ")로 " + (b.avg - b.base < a.avg - a.base ? "앞선 폭이 줄었습니다" : "앞선 폭이 유지됐습니다") + ".</p>" : "") + '<p>평균은 몇 번의 큰 성공이 끌어올린 값입니다. 그래서 이 표시는 <b>후보를 일찍 좁혀 주는 도구</b>로만 쓰고, 켜진 뒤에 이유 글과 종목들이 정말 같이 가는지를 보고 판단하세요.</p></div>' +
      tb("out", "2025년부터 — 확인용", "기준을 정한 뒤의 기간. 이쪽이 실력에 가깝습니다") + tb("in", "2022~24년 — 기준을 고를 때 본 기간", "좋게 나올 수밖에 없는 쪽") +
      '<ul class="fl-lim"><li>신호는 그날까지의 자료로만 켭니다(뒷날 자료를 안 씀). 켜지는 기준은 2022~24년만 보고 정했습니다.</li><li>다만 흐름의 종목 구성은 <b>오늘 기준</b>이라, 이미 크게 오른 회사가 들어 있어 과거 성적이 좋게 나옵니다. 그래서 같은 구성으로 잰 「평소」와 나란히 놓았습니다.</li><li>같은 시기에 여러 흐름이 같이 켜지면 서로 겹치는 기록이라, 횟수만큼 확실한 것은 아닙니다. 수수료와 세금은 빼지 않았습니다.</li><li>우연인지도 시험했습니다(2026년 12월 24일까지의 자료). 2025년부터 켜진 날짜들을 통째로 다른 날로 밀어 봤더니, 1개월 성적이 이만큼 이상 나온 경우가 <b>약 6%</b>, 3개월 성적은 <b>약 42%</b>였습니다. 1개월은 우연이라고만 보기는 어렵지만 확실하다고 할 정도는 아니고, 3개월은 우연과 구별되지 않습니다.</li></ul></section>';
  }
  function big() {
    if (!E.big || !E.big.length) return "";
    var L = V.big ? E.big : E.big.slice(0, 20), no = E.big.filter(function (x) { return !x.sig; }).length;
    return '<section class="x-card" id="fl-big" data-io><div class="x-ch"><h2>크게 간 흐름을 얼마나 일찍 잡았나 <small>흐름마다 2022년 뒤 가장 크게 오른 구간 하나씩 · 크게 오른 순 · ' + E.big.length + "개 가운데 못 잡은 것 " + no + '개</small></h2></div><div class="td-tw"><table class="td-tb fl-btb"><thead><tr><th>흐름</th><th>오른 구간</th><th class="num">구간 전체</th><th>처음 켜진 날</th><th class="num">켜지기 전에<br>이미 오른 폭</th><th class="num">켜진 뒤<br>남아 있던 폭</th></tr></thead><tbody>' + L.map(function (x) {
      return '<tr class="td-row" data-tgo="' + esc(x.id) + '" tabindex="0"><td><b class="fl-tn" data-st="--tc:' + ((th(x.id) || {}).color || "var(--accent)") + '">' + esc(x.n) + "</b></td><td>" + ym(x.a) + " → " + ym(x.b) + '</td><td class="num">' + P(x.g, 0) + "</td>" + (x.sig ? "<td>" + ym(x.sig) + " " + gp(x.gr) + '</td><td class="num">' + pct(x.bef, 0) + '</td><td class="num">' + P(x.left, 0) + "</td>" : '<td colspan="3" class="fl-dim">못 잡음</td>') + "</tr>";
    }).join("") + '</tbody></table></div><div class="fl-btns"><button type="button" class="x-btn" data-big="1">' + (V.big ? "접기" : E.big.length + "개 모두 보기") + '</button></div><p class="td-note fl-mt">크게 오른 뒤에 골라 만든 표라 표시의 실력을 재는 표가 아닙니다(뒷북 치우침). 「얼마나 늦게 켜졌나」만 보세요. 실력은 위의 성적표가 맞습니다.</p></section>';
  }
  function early(day) {
    var ks = Object.keys(E.days).sort(), last = ks[ks.length - 1], hit = ks.filter(function (k) { return E.days[k].length; }).pop() || last, k = day && E.days[day] ? day : hit;
    V.mo = day ? k.slice(0, 6) : V.mo || k.slice(0, 6);
    var draw = function (keep) {
      host.innerHTML = tabs("early") + hero("초기 흐름", "석 달 동안 조용하던 흐름에 거래가 처음 몰리고, 안의 여러 종목이 같이 뛴 날을 달력에 모읍니다. 바닥에서 갑자기 터진 것과 조금씩 오르다 터진 것을 둘 다 잡습니다. " + stamp()) +
        recent() + cal(k) + dayList(k) + perf() + big() + foot();
      on("[data-mo]", "click", function (b) { if (!b.dataset.mo) return; V.mo = b.dataset.mo; var y = window.scrollY; draw(1); window.scrollTo(0, y); });
      on("[data-rest]", "click", function (b) { V.allm[b.dataset.rest] = !V.allm[b.dataset.rest]; V.open = b.closest(".fl-t").dataset.id; var y = window.scrollY; draw(1); window.scrollTo(0, y); });
      on("[data-big]", "click", function () { V.big = !V.big; var y = window.scrollY; draw(1); window.scrollTo(0, y); });
      on(".fl-cc, .fl-rc", "click", function (a, ev) { if (ev.metaKey || ev.ctrlKey) return; V.open = a.dataset.id; if (a.dataset.k === k) { ev.preventDefault(); var t = document.getElementById("fl-t-" + V.open); if (t) { t.open = true; go(t); } } });
      rows(); mount(host); if (keep) host.querySelectorAll("[data-io]").forEach(function (e) { e.classList.add("io-in"); });
    };
    draw();
    if (V.goPerf) { V.goPerf = 0; return function () { go(document.getElementById("fl-perf")); }; }
    return day ? function () { go(document.getElementById("fl-t-" + V.open) || document.getElementById("fl-list")); } : null;
  }
  function go(el) { if (el) window.scrollTo(0, el.getBoundingClientRect().top + window.scrollY - 76); }
  function recent() {
    var r = []; Object.keys(E.days).sort().reverse().forEach(function (k) { E.days[k].forEach(function (x) { if (r.length < 8) r.push([k, x]); }); });
    return r.length ? '<section class="x-card" data-io><div class="x-ch"><h2>최근에 켜진 흐름</h2></div><div class="fl-rcs">' + r.map(function (a) { var x = a[1], t = th(x.id); return '<a class="fl-rc" href="#flow/early/' + a[0] + '" data-id="' + esc(x.id) + '" data-k="' + a[0] + '" data-st="--tc:' + (t ? t.color : "var(--accent)") + '"><span>' + gp(x.g) + mdw(a[0]) + "</span><b>" + esc(x.n) + "</b><small>" + TY[x.ty] + (a[0] === E.asof ? "" : " · 그 뒤 " + P(x.aft)) + "</small></a>"; }).join("") + "</div></section>" : "";
  }
  function rows() {   // 표의 종목 줄 → 회사 화면(없으면 주가 확대), 흐름 줄 → 흐름 화면
    var act = function (sel, f) { on(sel, "click", function (e, ev) { if (!ev.target.closest("a,button")) f(e); }); on(sel, "keydown", function (e, ev) { if (ev.key === "Enter" && ev.target === e) f(e); }); };
    act("[data-go]", function (e) { var c = e.dataset.go, s = D.stocks[c]; if (s && s.co) location.hash = "usa/c/" + encodeURIComponent(c); else openPx(c, e.dataset.th); });
    act("[data-tgo]", function (e) { if (th(e.dataset.tgo)) location.hash = "flow/t/" + e.dataset.tgo; });
  }

  /* ---------- 흐름 비교 ---------- */
  var CP = [[1, "오늘", "d1"], [5, "1주", "w1"], [21, "1개월", "m1"], [60, "3개월", "m3"]];
  var CC = ["#FFD23F", "#FF6A3D", "#2FD9C4", "#5CC8F0", "#8BD450"];
  function ret(a, n) { var b = a[Math.max(0, a.length - 1 - n)]; return b ? (a[a.length - 1] / b - 1) * 100 : null; }
  function cmp() {
    var n = +V.cmp, span = Math.max(n, 5), lab = CP.filter(function (x) { return x[0] === n; })[0][1], R = D.themes.map(function (t) { return { t: t, r: ret(t.idx, n) }; }).sort(function (a, b) { return b.r - a.r; });
    var pts = function (a) { var v = a.slice(-(span + 1)), d = D.d.slice(-(span + 1)); return v.map(function (x, i) { return [d[i], +(x / v[0] * 100 - 100).toFixed(2)]; }); };
    var ser = R.slice(0, 5).map(function (x, i) { return { n: x.t.name, c: CC[i], p: pts(x.t.idx), w: 2.6 }; });
    ser.push({ n: "S&P 500", c: "#FFFFFF", p: pts(D.market.GSPC.idx), w: 1.6, dash: 1 }, { n: "나스닥", c: "#A9B5C6", p: pts(D.market.IXIC.idx), w: 1.6, dash: 1 });
    var draw = function (h) { return legend(ser) + lines(ser.map(function (s) { return Object.assign({}, s, { p: s.p.slice() }); }), { h: h, base: 0, names: 1, u: "%", tu: "%", f: function (v) { return pct(v); } }); };
    zoomable("cmp", "흐름 비교 — " + lab + " 상위 다섯과 S&P 500 · 나스닥", draw);
    var mx = Math.max.apply(null, R.map(function (x) { return Math.abs(x.r); })) || 1, sp = ret(D.market.GSPC.idx, n), nq = ret(D.market.IXIC.idx, n);
    var bar = function (nm2, r, c, href, k) { return "<" + (href ? 'a href="' + href + '"' : "div") + ' class="td-cr ' + (k || "") + '"><span class="td-cr-n">' + (c ? '<i data-st="background:' + c + '"></i>' : "") + esc(nm2) + '</span><span class="td-cr-b"><i class="' + (r >= 0 ? "p" : "n") + '" data-st="width:' + Math.min(50, Math.abs(r) / mx * 50).toFixed(1) + '%"></i></span><b class="' + cls(r) + '">' + pct(r) + "</b></" + (href ? "a" : "div") + ">"; };
    var list = R.map(function (x, i) { return { r: x.r, h: bar(x.t.name, x.r, i < 5 ? CC[i] : null, "#flow/t/" + x.t.id, i < 5 ? "top" : "") }; }).concat([{ r: sp, h: bar("S&P 500", sp, "#FFFFFF", null, "fl-ix") }, { r: nq, h: bar("나스닥", nq, "#A9B5C6", null, "fl-ix") }]).sort(function (a, b) { return b.r - a.r; });
    var beat = R.filter(function (x) { return x.r > sp; }).length, half = Math.ceil(list.length / 2);
    var C = [["rk", "순위"], ["d1", "오늘"], ["w1", "1주"], ["m1", "1개월"], ["m3", "3개월"], ["m6", "6개월"], ["up", "오른 종목"], ["nh20", "20일 신고가"], ["vx", "오늘 몫 배수"], ["sh", "거래 몫"], ["shx", "석 달 전의"]];
    var val = function (t, k) { return k === "rk" ? -t.rk : k === "up" || k === "nh20" ? t.st[k] / t.st.n : t.st[k]; };
    var rowsT = D.themes.slice().sort(function (a, b) { var x = val(a, V.cs), y = val(b, V.cs); return ((y == null ? -1e9 : y) - (x == null ? -1e9 : x)) * V.cd; });
    host.innerHTML = tabs("cmp") + hero("흐름 비교", "흐름 " + D.themes.length + "개를 한 줄에 놓고 S&amp;P 500·나스닥과 견줍니다. " + stamp()) + thin() +
      '<section class="td-card" data-io><div class="td-ch"><h2>' + lab + " 상위 다섯 <small>S&amp;P 500을 이긴 흐름 " + beat + "개 / " + R.length + '개</small></h2><div class="td-seg">' + CP.map(function (x) { return '<button type="button" data-cmp="' + x[0] + '"' + (x[0] === n ? ' class="on"' : "") + ">" + x[1] + "</button>"; }).join("") + "</div>" + zoomBtn("cmp") + "</div>" + draw(340) + (n === 1 ? '<p class="td-note">순위는 오늘 하루 기준, 선은 최근 1주입니다.</p>' : "") + "</section>" +
      '<section class="td-card" data-io><div class="td-ch"><h2>' + lab + ' 등락 줄 세우기</h2></div><div class="fl-2c"><div>' + list.slice(0, half).map(function (x) { return x.h; }).join("") + "</div><div>" + list.slice(half).map(function (x) { return x.h; }).join("") + "</div></div></section>" +
      '<section class="td-card" data-io><div class="td-ch"><h2>한 표로 보기 <small>칸 제목을 누르면 그 순서로 · 줄을 누르면 흐름 화면</small></h2></div><div class="td-tw"><table class="td-tb fl-cmpt"><thead><tr><th>흐름</th>' + C.map(function (c) { return '<th class="num' + (V.cs === c[0] ? " on" : "") + '" data-cs="' + c[0] + '" tabindex="0">' + c[1] + (V.cs === c[0] ? V.cd > 0 ? " ▾" : " ▴" : "") + "</th>"; }).join("") + "</tr></thead><tbody>" + rowsT.map(function (t) {
        var s = t.st; return '<tr class="td-row" data-tgo="' + t.id + '" tabindex="0"><td class="td-nm"><b class="fl-tn" data-st="--tc:' + t.color + '">' + esc(t.name) + "</b>" + sigTag(t.id) + '</td><td class="num">' + t.rk + "</td>" + ["d1", "w1", "m1", "m3", "m6"].map(function (k) { return '<td class="num">' + P(s[k]) + "</td>"; }).join("") + '<td class="num">' + s.up + " / " + s.n + '</td><td class="num">' + s.nh20 + '</td><td class="num">' + X(s.vx) + '</td><td class="num">' + (s.sh == null ? "—" : s.sh.toFixed(2) + "%") + '</td><td class="num">' + X(s.shx) + "</td></tr>";
      }).join("") + '</tbody></table></div><p class="td-note fl-mt">순위 = 시장 대비 강도·거래·같이 오르는 정도를 섞은 것. 거래 몫 = 시장 전체 거래대금에서 이 흐름이 차지하는 비율(최근 한 달쯤 평균), 그 옆은 석 달 전 같은 값의 몇 배인지. 오늘 몫 배수 = 종목마다 오늘 거래 몫이 자기 60일 평균의 몇 배인지 보고 그 가운데 값. 20일 신고가 = 최근 20거래일 안에 52주 최고가를 새로 쓴 종목 수. 1달러 미만 주식은 받아 오는 가격이 센트 단위로 반올림된 경우가 있어 등락이 실제와 2~3%p 다를 수 있습니다.</p></section>' + foot();
    var re = function () { var y = window.scrollY; cmp(); host.querySelectorAll("[data-io]").forEach(function (e) { e.classList.add("io-in"); }); window.scrollTo(0, y); };
    on("[data-cmp]", "click", function (b) { V.cmp = b.dataset.cmp; re(); });
    var so = function (b) { V.cd = V.cs === b.dataset.cs ? -V.cd : 1; V.cs = b.dataset.cs; re(); };
    on("[data-cs]", "click", so); on("[data-cs]", "keydown", function (b, ev) { if (ev.key === "Enter") so(b); });
    rows(); on("[data-zoom]", "click", function (b) { openZoom(b.dataset.zoom); }); mount(host);
  }

  /* ---------- 흐름 하나 ---------- */
  function rsb(v, l) { return '<div class="td-rsb"><em>' + l + '</em><span><i data-st="width:' + (v || 0) + '%"></i></span><b>' + (v == null ? "—" : v) + "</b></div>"; }
  function leader(t, c, i, rs) {
    var s = D.stocks[c], r = rs[c] || {}; if (!s) return "";
    var why = [];
    if (r.down != null) why.push("흐름이 빠진 날 평균 " + Math.abs(r.down).toFixed(2) + "%p " + (r.down >= 0 ? "덜" : "더") + " 빠짐");
    if (r.up != null) why.push("흐름이 오른 날 평균 " + Math.abs(r.up).toFixed(2) + "%p " + (r.up >= 0 ? "더" : "덜") + " 오름");
    why.push(s.nh ? "오늘 52주 신고가" : s.nhd != null ? s.nhd + "거래일 전 52주 신고가" : "52주 고점 대비 " + pct(s.off));
    return '<div class="td-ld fl-ld" data-go="' + esc(c) + '" data-th="' + t.id + '" tabindex="0"><div class="td-ld-h"><span class="td-ld-no">' + (i + 1) + '</span><div><b class="fl-co">' + esc(s.n) + "</b><small>" + esc(c) + " · " + cap(s.mc) + '</small></div><span class="td-ld-sc">상대강도 <b>' + (r.sc == null ? "—" : r.sc) + '</b></span></div><div class="td-ld-p"><b>' + usd(s.c) + "</b>" + P(s.d1, 2) + "<span>1주 " + P(s.w1) + "</span><span>1개월 " + P(s.m1) + "</span></div>" + rsb(r.pd, "빠질 때 버팀") + rsb(r.pu, "오를 때 탄력") + rsb(r.hs, "신고가 가까움") + '<ul class="td-ld-why">' + why.map(function (w) { return "<li>" + w + "</li>"; }).join("") + "</ul></div>";
  }
  function scatter(t, rs) { return TA.lazy(function (W) { return scatterW(t, rs, W); }, function (el) { on("[data-dot]", "click", function (e) { var c = e.dataset.dot, s = D.stocks[c]; if (s && s.co) location.hash = "usa/c/" + encodeURIComponent(c); else openPx(c, t.id); }, el); }); }
  function scatterW(t, rs, W) {
    var cs = Object.keys(rs).filter(function (c) { return D.stocks[c] && rs[c].down != null && rs[c].up != null; }); if (cs.length < 3) return '<div class="td-empty">견줄 종목이 적습니다.</div>';
    var H = W < 520 ? 330 : 420, L = 44, R = 14, T = 26, B = 40, xs = cs.map(function (c) { return rs[c].down; }), ys = cs.map(function (c) { return rs[c].up; });
    var x0 = Math.min(0, Math.min.apply(null, xs)), x1 = Math.max(0, Math.max.apply(null, xs)), y0 = Math.min(0, Math.min.apply(null, ys)), y1 = Math.max(0, Math.max.apply(null, ys)), px = (x1 - x0) * .12 || .2, py = (y1 - y0) * .12 || .2; x0 -= px; x1 += px; y0 -= py; y1 += py;
    var x = function (v) { return L + (v - x0) / (x1 - x0) * (W - L - R); }, y = function (v) { return T + (1 - (v - y0) / (y1 - y0)) * (H - T - B); };
    var g = '<rect x="' + x(0).toFixed(1) + '" y="' + T + '" width="' + (W - R - x(0)).toFixed(1) + '" height="' + (y(0) - T).toFixed(1) + '" class="fl-q1"/><line class="td-base" x1="' + L + '" x2="' + (W - R) + '" y1="' + y(0).toFixed(1) + '" y2="' + y(0).toFixed(1) + '"/><line class="td-base" x1="' + x(0).toFixed(1) + '" x2="' + x(0).toFixed(1) + '" y1="' + T + '" y2="' + (H - B) + '"/>';
    TA.nice(y0, y1, 4).forEach(function (v) { g += '<text class="td-ax" x="' + (L - 6) + '" y="' + (y(v) + 4).toFixed(1) + '" text-anchor="end">' + v + "</text>"; });
    TA.nice(x0, x1, W < 520 ? 4 : 6).forEach(function (v) { g += '<text class="td-ax" x="' + x(v).toFixed(1) + '" y="' + (H - B + 15) + '" text-anchor="middle">' + v + "</text>"; });
    g += '<text class="td-ax" x="' + L + '" y="13">↑ 오른 날 더 오름(%p)</text><text class="td-ax fl-q1t" x="' + (W - R) + '" y="13" text-anchor="end">오른쪽 위 = 대장 자리</text><text class="td-ax" x="' + (W - R) + '" y="' + (H - 6) + '" text-anchor="end">빠진 날 덜 빠짐(%p) →</text>';
    var put = [], hit = function (b) { return b[0] < L || b[2] > W - 2 || b[1] < T - 6 || b[3] > H - B + 2 || put.some(function (q) { return b[0] < q[2] && b[2] > q[0] && b[1] < q[3] && b[3] > q[1]; }); };
    cs.sort(function (a, b) { return rs[b].sc - rs[a].sc; });
    cs.forEach(function (c) { var X0 = x(rs[c].down), Y0 = y(rs[c].up), r = 4 + rs[c].sc / 100 * 5; put.push([X0 - r, Y0 - r, X0 + r, Y0 + r]); });
    cs.forEach(function (c) {   // 이름은 자리가 있을 때만 — 겹치면 점만
      var s = D.stocks[c], r = rs[c], X0 = x(r.down), Y0 = y(r.up), rad = 4 + r.sc / 100 * 5, lead = t.lead.indexOf(c) >= 0, w = 0, k; for (k = 0; k < s.n.length; k++) w += s.n.charCodeAt(k) > 255 ? 12.6 : 7.4;
      var P4 = [[X0 + rad + 4, Y0 + 4], [X0 - rad - 4 - w, Y0 + 4], [X0 - w / 2, Y0 - rad - 5], [X0 - w / 2, Y0 + rad + 13]], at = null;
      for (k = 0; k < 4 && !at; k++) { var b = [P4[k][0] - 1, P4[k][1] - 11, P4[k][0] + w + 1, P4[k][1] + 3]; if (!hit(b)) { at = P4[k]; put.push(b); } }
      g += '<g class="fl-dot' + (lead ? " L" : "") + '" data-dot="' + esc(c) + '"><circle cx="' + X0.toFixed(1) + '" cy="' + Y0.toFixed(1) + '" r="' + rad.toFixed(1) + '"' + (lead ? "" : ' fill="' + t.color + '"') + "><title>" + esc(s.n + " · 상대강도 " + r.sc + " · 빠진 날 " + sg(r.down, 2, "%p") + " · 오른 날 " + sg(r.up, 2, "%p")) + "</title></circle>" + (at ? '<text x="' + at[0].toFixed(1) + '" y="' + at[1].toFixed(1) + '">' + esc(s.n) + "</text>" : "") + "</g>";
    });
    return '<svg viewBox="0 0 ' + W + " " + H + '" width="' + W + '" height="' + H + '">' + g + "</svg>";
  }
  function chainTable(t, d) {
    var K = [["rs", "상대강도"], ["d1", "오늘"], ["w1", "1주"], ["m1", "1개월"], ["m3", "3개월"], ["off", "52주 고점 대비"], ["vx", "오늘 몫 배수"], ["amt", "거래대금"], ["mc", "시가총액"]], k = V.sort;
    var v = function (c) { var s = D.stocks[c] || {}; return k === "rs" ? (d.rs[c] || {}).sc : s[k]; }, srt = function (a, b) { var x = v(a), y = v(b); return (y == null ? -1e9 : y) - (x == null ? -1e9 : x); };
    return '<div class="td-tw"><table class="td-tb fl-ctb"><thead><tr><th>종목</th><th class="num">종가</th>' + K.map(function (x) { return '<th class="num' + (x[0] === k ? " on" : "") + '" data-sort="' + x[0] + '" tabindex="0">' + x[1] + (x[0] === k ? " ▾" : "") + "</th>"; }).join("") + "<th>60일</th></tr></thead><tbody>" + t.chain.map(function (g, i) {
      return '<tr class="fl-grp"><td colspan="12"><div data-st="--tc:' + t.color + '"><i>' + (i + 1) + "</i><b>" + esc(g.name) + "</b><span>" + g.codes.length + "곳</span><span>오늘 " + P(g.d1) + "</span><span>1주 " + P(g.w1) + "</span><span>1개월 " + P(g.m1) + "</span></div></td></tr>" + g.codes.slice().sort(srt).map(function (c) {
        var s = D.stocks[c], r = d.rs[c], L = t.lead.indexOf(c); if (!s) return "";
        return '<tr class="td-row" data-go="' + esc(c) + '" data-th="' + t.id + '" tabindex="0"><td class="td-nm">' + (L >= 0 ? '<em class="fl-tag ld">대장 후보</em>' : "") + '<b class="fl-co">' + esc(s.n) + "</b><small>" + esc(c) + '</small></td><td class="num">' + usd(s.c) + '</td><td class="num">' + (r ? r.sc : "—") + '</td><td class="num">' + P(s.d1, 2) + '</td><td class="num">' + P(s.w1) + '</td><td class="num">' + P(s.m1) + '</td><td class="num">' + P(s.m3) + '</td><td class="num">' + (s.nh ? '<em class="fl-tag nh">신고가</em>' : pct(s.off)) + '</td><td class="num">' + X(s.vx) + '</td><td class="num">' + amt(s.amt) + '</td><td class="num">' + cap(s.mc) + '</td><td><button type="button" class="fl-sp" data-px="' + esc(c) + '" aria-label="' + esc(s.n) + ' 주가 확대">' + TA.spark((d.px[c] || []).slice(-60)) + "</button></td></tr>";
      }).join("");
    }).join("") + "</tbody></table></div>";
  }
  function article(a, day, t) {
    var s = a.story, f = a.kind === "first";
    return '<article class="x-card fl-art" id="fl-art" data-st="--tc:' + t.color + '"><div class="fl-new-t"><em class="fl-ty">' + (f ? "왜 떴나" : "그날 바뀐 것") + "</em><span>" + long(day) + " · 그날 " + pct(a.d1) + " · 상위 " + a.rank + "위</span></div><h2>" + esc(s.title) + '</h2><p class="fl-al">' + rich(s.lead) + "</p>" + (s.sections || []).map(function (q) { return "<section>" + (q.h ? "<h3>" + esc(q.h) + "</h3>" : "") + q.p.map(function (p) { return "<p>" + rich(p) + "</p>"; }).join("") + "</section>"; }).join("") +
      ((a.stocks || []).length ? '<h3 class="fl-ah">그날 움직인 종목</h3><div class="fl-astk">' + a.stocks.map(function (x) { return "<div>" + link(x.code, "<b>" + esc(nm(x.code)) + "</b><small>" + esc(x.code) + "</small>", "fl-alink") + "<p>" + rich(x.note || "") + "</p></div>"; }).join("") + "</div>" : "") +
      ((a.src || []).length ? '<h3 class="fl-ah">확인한 자료</h3><ul class="fl-src">' + a.src.filter(function (x) { return ok(x.u); }).map(function (x) { return '<li><a href="' + esc(x.u) + '" target="_blank" rel="noopener noreferrer">' + esc(x.t) + "</a><small>" + esc([x.o, x.d].filter(Boolean).join(" · ")) + "</small></li>"; }).join("") + "</ul>" : '<p class="td-note">확인한 기사가 없어 원인을 적지 않았습니다.</p>') + "</article>";
  }
  function flow(id, day) {
    var t = th(id); if (!t) { host.innerHTML = tabs("") + '<div class="x-card td-empty">없는 흐름입니다. <a class="fl-a" href="#flow">오늘의 흐름으로</a></div>'; return Promise.resolve(); }
    var ds = Object.keys(Y.days).filter(function (k) { return Y.days[k].arts && Y.days[k].arts[id]; }).sort().reverse(), cur = day && ds.indexOf(day) >= 0 ? day : ds[0];
    return Promise.all([det(id), cur ? note(cur) : null]).then(function (q) {
      var d = q[0], n = q[1], a = n && n.themes.filter(function (x) { return x.id === id; })[0], s = t.st, sig = [];
      Object.keys(E.days).sort().reverse().forEach(function (k) { E.days[k].forEach(function (x) { if (x.id === id) sig.push([k, x]); }); });
      var mk = sig.map(function (x) { return [Math.round(Date.UTC(+x[0].slice(0, 4), +x[0].slice(4, 6) - 1, +x[0].slice(6)) / 864e5), md(x[0]) + " " + GR[x[1].g][0] + " 켜짐"]; });
      var pts = function (v) { return d.d.map(function (x, i) { return [x, v[i]]; }); };
      var draw = function (h) { var ser = [{ n: t.name, c: t.color, p: pts(d.idx), w: 3, now: 1 }, { n: "S&P 500", c: "#FFFFFF", p: pts(d.spx), w: 1.6 }, { n: "나스닥", c: "#6FA8DC", p: pts(d.ndq), w: 1.6, dash: 1 }]; return legend(ser) + lines(ser, { h: h, base: 100, names: 1, r: 140, marks: mk }); };
      zoomable("idx", t.name + " — S&P 500·나스닥과 견주기", draw);
      var kv = function (l, v, sub) { return "<div><em>" + l + "</em><b>" + v + "</b>" + (sub ? "<small>" + sub + "</small>" : "") + "</div>"; };
      host.innerHTML = tabs("") + '<header class="x-hero fl-hero" data-io data-st="--tc:' + t.color + '"><div><a class="td-back" href="#flow">‹ 오늘의 흐름</a><div class="x-eyebrow">US · Market Flow · ' + t.rk + "위 / " + D.themes.length + "</div><h1>" + esc(t.name) + "</h1><p>" + esc(t.desc) + " · " + stamp() + "</p>" +
        (sig.length ? '<p class="fl-sigs">켜진 기록 ' + sig.slice(0, 4).map(function (x) { return '<a href="#flow/early/' + x[0] + '" data-id="' + id + '">' + gp(x[1].g) + ym(x[0]) + " " + TY[x[1].ty] + "</a>"; }).join("") + "</p>" : "") + '</div></header><div class="fl-stats" data-io>' +
        kv("오늘", P(s.d1), "S&amp;P 500 " + pct(D.market.GSPC.d1)) + kv("1주", P(s.w1), "S&amp;P 500 " + pct(D.market.GSPC.w1)) + kv("1개월", P(s.m1), "S&amp;P 500 " + pct(D.market.GSPC.m1)) + kv("3개월", P(s.m3), "S&amp;P 500 " + pct(D.market.GSPC.m3)) + kv("오른 종목", s.up + " / " + s.n, "1주로 보면 " + s.upw) + kv("오늘 거래 몫", X(s.vx), "60일 평균의(종목 가운데 값)") + kv("20일 안 신고가", s.nh20 + "곳", "52주 최고가 기준") + "</div>" +
        '<div class="fl-g2"><section class="td-card" data-io><div class="td-ch"><h2>시장과 견주기 <small>130거래일 전 = 100' + (mk.length ? " · 점선 세로줄 = 처음 켜진 날" : "") + "</small></h2>" + zoomBtn("idx") + "</div>" + draw(320) + '<h3 class="fl-ah">시장 거래대금에서 차지하는 몫 <small>5일 평균</small></h3>' + bars(d.d, d.sh, { h: 150 }) + '</section><section class="td-card" data-io><div class="td-ch"><h2>대장 후보 <small>빠질 때 버티고 오를 때 더 가는 둘</small></h2></div><div class="td-lds">' + t.lead.map(function (c, i) { return leader(t, c, i, d.rs); }).join("") + "</div></section></div>" +
        (ds.length ? '<div class="td-sh"><h2>날짜별 글</h2><span class="td-note">상위 6에 든 날의 이유</span></div><nav class="x-chips fl-dn">' + ds.map(function (k) { var r = Y.days[k].arts[id]; return '<a href="#flow/t/' + id + "/" + k + '"' + (k === cur ? ' class="on"' : "") + ">" + mdw(k) + (r[0] === "first" ? "<span>긴 글</span>" : "") + "</a>"; }).join("") + "</nav>" + (a ? article(a, cur, t) : "") : "") +
        '<section class="td-card" data-io><div class="td-ch"><h2>밸류체인과 종목 <small>칸 제목을 누르면 그 순서로 · 종목을 누르면 회사 화면 · 작은 그래프를 누르면 확대</small></h2></div><div id="fl-ct">' + chainTable(t, d) + '</div></section><section class="td-card" data-io><div class="td-ch"><h2>누가 끌고 가나 <small>최근 60거래일 · 흐름 평균과 견줌 · 원이 클수록 상대강도가 높음</small></h2></div>' + scatter(t, d.rs) + "</section>" + foot();
      var bt = function () { on("[data-sort]", "click", srt); on("[data-sort]", "keydown", function (b, ev) { if (ev.key === "Enter") srt(b); }); rows(); on("[data-px]", "click", function (b) { openPx(b.dataset.px, id); }); };
      var srt = function (b) { V.sort = b.dataset.sort; var c = document.getElementById("fl-ct"), w = c.firstChild.scrollLeft; c.innerHTML = chainTable(t, d); c.firstChild.scrollLeft = w; mount(c); on("[data-sort]", "click", srt, c); rows2(c, id); };
      bt(); on("[data-zoom]", "click", function (b) { openZoom(b.dataset.zoom); }); on(".fl-sigs a", "click", function () { V.open = id; }); mount(host);
      return day && a ? function () { go(document.getElementById("fl-art")); } : null;
    });
  }
  function rows2(c, id) { var keep = host; host = c; try { rows(); on("[data-px]", "click", function (b) { openPx(b.dataset.px, id); }); } finally { host = keep; } }

  /* ---------- 들어오는 문 ---------- */
  var SEQ = 0;
  function show(h, sub) {
    host = h; host.classList.add("xv2", "fl"); var me = ++SEQ, y = TA.navEnter(), p = String(sub || "").split("/");
    var run = function () {
      var top = function () { window.scrollTo(0, 0); }, end = function (f) { if (me === SEQ) TA.navDone(y, f || top); };
      if (p[0] === "early") end(early(p[1])); else if (p[0] === "cmp") { cmp(); end(); }
      else if (p[0] === "t") return flow(p[1], p[2]).then(function (f) { end(f); });
      else { var ks = Object.keys(Y.days).sort(); return note(V.day || ks[ks.length - 1]).then(function () { if (me !== SEQ) return; home(); end(); }); }
    };
    if (!D) host.innerHTML = '<div class="loading">불러오는 중…</div>';
    (D ? Promise.resolve() : Promise.all([get("index.json"), get("early.json"), get("days.json")]).then(function (r) { D = r[0]; E = r[1]; Y = r[2]; }))
      .then(function () { if (me === SEQ) return run(); })
      .catch(function (e) { if (me === SEQ) host.innerHTML = '<div class="td-empty">흐름 자료를 못 불러왔습니다(' + esc(e.message) + "). 새로고침해 주세요.</div>"; });
  }
  window.FLOW = { show: show };
})();
