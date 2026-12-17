/* ta.js — 차트 읽는 법을 그대로 계산·그림(2026-12-13 사용자가 준 방법).
   ① 방향성(위로 가나 아래로 가나) ② 저점·고점이 높아지나 낮아지나 ③ 주요 매물대 + 추세선 = 지지/돌파 라인
   ④ 뚫으면 추세 강화 · 못 뚫으면 반전 신호일 수 있음 ⑤ 지수 하나보다 여러 개를 같이 봄(합의).
   TA.analyze(rows) — rows = [[일, 시, 고, 저, 종, 거래량]] 또는 [[일, 값]].  TA.chart(rows, A, opt) — 실제 화면 폭으로 그리는 차트.
   TA.lazy / TA.mount — 차트를 들어갈 칸의 진짜 폭으로 그림(예전엔 고정 폭으로 그려 늘려서 글자가 찌그러졌음). */
(function () {
  "use strict";
  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }
  function fmt(v, d) { return v == null || isNaN(v) ? "—" : (+v).toLocaleString("ko-KR", { minimumFractionDigits: d || 0, maximumFractionDigits: d || 0 }); }
  function pct(v, d) { return v == null || isNaN(v) ? "—" : (v > 0 ? "+" : "") + v.toFixed(d == null ? 1 : d) + "%"; }
  function cls(v) { return v == null ? "" : v > 0 ? "up" : v < 0 ? "dn" : ""; }
  function dday(n) { return new Date(n * 864e5); }
  function md(n) { var d = dday(n); return (d.getUTCMonth() + 1) + "/" + d.getUTCDate(); }
  function ymd(n) { var d = dday(n); return d.getUTCFullYear() + "." + ("0" + (d.getUTCMonth() + 1)).slice(-2) + "." + ("0" + d.getUTCDate()).slice(-2); }
  function ema(a, n) { var o = [], k = 2 / (n + 1), s = 0; for (var i = 0; i < a.length; i++) { if (i < n) { s += a[i]; o.push(i === n - 1 ? s / n : null); } else o.push(a[i] * k + o[i - 1] * (1 - k)); } return o; }
  function ret(C, k) { var n = C.length; return n > k && C[n - 1 - k] ? (C[n - 1] / C[n - 1 - k] - 1) * 100 : null; }

  var DIRT = { "2": "강한 상승", "1": "상승", "0": "횡보 · 혼조", "-1": "하락", "-2": "강한 하락" };
  var STT = { up: "고점·저점 모두 높아짐", down: "고점·저점 모두 낮아짐", tri: "고점은 낮아지고 저점은 높아짐(수렴)", wide: "고점은 높아지고 저점은 낮아짐(변동 확대)", na: "아직 판단할 고점·저점이 부족" };

  function analyze(rows, opt) {
    opt = opt || {};
    var R = rows.map(function (r) { return r.length >= 5 ? r : [r[0], r[1], r[1], r[1], r[1], 0]; });
    var n = R.length; if (n < 30) return null;
    var D = [], O = [], H = [], L = [], C = [], V = [], i;
    for (i = 0; i < n; i++) { D.push(R[i][0]); O.push(R[i][1]); H.push(R[i][2]); L.push(R[i][3]); C.push(R[i][4]); V.push(R[i][5] || 0); }
    var e20 = ema(C, 20), e50 = ema(C, 50), e200 = ema(C, 200), c = C[n - 1], w0 = Math.max(0, n - (opt.lb || 260));
    // ① 방향성
    var a20 = e20[n - 1], a50 = e50[n - 1], a200 = e200[n - 1], p20 = e20[n - 6], dir = 0;
    if (a20 != null && a50 != null) {
      if (c > a20 && a20 > a50 && (a200 == null || a50 > a200)) dir = 2;
      else if (c > a50 && (a20 > a50 || (p20 != null && a20 > p20))) dir = 1;
      else if (c < a20 && a20 < a50 && (a200 == null || a50 < a200)) dir = -2;
      else if (c < a50 && (a20 < a50 || (p20 != null && a20 < p20))) dir = -1;
    }
    // 변동 폭(%) — 고저 폭이 없으면(종가만) 하루 등락으로
    var rg = 0, m = 0; for (i = Math.max(1, n - 20); i < n; i++) { var x = (H[i] - L[i]) / C[i]; if (!(x > 0)) x = Math.abs(C[i] / C[i - 1] - 1); rg += x; m++; }
    var atr = rg / (m || 1), rs = []; for (i = Math.max(1, w0); i < n; i++) { var y = (H[i] - L[i]) / C[i]; if (!(y > 0)) y = Math.abs(C[i] / C[i - 1] - 1); rs.push(y); }
    rs.sort(function (p, q) { return p - q; });
    var thr = Math.min(0.12, Math.max(0.03, (rs[Math.floor(rs.length / 2)] || atr) * 3));   // 되돌림 기준 = 1년 하루 변동 폭 중앙값 × 3 (3~12%)
    // ② 저점·고점 — 지그재그(되돌림 thr 이상이면 고점·저점 확정)
    var piv, up, ext, mx, mn, tries = 0;
    do {   // 고점·저점이 1년에 16개를 넘으면 기준을 키워 큰 흐름만 남김
    if (tries++) thr *= 1.3;
    piv = []; up = null; ext = w0; mx = w0; mn = w0;
    for (i = w0 + 1; i < n; i++) {
      if (up === null) {
        if (H[i] > H[mx]) mx = i; if (L[i] < L[mn]) mn = i;
        if (mn < i && H[i] >= L[mn] * (1 + thr)) { piv.push({ i: mn, t: "L" }); up = true; ext = i; }
        else if (mx < i && L[i] <= H[mx] * (1 - thr)) { piv.push({ i: mx, t: "H" }); up = false; ext = i; }
      } else if (up) {
        if (H[i] > H[ext]) ext = i; else if (L[i] <= H[ext] * (1 - thr)) { piv.push({ i: ext, t: "H" }); up = false; ext = i; }
      } else {
        if (L[i] < L[ext]) ext = i; else if (H[i] >= L[ext] * (1 + thr)) { piv.push({ i: ext, t: "L" }); up = true; ext = i; }
      }
    }
    if (up !== null) piv.push({ i: ext, t: up ? "H" : "L", prov: 1 });
    } while (piv.length > 16 && tries < 9);
    var lh = null, ll = null;
    piv.forEach(function (p) {
      p.day = D[p.i]; p.p = p.t === "H" ? H[p.i] : L[p.i];
      if (p.t === "H") { p.tag = lh == null ? "" : p.p > lh ? "HH" : "LH"; lh = p.p; } else { p.tag = ll == null ? "" : p.p > ll ? "HL" : "LL"; ll = p.p; }
    });
    function lastTag(t, sure) { for (var j = piv.length - 1; j >= 0; j--) { var p = piv[j]; if (p.t !== t || !p.tag) continue; if (p.prov && p.tag !== sure) continue; return p.tag; } return null; }   // 진행 중인 고점은 이미 넘었을 때만 인정
    var hT = lastTag("H", "HH"), lT = lastTag("L", "LL");
    var sk = !hT || !lT ? "na" : hT === "HH" && lT === "HL" ? "up" : hT === "LH" && lT === "LL" ? "down" : hT === "LH" ? "tri" : "wide";
    // ③ 매물대 — 가격대별 거래량(거래량이 없으면 머문 날 수)
    var lo = Infinity, hi = -Infinity, hasV = false; for (i = w0; i < n; i++) { if (L[i] < lo) lo = L[i]; if (H[i] > hi) hi = H[i]; if (V[i] > 0) hasV = true; }
    var NB = 48, bs = (hi - lo) / NB || 1, prof = []; for (i = 0; i < NB; i++) prof.push(0);
    function bin(p) { return Math.max(0, Math.min(NB - 1, Math.floor((p - lo) / bs))); }
    for (i = w0; i < n; i++) { var b0 = bin(L[i]), b1 = bin(H[i]), w = (hasV ? V[i] : 1) / (b1 - b0 + 1); for (var b = b0; b <= b1; b++) prof[b] += w; }
    var sm = prof.map(function (v, j) { return ((prof[j - 1] == null ? v : prof[j - 1]) + 2 * v + (prof[j + 1] == null ? v : prof[j + 1])) / 4; });
    var pm = Math.max.apply(null, sm) || 1, peaks = [];
    sm.forEach(function (v, j) { if (v < pm * 0.35) return; for (var q = Math.max(0, j - 2); q <= Math.min(NB - 1, j + 2); q++) if (sm[q] > v) return; peaks.push(j); });
    peaks.sort(function (a, b) { return sm[b] - sm[a]; });
    var zones = [];
    peaks.forEach(function (j) {
      if (zones.length >= 4 || zones.some(function (z) { return Math.abs(z.j - j) < 4; })) return;
      var a = j, b = j; while (a > 0 && j - a < 2 && sm[a - 1] >= sm[j] * 0.72) a--; while (b < NB - 1 && b - j < 2 && sm[b + 1] >= sm[j] * 0.72) b++;
      var z = { j: j, lo: lo + a * bs, hi: lo + (b + 1) * bs, w: sm[j] / pm }; z.mid = (z.lo + z.hi) / 2; z.side = z.lo > c ? "R" : z.hi < c ? "S" : "in"; zones.push(z);
    });
    var res = null, sup = null, inz = null;
    zones.forEach(function (z) { if (z.side === "R" && (!res || z.lo < res.lo)) res = z; if (z.side === "S" && (!sup || z.hi > sup.hi)) sup = z; if (z.side === "in") inz = z; });
    // 추세선 — 확정된 마지막 두 저점 / 두 고점을 이은 선
    function tline(t) { var ps = piv.filter(function (p) { return p.t === t && !p.prov; }).slice(-2); if (ps.length < 2 || ps[1].i === ps[0].i) return null; var s = (ps[1].p - ps[0].p) / (ps[1].i - ps[0].i); return { a: ps[0], b: ps[1], s: s, at: function (k) { return ps[1].p + s * (k - ps[1].i); }, now: ps[1].p + s * (n - 1 - ps[1].i) }; }
    var tl = { lo: tline("L"), hi: tline("H") };
    ["lo", "hi"].forEach(function (k) { var l = tl[k]; if (l && Math.abs(l.now / c - 1) > Math.max(0.12, thr * 2.5)) tl[k] = null; });   // 지금 가격에서 너무 멀어진 선은 이미 끝난 선 → 버림
    // ④ 지금 — 최근 10거래일에 라인을 뚫었나, 막혔나
    var k0 = Math.max(0, n - 11), pc = C[k0], band = atr * c, sig = null, f = opt.fmt || function (v) { return fmt(v, opt.dec || 0); };
    var zt = function (z) { return f(z.lo) + "~" + f(z.hi); };
    zones.slice().sort(function (a, b) { return b.w - a.w; }).forEach(function (z) {
      if (sig) return;
      if (pc <= z.hi && c > z.hi + band * 0.3 && c > pc) sig = { k: "break", tone: "up", t: "매물대 돌파 → 추세 강화", d: "최근 10거래일 사이 매물대 " + zt(z) + " 를 위로 뚫었습니다. 이 자리가 이제 지지 라인." };
      else if (pc >= z.lo && c < z.lo - band * 0.3 && c < pc) sig = { k: "lost", tone: "dn", t: "매물대 이탈 → 하락 강화", d: "최근 10거래일 사이 매물대 " + zt(z) + " 아래로 내려왔습니다. 이 자리가 이제 저항 라인." };
    });
    if (!sig && tl.hi && pc <= tl.hi.at(k0) && c > tl.hi.now + band * 0.3 && c > pc && c > a20) sig = { k: "break", tone: "up", t: "고점 추세선 돌파 → 추세 강화", d: "고점을 이은 추세선(" + f(tl.hi.now) + ")을 위로 넘었습니다." };
    if (!sig && tl.lo && pc >= tl.lo.at(k0) && c < tl.lo.now - band * 0.3 && c < pc && c < a20) sig = { k: "lost", tone: "dn", t: "저점 추세선 이탈 → 하락 강화", d: "저점을 이은 추세선(" + f(tl.lo.now) + ") 아래로 내려왔습니다." };
    if (!sig) {
      var h10 = Math.max.apply(null, H.slice(k0 + 1)), l10 = Math.min.apply(null, L.slice(k0 + 1));
      if (res && h10 >= res.lo && c < res.lo && h10 - c > band) sig = { k: "reject", tone: "dn", t: "저항 매물대에서 막힘 → 반전 신호일 수 있음", d: "매물대 " + zt(res) + " 에 닿았다가 밀렸습니다. 다시 뚫으면 추세 강화." };
      else if (sup && l10 <= sup.hi && c > sup.hi && c - l10 > band) sig = { k: "bounce", tone: "up", t: "지지 매물대에서 반등", d: "매물대 " + zt(sup) + " 에서 받쳤습니다. 이 자리를 깨면 하락 강화." };
      else if (inz) sig = { k: "in", tone: "neu", t: "매물대 안에서 힘겨루기", d: "지금 가격이 매물대 " + zt(inz) + " 안입니다. 위로 벗어나면 돌파, 아래로 벗어나면 이탈." };
      else sig = { k: "mid", tone: "neu", t: "라인 사이 — 뚜렷한 신호 없음", d: (res ? "위 저항 " + zt(res) + " (" + pct((res.lo / c - 1) * 100) + ")" : "위쪽 매물대 없음(1년 고점권)") + " · " + (sup ? "아래 지지 " + zt(sup) + " (" + pct((sup.hi / c - 1) * 100) + ")" : "아래쪽 매물대 없음(1년 저점권)") };
    }
    return { n: n, D: D, O: O, H: H, L: L, C: C, V: V, e20: e20, e50: e50, e200: e200, c: c, w0: w0, ohlc: H.some(function (h, j) { return h !== L[j]; }), hasV: hasV,
      d1: ret(C, 1), w1: ret(C, 5), m1: ret(C, 21), m3: ret(C, 63), e200d: a200 ? (c / a200 - 1) * 100 : null,
      dir: dir, dirT: DIRT[dir], piv: piv, hT: hT, lT: lT, sk: sk, skT: STT[sk], zones: zones, res: res, sup: sup, inz: inz, prof: sm, plo: lo, pbs: bs, tl: tl, sig: sig, atr: atr, thr: thr };
  }

  /* ---------- 칸 폭에 맞춰 그리기 ---------- */
  var LZ = {}, seq = 0, io = null;
  function lazy(draw, bind) { var id = ++seq; LZ[id] = { d: draw, b: bind }; return '<div class="ta-lz" data-lz="' + id + '"></div>'; }
  function styles(root) { root.querySelectorAll("[data-st]").forEach(function (e) { e.style.cssText += ";" + e.getAttribute("data-st"); e.removeAttribute("data-st"); }); }   // CSP: style 속성 금지 → CSSOM
  function paint(el, force) {
    var z = LZ[el.dataset.lz]; if (!z) return; var w = Math.floor(el.clientWidth); if (w < 60 || (!force && el._w === w)) return;
    el._w = w; el.innerHTML = z.d(w); styles(el); if (z.b) z.b(el);
  }
  function mount(root) {
    var live = {}; document.querySelectorAll(".ta-lz").forEach(function (e) { live[e.dataset.lz] = 1; }); Object.keys(LZ).forEach(function (k) { if (!live[k]) delete LZ[k]; });
    if (!io && window.IntersectionObserver) io = new IntersectionObserver(function (es) { es.forEach(function (e) { if (e.isIntersecting) { e.target.classList.add("io-in"); io.unobserve(e.target); } }); }, { rootMargin: "0px 0px -8% 0px" });
    (root || document).querySelectorAll(".ta-lz").forEach(function (e) { paint(e); });
    var els = [].slice.call((root || document).querySelectorAll(".ta-lz, [data-io]")); if (root && root.matches && root.matches("[data-io]")) els.push(root);
    els.forEach(function (e) { if (e.classList.contains("io-in")) return; if (io) io.observe(e); else e.classList.add("io-in"); });
    styles(root || document);
  }
  var rt = null; window.addEventListener("resize", function () { clearTimeout(rt); rt = setTimeout(function () { document.querySelectorAll(".ta-lz").forEach(function (e) { paint(e); }); }, 150); });
  function count(root) {   // 큰 숫자 올라가는 효과
    if (window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    (root || document).querySelectorAll("[data-cnt]").forEach(function (e) {
      var to = +e.dataset.cnt, d = +(e.dataset.dec || 0), t0 = null; e.removeAttribute("data-cnt"); if (isNaN(to)) return;
      var step = function (t) { if (!t0) t0 = t; var k = Math.min(1, (t - t0) / 700), v = to * (1 - Math.pow(1 - k, 3)); e.textContent = fmt(v, d); if (k < 1) requestAnimationFrame(step); };
      requestAnimationFrame(step);
    });
  }

  function nice(mn, mx, n) { var r = mx - mn || Math.abs(mx) || 1, st = Math.pow(10, Math.floor(Math.log10(r / n))), e = r / n / st; st *= e >= 5 ? 10 : e >= 2 ? 5 : e >= 1 ? 2 : 1; var o = []; for (var v = Math.ceil(mn / st) * st; v <= mx + 1e-9; v += st) o.push(+v.toFixed(6)); return o; }
  var TAGT = { HH: "고점↑", LH: "고점↓", HL: "저점↑", LL: "저점↓" };

  /* 구조 차트: 봉(또는 선) + 20·50·200일선 + 매물대 띠·가격대 막대 + 추세선 + 고점·저점 표시. opt = {n 보이는 날 수, h, dec, name} */
  function chart(A, opt) {
    opt = opt || {};
    var dec = opt.dec || 0, f = function (v) { return fmt(v, dec); };
    return lazy(function (W) {
      var N = Math.min(opt.n || 180, A.n), s = A.n - N, Hh = opt.h || (W < 560 ? 300 : W < 900 ? 400 : 470), L = 6, R = W < 560 ? 62 : 76, T = 16, B = 26, pw = W - L - R, ph = Hh - T - B, uid = "tc" + (++seq), i;
      var lo = Infinity, hi = -Infinity;
      for (i = s; i < A.n; i++) { lo = Math.min(lo, A.L[i]); hi = Math.max(hi, A.H[i]); [A.e20[i], A.e50[i], A.e200[i]].forEach(function (v) { if (v != null) { lo = Math.min(lo, v); hi = Math.max(hi, v); } }); }
      var pad = (hi - lo) * 0.06 || 1; lo -= pad; hi += pad;
      var bw = pw / N, X = function (k) { return L + (k - s + 0.5) * bw; }, Y = function (v) { return T + (1 - (v - lo) / (hi - lo)) * ph; };
      var g = '<defs><clipPath id="' + uid + '"><rect x="' + L + '" y="' + T + '" width="' + pw + '" height="' + ph + '"/></clipPath><linearGradient id="' + uid + 'g" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="var(--ink)" stop-opacity=".16"/><stop offset="1" stop-color="var(--ink)" stop-opacity="0"/></linearGradient></defs>';
      nice(lo, hi, 5).forEach(function (v) { g += '<line class="ta-grid" x1="' + L + '" x2="' + (W - R) + '" y1="' + Y(v).toFixed(1) + '" y2="' + Y(v).toFixed(1) + '"/><text class="ta-ax" x="' + (W - R + 8) + '" y="' + (Y(v) + 4).toFixed(1) + '">' + f(v) + "</text>"; });
      var lm = -1; for (i = s; i < A.n; i++) { var d = dday(A.D[i]), mo = d.getUTCMonth(); if (mo !== lm && i > s) { if (X(i) > L + 14 && X(i) < W - R - 20) g += '<line class="ta-grid v" x1="' + X(i).toFixed(1) + '" x2="' + X(i).toFixed(1) + '" y1="' + T + '" y2="' + (Hh - B) + '"/><text class="ta-ax" x="' + X(i).toFixed(1) + '" y="' + (Hh - 8) + '" text-anchor="middle">' + (mo === 0 ? d.getUTCFullYear() + "년" : (mo + 1) + "월") + "</text>"; } lm = mo; }
      var body = "";
      // 가격대별 막대(오른쪽) + 매물대 띠
      var pmx = Math.max.apply(null, A.prof) || 1, PW = Math.min(110, pw * 0.16);
      A.prof.forEach(function (v, j) { var y1 = Y(A.plo + j * A.pbs), y0 = Y(A.plo + (j + 1) * A.pbs); if (y0 > Hh - B || y1 < T) return; var w = v / pmx * PW; body += '<rect class="ta-pf" x="' + (W - R - w).toFixed(1) + '" y="' + y0.toFixed(1) + '" width="' + w.toFixed(1) + '" height="' + Math.max(1, y1 - y0 - 1).toFixed(1) + '"/>'; });
      A.zones.forEach(function (z) {
        var y0 = Y(z.hi), y1 = Y(z.lo); if (y1 < T || y0 > Hh - B) return;
        body += '<rect class="ta-zone ' + z.side + '" x="' + L + '" y="' + y0.toFixed(1) + '" width="' + pw + '" height="' + Math.max(2, y1 - y0).toFixed(1) + '"/>' +
          '<text class="ta-zt ' + z.side + '" x="' + (L + 8) + '" y="' + (y0 + Math.min(15, (y1 - y0) / 2 + 4)).toFixed(1) + '">' + (z.side === "R" ? "저항" : z.side === "S" ? "지지" : "현재") + " 매물대 " + f(z.lo) + "~" + f(z.hi) + "</text>";
      });
      // 이동평균
      [[A.e200, "e200"], [A.e50, "e50"], [A.e20, "e20"]].forEach(function (e) { var d = "", on = false; for (i = s; i < A.n; i++) { if (e[0][i] == null) continue; d += (on ? "L" : "M") + X(i).toFixed(1) + " " + Y(e[0][i]).toFixed(1); on = true; } if (d) body += '<path class="ta-ma ' + e[1] + '" d="' + d + '"/>'; });
      // 봉 / 선
      if (A.ohlc && bw >= 3.2) {
        var cw = Math.max(1.6, Math.min(11, bw * 0.66));
        for (i = s; i < A.n; i++) { var u = A.C[i] >= A.O[i], x = X(i), yo = Y(A.O[i]), yc = Y(A.C[i]); body += '<g class="ta-cd ' + (u ? "u" : "d") + '"><line x1="' + x.toFixed(1) + '" x2="' + x.toFixed(1) + '" y1="' + Y(A.H[i]).toFixed(1) + '" y2="' + Y(A.L[i]).toFixed(1) + '"/><rect x="' + (x - cw / 2).toFixed(1) + '" y="' + Math.min(yo, yc).toFixed(1) + '" width="' + cw.toFixed(1) + '" height="' + Math.max(1, Math.abs(yc - yo)).toFixed(1) + '"/></g>'; }
      } else {
        var dl = ""; for (i = s; i < A.n; i++) dl += (i > s ? "L" : "M") + X(i).toFixed(1) + " " + Y(A.C[i]).toFixed(1);
        body += '<path d="' + dl + "L" + X(A.n - 1).toFixed(1) + " " + (Hh - B) + "L" + X(s).toFixed(1) + " " + (Hh - B) + 'Z" fill="url(#' + uid + 'g)"/><path class="ta-px ta-draw" pathLength="1" d="' + dl + '"/>';
      }
      // 추세선
      [["lo", "저점 추세선"], ["hi", "고점 추세선"]].forEach(function (t) { var l = A.tl[t[0]]; if (!l) return; var k0 = Math.max(s, l.a.i); body += '<line class="ta-tl ' + t[0] + '" x1="' + X(k0).toFixed(1) + '" y1="' + Y(l.at(k0)).toFixed(1) + '" x2="' + X(A.n - 1 + 4).toFixed(1) + '" y2="' + Y(l.at(A.n - 1 + 4)).toFixed(1) + '"><title>' + t[1] + " · 지금 " + f(l.now) + "</title></line>"; });
      // 고점·저점
      A.piv.forEach(function (p) { if (p.i < s) return; var x = X(p.i), y = Y(p.p), h = p.t === "H", good = p.tag === "HH" || p.tag === "HL"; body += '<g class="ta-pv ' + (p.tag ? (good ? "g" : "b") : "") + (p.prov ? " pr" : "") + '"><circle cx="' + x.toFixed(1) + '" cy="' + y.toFixed(1) + '" r="3.5"/>' + (p.tag ? '<text x="' + x.toFixed(1) + '" y="' + (h ? y - 9 : y + 17).toFixed(1) + '" text-anchor="middle">' + TAGT[p.tag] + "</text>" : "") + "<title>" + ymd(p.day) + " " + (h ? "고점 " : "저점 ") + f(p.p) + (p.prov ? " (진행 중)" : "") + "</title></g>"; });
      g += '<g class="ta-wipe"><g clip-path="url(#' + uid + ')">' + body + "</g></g>";
      var yl = Math.max(T + 9, Math.min(Hh - B - 9, Y(A.c)));
      g += '<line class="ta-last" x1="' + L + '" x2="' + (W - R) + '" y1="' + Y(A.c).toFixed(1) + '" y2="' + Y(A.c).toFixed(1) + '"/><rect class="ta-lastb ' + cls(A.d1) + '" x="' + (W - R + 3) + '" y="' + (yl - 10).toFixed(1) + '" width="' + (R - 5) + '" height="20" rx="4"/><text class="ta-lastt" x="' + (W - R + 8) + '" y="' + (yl + 4).toFixed(1) + '">' + f(A.c) + "</text>";
      g += '<line class="ta-cur" x1="0" x2="0" y1="' + T + '" y2="' + (Hh - B) + '" visibility="hidden"/>';
      return '<div class="ta-chart"><svg viewBox="0 0 ' + W + " " + Hh + '" width="' + W + '" height="' + Hh + '">' + g + '</svg><div class="ta-tip" hidden></div></div>';
    }, function (el) {
      var box = el.querySelector(".ta-chart"), svg = box.querySelector("svg"), tip = box.querySelector(".ta-tip"), cur = box.querySelector(".ta-cur");
      box.addEventListener("mousemove", function (ev) {
        var r = svg.getBoundingClientRect(), W = r.width, N = Math.min(opt.n || 180, A.n), s = A.n - N, R = W < 560 ? 62 : 76, bw = (W - 6 - R) / N;
        var k = Math.max(s, Math.min(A.n - 1, s + Math.floor((ev.clientX - r.left - 6) / bw))), x = 6 + (k - s + 0.5) * bw, pv = k > 0 ? (A.C[k] / A.C[k - 1] - 1) * 100 : null;
        cur.setAttribute("x1", x); cur.setAttribute("x2", x); cur.setAttribute("visibility", "visible");
        tip.innerHTML = "<b>" + ymd(A.D[k]) + '</b><div><em>종가</em><span>' + f(A.C[k]) + ' <i class="' + cls(pv) + '">' + pct(pv, 2) + "</i></span></div>" + (A.ohlc ? "<div><em>시 · 고 · 저</em><span>" + f(A.O[k]) + " · " + f(A.H[k]) + " · " + f(A.L[k]) + "</span></div>" : "") +
          (A.e20[k] != null ? "<div><em>20일선</em><span>" + f(A.e20[k]) + "</span></div>" : "") + (A.e50[k] != null ? "<div><em>50일선</em><span>" + f(A.e50[k]) + "</span></div>" : "") + (A.e200[k] != null ? "<div><em>200일선</em><span>" + f(A.e200[k]) + "</span></div>" : "");
        tip.hidden = false; tip.style.left = Math.min(W - R - 190, Math.max(4, x + 14)) + "px";
      });
      box.addEventListener("mouseleave", function () { tip.hidden = true; cur.setAttribute("visibility", "hidden"); });
    });
  }
  function spark(vals, col, cl) {   // 늘어나도 선 굵기가 안 변하는 작은 선
    vals = (vals || []).filter(function (v) { return v != null; }); if (vals.length < 2) return "";
    var mn = Math.min.apply(null, vals), mx = Math.max.apply(null, vals), r = mx - mn || 1, w = 100, h = 32;
    var d = vals.map(function (v, i) { return (i ? "L" : "M") + (i / (vals.length - 1) * w).toFixed(1) + " " + (h - 2 - (v - mn) / r * (h - 4)).toFixed(1); }).join("");
    var c = col || (vals[vals.length - 1] >= vals[0] ? "var(--up)" : "var(--down)");
    return '<svg class="ta-sp ' + (cl || "") + '" viewBox="0 0 ' + w + " " + h + '" preserveAspectRatio="none"><path d="' + d + "L" + w + " " + h + "L0 " + h + 'Z" fill="' + c + '" fill-opacity=".10" stroke="none"/><path class="ta-draw" pathLength="1" d="' + d + '" fill="none" stroke="' + c + '" stroke-width="1.8" stroke-linejoin="round" stroke-linecap="round" vector-effect="non-scaling-stroke"/></svg>';
  }
  var LEG = '<div class="ta-leg"><span><i class="k px"></i>가격</span><span><i class="k e20"></i>20일선</span><span><i class="k e50"></i>50일선</span><span><i class="k e200"></i>200일선</span><span><i class="k zn"></i>매물대(거래 많았던 가격대)</span><span><i class="k tl"></i>추세선(고점끼리·저점끼리)</span><span><i class="k pv"></i>고점·저점</span></div>';
  /* 뒤로가기·앞으로가기 때 보던 자리로 돌아감(2026-12-13 사용자: 뒤로 가면 맨 위로 올라가 버림).
     방문 기록 칸마다 번호를 붙이고(history.state.xk) 그 칸의 스크롤 위치를 기억. 새로 연 칸(번호 없음)은 맨 위에서 시작. */
  var NAV = { pos: {}, id: null, hash: null, lock: false, t: 0, n: 0 };
  try { NAV.pos = JSON.parse(sessionStorage.getItem("x-nav-pos") || "{}") || {}; } catch (e) {}
  function navFlush() { try { var ks = Object.keys(NAV.pos).filter(function (k) { return k.slice(0, 2) !== "h:"; }); if (ks.length > 80) ks.slice(0, ks.length - 80).forEach(function (k) { delete NAV.pos[k]; }); sessionStorage.setItem("x-nav-pos", JSON.stringify(NAV.pos)); } catch (e) {} }
  function navSave() { var y = Math.round(window.scrollY); NAV.pos[NAV.id] = y; if (NAV.hash === "#trd") NAV.pos["h:#trd"] = y; }
  window.addEventListener("scroll", function () { if (NAV.lock || NAV.gone || NAV.id == null || location.hash !== NAV.hash) return; navSave(); }, { passive: true });
  window.addEventListener("pagehide", navFlush);
  window.addEventListener("hashchange", function (e) { var u = e.oldURL || "", i = u.indexOf("#"); NAV.from = i < 0 ? "" : u.slice(i); NAV.gone = true; });   // app.js 보다 먼저 등록됨 → 어느 화면에서 왔는지
  function navEnter() {   // 화면을 그리기 전에 부름 → 기억해 둔 위치(없으면 null)
    // 떠나는 화면의 위치를 한 번 더 적어 둠(스크롤 이벤트가 늦게 오는 브라우저 대비). 트레이딩 칸은 브라우저 자동 복원을 끔 → 이 시점의 scrollY 가 곧 떠나는 화면의 위치
    if (NAV.id != null && !NAV.lock && (NAV.gone ? NAV.from === NAV.hash : location.hash === NAV.hash)) navSave();
    try { history.scrollRestoration = "manual"; } catch (e) {}
    var st = history.state, id = st && st.xk, y = null;
    if (id != null && NAV.pos[id] != null) y = NAV.pos[id];
    // 「‹ 트레이딩」 링크·ESC·탭으로 첫 화면에 돌아오면 새 방문 기록이라 번호가 없음 → 첫 화면에서 마지막으로 보던 자리로(2026-12-17 사용자)
    else if (id == null && location.hash === "#trd" && NAV.pos["h:#trd"] != null) y = NAV.pos["h:#trd"];
    if (id == null) { id = Date.now().toString(36) + "." + (++NAV.n); try { var ns = {}; if (st && typeof st === "object") for (var k in st) ns[k] = st[k]; ns.xk = id; history.replaceState(ns, ""); } catch (e) {} }
    navFlush(); NAV.id = id; NAV.hash = location.hash; NAV.gone = false; NAV.lock = true; clearTimeout(NAV.t); NAV.t = setTimeout(function () { NAV.lock = false; }, 4000);
    return y;
  }
  function navDone(y, def) {   // 다 그린 뒤 부름: 기억한 위치가 있으면 거기로, 없으면 def()
    if (y != null) window.scrollTo(0, y); else if (def) def();
    clearTimeout(NAV.t); NAV.t = setTimeout(function () { NAV.lock = false; if (NAV.id != null && location.hash === NAV.hash) navSave(); }, 120);
  }
  window.TA = { analyze: analyze, chart: chart, lazy: lazy, mount: mount, count: count, spark: spark, fmt: fmt, pct: pct, cls: cls, md: md, ymd: ymd, esc: esc, LEG: LEG, navEnter: navEnter, navDone: navDone, DIRT: DIRT, STT: STT, nice: nice };
})();
