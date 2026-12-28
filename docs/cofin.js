/* 기업 화면 공용 부품(2026-12-22 사용자) — 일본·한국·미국 기업 창과 선행지표 기업 화면이 같이 쓴다.
 *  COFIN.fs(칸, {m, c, rows, unit, note, xl})  10년치(최대 40분기) 분기 재무제표 하나 + 큰 복사 버튼
 *     rows = 화면이 이미 가진 분기 [{p, s, g, sg, o, n, sy, oy, m, plan}]. data/<m>/q10/<코드>.json 이 있으면 합쳐 다시 그린다.
 *  COFIN.px(칸, {m, c, ann, line, cur, big})   2년 일봉 캔들(거래량·이동평균). 일봉 파일이 없으면 종가 선
 *  COFIN.btn()                                 복사 버튼 — .dsec 제목 줄에 넣으면 바로 아래 표를 엑셀에 붙일 모양으로 복사 */
(function () {
  "use strict";
  var LIB = "vendor/lightweight-charts-4.2.0.js?v=1", J = {}, libP = null;
  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (m) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[m]; }); }
  function get(u) { return J[u] || (J[u] = fetch(u, { cache: "no-cache" }).then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })); }
  function ok(v) { return v != null && isFinite(v); }
  function num(v, d) { return (v < 0 ? "−" : "") + Math.abs(v).toLocaleString("ko-KR", { minimumFractionDigits: d || 0, maximumFractionDigits: d || 0 }); }
  function amt(v) { return ok(v) ? num(v, Math.abs(v) < 1 ? 2 : Math.abs(v) < 100 ? 1 : 0) : "—"; }
  function pct(v, sign) { if (!ok(v)) return "—"; var a = Math.abs(v); return (v < 0 ? "−" : sign && v > 0 ? "+" : "") + (a >= 1000 ? Math.round(a).toLocaleString("ko-KR") : a.toFixed(1)) + "%"; }

  /* ---------- 분기 재무제표 ---------- */
  var PR = /^(\d\d)\.(\d)Q$/;
  function ord(p) { var m = PR.exec(p); return m ? +m[1] * 4 + +m[2] : null; }
  function merge(base, q10) {   // 10년 파일이 먼저, 빈 칸과 더 새 분기는 화면이 가진 값으로
    if (!q10 || !q10.length) return base.slice();
    if (base.length && base.every(function (r) { return ord(r.p) == null; })) return q10.length > base.length ? q10 : base.slice();
    var by = {}, em = {}, out = q10.map(function (r) { var x = Object.assign({}, r), e = mon(r); by[r.p] = x; if (e != null) em[e] = x; return x; });
    base.forEach(function (r) {
      var e = mon(r), x = e == null ? by[r.p] : em[e] || em[e - 1] || em[e + 1];   // 분기 끝 달을 알면 달로 맞춘다(달력 분기 ↔ 결산기 분기)
      if (!x) { out.push(Object.assign({}, r)); return; }
      Object.keys(r).forEach(function (k) { if (x[k] == null && !(k === "sg" && x.ns)) x[k] = r[k]; });   // ns = 매출과 보고서 기준이 달라 일부러 비운 판관비(build_q10.py)
    });
    return out.sort(function (a, b) { return (ord(a.p) || 0) - (ord(b.p) || 0); });
  }
  function mon(r) { var m = /^(\d{4})-(\d\d)/.exec(r.e || ""); return m ? +m[1] * 12 + +m[2] : null; }   // 결산월 — 분기 이름은 한 회사 안에서 겹칠 수 있다(결산월 변경·52주 회계)
  function prior(by, r) {
    var e = mon(r), o = ord(r.p);
    if (e != null) for (var d = 0, L = [12, 13, 11]; d < 3; d++) if (by["e" + (e - L[d])]) return by["e" + (e - L[d])];
    return o == null ? null : by[o - 4];
  }
  function yoy(by, r, k, given) {   // 전년 같은 분기 — 적자가 끼면 흑전·적전·적지
    var b = prior(by, r), a = r[k], z = b ? b[k] : null;
    if (ok(a) && ok(z)) {
      if (z <= 0) return a > 0 ? ["흑전", 1] : ["적지", -1];
      if (a < 0 && k !== "s") return ["적전", -1];
      var v = (a / z - 1) * 100; return [pct(v, 1), v, v];
    }
    return ok(given) ? [pct(given, 1), given, given] : ["—", 0];
  }
  /* 증감 칸 단계(전 탭 하나로, 2026-12-22) — 0 빈칸 · 1 · 2 · 3. 실적·연초·3년 10/30/100, 월차·1일·3일·1주 3/7/15, 1·3개월 10/20/40. 값은 화면에 보이는 자리로 반올림해 넘긴다 */
  var STEP = { fin: [10, 30, 100], mon: [3, 7, 15], mid: [10, 20, 40] };
  function lv(v, k) { var a = Math.abs(v || 0), n = 0; (STEP[k] || STEP.fin).forEach(function (x) { if (a >= x) n++; }); return n; }
  /* 전년비 = 흐름 물결 + 흰 숫자(2026-12-28 사용자가 10개 샘플에서 고름) — 봇 그림(jp-surp-bot figs.py)과 같은 자. 0선 위 빨강 증가 · 아래 파랑 감소
     wm(값, 흑전|적전|적지) = 물결 높이 −1~1. 100% 를 넘어도 평평해지지 않게 눌러 담는다(10% .20 · 50% .67 · 100% .89) */
  function wm(v, st) { return st === "흑전" ? 1 : st === "적전" ? -1 : st === "적지" ? -.6 : !ok(v) ? null : Math.abs(v) < .05 ? 0 : (v < 0 ? -1 : 1) * (1 - Math.exp(-Math.abs(v) / 45)); }
  /* wv(앞, 지금, 뒤, 마디) = 한 칸 몫의 물결. 옆 칸과 이어지게 칸 경계와 0선에서 정확히 잘라 그린다(이미지 복사는 자르기를 모른다). 마디 = 칸 안에서 숫자 가운데 자리 0~1 */
  function wv(a, b, c, nd) {
    var out = { u: ["", ""], d: ["", ""] }, N = nd * 100, F = function (v) { return +v.toFixed(2); };
    function seg(x, p, q) {   // x = 앞 마디 자리, p → q
      if (p == null || q == null) return;
      var X = [x, x + 50, x + 50, x + 100], Y = [20 - p * 17, 20 - p * 17, 20 - q * 17, 20 - q * 17];
      var at = function (P, r, s, t) { var m = function (g, h, k) { return g + (h - g) * k; }, a1 = m(P[0], P[1], r), b1 = m(P[1], P[2], r), c1 = m(P[2], P[3], r); return m(m(a1, b1, s), m(b1, c1, s), t); };
      var root = function (P, v) { var l = 0, h = 1, up = P[3] > P[0]; for (var i = 0; i < 24; i++) { var k = (l + h) / 2; if ((at(P, k, k, k) < v) === up) l = k; else h = k; } return (l + h) / 2; };
      var T = [x < 0 ? root(X, 0) : 0, x + 100 > 100 ? root(X, 100) : 1]; if (p * q < 0) { var z = root(Y, 20); if (z > T[0] && z < T[1]) T.splice(1, 0, z); }
      for (var i = 0; i + 1 < T.length; i++) {
        var s = T[i], e = T[i + 1], P = [[s, s, s], [s, s, e], [s, e, e], [e, e, e]].map(function (k) { return F(at(X, k[0], k[1], k[2])) + " " + F(at(Y, k[0], k[1], k[2])); }), mid = (s + e) / 2, o = out[at(Y, mid, mid, mid) <= 20 ? "u" : "d"];
        var line = "M" + P[0] + "C" + P[1] + " " + P[2] + " " + P[3]; o[1] += line; o[0] += line + "L" + P[3].split(" ")[0] + " 20L" + P[0].split(" ")[0] + " 20Z";
      }
    }
    if (b != null) { seg(N - 100, a, b); seg(N, b, c); }
    var one = b != null && a == null && c == null ? '<path class="' + (b < 0 ? "d" : "u") + 'l" d="M' + F(N - 8) + " " + F(20 - b * 17) + "H" + F(N + 8) + '"/>' : "";
    return '<svg class="wv" viewBox="0 0 100 40" preserveAspectRatio="none" aria-hidden="true"><path class="z" d="M0 20H100"/>' + ["u", "d"].map(function (k) { return out[k][1] ? '<path class="' + k + 'f" d="' + out[k][0] + '"/><path class="' + k + 'l" d="' + out[k][1] + '"/>' : ""; }).join("") + one + "</svg>";
  }
  function fsHtml(rows, opt, cut) {   // cut = {a, b, l, r} — a~b 번째 분기만, 왼쪽 l칸·오른쪽 r칸은 비움(확대 창이 여러 단으로 나눌 때). 증감은 늘 전체 자료로 계산
    var by = {}; rows.forEach(function (r) { var o = ord(r.p); if (r.plan) return; if (o != null) by[o] = r; var e = mon(r); if (e != null) by["e" + e] = r; });
    var last = -1; rows.forEach(function (r, i) { if (!r.plan) last = i; });
    var from = cut ? cut.a : 0, to = cut ? cut.b : rows.length, gap = function (n) { return new Array((n || 0) + 1).join('<td class="x"></td>'); };
    var each = function (f) { return gap(cut && cut.l) + rows.map(function (r, i) { return i < from || i >= to ? "" : f(r, i); }).join("") + gap(cut && cut.r); };
    // 빈 판관비 = 매출총이익 − 영업이익. 공시된 분기에서 이 셈이 안 맞는 회사(연구개발비를 따로 내는 회사)는 다른 비용이 섞이므로 채우지 않는다
    var sgF = rows.filter(function (r) { return !r.plan && ok(r.sg) && ok(r.g) && ok(r.o) && r.s; });
    var sgX = sgF.filter(function (r) { return Math.abs(r.g - r.sg - r.o) > 0.02 * Math.abs(r.s); }).length * 2 > sgF.length;
    if (!opt.ob && !sgX) rows.forEach(function (r) { if (r.sg == null && !r.ns && ok(r.g) && ok(r.o)) r.sg = +(r.g - r.o).toFixed(4); });
    var has = function (k) { return rows.some(function (r) { return ok(r[k]); }); };
    var rate = function (k) { return function (r) { return ok(r[k]) && r.s ? [pct(r[k] / r.s * 100), 0, r[k] / r.s * 100] : ["—", 0]; }; };
    var val = function (k) { return function (r) { return [amt(r[k]), ok(r[k]) && r[k] < 0 ? "neg" : 0, r[k]]; }; };
    var yo = function (k, g) { return function (r) { return yoy(by, r, k, g ? r[g] : null); }; };
    var R = [["매출액", "m", val("s")], ["YoY", "s y", yo("s", "sy")]];
    if (has("g")) R.push(["매출총이익", "t", val("g")], ["매출총이익률", "s", rate("g")]);
    if (has("sg")) R.push(["판매관리비", "t", val("sg")], ["판관비율", "s", rate("sg")]);
    if (has("o") && !opt.ob) R.push(["영업이익", "m", val("o")], ["영업이익률", "s", rate("o")], ["YoY", "s y", yo("o", "oy")]);
    if (has("n")) R.push(["순이익", "m", val("n")], ["YoY", "s y", yo("n", "ny")]);
    var cls = function (r, i) { var m = PR.exec(r.p), y = i > from && (m ? m[2] === "1" : /^1Q/.test(r.p)); return (y ? " yr" : "") + (i === last ? " now" : "") + (r.plan ? " e" : ""); };
    var head = "<tr><th>" + esc(opt.unit || "") + "</th>" + each(function (r, i) {
      return '<th class="n' + cls(r, i) + '">' + (r.plan ? "<small>" + esc(opt.plan || "컨센서스") + "</small>" : r.m ? '<small class="mg" title="' + esc(r.m) + '">인수</small>' : "") + esc(r.p) + (r.x ? '<i title="회계기준이 바뀐 때라 앞뒤 분기와 기준이 다를 수 있음">*</i>' : "") + (r.e ? "<small>" + esc(String(r.e).slice(0, 7).replace("-", ".")) + "</small>" : "") + "</th>";
    }) + "</tr>";
    var body = R.map(function (q) {
      var Y = /y/.test(q[1]) ? rows.map(function (r) { var v = q[2](r); return wm(v[2], v[0]); }) : null;
      return '<tr class="' + q[1] + '"><th>' + q[0] + "</th>" + each(function (r, i) {
        var v = q[2](r), t = v[1] === "neg" ? " neg" : /y/.test(q[1]) && v[1] ? (v[1] > 0 ? " up" : " dn") : "";
        var w = Y && Y[i] != null;
        return '<td class="n' + cls(r, i) + t + (Y ? " yw" : "") + '"' + (ok(v[2]) ? ' data-v="' + (+(+v[2]).toFixed(2)) + '"' : "") + ">" + (w ? wv(Y[i - 1], Y[i], Y[i + 1], cut && cut.nd || .6) + "<b>" + v[0] + "</b>" : v[0]) + "</td>";
      }) + "</tr>";
    }).join("");
    return '<table class="cf-t"><thead>' + head + "</thead><tbody>" + body + "</tbody></table>";
  }
  /* 재무제표 확대(2026-12-23 사용자) — 크게 키우는 것이 아니라 10년 전체가 한 화면에 다 보이는 창.
     화면을 꽉 채우고, 한 줄로 다 못 넣으면 같은 폭의 단으로 나눠 위(옛날)에서 아래(최근)로 쌓는다. 한 단은 4분기의 배수라 위아래로 같은 분기가 맞는다.
     단 수와 글씨는 가로·세로에 다 들어가면서 글씨가 가장 커지는 쪽으로 고른다. 휴대폰처럼 글씨가 11px 아래로 내려가는 화면만 아래로 넘겨 본다 */
  var LAY = null;
  function lay() {
    if (!LAY || !LAY.f.isConnected || LAY.f.closest(".zm").hidden) return;
    var f = LAY.f, rows = LAY.rows, w = f.parentNode, host = f.querySelector(".fs-b"); if (!host) return;
    var act = rows.filter(function (r) { return !r.plan; }).length, plan = rows.length - act, k = Math.min(LAY.k || act, act), a0 = act - k, B = 20;
    host.style.fontSize = B + "px"; host.className = "fs-b"; host.innerHTML = fsHtml(rows, LAY.opt, { a: a0, b: rows.length });
    var t = host.firstChild, lab = 0, col = 0, h1 = t.offsetHeight, st = getComputedStyle(w), GAP = 14;
    [].forEach.call(t.rows, function (tr) { [].forEach.call(tr.cells, function (c, i) { if (i) col = Math.max(col, c.offsetWidth); else lab = Math.max(lab, c.offsetWidth); }); });
    var W = w.clientWidth - parseFloat(st.paddingLeft) - parseFloat(st.paddingRight), H = w.clientHeight - parseFloat(st.paddingTop) - parseFloat(st.paddingBottom) - (f.offsetHeight - host.offsetHeight) - 4;
    var best = null, long = null;
    for (var n = 1; n <= Math.ceil(k / 4); n++) {
      var per = n === 1 ? k : Math.ceil(k / n / 4) * 4; if (n > 1 && Math.ceil(k / per) !== n) continue;
      var zw = B * W / (lab + (per + plan) * col), z = Math.min(24, zw, B * (H - (n - 1) * GAP) / (n * h1)), o = { n: n, per: per, z: z };
      if (!best || (best.z < 13 && z > best.z * 1.04)) best = o;
      if (!long && zw >= 11.5) long = { n: n, per: per, z: Math.min(15, zw) };
    }
    if (best.z < 10 && long) best = long;                // 다 넣으면 너무 작아지는 화면(휴대폰)
    var out = "", nd = Math.max(.5, 1 - 1.85 * best.z * (best.per + plan) / Math.max(1, W - lab * best.z / B));   // 물결 마디 = 오른쪽에 붙은 숫자의 가운데
    for (var i = 0; i < best.n; i++) { var e = act - i * best.per, b = Math.max(a0, e - best.per); out = '<div class="fs-1">' + fsHtml(rows, LAY.opt, { a: b, b: i ? e : rows.length, l: best.per - (e - b), r: i ? plan : 0, nd: nd }) + "</div>" + out; }
    host.style.fontSize = Math.floor(best.z * 10) / 10 + "px"; host.classList.add("on"); host.innerHTML = out;
    host.querySelectorAll("tr > th:first-child").forEach(function (c) { c.style.width = Math.ceil(lab * best.z / B) + "px"; });
    for (var g = 0, z2 = best.z; best !== long && g < 6 && w.scrollHeight > w.clientHeight + 1; g++) {   // 줄 테두리는 글씨와 같이 줄지 않아 조금 넘칠 때
      z2 *= Math.min(.985, w.clientHeight / w.scrollHeight); host.style.fontSize = Math.floor(z2 * 10) / 10 + "px";
    }
    w.scrollLeft = 0; w.scrollTop = w.scrollHeight;
  }
  window.addEventListener("resize", lay);
  function big(rows, opt, note) {
    var n = rows.filter(function (r) { return !r.plan; }).length, R = [[4, "1년"], [12, "3년"], [20, "5년"]].filter(function (x) { return x[0] < n; }).map(function (x) { return [x[1], x[0]]; }), K = n;
    R.push([n >= 38 ? "10년" : "전체 " + +(n / 4).toFixed(1) + "년", n]);
    ZOOM.open([{ t: (opt.n ? opt.n + " · " : "") + "분기 재무제표", sub: opt.unit || "", cls: "fs", rng: R, after: function (f) { LAY = { f: f, rows: rows, opt: opt, k: K }; lay(); }, html: function (k) { K = k; return '<div class="fs-b"></div><p class="cf-n">' + note + "</p>"; } }], 0);
  }
  function fs(el, opt) {
    if (!el) return;
    var base = (opt.rows || []).filter(function (r) { return ok(r.s) || ok(r.o); });
    function draw(rows, src) {
      var note = "";
      if (!rows.length) { el.innerHTML = '<div class="cf-h"><h3>분기 재무제표</h3></div><p class="cf-n">' + esc(opt.none || "분기 실적 자료가 아직 없습니다.") + "</p>"; return; }
      var n = rows.filter(function (r) { return !r.plan; }).length, mg = rows.filter(function (r) { return r.m; }).map(function (r) { return r.m; }).filter(function (v, i, a) { return a.indexOf(v) === i; });
      el.innerHTML = '<div class="cf-h"><h3>분기 재무제표 <small>' + (n >= 38 ? "10년 · " : "") + n + "분기 · " + esc(opt.unit || "") + ' · 오른쪽이 최근</small></h3><span class="cf-b">' +
        (opt.xl ? '<a class="cf-btn line" href="' + esc(opt.xl) + '" download>엑셀 받기</a>' : "") + (window.ZOOM ? '<button type="button" class="cf-btn line" data-cf-big title="10년 전체를 한 화면에서 보기 · 이미지 복사">확대</button>' : "") + '<button type="button" class="cf-btn" data-cf-copy>표 복사</button></span></div>' +
        '<div class="cf-w" tabindex="0" aria-label="분기 재무제표">' + fsHtml(rows, opt) + "</div>" +
        '<p class="cf-n">' + (note = (opt.note || "") + (src ? " 출처: " + esc(src) + "." : "") + (opt.ob ? " 이 회사는 영업이익을 따로 공시하지 않음." : "") + (rows.some(function (r) { return r.x; }) ? " * 회계기준이 바뀐 때라 앞뒤와 기준이 다를 수 있음." : "") + (mg.length ? " 인수: " + esc(mg.join(" · ")) + " — 그 분기부터 인수한 회사가 실적에 더해짐." : "")) + "</p>";
      var bb = el.querySelector("[data-cf-big]"); if (bb) bb.addEventListener("click", function (e) { e.preventDefault(); e.stopPropagation(); big(rows, opt, note); });
      var w = el.querySelector(".cf-w"); w.scrollLeft = w.scrollWidth;
      if (window.KD && KD.perf && opt.graph !== false) {
        var by = {}; rows.forEach(function (r) { if (r.plan) return; var o = ord(r.p), e = mon(r); if (o != null) by[o] = r; if (e != null) by["e" + e] = r; });
        var g = document.createElement("div"); g.className = "cf-g"; el.appendChild(g);
        KD.perf(g, opt.c, rows.map(function (r) { return Object.assign({}, r, { ys: yoy(by, r, "s", r.sy)[2], yo: yoy(by, r, "o", r.oy)[2], yn: yoy(by, r, "n", r.ny)[2] }); }), { m: opt.m, unit: opt.unit, ob: opt.ob, src: src || opt.src, name: opt.n });
      }
    }
    draw(base, opt.src);
    if (opt.m === "kr" && window.KD && KD.annual) get("data/kr/fin10/" + encodeURIComponent(opt.c) + ".json").then(function (f) {   // 한국 연간 10년(DART) — 있는 회사만
      KD.annual(opt.c, (f.p || []).map(function (y, i) { return { x: String(y), sales: (f.rev || [])[i], op: (f.op || [])[i] }; }).filter(function (r) { return r.sales != null; }).reverse(), "DART 사업보고서");
    }).catch(function () {});
    q10(opt.m, opt.c).then(function (d) {
      if (!d) return;
      if (d.ob) opt = Object.assign({}, opt, { ob: 1 });
      if (opt.m === "jp" && opt.note) opt = Object.assign({}, opt, { note: opt.note.replace(/분기는 달력 기준\([^)]*\)\.?/, "분기는 결산기 기준(27.2Q = 2027년에 끝나는 결산기의 2분기).") });   // 10년 자료의 분기 이름을 쓰므로
      if (!el.isConnected) return;
      var on = LAY && LAY.opt.c === opt.c && LAY.opt.m === opt.m && LAY.f.isConnected && !LAY.f.closest(".zm").hidden;   // 확대 창을 먼저 열어 뒀으면 10년치로 바꿔 줌
      draw(merge(base, (d.q || []).slice(-40)), d.src);
      if (on) { var bb = el.querySelector("[data-cf-big]"); if (bb) bb.click(); }
    });
  }
  function q10(m, c) {   // 10년치 분기 파일 하나(없으면 null)
    return get("data/" + m + "/q10/index.json").then(function (ix) {
      var v = (ix.items || {})[c]; return v ? get("data/" + m + "/q10/" + encodeURIComponent(c) + ".json?v=" + encodeURIComponent(v + (ix.at || ""))) : null;
    }).catch(function () { return null; });
  }

  /* ---------- 복사 ---------- */
  function cellTxt(c) { if (c.dataset && c.dataset.v != null) return /%/.test(c.textContent) ? c.dataset.v + "%" : c.dataset.v; var k = c.cloneNode(true); k.querySelectorAll("small.mg").forEach(function (s) { s.remove(); }); k.querySelectorAll("small,br").forEach(function (s) { s.insertAdjacentText("beforebegin", " "); }); return k.textContent.replace(/\s+/g, " ").replace(/−/g, "-").trim(); }
  function copyTable(t) {
    var rows = [].slice.call(t.rows).filter(function (r) { return r.offsetParent !== null; }).map(function (r) { return [].slice.call(r.cells).map(function (c) { return cellTxt(c); }); });
    var tsv = rows.map(function (r) { return r.join("\t"); }).join("\n");
    var html = "<table>" + rows.map(function (r, i) { return "<tr>" + r.map(function (c) { return (i ? "<td>" : "<th>") + esc(c) + (i ? "</td>" : "</th>"); }).join("") + "</tr>"; }).join("") + "</table>";
    function old() { var a = document.createElement("textarea"); a.value = tsv; a.className = "cf-off"; document.body.appendChild(a); a.select(); var y = document.execCommand("copy"); a.remove(); if (!y) throw new Error("copy"); }
    if (window.ClipboardItem && navigator.clipboard && navigator.clipboard.write) return navigator.clipboard.write([new ClipboardItem({ "text/plain": new Blob([tsv], { type: "text/plain" }), "text/html": new Blob([html], { type: "text/html" }) })]).catch(old);
    return Promise.resolve().then(old);
  }
  document.addEventListener("click", function (e) {
    var b = e.target.closest && e.target.closest("[data-cf-copy]"); if (!b) return;
    e.preventDefault(); e.stopPropagation();
    var h = b.closest(".cf-h,.dsec"), n = h, t = null;
    while (n && !t) { n = n.nextElementSibling; t = n && (n.matches("table") ? n : n.querySelector("table")); }
    if (!t) return;
    var lab = b.dataset.l || (b.dataset.l = b.textContent);
    copyTable(t).then(function () { b.textContent = "복사됨"; b.classList.add("done"); }, function () { b.textContent = "복사 실패"; }).then(function () { clearTimeout(b._t); b._t = setTimeout(function () { b.textContent = lab; b.classList.remove("done"); }, 1800); });
  });
  function btn(t) { return '<button type="button" class="cf-btn" data-cf-copy>' + esc(t || "표 복사") + "</button>"; }

  /* ---------- 주가 2년 캔들 ---------- */
  function lib() {
    if (window.LightweightCharts) return Promise.resolve();
    return libP || (libP = new Promise(function (y, n) { var s = document.createElement("script"); s.src = LIB; s.onload = y; s.onerror = n; document.head.appendChild(s); }));
  }
  var DIR = { jp: ["data/jp/px/", "data/jp/pxall/"], us: ["data/us/sc/px/"], kr: ["data/kr/sc/px/", "data/kr/px/"] };
  var IX = { "data/jp/px/": 1, "data/jp/pxall/": 1, "data/jp/pxs/": 1 };   // index.json 의 items 로 파일이 있는지 먼저 보는 폴더
  function daily(m, c) {
    return (DIR[m] || []).reduce(function (p, d) {
      return p.then(function (r) { if (r) return r; var f = d + encodeURIComponent(c) + ".json"; return (IX[d] ? get(d + "index.json").then(function (ix) { return (ix.items || {})[c] ? get(f) : null; }) : get(f)).catch(function () { return null; }); });
    }, Promise.resolve(null));
  }
  function dstr(x) { return new Date(x * 864e5).toISOString().slice(0, 10); }
  function px(el, opt) {
    if (!el) return;
    if (el._ch) { try { el._ch.remove(); } catch (e) {} el._ch = null; }
    el.innerHTML = '<div class="cf-h"><h3>주가 <small>2년 · 일봉</small></h3><span class="cf-b"><span class="cf-seg">' + [["6개월", 125], ["1년", 250], ["2년", 500]].map(function (r) { return '<button type="button" data-n="' + r[1] + '" aria-pressed="' + (r[1] === 500) + '">' + r[0] + "</button>"; }).join("") + "</span>" +
      (opt.big ? '<button type="button" class="cf-btn line" data-big>확대</button>' : "") + '</span></div><p class="cf-lg"></p><div class="cf-c"></div>';
    var box = el.querySelector(".cf-c"), lg = el.querySelector(".cf-lg"), big = el.querySelector("[data-big]");
    if (big) big.onclick = opt.big;
    var LQ = window.QUOTE && (opt.m === "jp" || opt.m === "us") ? QUOTE : null;   // 일본·미국은 마지막 봉을 현재가로(quote.js)
    Promise.all([lib(), daily(opt.m, opt.c), LQ ? Promise.race([LQ.load(opt.m, [opt.c]), new Promise(function (y) { setTimeout(y, 2500); })]) : 0]).then(function (r) {
      if (!el.isConnected) return;
      var cd = r[1] && r[1].length > 5 ? r[1] : null; if (cd && LQ) cd = LQ.bar(opt.m, opt.c, cd); cd = cd && cd.slice(-500);
      var rows = cd || (opt.line || []).filter(function (p) { return p[1] > 0; }).slice(-500).map(function (p) { return [dstr(p[0]), p[1], p[1], p[1], p[1], null]; });
      if (rows.length < 5) { el.innerHTML = '<div class="cf-h"><h3>주가</h3></div><p class="cf-n">주가 자료가 없습니다.</p>'; return; }
      if (!cd) el.querySelector("h3 small").textContent = "종가 선(일봉 자료 없음)";
      draw(rows, !!cd);
    }).catch(function () { lg.textContent = "차트를 못 불러왔습니다."; });
    function draw(rows, candle) {
      var LC = window.LightweightCharts, dp = opt.m === "us" ? 2 : rows[rows.length - 1][4] < 100 ? 1 : 0;
      var ch = el._ch = LC.createChart(box, {
        autoSize: true, layout: { background: { color: "#0A0E14" }, textColor: "#D6DEE9", fontSize: 13, fontFamily: '"Noto Sans KR", sans-serif', attributionLogo: false },
        grid: { vertLines: { color: "#1C2635" }, horzLines: { color: "#1E2836" } }, crosshair: { mode: 0 },
        handleScroll: { mouseWheel: false, vertTouchDrag: false }, handleScale: { mouseWheel: false },
        rightPriceScale: { borderColor: "#3E4C64", scaleMargins: { top: 0.08, bottom: candle ? 0.24 : 0.08 } }, timeScale: { borderColor: "#3E4C64", rightOffset: 3, minBarSpacing: 0.5, fixLeftEdge: true },
        localization: { locale: "ko-KR", dateFormat: "yyyy-MM-dd", priceFormatter: function (v) { return v > 0 ? num(v, dp) : ""; } }
      });
      var UP = "#F0384A", DN = "#2F80FF", s;
      if (candle) {
        s = ch.addCandlestickSeries({ upColor: UP, downColor: DN, borderUpColor: UP, borderDownColor: DN, wickUpColor: UP, wickDownColor: DN, priceLineColor: "#A9B5C6" });
        s.setData(rows.map(function (r) { return { time: r[0], open: r[1], high: r[2], low: r[3], close: r[4] }; }));
        var v = ch.addHistogramSeries({ priceScaleId: "vol", priceFormat: { type: "volume" }, lastValueVisible: false, priceLineVisible: false });
        ch.priceScale("vol").applyOptions({ scaleMargins: { top: 0.82, bottom: 0 } });
        v.setData(rows.map(function (r, i) { return { time: r[0], value: r[5] || 0, color: (i && r[4] < rows[i - 1][4] ? DN : UP) + "80" }; }));
      } else { s = ch.addLineSeries({ color: "#FFFFFF", lineWidth: 2, priceLineColor: "#A9B5C6" }); s.setData(rows.map(function (r) { return { time: r[0], value: r[4] }; })); }
      var MA = [[20, "#F0B02E"], [60, "#FFFFFF"], [120, "#DB78CB"]].map(function (m) {
        var o = [], t = 0; rows.forEach(function (r, i) { t += r[4]; if (i >= m[0]) t -= rows[i - m[0]][4]; if (i >= m[0] - 1) o.push({ time: r[0], value: t / m[0] }); });
        if (o.length > 1) ch.addLineSeries({ color: m[1], lineWidth: 1, priceLineVisible: false, lastValueVisible: false, crosshairMarkerVisible: false }).setData(o);
        return o.length > 1 ? '<i class="cf-ma m' + m[0] + '">' + m[0] + "일선</i>" : "";
      }).join("");
      if (opt.ann) { var ai = rows.findIndex(function (r) { return r[0] >= opt.ann; }); if (ai >= 0) s.setMarkers([{ time: rows[ai][0], position: "aboveBar", color: "#F2F2F2", shape: "arrowDown", text: (rows.length - ai < 45 ? "실적 " : "실적 발표 ") + (+opt.ann.slice(5, 7)) + "/" + (+opt.ann.slice(8, 10)) }]); }
      function legend(i) {
        var r = rows[i], pv = i ? rows[i - 1][4] : r[4], g = (r[4] / pv - 1) * 100, lq = LQ && candle && i === rows.length - 1 && LQ.q(opt.m, opt.c); if (lq && lq.d === r[0] && lq.ch != null) g = lq.ch;
        var f = function (x) { return num(x, dp); };
        lg.innerHTML = "<span>" + r[0] + "</span>" + (candle ? "<span>시 <b>" + f(r[1]) + "</b></span><span>고 <b>" + f(r[2]) + "</b></span><span>저 <b>" + f(r[3]) + "</b></span>" : "") + "<span>종 <b>" + f(r[4]) + '</b> <b class="' + (g >= 0 ? "up" : "dn") + '">' + pct(g, 1) + "</b></span>" + (r[5] ? "<span>거래량 <b>" + num(r[5]) + "</b></span>" : "") + (lq && LQ.tag(opt.m) ? "<span>" + LQ.tag(opt.m) + "</span>" : "") + "<span>" + MA + "</span>";
      }
      legend(rows.length - 1);
      ch.subscribeCrosshairMove(function (p) { legend(p.point && p.logical != null ? Math.max(0, Math.min(rows.length - 1, Math.round(p.logical))) : rows.length - 1); });
      if (LQ && candle) { clearInterval(el._lq); el._lq = setInterval(function () {   // 장중 1분마다 마지막 봉만 갱신
        if (!el.isConnected || el._ch !== ch) { clearInterval(el._lq); return; }
        if (document.hidden || !LQ.open(opt.m)) return;
        LQ.load(opt.m, [opt.c]).then(function () { if (el._ch !== ch) return; var n = LQ.bar(opt.m, opt.c, rows), b = n[n.length - 1]; if (n === rows) return; if (n.length > rows.length) rows.push(b); else rows[rows.length - 1] = b; s.update({ time: b[0], open: b[1], high: b[2], low: b[3], close: b[4] }); v.update({ time: b[0], value: b[5] || 0, color: (rows.length > 1 && b[4] < rows[rows.length - 2][4] ? DN : UP) + "80" }); legend(rows.length - 1); });
      }, 60e3); }
      function range(n) { ch.timeScale().setVisibleLogicalRange({ from: Math.max(-0.5, rows.length - n), to: rows.length + 2 }); }
      range(500);
      el.querySelectorAll(".cf-seg button").forEach(function (b) { b.onclick = function () { range(+b.dataset.n); el.querySelectorAll(".cf-seg button").forEach(function (x) { x.setAttribute("aria-pressed", x === b); }); }; });
    }
  }
  window.COFIN = { lv: lv, wm: wm, wv: wv, q10: q10, fs: fs, px: px, btn: btn, copyTable: copyTable, daily: daily };
})();
