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
  function amt(v) { return ok(v) ? num(v, Math.abs(v) < 100 ? 1 : 0) : "—"; }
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
      Object.keys(r).forEach(function (k) { if (x[k] == null) x[k] = r[k]; });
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
  function fsHtml(rows, opt, k) {   // k = 최근 k분기만(예상 칸은 늘 같이). 증감은 전체 자료로 계산
    var by = {}; rows.forEach(function (r) { var o = ord(r.p); if (r.plan) return; if (o != null) by[o] = r; var e = mon(r); if (e != null) by["e" + e] = r; });
    var last = -1; rows.forEach(function (r, i) { if (!r.plan) last = i; });
    var from = k ? Math.max(0, last + 1 - k) : 0, each = function (f) { return rows.map(function (r, i) { return i < from ? "" : f(r, i); }).join(""); };
    rows.forEach(function (r) { if (r.sg == null && ok(r.g) && ok(r.o)) r.sg = +(r.g - r.o).toFixed(2); });
    var has = function (k) { return rows.some(function (r) { return ok(r[k]); }); };
    var rate = function (k) { return function (r) { return ok(r[k]) && r.s ? [pct(r[k] / r.s * 100), 0, r[k] / r.s * 100] : ["—", 0]; }; };
    var val = function (k) { return function (r) { return [amt(r[k]), ok(r[k]) && r[k] < 0 ? "neg" : 0, r[k]]; }; };
    var yo = function (k, g) { return function (r) { return yoy(by, r, k, g ? r[g] : null); }; };
    var R = [["매출액", "m", val("s")], ["YoY", "s y", yo("s", "sy")]];
    if (has("g")) R.push(["매출총이익", "t", val("g")], ["매출총이익률", "s", rate("g")]);
    if (has("sg")) R.push(["판매관리비", "t", val("sg")], ["판관비율", "s", rate("sg")]);
    if (has("o")) R.push([opt.ob ? "세전이익" : "영업이익", "m", val("o")], [opt.ob ? "세전이익률" : "영업이익률", "s", rate("o")], ["YoY", "s y", yo("o", "oy")]);
    if (has("n")) R.push(["순이익", "m", val("n")], ["YoY", "s y", yo("n", "ny")]);
    var cls = function (r, i) { var m = PR.exec(r.p), y = i > from && (m ? m[2] === "1" : /^1Q/.test(r.p)); return (y ? " yr" : "") + (i === last ? " now" : "") + (r.plan ? " e" : ""); };
    var head = "<tr><th>" + esc(opt.unit || "") + "</th>" + each(function (r, i) {
      return '<th class="n' + cls(r, i) + '">' + (r.plan ? "<small>" + esc(opt.plan || "컨센서스") + "</small>" : r.m ? '<small class="mg" title="' + esc(r.m) + '">인수</small>' : "") + esc(r.p) + (r.x ? '<i title="회계기준이 바뀐 때라 앞뒤 분기와 기준이 다를 수 있음">*</i>' : "") + (r.e ? "<small>" + esc(String(r.e).slice(0, 7).replace("-", ".")) + "</small>" : "") + "</th>";
    }) + "</tr>";
    var body = R.map(function (q) {
      return '<tr class="' + q[1] + '"><th>' + q[0] + "</th>" + each(function (r, i) {
        var v = q[2](r), t = v[1] === "neg" ? " neg" : /y/.test(q[1]) && v[1] ? (v[1] > 0 ? " up" : " dn") : "";
        var w = /y/.test(q[1]) && v[1] && v[1] !== "neg" ? /흑전|적전/.test(v[0]) ? 3 : /적지/.test(v[0]) ? "j" : ok(v[2]) ? lv(Math.round(v[2] * 10) / 10) : 0 : 0;
        return '<td class="n' + cls(r, i) + t + (w ? " w" + w : "") + '"' + (ok(v[2]) ? ' data-v="' + (+(+v[2]).toFixed(2)) + '"' : "") + ">" + (w ? "<b>" + v[0] + "</b>" : v[0]) + "</td>";
      }) + "</tr>";
    }).join("");
    return '<table class="cf-t"><thead>' + head + "</thead><tbody>" + body + "</tbody></table>";
  }
  /* 재무제표 확대(2026-12-23 사용자) — 그래프와 같은 확대 창. 글씨는 창 높이에 맞춰 키우고, 폭에 다 들어가면 폭에도 맞춘다 */
  function fit(f) {
    var t = f.querySelector(".cf-t"), w = f.parentNode, small = innerWidth <= 760; if (!t) return;
    var set = function (z) { t.style.fontSize = z + "px"; }, base = 20; set(base); t.style.minWidth = "0";
    var st = getComputedStyle(w), W = w.clientWidth - parseFloat(st.paddingLeft) - parseFloat(st.paddingRight), H = innerHeight - (small ? 0 : 40) - box(w) - (f.offsetHeight - t.offsetHeight) - parseFloat(st.paddingTop) - parseFloat(st.paddingBottom) - 24;
    var h = Math.min(small ? 18 : 26, base * H / t.offsetHeight), v = base * W / t.offsetWidth;
    set(Math.floor(Math.max(small ? 15 : 16, v >= (small ? 14 : 15) ? Math.min(h, v) : Math.min(h, small ? 17 : 22)) * 2) / 2);
    t.style.minWidth = ""; w.scrollTop = 0; w.scrollLeft = w.scrollWidth;
  }
  function box(w) { return w.previousElementSibling ? w.previousElementSibling.offsetHeight : 0; }
  function big(rows, opt, note) {
    var n = rows.filter(function (r) { return !r.plan; }).length, R = [[4, "1년"], [12, "3년"], [20, "5년"]].filter(function (x) { return x[0] < n; }).map(function (x) { return [x[1], x[0]]; });
    R.push([n >= 38 ? "10년" : "전체 " + +(n / 4).toFixed(1) + "년", n]);
    ZOOM.open([{ t: (opt.n ? opt.n + " · " : "") + "분기 재무제표", sub: opt.unit || "", cls: "tbl fs", rng: R, after: fit, html: function (k) { return fsHtml(rows, opt, k) + '<p class="cf-n">' + note + "</p>"; } }], 0);
  }
  function fs(el, opt) {
    if (!el) return;
    var base = (opt.rows || []).filter(function (r) { return ok(r.s) || ok(r.o); });
    function draw(rows, src) {
      var note = "";
      if (!rows.length) { el.innerHTML = '<div class="cf-h"><h3>분기 재무제표</h3></div><p class="cf-n">' + esc(opt.none || "분기 실적 자료가 아직 없습니다.") + "</p>"; return; }
      var n = rows.filter(function (r) { return !r.plan; }).length, mg = rows.filter(function (r) { return r.m; }).map(function (r) { return r.m; }).filter(function (v, i, a) { return a.indexOf(v) === i; });
      el.innerHTML = '<div class="cf-h"><h3>분기 재무제표 <small>' + (n >= 38 ? "10년 · " : "") + n + "분기 · " + esc(opt.unit || "") + ' · 오른쪽이 최근</small></h3><span class="cf-b">' +
        (opt.xl ? '<a class="cf-btn line" href="' + esc(opt.xl) + '" download>엑셀 받기</a>' : "") + (window.ZOOM ? '<button type="button" class="cf-btn line" data-cf-big title="크게 보고 이미지로 복사">확대</button>' : "") + '<button type="button" class="cf-btn" data-cf-copy>표 복사</button></span></div>' +
        '<div class="cf-w" tabindex="0" aria-label="분기 재무제표">' + fsHtml(rows, opt) + "</div>" +
        '<p class="cf-n">' + (note = (opt.note || "") + (src ? " 출처: " + esc(src) + "." : "") + (opt.ob ? " 영업이익을 따로 내지 않아 세전이익으로 적음." : "") + (rows.some(function (r) { return r.x; }) ? " * 회계기준이 바뀐 때라 앞뒤와 기준이 다를 수 있음." : "") + (mg.length ? " 인수: " + esc(mg.join(" · ")) + " — 그 분기부터 인수한 회사가 실적에 더해짐." : "")) + "</p>";
      var bb = el.querySelector("[data-cf-big]"); if (bb) bb.addEventListener("click", function (e) { e.preventDefault(); e.stopPropagation(); big(rows, opt, note); });
      var w = el.querySelector(".cf-w"); w.scrollLeft = w.scrollWidth;
      if (window.KD && KD.perf && opt.graph !== false) {
        var by = {}; rows.forEach(function (r) { if (r.plan) return; var o = ord(r.p), e = mon(r); if (o != null) by[o] = r; if (e != null) by["e" + e] = r; });
        var g = document.createElement("div"); g.className = "cf-g"; el.appendChild(g);
        KD.perf(g, opt.c, rows.map(function (r) { return Object.assign({}, r, { ys: yoy(by, r, "s", r.sy)[2], yo: yoy(by, r, "o", r.oy)[2] }); }), { m: opt.m, unit: opt.unit, ob: opt.ob, src: src || opt.src, name: opt.n });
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
      if (el.isConnected) draw(merge(base, (d.q || []).slice(-40)), d.src);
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
    Promise.all([lib(), daily(opt.m, opt.c)]).then(function (r) {
      if (!el.isConnected) return;
      var cd = r[1] && r[1].length > 5 ? r[1].slice(-500) : null;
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
        var r = rows[i], pv = i ? rows[i - 1][4] : r[4], g = (r[4] / pv - 1) * 100, f = function (x) { return num(x, dp); };
        lg.innerHTML = "<span>" + r[0] + "</span>" + (candle ? "<span>시 <b>" + f(r[1]) + "</b></span><span>고 <b>" + f(r[2]) + "</b></span><span>저 <b>" + f(r[3]) + "</b></span>" : "") + "<span>종 <b>" + f(r[4]) + '</b> <b class="' + (g >= 0 ? "up" : "dn") + '">' + pct(g, 1) + "</b></span>" + (r[5] ? "<span>거래량 <b>" + num(r[5]) + "</b></span>" : "") + "<span>" + MA + "</span>";
      }
      legend(rows.length - 1);
      ch.subscribeCrosshairMove(function (p) { legend(p.point && p.logical != null ? Math.max(0, Math.min(rows.length - 1, Math.round(p.logical))) : rows.length - 1); });
      function range(n) { ch.timeScale().setVisibleLogicalRange({ from: Math.max(-0.5, rows.length - n), to: rows.length + 2 }); }
      range(500);
      el.querySelectorAll(".cf-seg button").forEach(function (b) { b.onclick = function () { range(+b.dataset.n); el.querySelectorAll(".cf-seg button").forEach(function (x) { x.setAttribute("aria-pressed", x === b); }); }; });
    }
  }
  window.COFIN = { lv: lv, q10: q10, fs: fs, px: px, btn: btn, copyTable: copyTable, daily: daily };
})();
