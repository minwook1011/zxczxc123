/* 그래프 표준(2026-12-23 사용자 확정) — 분기·연간·월차 그래프는 모두 이 파일이 그린다. 새 기업·새 그래프도 자동으로 같은 모양.
 *  막대 파랑, 가장 최근만 노랑 · 숫자는 모두 같은 크기 · 가로축은 27.2Q, 가장 최근 칸 밑에만 (11/10) 발표일 · 계획·추정은 점선 막대
 *  전년 대비는 확대 창에서 위 칸 흰 선, 작은 그래프에서는 머리글 숫자로 · 이익률은 막대에 겹친 민트 꺾은선, 0% 는 막대 0선과 같은 높이. 그때도 막대 숫자는 막대 끝, 선이 지나가면 막대 안쪽 끝(2026-12-28 사용자) · 비중은 꺾은선 + 선 끝 이름·값 · 외부 지표는 주홍
 *  이슈(data/issues.json)는 「이슈체크」를 켰을 때만 — 주가가 10% 넘게 뛴 이유를 그날 기사로 확인한 회사만 들어 있다
 *  GS.fig(S) → <figure> 문자열. S = { key "jp:5121", t, def, src, big, cats:[{x, e, est}], bars:[{n,u,v,f}], lines:[…], top:[{n,u,v,yoy,ext}], stack, base, min, max, ax }
 *  실제 그림은 <gs-plot> 이 화면에 붙어 폭이 정해질 때 그려진다(폭이 바뀌면 다시) — 글씨가 어느 칸에서나 13px */
(function () {
  "use strict";
  var C = { bar: "#2D74E6", now: "#FFD400", bar2: "#8FD0FF", est: "#6CA6FF", ext: "#FF6A3D", is: "#1FC2AE", bub: "#0F7A6D", ax: "#C3CAD6", mu: "#AEB6C2", gr: "#2A3340", ze: "#7C889A", bg: "#0E131A", om: "#4DF5C3" };
  var BC = [C.bar, C.bar2, "#C6AE92", "#DB78CB", "#C3E86B", "#3FA36B", "#64789A"];
  var LN = ["#FFFFFF", "#3D8BFF", "#FF6A3D", "#8FD0FF", "#FFD400", "#DB78CB", "#C3E86B", "#C6AE92", "#3FC48A", "#F0B02E", "#8FB0D8"];
  var REG = [], CTX = {}, J = {}, KEY = "gs-iss";
  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (m) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[m]; }); }
  function get(u) { return J[u] || (J[u] = fetch(u, { cache: "no-cache" }).then(function (r) { return r.ok ? r.json() : {}; }).catch(function () { return {}; })); }
  function ok(v) { return v != null && isFinite(v); }
  function on() { try { return localStorage.getItem(KEY) === "1"; } catch (e) { return false; } }

  /* ---------- 숫자 ---------- */
  function fx(v, d) { return (v < 0 ? "−" : "") + Math.abs(v).toLocaleString("en-US", { minimumFractionDigits: d, maximumFractionDigits: d }); }
  function short(v, u) {   // 그림 안 숫자 — 1만이 넘으면 1.06조 · 9.7만
    var a = Math.abs(v); if (u === "%") return fx(v, pd(v)) + "%";
    if (a >= 10000 && !/^(백만|천)/.test(u || "")) {
      var m = /^억/.test(u || "") ? "조" : /^만/.test(u || "") ? "억" : "만", w = a / 10000; if (m === "만" && w >= 10000) { w /= 10000; m = "억"; }
      return (v < 0 ? "−" : "") + (w >= 100 ? fx(Math.round(w), 0) : String(+w.toFixed(m === "조" && w < 10 ? 2 : 1))) + m;
    }
    return full(v);
  }
  function full(v) { var a = Math.abs(v); return fx(v, a >= 100 || Math.abs(v - Math.round(v)) < 1e-9 ? 0 : a < 1 ? 2 : 1); }
  function unit(u) { return !u || u === "전년=100" ? "" : u.replace(/^(억|만|백만|천|조)(엔|원|달러)$/, "$1 $2"); }
  function pd(v) { var a = Math.abs(v); return a < 10 && Math.abs(Math.round(a * 100) % 10) > 0 ? 2 : 1; }   // 순이자마진 2.43% 처럼 작은 비율은 둘째 자리까지
  function withU(v, u) { var t = unit(u); return u === "%" ? fx(v, pd(v)) + "%" : full(v) + (/^[가-힣A-Za-z]/.test(t) && t.length > 2 && !/^(억|만|백만|천|조) /.test(t) ? " " : "") + t; }
  function sg(v) { var a = Math.abs(v); return (v > 0 ? "+" : v < 0 ? "−" : "") + fx(a, a < 9.95 && a >= .05 ? 1 : 0) + "%"; }
  function sgH(v) { return '<i class="' + (v >= 0 ? "up" : "dn") + '">' + sg(v) + "</i>"; }
  var cv = null, TW = {};
  function tw(s, z, w) { var k = s + "|" + z + "|" + (w || 600); if (TW[k]) return TW[k]; cv = cv || document.createElement("canvas").getContext("2d"); cv.font = (w || 600) + " " + z + 'px "Noto Sans KR",sans-serif'; return (TW[k] = cv.measureText(s).width); }

  /* ---------- 가로축 이름 → 종류와 끝나는 달 ---------- */
  function info(x) {
    x = String(x); var m;
    if ((m = /^(\d\d)\.([1-4])Q/.exec(x))) return { k: "q", q: +m[1] * 4 + +m[2], s: m[0] };
    if ((m = /^(\d\d)\.(0[1-9]|1[0-2])(?![\d~])/.exec(x))) return { k: "m", e: (2000 + +m[1]) * 12 + +m[2] - 1, s: m[0] };
    if ((m = /^(?:FY)?(?:20)?(\d\d)[.\/ ]?(?:\d{1,2}기?\s*)?(상|하|[12]H|H[12])/.exec(x))) return { k: "h", q: +m[1] * 4 + (/상|1/.test(m[2]) ? 2 : 4) };
    if ((m = /^20(\d\d)(?![\d.\/~])/.exec(x))) return { k: "y", q: +m[1] * 4 + 4, s: m[0] };
    return { k: /^(FY|20)?\d\d/.test(x) ? "t" : "c" };
  }
  var EST = /계획|목표|예상|예측|추정|계약/;
  function mon(e) { var m = /^(\d{4})-(\d\d)/.exec(e || ""); return m ? +m[1] * 12 + +m[2] - 1 : null; }
  function per(s) { var m = /^(\d\d)\.(\d\d)-(\d\d)$/.exec(s || ""); return m ? (2000 + +m[1] + (+m[3] < +m[2] ? 1 : 0)) * 12 + +m[3] - 1 : null; }   // 26.07-09 → 끝나는 달
  function pmd(d) { return d ? "(" + +d.slice(5, 7) + "/" + +d.slice(8, 10) + ")" : ""; }

  /* 최근 실적 발표일 — date("jp:5121", "2026-09") → 그 분기를 발표한 날이면 "(11/10)", 모르면 "" */
  function annOf(key) { var a = key.split(":"), m = a[0]; return get(m === "jp" ? "data/jp/ann.json" : "data/" + m + "/sc/q3.json").then(function (r) { var i = (r.items || {})[a[1]] || {}; return { d: m === "jp" ? i.ld : i.d, e: per(m === "jp" ? i.lp : i.per), w: m === "us" ? 1 : 0 }; }); }   // 미국은 결산월이 한 달 어긋나게 적힌 곳이 있어 앞뒤 한 달까지 같은 분기로
  function date(key, ym) { return annOf(key).then(function (o) { var e = mon(ym); return e != null && o.e != null && Math.abs(o.e - e) <= o.w ? pmd(o.d) : ""; }); }

  /* ---------- 회사마다 한 번 — 최근 분기 발표일 · 월차 발표일 · 이슈 ---------- */
  function ctx(key) {
    if (!key) return {}; if (CTX[key]) return CTX[key];
    var x = CTX[key] = {}, a = key.split(":"), m = a[0], c = a[1], jp = m === "jp";
    Promise.all([annOf(key), jp ? get("data/jp/monthly/hub.json") : {}, get("data/issues.json"), window.COFIN && COFIN.q10 ? COFIN.q10(m, c).catch(function () { return null; }) : null]).then(function (r) {
      var h = (r[1].items || []).filter(function (o) { return o.c === c; })[0], q = r[3] && (r[3].q || []).slice(-1)[0], k = q && info(q.p);
      x.d = r[0].d; x.e = r[0].e; x.w = r[0].w;
      if (h) { x.md = h.pub; x.me = mon(h.m); }
      if (k && k.k === "q" && mon(q.e) != null) x.an = { q: k.q, e: mon(q.e) };
      x.is = r[2][key] || null; x.ok = 1;
      document.querySelectorAll('gs-plot[data-k="' + key + '"]').forEach(function (p) { p.draw(); });
    });
    return x;
  }
  function endOf(c, x) { return c.e != null ? (typeof c.e === "number" ? c.e : mon(c.e)) : c.i.e != null ? c.i.e : c.i.q != null && x.an ? x.an.e + (c.i.q - x.an.q) * 3 : null; }

  /* ---------- 말로 — 머리글·짚은 칸이 같은 틀 ---------- */
  function prev(S, i) {   // 전년 같은 때 칸
    var c = S.cats[i], back = { q: 4, h: S.half2 ? 2 : 1, y: 1, m: 12 }[c.i.k], p = S.cats[i - back]; if (!p || !back) return -1;
    if (c.i.k === "m") return c.i.e - p.i.e === 12 ? i - back : -1;
    return c.i.q != null && c.i.q - p.i.q === 4 ? i - back : -1;
  }
  function change(S, s, i) {
    if (/%|배|개월|전년/.test(s.u || "")) return "";
    var j = prev(S, i), n = s.v[i], p = j < 0 ? null : s.v[j]; if (!ok(n) || !ok(p) || p === 0) return "";
    if (p < 0 || n < 0) return "<b>" + (p < 0 && n >= 0 ? "흑자 전환" : p >= 0 ? "적자 전환" : n > p ? "적자 축소" : "적자 확대") + "</b>";
    return "전년 대비 " + sgH((n / p - 1) * 100);
  }
  function say(S, i, box) {
    var c = S.cats[i], L = [], all = S.bars.concat(S.lines), x = esc(c.x), share = !S.bars.length && S.lines.length > 1 && S.lines.every(function (s) { return s.u === "%"; });
    if (all.length === 1) {
      var s = all[0]; if (ok(s.v[i])) L.push(x + " " + (s.yoy ? sgH(s.v[i]) : "<b>" + withU(s.v[i], s.u) + "</b>") + (s.u === "전년=100" || S.base === 100 ? " (전년=100)" : ""));
      if (!c.est && !S.top.some(function (t) { return t.yoy && ok(t.v[i]); })) { var y = change(S, s, i); if (y) L.push(y); }
    } else {
      var o = all.map(function (s) { return [s, s.v[i]]; }).filter(function (q) { return ok(q[1]); }); if (!box && !S.bars.length) o.sort(function (a, b) { return b[1] - a[1]; });
      if (box) L.push("<b>" + x + "</b>");
      (box ? o : o.slice(0, share ? 1 : 2)).forEach(function (q, k) { L.push((k || box ? "" : x + " ") + esc(q[0].n) + " <b>" + withU(q[1], q[0].u) + "</b>" + (q[0].amt && ok(q[0].amt[i]) ? " (" + withU(q[0].amt[i], q[0].au) + ")" : "")); });
    }
    S.top.forEach(function (t) { if (ok(t.v[i])) L.push(esc(t.yoy && all.length === 1 ? "전년 대비" : t.n) + " " + (t.yoy ? sgH(t.v[i]) : "<b" + (isM(t) && S.bars.length ? ' class="om"' : "") + ">" + withU(t.v[i], t.u) + "</b>")); });
    if (!L.length) L.push(x + " 값 없음");
    return box ? L.map(function (t) { return "<div>" + t + "</div>"; }).join("") : L.map(function (t, k) { return "<span>" + t + (k < L.length - 1 ? " ·" : "") + "</span>"; }).join(" ");
  }
  function nice(lo, hi, n) { var r = (hi - lo) / n || 1, p = Math.pow(10, Math.floor(Math.log10(r))), s = [1, 2, 2.5, 5, 10].filter(function (k) { return k * p >= r - 1e-12; })[0] * p, o = []; for (var v = Math.ceil(lo / s - 1e-9) * s; v <= hi + s * 1e-9; v += s) o.push(+v.toPrecision(8)); return o; }

  function prep(S) {
    S.bars = S.bars || []; S.lines = S.lines || []; S.top = S.top || [];
    S.cats.forEach(function (c) { c.i = c.i || info(c.x); if (!c.est && EST.test(c.x)) c.est = EST.exec(c.x)[0]; });
    var all = S.bars.concat(S.lines, S.top), keep = S.cats.map(function (c, i) { return c.gap || all.some(function (s) { return ok(s.v[i]); }); });
    if (keep.indexOf(false) >= 0) { S.cats = S.cats.filter(function (c, i) { return keep[i]; }); all.forEach(function (s) { s.v = s.v.filter(function (v, i) { return keep[i]; }); if (s.amt) s.amt = s.amt.filter(function (v, i) { return keep[i]; }); }); }
    S.last = -1; S.cats.forEach(function (c, i) { if (!c.est) S.last = i; }); if (S.last < 0) S.last = S.cats.length - 1;
    if (!S.cats.length) return S;
    var k0 = S.cats[S.last].i.k; if (k0 === "c" && !S.bars.length && S.lines.length && S.lines[0].u !== "%") { S.bars = S.lines; S.lines = []; }   // 지역·제품처럼 순서가 없는 칸은 선으로 잇지 않는다
    if (k0 === "c" && S.hi != null) S.last = Math.min(S.hi, S.cats.length - 1);   // 임상 결과처럼 큰 값이 대표가 아닌 비교는 자료가 정한 칸
    else if (k0 === "c") S.cats.forEach(function (c, i) { var v = (S.bars[0] || S.lines[0] || S.top[0]).v; if (ok(v[i]) && !(v[i] <= v[S.last])) S.last = i; });   // 머리글에는 가장 큰 칸
    S.kind = k0; S.half2 = S.cats.some(function (c, i) { return i && c.i.k === "h" && c.i.q - (S.cats[i - 1].i.q || 0) === 2; });
    return S;
  }

  /* ---------- 그리기 ---------- */
  function draw(el) {
    var S = REG[+el.dataset.g], W = Math.floor(el.clientWidth); if (!S || !W) return;
    var x = ctx(S.key), small = !S.big, ph = W < 560, narrow = ph && !small, n0 = S.cats.length, from = 0;
    if (small) { var mx = { q: W < 370 ? 12 : 20, m: W < 370 ? 12 : 24 }[S.kind]; if (mx) from = Math.max(0, n0 - Math.max(mx + (n0 - 1 - S.last), 1)); }
    var cut = function (s) { return Object.assign({}, s, { v: s.v.slice(from) }); }, cats = S.cats.slice(from), bars = S.bars.map(cut), lines = S.lines.map(cut), top = S.top.map(cut), n = cats.length, last = S.last - from;
    var ov = bars.length ? top.filter(isM)[0] : null; if (ov) top = top.filter(function (t) { return t !== ov; });   // 이익률은 위 칸으로 빼지 않고 막대에 겹친다 — 막대가 칸을 꽉 채운다(2026-12-28 사용자)
    if (small && bars.length) top = [];   // 작은 그래프는 막대만(전년 대비는 머리글에)
    var sub = cats[last] ? endOf(cats[last], x) : null, date = sub == null ? "" : S.kind === "m" ? (x.me === sub ? pmd(x.md) : "") : x.e != null && Math.abs(x.e - sub) <= x.w ? pmd(x.d) : ""; if (S.date) date = pmd(S.date);
    var F = 13, H = S.h ? S.h : small ? (S.tall ? 292 : 240) : ph ? 380 : 520, u0 = (bars[0] || lines[0] || {}).u || "", endN = lines.length > 1, hasE = last < n - 1;
    /* 이슈 */
    var q = on() && x.is && /^[qmh]$/.test(S.kind) ? issue(cats, x) : null, bz = small || ph ? 13 : 15, bh = small ? 26 : 32, band = q ? bh + 14 : small ? 6 : 10;
    /* 세로 눈금 */
    var V = [], stack = S.stack && bars.length > 1;
    if (stack) cats.forEach(function (c, i) { var a = 0, b = 0; bars.forEach(function (s) { var v = s.v[i] || 0; if (v > 0) a += v; else b += v; }); V.push(a, b); }); else bars.forEach(function (s) { V = V.concat(s.v.filter(ok)); });
    lines.forEach(function (s) { V = V.concat(s.v.filter(ok)); }); if (!V.length) V = [0, 1];
    var lo = Math.min.apply(null, V), hi = Math.max.apply(null, V), rg = hi - lo || Math.abs(hi) * .1 || 1, pct = u0 === "%";
    if (S.base != null) { var p0 = Math.max(4, rg * .12); lo = Math.min(lo, S.base) - p0 * .5; hi = Math.max(hi, S.base) + p0; }
    else if (!bars.length) { var l0 = lo; lo -= rg * .16; hi += rg * .16; if (l0 >= 0) lo = Math.max(0, lo); }   // 선은 값 범위에 맞춰(납작해지지 않게)
    else if (!ov && !stack && lo > 0 && lo / hi > .6 && !S.max) { lo = Math.max(0, lo - rg * .8); hi += rg * .22; }
    else { hi = hi > 0 ? hi * 1.12 : 0; lo = lo < 0 ? lo - Math.max(-lo * .14, (hi - lo) * 21 / Math.max(80, H - 90)) : 0; }   // 마이너스 숫자가 축 글자에 닿지 않게 아래도 한 줄 비움
    if (S.min != null && bars.length) lo = Math.min(S.min, Math.min.apply(null, V)); if (S.max && S.max >= Math.max.apply(null, V)) hi = S.max;
    if (hi <= lo) hi = lo + 1;
    var oz = ov && zone(ov.v); if (ov) {   // 이익률 적자가 더 깊으면 0선 아래를 칸의 1/4까지 넓힌다. 0% 근처 점이 있으면 숫자 비켜 줄 자리만. 거의 다 적자여도 0선 위에 24px 은 남긴다(없으면 배율이 음수가 돼 선이 뒤집혀 솟음 — 2026-12-28 ACSL)
      lo = Math.min(lo, 0); hi = Math.max(hi, 0); if (oz[1] > 0) hi = Math.max(hi, -lo * 24 / (H - 94)); var ng = Math.max(-lo / (hi - lo), Math.min(-oz[0] / (oz[1] - oz[0] || 1), .25)); if (oz[0] < 0 || ov.v.some(function (v) { return ok(v) && v < oz[1] * .1; })) ng = Math.max(ng, 26 / (H - 70));
      if (hi > 0) lo = -hi * ng / (1 - ng);
    }
    var tk = nice(lo, hi, small ? 2 : 3), tz = ph || small ? 11.5 : 12, tl = function (v) { return Math.abs(v) >= 10000 ? short(v, u0) : fx(v, Math.abs(v % 1) < 1e-9 ? 0 : Math.abs(v * 10 % 1) < 1e-6 ? 1 : 2) + (pct ? "%" : ""); };
    var ends = [], ml = Math.ceil(Math.max.apply(null, tk.map(function (v) { return tw(tl(v), tz, 500); }).concat(top.length ? [tw("−100%", tz, 500)] : [18]))) + 12;
    var names = endN && !small && !ph, nmT = function (s, v) { return names ? cutT(s.n, Math.max(90, W * .16)) + " " + short(v, s.u) : short(v, s.u); };
    var mr = !lines.length ? (small || ph ? 8 : 16) : 0; lines.forEach(function (s) { var v = s.v[last]; if (ok(v)) mr = Math.max(mr, tw(nmT(s, v), F) + 18); }); mr = Math.ceil(mr || 16);
    var cw = (W - ml - mr) / n, X = function (i) { return ml + cw * (i + .5); };
    var topH = top.length ? Math.round((H - band - 48) * (bars.length ? (small ? .32 : .28) : .42)) : 0, gap = topH ? 28 : 0, y0 = band + topH + gap + (topH ? 0 : 20), lab2 = S.kind === "c" && cats.some(function (c) { return tw(String(c.i.s || c.x), 13) > W / n - 6; }), yb = H - (date || lab2 ? (small ? 38 : 42) : 28);
    var Y = function (v) { return yb - (v - lo) / (hi - lo) * (yb - y0); };
    var o = "", T = function (tx, y, s, a) { a = a || {}; o += '<text x="' + tx.toFixed(1) + '" y="' + y.toFixed(1) + '" fill="' + (a.c || C.ax) + '" font-size="' + (a.z || 12) + '" font-weight="' + (a.w || 500) + '" text-anchor="' + (a.a || "start") + '"' + (a.h ? ' paint-order="stroke" stroke="' + C.bg + '" stroke-width="4" stroke-linejoin="round"' : "") + ">" + esc(s) + "</text>"; };
    var Ln = function (x1, y1, x2, y2, c, w, e) { o += '<line x1="' + x1.toFixed(1) + '" x2="' + x2.toFixed(1) + '" y1="' + y1.toFixed(1) + '" y2="' + y2.toFixed(1) + '" stroke="' + c + '" stroke-width="' + w + '" ' + (e || "") + "/>"; };
    var dotAt = function (i, y, c, r) { o += '<circle cx="' + X(i).toFixed(1) + '" cy="' + y.toFixed(1) + '" r="' + (r || 4) + '" fill="' + c + '" stroke="' + C.bg + '" stroke-width="2"/>'; };
    tk.forEach(function (v) { var z = v === 0 || v === S.base; Ln(ml, Y(v), W - mr + 2, Y(v), z ? C.ze : C.gr, z ? 1.5 : 1); T(ml - 8, Y(v) + 4, tl(v), { a: "end", c: C.mu, z: tz }); });
    if (S.base != null && tk.indexOf(S.base) < 0) { Ln(ml, Y(S.base), W - mr + 2, Y(S.base), C.ze, 1.5); T(ml - 8, Y(S.base) + 4, String(S.base), { a: "end", c: "#fff", w: 700, z: tz }); }
    if (lo < 0 && hi > 0 && bars.length) Ln(ml, Y(0), W - mr + 2, Y(0), "#E6EBF2", 1.5);
    T(0, y0 - (topH ? 12 : 9), S.ax || (u0 === "전년=100" ? "전년 같은 달=100" : unit(u0)), { c: C.mu, z: 12 });
    if (q) { q.x = ml + cw * q.s; Ln(q.x, bh, q.x, yb, C.is, 2); }
    var box = [], put = function (px, y, s, a) {   // 겹치면 그리지 않는다
      a = Object.assign({ z: F, w: 600 }, a); var w = tw(s, a.z, a.w); if (q && Math.abs(px - q.x) < w / 2 + 4) px = px < q.x ? q.x - 5 - w / 2 : q.x + 6 + w / 2;
      px = Math.min(Math.max(px, w / 2), W - w / 2); var b = [px - w / 2 - 2, px + w / 2 + 2, y - a.z, y + 3];
      if (y - a.z < band - 8 || box.some(function (p) { return b[0] < p[1] && b[1] > p[0] && b[2] < p[3] && b[3] > p[2]; })) return false;
      box.push(b); T(px, y, s, Object.assign({}, a, { a: "middle", h: 1 })); return true;
    };
    var LB = function (v, u) { return bars[0].yoy ? sg(v) : short(v, u); };
    var yr = { q: 4, h: S.half2 ? 2 : 1, y: 1, m: 12 }[S.kind] || 0;
    var mm = function (v) { var a = -1, b = -1; v.forEach(function (z, i) { if (!ok(z) || cats[i].est) return; if (a < 0 || z > v[a]) a = i; if (b < 0 || z < v[b]) b = i; }); return [a, b]; };
    /* 막대 */
    if (bars.length) {
      var FT = [], fillNow = bars.length === 1 && S.kind !== "c", g = stack ? 1 : bars.length, bw = Math.max(Math.min(cw * (g > 1 ? .78 : .82), g > 1 ? g * 34 : 72), Math.min(3, cw * .8)), sw = g > 1 ? (bw - (g - 1) * Math.min(2, bw * .04)) / g : bw, st = g > 1 ? (bw - sw) / (g - 1) : 0, rd = cw < 10 ? 1 : 3;
      var rect = function (px, w, v0, v1, fill, e, op) {
        var a = Y(Math.max(v0, v1)), b = Y(Math.min(v0, v1)), h = Math.max(b - a, 1), r = Math.min(rd, h, w / 2), L = px.toFixed(1), R = (px + w).toFixed(1); b = a + h;
        var d = v1 >= v0 ? "M" + L + "," + b.toFixed(1) + "V" + (a + r).toFixed(1) + "Q" + L + "," + a.toFixed(1) + " " + (px + r).toFixed(1) + "," + a.toFixed(1) + "H" + (px + w - r).toFixed(1) + "Q" + R + "," + a.toFixed(1) + " " + R + "," + (a + r).toFixed(1) + "V" + b.toFixed(1) + "Z"
          : "M" + L + "," + a.toFixed(1) + "V" + (b - r).toFixed(1) + "Q" + L + "," + b.toFixed(1) + " " + (px + r).toFixed(1) + "," + b.toFixed(1) + "H" + (px + w - r).toFixed(1) + "Q" + R + "," + b.toFixed(1) + " " + R + "," + (b - r).toFixed(1) + "V" + a.toFixed(1) + "Z";
        o += '<path d="' + d + '" ' + (e ? 'fill="' + fill + '" fill-opacity=".14" stroke="' + (fill === C.bar ? C.est : fill) + '" stroke-width="1.5" stroke-dasharray="4 3"' : 'fill="' + fill + '"' + (op ? ' opacity=".45"' : "")) + "/>";
      };
      var b0 = Math.max(0, lo), solo = function (k, i) { return g > 1 && bars.every(function (s, m) { return m === k || !ok(s.v[i]); }); }, cx = function (k, i) { return g === 1 || solo(k, i) ? X(i) : X(i) - bw / 2 + k * st + sw / 2; };
      cats.forEach(function (c, i) {
        var a = 0, b = 0;
        bars.forEach(function (s, k) {
          var v = s.v[i]; if (!ok(v)) return; var fill = bars.length > 1 ? BC[k % BC.length] : i === last && S.kind !== "c" && !c.est ? C.now : C.bar;
          if (stack) { if (v >= 0) { rect(X(i) - bw / 2, bw, a, a + v, fill, c.est, s.f); a += v; } else { rect(X(i) - bw / 2, bw, b, b + v, fill, c.est, s.f); b += v; } }
          else rect(cx(k, i) - sw / 2, sw, b0, v, fill, c.est, s.f);
        });
      });
      var yl = function (v) { return v >= 0 ? Y(v) - 6 : Y(v) + F + 2; };
      if (ov) {   // 겹친 이익률 — 0% 를 막대 0선에 맞춘다(적자가 흑자처럼 보이지 않게). 검은 테두리를 둘러 막대 위에서도 또렷하게
        var ko = Math.min(oz[1] > 0 ? Math.max(Y(0) - y0 - 12, 6) / oz[1] : 1e9, oz[0] < 0 ? Math.max(yb - Y(0) - 28, 6) / -oz[0] : 1e9), OY = function (v) { return Y(0) - Math.min(Math.max(v, oz[0]), oz[1]) * ko; };
        path(ov.v, OY, C.bg, small || ph ? 6 : 7.5); path(ov.v, OY, C.om, small || ph ? 2.6 : 3.4);
        if (cw >= 13) ov.v.forEach(function (v, i) { if (ok(v)) dotAt(i, OY(v), C.om, small ? 3.2 : 4); });
      }
      if (g === 1) {
        var M = stack ? cats.map(function (c, i) { return bars.some(function (s) { return ok(s.v[i]); }) ? bars.reduce(function (a, s) { return a + (s.v[i] || 0); }, 0) : null; }) : bars[0].v, u = bars[0].u, lw = Math.max.apply(null, M.map(function (v) { return ok(v) ? tw(LB(v, u), F) : 0; }));
        var fz = function (t) { return Math.max(Math.min(F, F * (cw - 2) / tw(t, F, 700)), 10.5); }, kb = ov ? lw * 10.5 / F <= cw - 1 ? 1 : Math.ceil((lw + 2) / cw) : 9, foot = kb <= 2;   // 이익률이 겹친 그래프 — 막대 숫자는 막대 끝(좁으면 하나 걸러)
        if (foot) for (var f1 = n - 1; f1 >= 0; f1--) if (ok(M[f1]) && (last - f1) % kb === 0) {
          var t1 = LB(M[f1], u), z1 = kb > 1 ? F : fz(t1), w1 = tw(t1, z1, 700), p1 = Y(Math.max(M[f1], 0)), big1 = !cats[f1].est && M[f1] > 0 && Y(0) - p1 > z1 + 10;
          var hit1 = function (y) { var k = 0; ov.v.forEach(function (v, i) { if (i && ok(v) && ok(ov.v[i - 1]) && Math.abs(i - f1 - .5) < 1.6) for (var q1 = 0; q1 <= 12; q1++) { var a = X(i - 1) + cw * q1 / 12, b = OY(ov.v[i - 1]) + (OY(v) - OY(ov.v[i - 1])) * q1 / 12; if (Math.abs(a - X(f1)) < w1 / 2 + 1 && b > y - z1 * .8 - 3 && b < y + 4) k++; } }); return k + (y - z1 < y0 - 18 ? 99 : 0); };
          var o1 = (M[f1] < 0 ? [[yl(M[f1]), 0, 0], [Y(0) - 6, 1.5, 0]] : [[p1 - 6, 0, 0], [p1 - 20, 2.5, 0]].concat(big1 ? [[p1 + z1 + 3, 1.5, 1]] : [])).map(function (c) { return [c[1] + hit1(c[0]), c[0], c[2]]; }).sort(function (a, b) { return a[0] - b[0]; })[0];
          var ye1 = f1 === last && fillNow, ink1 = w1 <= bw + 1;   // 노란 막대보다 넓은 숫자는 검은 글씨가 바탕에 묻히므로 흰 글씨로
          FT.push([X(f1), o1[1], t1, o1[2] && ye1 && ink1 ? C.bg : cats[f1].est ? "#8FC0FF" : "#fff", o1[2] ? ye1 ? ink1 ? null : C.bg : "#0B2A5C" : C.bg, z1]);
        }
        FT.forEach(function (t) { var w = tw(t[2], t[5], 700); box.push([t[0] - w / 2 - 1, t[0] + w / 2 + 1, t[1] - F, t[1] + 3]); });
        // 칸이 조금 모자라면(네 자리 숫자 등) 숫자를 빼지 않고 글씨만 줄여 전부 적는다
        var fit = !foot && S.kind !== "c" && !hasE && n > 6 && cw < lw + (n <= 16 ? 5 : 3) && lw * 10.5 / F <= cw - 1;
        if (fit) M.forEach(function (v, i) { if (ok(v)) { var t = LB(v, u), z2 = fz(t), w = tw(t, z2, 700); T(X(i), yl(v), t, { a: "middle", c: "#fff", z: z2.toFixed(1), w: 700, h: 1 }); box.push([X(i) - w / 2 - 1, X(i) + w / 2 + 1, yl(v) - F, yl(v) + 3]); } });
        foot = foot || fit;
        if (!foot && ok(M[last])) put(X(last), yl(M[last]), LB(M[last], u), { c: "#fff" });
        if (!foot) cats.forEach(function (c, i) { if (c.est && ok(M[i])) { var t = LB(M[i], u), wd = (c.est === true ? "계획" : c.est) + " " + t; put(X(i), yl(M[i]), tw(wd, F) < cw * 1.5 || i === n - 1 && i - last === 1 && !small ? wd : t, { c: "#8FC0FF" }); } });
        var e2 = mm(M), want = foot ? [] : cw >= lw + (n <= 16 ? 5 : 3) || S.kind === "c" ? M.map(function (v, i) { return i; }).reverse() : small ? [] : narrow ? [e2[0]] : [last - yr, e2[0], e2[1]];
        want.forEach(function (i) { if (i !== last && ok(M[i]) && cats[i] && !cats[i].est) put(X(i), yl(M[i]), LB(M[i], u), { c: "#fff" }); });
      } else {
        var some = S.kind === "c" || n <= 16 && !small && !narrow ? cats.map(function (c, i) { return i; }).reverse() : [last];
        some = [last].concat(some.filter(function (i) { return i !== last; }), !small && n > 16 && !narrow ? [last - yr] : []);
        some.forEach(function (i) { bars.forEach(function (s, k) { if (cats[i] && ok(s.v[i])) put(cx(k, i), yl(s.v[i]), short(s.v[i], s.u), { c: k ? "#C9E8FF" : "#fff" }); }); });
      }
    }
    /* 선 */
    if (ov) {   // 이익률 숫자 — 막대 숫자를 먼저 놓고 빈 자리에
      var e5 = mm(ov.v), l5 = ok(ov.v[last]) ? last : e5[0], tx5 = function (i) { return ov.v[i] >= 1000 || ov.v[i] <= -1000 ? short(ov.v[i], "") : fx(ov.v[i], Math.abs(ov.v[i]) < 100 ? 1 : 0); }, w5 = Math.max.apply(null, ov.v.map(function (v, i) { return ok(v) ? tw(tx5(i), F, 700) : 0; })), fit5 = w5 * 10.5 / F <= cw - 1;
      var must = [l5, e5[0], e5[1]], all5 = must.concat(fit5 ? cats.map(function (c, i) { return i; }).reverse() : []), ln5 = [];
      for (var i5 = 1; i5 < n; i5++) if (ok(ov.v[i5]) && ok(ov.v[i5 - 1])) for (var q5 = 0; q5 <= 10; q5++) ln5.push([X(i5 - 1) + cw * q5 / 10, OY(ov.v[i5 - 1]) + (OY(ov.v[i5]) - OY(ov.v[i5 - 1])) * q5 / 10]);
      all5.forEach(function (i, j) {
        if (i < 0 || !ok(ov.v[i]) || all5.indexOf(i) !== j) return;
        var y5 = OY(ov.v[i]), t5 = tx5(i) + (cw >= w5 + 14 || !fit5 ? "%" : "") + (ov.v[i] < oz[0] ? "↓" : ov.v[i] > oz[1] ? "↑" : ""), z5 = fit5 ? Math.max(Math.min(F, F * (cw - 2) / tw(t5, F, 700)), 10.5) : F, w6 = tw(t5, z5, 700), nb = [i - 1, i + 1].filter(function (k) { return ok(ov.v[k]); }).map(function (k) { return OY(ov.v[k]); }), lowS = nb.length && y5 > nb.reduce(function (a, b) { return a + b; }, 0) / nb.length + .5, U = lowS ? [21, -11] : [-11, 21], best = null;
        if (i === l5) dotAt(i, y5, C.om, small ? 5 : 6);
        [[0, U[0]], [0, U[1]], [9, U[0]], [-9, U[0]], [9, U[1]], [-9, U[1]], [0, 35], [0, -26], [w6 / 2 + 9, 5], [-w6 / 2 - 9, 5]].forEach(function (d, c) {   // 글자끼리 → 선 순으로 덜 부딪치는 자리
          var x5 = Math.min(Math.max(X(i) + d[0], w6 / 2), W - w6 / 2), b = [x5 - w6 / 2 - 1, x5 + w6 / 2 + 1, y5 + d[1] - F + 2, y5 + d[1] + 2];
          var h5 = box.filter(function (p) { return b[0] < p[1] && b[1] > p[0] && b[2] < p[3] && b[3] > p[2]; }).length, s5 = h5 * 100 + c * 1.5 + 4 * ln5.filter(function (p) { return p[0] > b[0] && p[0] < b[1] && p[1] > b[2] - 1 && p[1] < b[3] + 1; }).length + (b[2] < y0 - 16 || b[3] > yb ? 300 : 0);
          if (!best || s5 < best[0]) best = [s5, x5, y5 + d[1], b, h5];
        });
        if (best[4] && i !== l5) return; var B = best[3], v5 = stack ? null : bars[0].v[i]; box.push(B);
        if (ok(v5) && B[3] > Y(Math.max(v5, 0)) && B[2] < Y(Math.min(v5, 0))) o += '<rect x="' + (B[0] - 1.5).toFixed(1) + '" y="' + (B[2] - 2).toFixed(1) + '" width="' + (w6 + 5).toFixed(1) + '" height="' + (F + 4) + '" rx="3" fill="' + C.bg + '" opacity=".86"/>';
        T(best[1], best[2], t5, { a: "middle", c: C.om, z: z5, w: 700, h: 1 });
      });
      FT.forEach(function (t) { o += '<text x="' + t[0].toFixed(1) + '" y="' + t[1].toFixed(1) + '" text-anchor="middle" font-size="' + t[5].toFixed(1) + '" font-weight="700" fill="' + t[3] + '"' + (t[4] ? ' paint-order="stroke" stroke="' + t[4] + '" stroke-width="3.5" stroke-linejoin="round"' : "") + ">" + esc(t[2]) + "</text>"; });
    }
    function path (v, YY, col, w) { var d = "", pen = 0; v.forEach(function (z, i) { if (!ok(z)) { pen = 0; return; } d += (pen ? "L" : "M") + X(i).toFixed(1) + "," + YY(z).toFixed(1); pen = 1; }); o += '<path d="' + d + '" fill="none" stroke="' + col + '" stroke-width="' + w + '" stroke-linejoin="round" stroke-linecap="round"/>'; }
    lines.forEach(function (s, k) {
      var one = lines.length === 1, col = s.ext ? C.ext : LN[k % LN.length]; path(s.v, Y, col, small || ph ? 2 : 2.5);
      s.v.forEach(function (v, i) { if (ok(v) && !ok(s.v[i - 1]) && !ok(s.v[i + 1])) dotAt(i, Y(v), col, 3); });
      if (ok(s.v[last])) { dotAt(last, Y(s.v[last]), one && !bars.length ? C.now : col, one && !bars.length ? 5.5 : 4); ends.push({ y: Y(s.v[last]), t: nmT(s, s.v[last]), c: col }); }
      if (one && !bars.length && !small) { var e3 = mm(s.v); (narrow ? [e3[0]] : [e3[0], e3[1], last - yr]).forEach(function (i, j) { if (i === last || !ok(s.v[i])) return; if (put(X(i), Y(s.v[i]) + (j === 1 ? 21 : -11), short(s.v[i], s.u), { c: "#fff" })) dotAt(i, Y(s.v[i]), col); }); }
    });
    ends.sort(function (a, b) { return a.y - b.y; }); var GP = Math.min(17, (yb - y0 + 8) / Math.max(1, ends.length)); ends.forEach(function (e, i) { e.p = i ? Math.max(e.y, ends[i - 1].p + GP) : e.y; });
    for (var z = ends.length - 1; z >= 0; z--) ends[z].p = Math.min(ends[z].p, z === ends.length - 1 ? yb - 2 : ends[z + 1].p - GP);
    ends.forEach(function (e) { var ex = X(last) + 5, tx = Math.max(ex + 9, ml + cw * (hasE ? last + 1 : n) + 3); tx = Math.min(tx, W - tw(e.t, F)); if (Math.abs(e.p - e.y) > 2) Ln(ex, e.y, tx - 3, e.p, e.c, 1, 'opacity=".7"'); T(tx, e.p + 5, e.t, { c: e.c, z: F, w: 600, h: 1 }); });
    /* 위 칸 — 전년 대비·이익률·따로 재는 지표 */
    if (topH) {
      var b1 = band + 8, e1 = band + topH, clip = function (t, v) { return t.yoy || t.u === "%" ? Math.max(-300, Math.min(300, v)) : v; }, Z = [], topOne = top.length === 1;
      top.forEach(function (t) { t.v.forEach(function (v) { if (ok(v)) Z.push(clip(t, v)); }); });
      if (Z.length) {
        var a1 = Math.min.apply(null, Z), z1 = Math.max.apply(null, Z), YY = function (v) { return e1 - 8 - (v - a1) / (z1 - a1 || 1) * (e1 - b1 - 30); }, tt = top[0];
        if (a1 < 0 && z1 > 0) { Ln(ml, YY(0), W - mr + 2, YY(0), C.ze, 1); T(ml - 8, YY(0) + 4, tt.u === "%" || tt.yoy ? "0%" : "0", { a: "end", c: C.mu, z: tz }); }
        T(0, band + 12, topOne ? cutT(tt.n, W * .5) : top.map(function (t) { return t.n; }).join(" · ").slice(0, 40), { c: tt.ext ? C.ext : "#fff", z: 12, w: 600 });
        box.push([0, tw(topOne ? cutT(tt.n, W * .5) : "가나다라마바사", 12), band, band + 15]);
        top.forEach(function (t, k) {
          var col = t.ext ? C.ext : topOne ? "#FFFFFF" : LN[(lines.length + k) % LN.length], y = function (v) { return YY(clip(t, v)); }, f = function (v) { return t.yoy ? sg(Math.round(v)) : short(v, t.u); }, e4 = mm(t.v), li = ok(t.v[last]) ? last : e4[0];
          path(t.v, y, col, 2);
          t.v.forEach(function (v, i) { if (ok(v) && !ok(t.v[i - 1]) && !ok(t.v[i + 1])) dotAt(i, y(v), col, 3); });
          (small ? [li] : [li, e4[0], e4[1]]).forEach(function (i, j) { if (i < 0 || (j && i === li)) return; if (put(X(i), y(t.v[i]) + (j === 2 ? 20 : -9), f(t.v[i]), { c: col })) dotAt(i, y(t.v[i]), col); });
        });
      }
    }
    /* 가로축 */
    var az = small || ph ? 12 : 13, name = function (i) { return cats[i].i.s || String(cats[i].x); };
    if (S.kind === "c" && lab2) {      // 긴 이름은 두 줄로 — 띄어쓰기·괄호·가운뎃점에서 나눈다
      cats.forEach(function (c, i) {
        var s = name(i), ps = s.match(/[^\s(·]+[\s·]?|\([^)]*\)?/g) || [s], best = [s, ""], m = 1e9, wm2 = Math.max(cw - 5, 34);
        for (var k = 1; k < ps.length; k++) { var a1 = ps.slice(0, k).join("").trim(), b1 = ps.slice(k).join("").trim(), g = Math.max(tw(a1, az), tw(b1, az)); if (g < m) { m = g; best = [a1, b1]; } }
        best.forEach(function (b, r) { if (!b) return; var u2 = cutT(b, wm2, az), w3 = tw(u2, az); T(Math.max(w3 / 2, Math.min(W - w3 / 2, X(i))), yb + 17 + r * 15, u2, { a: "middle", z: az, w: 500, c: C.ax }); });
      });
    } else if (S.kind === "c" || S.kind === "t") {
      var W1 = cats.map(function (c, i) { return cutT(name(i), Math.max(cw - 6, S.kind === "t" ? 74 : 40), az); }), k1 = Math.max(1, Math.ceil((Math.max.apply(null, W1.map(function (t) { return tw(t, az, 700); })) + 8) / cw)), end = 1e9;
      for (var i = n - 1; i >= 0; i -= k1) { var w1 = tw(W1[i], az, 700), tx = Math.max(w1 / 2, Math.min(W - w1 / 2, X(i))); if (tx + w1 / 2 > end) continue; T(tx, yb + 19, W1[i], { a: "middle", z: az, w: S.kind === "t" && i === last ? 700 : 500, c: S.kind === "t" && i === last ? "#fff" : C.ax }); end = tx - w1 / 2 - 5; }
    } else {
      var wm = Math.max.apply(null, cats.map(function (c, i) { return tw(name(i), az); })) + (small ? 14 : 16), ks = S.kind === "m" ? [1, 3, 6, 12, 24] : [1, 2, 4, 8, 12], kk = ks.filter(function (v) { return cw * v >= wm; })[0] || ks[4];
      var wl = tw(name(last), az, 700), lx = Math.max(wl / 2, Math.min(W - wl / 2, X(last))), left = lx - wl / 2, right = lx + wl / 2;
      for (var j = last - kk; j >= 0; j -= kk) { var hw = tw(name(j), az) / 2; if (X(j) + hw > left - 6) continue; if (X(j) - hw < -1) break; Ln(X(j), yb, X(j), yb + 5, C.ze, 1); T(X(j), yb + 19, name(j), { a: "middle", z: az }); }
      T(lx, yb + 19, name(last), { a: "middle", z: az, w: 700, c: "#fff" });
      for (var r1 = last + 1; r1 < n; r1++) { var hw2 = tw(name(r1), az) / 2; if (X(r1) - hw2 < right + 5 || X(r1) + hw2 > W) continue; T(X(r1), yb + 19, name(r1), { a: "middle", z: az, c: "#8FC0FF" }); right = X(r1) + hw2; }
      if (date) T(Math.min(lx, W - tw(date, 12) / 2 - 1), yb + (small ? 33 : 36), date, { a: "middle", z: 12 });
    }
    if (q) {
      var d1 = q.d.slice(2, 4) + "년 " + +q.d.slice(5, 7) + "월", w2 = tw(q.t, bz, 700), ww = w2 + tw(d1, bz - 2, 500) + 30, bx = Math.max(0, Math.min(q.x - ww / 2, W - ww));
      o += '<path d="M' + (q.x - 7).toFixed(1) + "," + (bh - 1) + 'h14l-7,8z" fill="' + C.bub + '"/><rect x="' + bx.toFixed(1) + '" y="0" width="' + ww.toFixed(1) + '" height="' + bh + '" rx="5" fill="' + C.bub + '"/>';
      T(bx + 11, bh / 2 + bz * .36, q.t, { c: "#fff", z: bz, w: 700 }); T(bx + 19 + w2, bh / 2 + (bz - 2) * .36, d1, { c: "#C9F5EE", z: bz - 2 });
    }
    el.querySelector("svg").outerHTML = '<svg viewBox="0 0 ' + W + " " + H + '" width="' + W + '" height="' + H + '" role="img" aria-label="' + esc(S.t) + '">' + o + '<rect class="gs-cur" x="0" y="' + band + '" width="' + cw.toFixed(1) + '" height="' + (yb - band).toFixed(1) + '" fill="none"/></svg>';
    el._g = { S: S, ml: ml, cw: cw, n: n, from: from, W: W, band: band, X: X };
    side(el, S, x);
  }
  function isM(t) { return /이익률$|^OPM$/.test(t.n) && t.u === "%" && !t.yoy && t.v.filter(ok).length > 1; }
  function zone(v) {   // 겹친 이익률의 위아래 끝 — 한두 칸만 크게 튀면 나머지가 납작해지지 않게 그 점은 끝에 붙인다(숫자는 그대로)
    var z = v.filter(ok).sort(function (a, b) { return a - b; }), n = z.length, p = z[Math.floor(n / 10)], q = z[n - 1 - Math.floor(n / 10)];
    return [Math.min(Math.max(z[0], p - 3 * (q - p) - 5), 0), Math.max(Math.min(z[n - 1], q + 3 * (q - p) + 5), 0)];
  }
  function cutT(t, w, z) { t = String(t); z = z || 13; if (tw(t, z) <= w) return t; while (t.length > 1 && tw(t + "…", z) > w) t = t.slice(0, -1); return t + "…"; }
  function issue(cats, x) {
    var m = mon(x.is.d), n = cats.length, st = { q: 3, m: 1, h: 6 }[cats[0].i.k] || 3;
    for (var i = 0; i < n; i++) { var e = endOf(cats[i], x); if (e == null) continue; if (m <= e) { if (m <= e - st && i === 0) return null; return Object.assign({ s: i }, x.is); } }
    var f = endOf(cats[n - 1], x); return f == null || m - f > st * 2 ? null : Object.assign({ s: n }, x.is);
  }
  function side(el, S, x) {   // 이슈체크 칸과 이슈 설명 — 이슈가 있는 회사의 분기·월 그래프에만
    var f = el.closest(".gs-fig"); if (!f) return;
    var h = f.querySelector(".gs-ck"), I = x.is && /^[qmh]$/.test(S.kind) && issue(S.cats, x); if (h) { h.hidden = !I; h.querySelector("input").checked = on(); }
    var p = f.querySelector(".gs-one"); if (!p) return; p.hidden = !(I && on() && S.big);
    if (!p.hidden) p.innerHTML = "<b>" + esc(I.t) + "</b><span>" + esc(I.d.replace(/-0?/g, ".")) + "</span>" + esc(I.x) + " " + esc(I.r) + (/^https:\/\//.test(I.u) ? ' <a href="' + esc(I.u) + '" target="_blank" rel="noopener noreferrer">그날 기사</a>' : "");
  }

  class Plot extends HTMLElement {
    connectedCallback() {
      if (this._on) { this.draw(); return; } this._on = 1;
      this.innerHTML = '<svg></svg><div class="gs-tip" data-noimg></div>';
      var me = this, w = 0; this._ro = new ResizeObserver(function () { var c = Math.floor(me.clientWidth); if (c && c !== w) { w = c; draw(me); } }); this._ro.observe(this); setTimeout(function () { if (!me._g) me.draw(); }, 0);   // 뒤에 있는 탭에서는 폭 알림이 오지 않아 한 번은 직접
      this.addEventListener("pointermove", function (e) { me.hover(e); }); this.addEventListener("pointerdown", function (e) { me.hover(e); });
      this.addEventListener("pointerleave", function () { me.leave(); });
    }
    draw() { if (this.isConnected && this.clientWidth) draw(this); }
    hover(e) {
      var g = this._g; if (!g) return; var b = this.getBoundingClientRect(), i = Math.max(0, Math.min(g.n - 1, Math.floor((e.clientX - b.left - g.ml) / g.cw))), cur = this.querySelector(".gs-cur"), tip = this.querySelector(".gs-tip"), f = this.closest(".gs-fig"), rd = f && f.querySelector(".gs-read");
      if (cur) { cur.setAttribute("x", g.ml + g.cw * i); cur.setAttribute("fill", "rgba(255,255,255,.09)"); }
      if (rd && getComputedStyle(rd).display !== "none") { rd.innerHTML = say(g.S, i + g.from); return; }
      tip.innerHTML = say(g.S, i + g.from, true); tip.style.display = "block"; tip.style.top = g.band + 6 + "px";
      var w = tip.offsetWidth, cx = g.X(i); tip.style.left = (cx > g.W / 2 ? Math.max(0, cx - w - 20) : Math.min(g.W - w, cx + 20)) + "px";
    }
    leave() { var g = this._g, c = this.querySelector(".gs-cur"), t = this.querySelector(".gs-tip"), f = this.closest(".gs-fig"), rd = f && f.querySelector(".gs-read"); if (c) c.setAttribute("fill", "none"); if (t) t.style.display = "none"; if (rd && g) rd.innerHTML = say(g.S, g.S.last); }
  }
  if (!customElements.get("gs-plot")) customElements.define("gs-plot", Plot);
  document.addEventListener("change", function (e) {
    if (!e.target.matches || !e.target.matches(".gs-ck input")) return;
    try { localStorage.setItem(KEY, e.target.checked ? "1" : "0"); } catch (x) {}
    document.querySelectorAll("gs-plot").forEach(function (p) { p.draw(); });
  });
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(function () { TW = {}; document.querySelectorAll("gs-plot").forEach(function (p) { p.draw(); }); });

  function plot(S) { prep(S); if (!S.cats.length) return ""; var id = REG.push(S) - 1; return '<gs-plot data-g="' + id + '" data-k="' + esc(S.key || "") + '"' + (S.h ? ' class="fix"' : S.big ? ' class="big"' : "") + "></gs-plot>"; }
  function keyRow(S) {   // 범례 — 계열이 하나뿐이면 제목이 대신한다
    var L = [], many = S.bars.length + S.lines.length > 1, top = S.big || !S.bars.length ? S.top : S.top.filter(isM);
    if (many || top.length) {
      S.bars.forEach(function (s, k) { L.push('<li><i class="b' + (s.f ? " f" : "") + '" data-c="' + (S.bars.length > 1 ? BC[k % BC.length] : C.bar) + '"></i>' + esc(s.n) + (s.u && s.u !== S.bars[0].u ? "(" + esc(unit(s.u)) + ")" : "") + "</li>"); });
      S.lines.concat(top).forEach(function (s, k) { var one = k >= S.lines.length && top.length === 1; L.push('<li><i data-c="' + (s.ext ? C.ext : isM(s) ? C.om : one ? "#FFFFFF" : LN[k % LN.length]) + '"></i>' + esc(s.n) + "</li>"); });
    }
    if (S.cats.some(function (c) { return c.est; }) && S.bars.length) { var w = S.cats.filter(function (c) { return c.est; })[0].est; L.push('<li><i class="e"></i>' + esc(w === true ? "계획" : w) + "</li>"); }
    return L.length ? '<ul class="gs-key">' + L.join("") + "</ul>" : "";
  }
  function paint(root) { root.querySelectorAll("[data-c]").forEach(function (i) { if (i.closest(".gs-key")) { if (i.classList.contains("b")) i.style.background = i.dataset.c; else i.style.borderColor = i.dataset.c; } }); }   // CSP 가 style 속성을 막아 JS 로
  new MutationObserver(function (L) { L.forEach(function (m) { m.addedNodes.forEach(function (n) { if (n.nodeType === 1 && (n.matches(".gs-key") || n.querySelector(".gs-key"))) paint(n); }); }); }).observe(document.documentElement, { childList: true, subtree: true });
  function fig(S) {
    prep(S); if (!S.cats.length) return "";
    return '<figure class="kd-fig gs-fig' + (S.big ? " big" : "") + '">' + (S.big ? "" : "<figcaption><b>" + esc(S.t) + "</b></figcaption>") +
      '<div class="gs-bar"><p class="gs-sub">' + say(S, S.last) + '</p><label class="gs-ck" data-noimg hidden><input type="checkbox">이슈체크</label></div>' + keyRow(S) + plot(S) +
      (S.big ? '<p class="gs-read" data-noimg>' + say(S, S.last) + '</p><p class="gs-one" hidden></p>' : "") + (S.def ? '<p class="kd-def">' + esc(S.def) + "</p>" : "") + (S.src && S.big ? '<p class="kd-src">출처: ' + esc(S.src) + "</p>" : "") + "</figure>";
  }
  window.GS = { fig: fig, plot: plot, date: date, pmd: pmd };
})();
