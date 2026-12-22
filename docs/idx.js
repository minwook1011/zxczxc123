/* idx.js — 200억 트레이딩 안의 「지수」 탭(#trd/idx — 처음엔 상단 메뉴였으나 사용자가 트레이딩 안으로 옮기라고 함) + 트레이딩 첫 화면의 대표 지수(2026-12-13 사용자).
   한국·미국·일본 대표 지수, 섹터·ETF, 금리, 원자재, 코인, 변동성을 한 줄에 하나씩 넓게.
   읽는 법은 ta.js: ① 방향 ② 고점·저점 ③ 매물대·추세선(지지/돌파 라인) ④ 지금(돌파·막힘) ⑤ 여러 지수 합의.
   데이터: data/kr/trade/idx.json (tools/build_idx.py — 평일 08:00·13:00·16:00). */
(function () {
  "use strict";
  var X = null, AN = {}, REG = {}, host = null, PRE = "", P = null, V = { n: {}, g: "" };
  var esc = TA.esc, fmt = TA.fmt, pct = TA.pct, cls = TA.cls;
  function getJSON(p) { return fetch(p + "?t=" + Date.now(), { cache: "no-cache" }).then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); }); }
  function load() {
    if (!P) P = getJSON("data/kr/trade/idx.json").then(function (d) {
      X = d; Object.keys(d.items).forEach(function (k) { var it = d.items[k]; AN[k] = TA.analyze(it.rows, { dec: it.d }); });
      return d;
    }).catch(function (e) { P = null; throw e; });
    return P;
  }
  function px(k, v) { var it = (REG[k] && REG[k].it) || X.items[k], s = fmt(v, it.d); return it.u === "$" ? "$" + s : s + (it.u === "%" ? "%" : it.u ? '<small class="x-u">' + it.u + "</small>" : ""); }
  function Pc(v, d) { return '<span class="' + cls(v) + '">' + pct(v, d) + "</span>"; }
  var ARW = { "2": "⬈", "1": "↗", "0": "→", "-1": "↘", "-2": "⬊" };
  function dirB(A) { var t = A.dir > 0 ? "up" : A.dir < 0 ? "dn" : "neu"; return '<span class="x-dir ' + t + '"><i>' + ARW[A.dir] + "</i>" + A.dirT + "</span>"; }
  var SKS = { up: ["고점·저점 ↑", "up"], down: ["고점·저점 ↓", "dn"], tri: ["수렴", "neu"], wide: ["변동 확대", "neu"], na: ["구조 —", "neu"] };
  function skB(A) { var s = SKS[A.sk]; return '<span class="x-sk ' + s[1] + '">' + s[0] + "</span>"; }
  function sigB(A) { return '<span class="x-sig ' + A.sig.tone + '">' + esc(A.sig.t) + "</span>"; }

  /* 흐르는 시세 띠 */
  function ticker(keys) {
    var one = (keys || Object.keys(X.items)).map(function (k) { var A = AN[k]; if (!A) return ""; return '<a href="#trd/idx/' + k + '"><b>' + esc(X.items[k].n) + "</b><span>" + px(k, A.c) + "</span>" + Pc(A.d1, 2) + "</a>"; }).join("");
    return '<div class="x-tick" aria-label="지수 시세"><div class="x-tick-in">' + one + "</div></div>";   // 2026-12-13 사용자: 옆으로 흘러가는 것 멈춤 → 고정 띠(넘치면 손으로 넘김)
  }
  /* 어떻게 읽나 — 사용자가 준 순서 그대로 */
  function guide() {
    var st = [["방향", "위로 가는지 아래로 가는지. 20·50·200일선 위아래와 기울기."], ["고점·저점", "저점과 고점이 높아지는지 낮아지는지. 둘 다 높아지면 상승 구조."], ["매물대 · 추세선", "거래가 많았던 가격대와 고점끼리·저점끼리 이은 선 = 지지/돌파 라인."], ["뚫었나, 막혔나", "라인을 뚫으면 추세 강화, 못 뚫고 밀리면 반전 신호일 수 있음."], ["여러 지수 같이", "지수 하나보다 여러 개가 같은 쪽을 가리킬 때 신뢰도가 높음."]];
    return '<ol class="x-guide" data-io>' + st.map(function (s, i) { return "<li><i>" + (i + 1) + "</i><b>" + s[0] + "</b><span>" + s[1] + "</span></li>"; }).join("") + "</ol>";
  }
  /* ⑤ 여러 지수 합의 */
  function consensus(keys, title) {
    keys = (keys || Object.keys(X.items).filter(function (k) { return X.items[k].eq; })).filter(function (k) { return AN[k]; });
    var n = keys.length, up = 0, dn = 0, su = 0, sd = 0, a2 = 0;
    keys.forEach(function (k) { var A = AN[k]; if (A.dir > 0) up++; else if (A.dir < 0) dn++; if (A.sk === "up") su++; else if (A.sk === "down") sd++; if (A.e200d > 0) a2++; });
    var tone = dn / n >= 0.7 ? "dn" : up / n >= 0.7 ? "up" : "neu";
    var msg = tone === "dn" ? n + "개 가운데 " + dn + "개가 아래 방향 — 같은 쪽을 가리켜 하락 신뢰도가 높습니다." : tone === "up" ? n + "개 가운데 " + up + "개가 위 방향 — 같은 쪽을 가리켜 상승 신뢰도가 높습니다." : "위 " + up + " · 아래 " + dn + " · 횡보 " + (n - up - dn) + " — 방향이 엇갈려 신뢰도가 낮습니다. 지수 하나만 보고 판단하지 마세요.";
    var bar = function (lab, a, b, la, lb) { return '<div class="x-cb"><em>' + lab + '</em><div class="x-cbb"><i class="u" data-st="flex:' + a + '"></i><i class="m" data-st="flex:' + (n - a - b) + '"></i><i class="d" data-st="flex:' + b + '"></i></div><span><b class="up">' + la + " " + a + '</b><b class="dn">' + lb + " " + b + "</b></span></div>"; };
    return '<section class="x-card x-cons ' + tone + '" data-io><div class="x-cons-l"><div class="x-eyebrow">' + esc(title || "여러 지수 합의") + '</div><p class="x-cons-m">' + msg + "</p>" +
      '<div class="x-cons-d">' + keys.map(function (k) { var A = AN[k], t = A.dir > 0 ? "up" : A.dir < 0 ? "dn" : "neu"; return '<a class="' + t + '" href="#trd/idx/' + k + '" title="' + esc(X.items[k].n + " · " + A.dirT + " · " + A.skT) + '"><i>' + ARW[A.dir] + "</i>" + esc(X.items[k].n) + "</a>"; }).join("") + "</div></div>" +
      '<div class="x-cons-r">' + bar("방향", up, dn, "위", "아래") + bar("고점·저점", su, sd, "높아짐", "낮아짐") + bar("200일선", a2, n - a2, "위", "아래") + "</div></section>";
  }
  /* 코스피·코스닥은 장중이면 trd.js liveApply 가 실시간 값으로 바꾼다(관심종목과 같은 값) */
  function lk(k, a) { var n = (X.items[k] || {}).n, id = n === "코스피" ? "KOSPI" : n === "코스닥" ? "KOSDAQ" : ""; return id ? " data-" + a + '="' + id + '"' : ""; }
  function nm(it) { return it.n === "TOPIX" && it.u === "엔" || it.n === "TOPIX" && /1306|ETF/.test(it.sub || "") ? "TOPIX ETF(1306)" : it.n; }
  /* 대표 지수 작은 카드 */
  function md(A) { var d = A.D && A.D[A.D.length - 1]; if (!d) return "종가"; d = new Date(d * 864e5); return (d.getUTCMonth() + 1) + "/" + d.getUTCDate() + " 종가"; }   // 장중 시세와 헷갈리지 않게 기준일을 적는다
  function tile(k) {
    var it = X.items[k], A = AN[k]; if (!A) return "";
    return '<a class="x-tile ' + cls(A.d1) + '" href="#trd/idx/' + k + '" data-io><div class="x-tile-h"><b>' + esc(nm(it)) + "</b><small>" + esc(it.g) + '</small></div><div class="x-tile-p"><strong' + lk(k, "lic") + ">" + px(k, A.c) + '</strong><span class="x-chg ' + cls(A.d1) + '"' + lk(k, "li") + ">" + pct(A.d1, 2) + '</span></div><em class="x-asof"' + lk(k, "lid") + ">" + md(A) + "</em>" +
      TA.spark(A.C.slice(-60), "#D5DDE8") + '<div class="x-tile-f">' + dirB(A) + skB(A) + "</div></a>";
  }
  function tiles(keys) { return '<div class="x-tiles">' + (keys || X.main).map(tile).join("") + "</div>"; }
  /* 한 줄에 한 지수 — 왼쪽 읽기, 오른쪽 넓은 차트 */
  function chartOf(k) { var r = REG[k]; return TA.chart(r.A, { n: V.n[k] || 180, dec: r.it.d }); }
  function row(k, it0, A0) {
    var it = it0 || X.items[k], A = A0 || AN[k]; if (!A) return ""; REG[k] = { it: it, A: A };
    var a = function (v, ref) { return v == null || ref == null ? "" : v > ref ? "위" : "아래"; };
    var lv = function (lab, z, far) { return "<li><em>" + lab + "</em>" + (z ? "<b>" + px(k, z.lo) + " ~ " + px(k, z.hi) + "</b><span>" + pct(((far ? z.lo : z.hi) / A.c - 1) * 100) + "</span>" : '<b class="na">없음</b><span>' + (far ? "1년 고점권" : "1년 저점권") + "</span>") + "</li>"; };
    var tlv = function (lab, l) { return l ? "<li><em>" + lab + "</em><b>" + px(k, l.now) + "</b><span>" + (l.s > 0 ? "오르는 선" : "내리는 선") + " · " + pct((l.now / A.c - 1) * 100) + "</span></li>" : ""; };
    var seg = [[65, "3개월"], [130, "6개월"], [180, "9개월"], [260, "1년"]].filter(function (x) { return x[0] <= A.n + 50; }).map(function (x) { return '<button data-ixn="' + x[0] + '" data-k="' + k + '"' + ((V.n[k] || 180) === x[0] ? ' class="on"' : "") + ">" + x[1] + "</button>"; }).join("");
    return '<section class="x-card x-row" id="ix-' + k + '" data-io><div class="x-row-s">' +
      '<div class="x-row-n"><b>' + esc(nm(it)) + "</b><small>" + esc(it.sub) + '</small></div><div class="x-row-p"><strong>' + px(k, A.c) + '</strong><em class="x-asof">' + md(A) + "</em>" + '<span class="x-chg ' + cls(A.d1) + '">' + pct(A.d1, 2) + "</span></div>" +
      '<div class="x-row-r"><span>1주 ' + Pc(A.w1) + "</span><span>1개월 " + Pc(A.m1) + "</span><span>3개월 " + Pc(A.m3) + "</span></div>" +
      '<dl class="x-read"><div><dt><i>1</i>방향</dt><dd>' + dirB(A) + "<p>20일선 " + a(A.c, A.e20[A.n - 1]) + " · 50일선 " + a(A.c, A.e50[A.n - 1]) + (A.e200d != null ? " · 200일선 대비 " + Pc(A.e200d) : "") + "</p></dd></div>" +
      "<div><dt><i>2</i>고점·저점</dt><dd>" + skB(A) + "<p>" + A.skT + "</p></dd></div>" +
      '<div><dt><i>3</i>지지 · 돌파 라인</dt><dd><ul class="x-lv">' + lv("위 저항", A.res, 1) + (A.inz ? lv("현재 매물대", A.inz, 0) : "") + lv("아래 지지", A.sup, 0) + tlv("고점 추세선", A.tl.hi) + tlv("저점 추세선", A.tl.lo) + "</ul></dd></div>" +
      '<div class="x-now ' + A.sig.tone + '"><dt><i>4</i>지금</dt><dd><b>' + esc(A.sig.t) + "</b><p>" + esc(A.sig.d) + "</p></dd></div></dl></div>" +
      '<div class="x-row-c"><div class="x-row-ch">' + TA.LEG + '<div class="x-seg">' + seg + '</div></div><div class="x-row-cv">' + chartOf(k) + "</div></div></section>";
  }
  function bind(root) {
    root.querySelectorAll("[data-ixn]").forEach(function (b) {
      b.onclick = function () {
        var k = b.dataset.k; V.n[k] = +b.dataset.ixn;
        var r = b.closest(".x-row"); r.querySelectorAll("[data-ixn]").forEach(function (x) { x.classList.toggle("on", x === b); });
        var cv = r.querySelector(".x-row-cv"); cv.innerHTML = chartOf(k); TA.mount(cv); cv.querySelector(".ta-lz").classList.add("io-in");
      };
    });
  }
  /* 전체 표 */
  function matrix(keys) {
    return '<section class="x-card" data-io><div class="x-ch"><h2>한눈에 <small>줄을 누르면 그 지수 차트로</small></h2></div><div class="x-tw"><table class="x-tb"><thead><tr><th>지수</th><th class="r">현재</th><th class="r">오늘</th><th class="r">1주</th><th class="r">1개월</th><th class="r">3개월</th><th>방향</th><th>고점·저점</th><th class="r">200일선 대비</th><th>지금</th><th>60일</th></tr></thead><tbody>' +
      keys.map(function (k) { var it = X.items[k], A = AN[k]; if (!A) return ""; return '<tr data-go="' + k + '"><td class="l"><b>' + esc(nm(it)) + "</b><small>" + esc(it.g) + '</small></td><td class="r"><b>' + px(k, A.c) + '</b></td><td class="r">' + Pc(A.d1, 2) + '</td><td class="r">' + Pc(A.w1) + '</td><td class="r">' + Pc(A.m1) + '</td><td class="r">' + Pc(A.m3) + '</td><td class="l">' + dirB(A) + '</td><td class="l">' + skB(A) + '</td><td class="r">' + Pc(A.e200d) + '</td><td class="l">' + sigB(A) + '</td><td class="sp">' + TA.spark(A.C.slice(-60)) + "</td></tr>"; }).join("") + "</tbody></table></div></section>";
  }
  function go(k) { var e = document.getElementById("ix-" + k); if (e) { var y = e.getBoundingClientRect().top + window.scrollY - 70; window.scrollTo({ top: y, behavior: "smooth" }); e.classList.add("flash"); setTimeout(function () { e.classList.remove("flash"); }, 1400); } }
  function render(target) {
    var gs = X.groups.filter(function (g) { return !V.g || g[0] === V.g; }), all = []; gs.forEach(function (g) { all = all.concat(g[1]); });
    var chips = '<nav class="x-chips" id="ixg"><button data-g=""' + (!V.g ? ' class="on"' : "") + ">전체<span>" + Object.keys(X.items).length + "</span></button>" + X.groups.map(function (g) { return '<button data-g="' + esc(g[0]) + '"' + (V.g === g[0] ? ' class="on"' : "") + ">" + esc(g[0]) + "<span>" + g[1].length + "</span></button>"; }).join("") + "</nav>";
    host.innerHTML = PRE + '<header class="x-hero" data-io><div><div class="x-eyebrow">Index Board · Korea · US · Japan</div><h1>지수</h1><p>한국·미국·일본 대표 지수와 섹터·금리·원자재·코인·변동성 ' + Object.keys(X.items).length + '개 <span class="x-live"><i></i>갱신 ' + esc(X.updated) + ' KST</span></p></div></header>' +
      guide() + consensus(null, "⑤ 여러 지수 합의 — 한국·미국·일본 주식 지수") + chips + matrix(all) +
      gs.map(function (g) { return '<div class="x-sh"><h2>' + esc(g[0]) + "</h2><span>" + g[1].length + "개</span></div>" + g[1].map(function (k) { return row(k); }).join(""); }).join("") +
      '<p class="x-foot">방향 = 종가와 20·50·200일 지수이동평균의 위아래. 고점·저점 = 하루 변동 폭의 약 3배 이상 되돌리면 고점·저점으로 확정(지그재그), 직전 고점·저점과 비교. 매물대 = 최근 1년 가격대별 거래량이 몰린 구간(거래량이 없는 지수·금리는 머문 날 수). 추세선 = 확정된 마지막 두 고점 / 두 저점을 이은 선. 「지금」 = 최근 10거래일에 그 라인을 뚫었는지·닿고 밀렸는지. 자동 계산이라 참고용입니다.<br>자료: ' + esc(X.src) + " · 금리는 야후 금리 지수(20년물은 자료가 없어 뺌) · TOPIX 는 지수 대신 ETF(1306).</p>";
    TA.mount(host); bind(host); TA.count(host);
    host.querySelectorAll("#ixg button").forEach(function (b) { b.onclick = function () { V.g = b.dataset.g; var y = window.scrollY; render(); window.scrollTo(0, y); }; });
    host.querySelectorAll("[data-go]").forEach(function (tr) { tr.onclick = function () { go(tr.dataset.go); }; });
    if (target && X.items[target]) setTimeout(function () { go(target); }, 60); else if (target !== false) window.scrollTo(0, 0);
  }
  /* 트레이딩 화면 안에 그림. fin(def) = 다 그린 뒤 스크롤 처리(뒤로가기면 보던 자리, 아니면 def) */
  function show(el, target, fin, pre) {
    host = el; PRE = pre || ""; fin = fin || function (d) { d(); };
    var after = function () { fin(function () { if (target && X.items[target]) setTimeout(function () { go(target); }, 60); else window.scrollTo(0, 0); }); };
    var fix = function () { if (target && X.items[target] && V.g && X.items[target].g !== V.g) { V.g = ""; return true; } return false; };
    if (X && host.querySelector("#ixg")) { if (fix()) render(false); return after(); }
    if (!X) host.innerHTML = PRE + '<div class="loading">불러오는 중…</div>';
    load().then(function () { if (!/^#trd\/idx/.test(location.hash)) return; fix(); render(false); after(); }).catch(function (e) { host.innerHTML = PRE + '<div class="x-empty">지수 자료를 못 불러왔습니다(' + esc(e.message) + ")</div>"; });
  }
  window.IDX = { show: show, load: load, tiles: tiles, row: row, ticker: ticker, consensus: consensus, guide: guide, bind: bind, an: function (k) { return AN[k]; }, data: function () { return X; }, dirB: dirB, skB: skB, sigB: sigB };
})();
