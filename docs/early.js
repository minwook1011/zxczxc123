/* early.js — 트레이딩 「초기 상승」 탭(#trd/early[/YYYYMMDD]) (2026-12-21 사용자)
   거래대금이 슬금슬금 늘고 주가가 완만하게 오르며 뉴스가 붙기 시작한 종목을 날짜별로.
   데이터 data/kr/trade/early/index.json(tools/build_early.py). 고르는 기준은 사이트에 안 올림 — 순서가 곧 순위. */
(function () {
  "use strict";
  var D = null, V = {};
  var esc = function (s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); };
  var cls = function (v) { return v == null ? "" : v > 0 ? "up" : v < 0 ? "dn" : ""; };
  var P = function (v, d) { return v == null ? '<span class="ea-na">—</span>' : '<span class="' + cls(v) + '">' + (v > 0 ? "+" : "") + (+v).toFixed(d == null ? 1 : d) + "%</span>"; };
  var X = function (v) { return v == null ? '<span class="ea-na">—</span>' : (+v).toFixed(1) + "배"; };
  var WD = ["일", "월", "화", "수", "목", "금", "토"];
  function dd(s) { return new Date(+s.slice(0, 4), +s.slice(4, 6) - 1, +s.slice(6, 8)); }
  function md(s) { var d = dd(s); return (d.getMonth() + 1) + "/" + d.getDate(); }
  function long(s) { var d = dd(s); return d.getFullYear() + "년 " + (d.getMonth() + 1) + "월 " + d.getDate() + "일 (" + WD[d.getDay()] + ")"; }
  function eok(v) { if (v == null) return "—"; return v >= 10000 ? (v / 10000).toFixed(v >= 100000 ? 0 : 1) + "조" : Math.round(v).toLocaleString("ko-KR") + "억"; }
  function st(root) { root.querySelectorAll("[data-st]").forEach(function (e) { e.style.cssText += ";" + e.getAttribute("data-st"); e.removeAttribute("data-st"); }); }
  function col(code) { var h = 0; for (var i = 0; i < code.length; i++) h = (h * 31 + code.charCodeAt(i)) >>> 0; return ["#ff6b6b", "#4dabf7", "#ffd43b", "#69db7c", "#b197fc", "#ffa94d", "#3bc9db", "#f783ac", "#a9e34b", "#e599f7", "#74c0fc", "#ffc078"][h % 12]; }
  var days = function () { return Object.keys(D.days).sort(); };

  function cal(sel) {
    var ks = days(), mo = V.mo || sel.slice(0, 6), y = +mo.slice(0, 4), m = +mo.slice(4, 6);
    var months = Array.from(new Set(ks.map(function (k) { return k.slice(0, 6); }))).sort(), mi = months.indexOf(mo);
    var first = new Date(y, m - 1, 1), last = new Date(y, m, 0), cells = [];
    var lead = (first.getDay() + 6) % 7; if (lead > 4) lead = 0;
    for (var i = 0; i < lead; i++) cells.push('<div class="nt-c off"></div>');
    for (var d = 1; d <= last.getDate(); d++) {
      var wd = new Date(y, m - 1, d).getDay(); if (wd === 0 || wd === 6) continue;
      var k = mo + (d < 10 ? "0" : "") + d, e = D.days[k];
      if (!e) { cells.push('<div class="nt-c empty"><b>' + d + "</b>" + (k > ks[ks.length - 1] || k < ks[0] ? "" : "<small>휴장 · 자료 없음</small>") + "</div>"); continue; }
      var chips = e.map(function (x, j) {
        return '<a class="nt-chip ea-chip' + (x.age === 1 ? " new" : "") + (V.hl === x.c ? " hl" : "") + '" data-c="' + esc(x.c) + '" href="#trd/early/' + k + '" data-st="--tc:' + col(x.c) + '" title="' + esc(md(k) + " " + (j + 1) + "위 " + x.n + " · " + x.age + "일째" + (x.s ? " · " + x.s : "")) + '"><i>' + (j + 1) + "</i>" + esc(x.n) + "</a>";
      }).join("");
      cells.push('<div class="nt-c ea-c' + (k === sel ? " on" : "") + '"><a class="nt-ch" href="#trd/early/' + k + '"><b>' + d + "</b>" + (e.length ? "<em>" + e.length + "곳</em>" : "") + "</a>" + (chips || '<small class="ea-none">없음</small>') + "</div>");
    }
    return '<section class="x-card nt-cal ea-cal" data-io><div class="x-ch"><h2>' + y + "년 " + m + "월 <small>칸마다 그날 초기 상승 종목 · 순서 = 순위 · NEW = 그날 처음 든 종목 · 종목을 누르면 그 종목이 든 날만 밝힘</small></h2>" +
      '<div class="x-seg"><button data-mo="' + (months[mi - 1] || "") + '"' + (mi > 0 ? "" : " disabled") + '>‹ 이전 달</button><button data-mo="' + (months[mi + 1] || "") + '"' + (mi >= 0 && mi < months.length - 1 ? "" : " disabled") + ">다음 달 ›</button></div></div>" +
      '<div class="nt-wd ea-wd">' + ["월", "화", "수", "목", "금"].map(function (w) { return "<span>" + w + "</span>"; }).join("") + '</div><div class="nt-grid ea-grid">' + cells.join("") + "</div></section>";
  }

  function table(k) {
    var e = D.days[k] || [], past = k !== D.asof, now = !past && window.KRLIVE && KRLIVE.open();
    if (!e.length) return '<section class="x-card" data-io><div class="x-eyebrow">' + long(k) + '</div><p class="x-empty">이날은 조건에 든 종목이 없습니다.</p></section>';
    var rows = e.map(function (x, j) {
      var th = (x.th || []).map(function (t) { return '<i class="ea-th">' + esc(t) + "</i>"; }).join("");
      return '<tr class="ea-r" data-c="' + esc(x.c) + '"><td class="num ea-rk">' + (j + 1) + '</td><td class="td-nm"><b>' + esc(x.n) + (x.age === 1 ? ' <em class="ea-new">NEW</em>' : "") + "</b><small>" + esc(x.c) + " · " + (x.m === "KQ" ? "코스닥" : "코스피") + (x.s ? " · " + esc(x.s) : "") + "</small>" + (th ? '<span class="ea-ths">' + th + "</span>" : "") + "</td>" +
        '<td class="num"><b>' + x.age + "일째</b><small>" + md(x.since) + "부터</small></td>" +
        '<td class="num">' + eok(x.mc) + "</td>" +
        '<td class="num">' + P(x.d1, 2) + "</td>" + (now ? '<td class="num ea-now" data-ea="' + esc(x.c) + '"><span class="ea-na">—</span></td>' : "") + "<td class=\"num\">" + P(x.r60) + "</td><td class=\"num\">" + P(x.fb) + "</td><td class=\"num\">" + P(x.off) + "</td>" +
        '<td class="num">' + eok(x.a20) + "</td><td class=\"num\">" + X(x.ax) + "</td><td class=\"num\">" + X(x.shx) + "</td>" +
        '<td class="num">' + (x.n20 == null ? '<span class="ea-na">—</span>' : x.n20 + "건") + (x.nr != null ? "<small>" + X(x.nr) + "</small>" : "") + "</td>" +
        (past ? '<td class="num">' + P(x.aft) + "</td>" : "") + "</tr>";
    }).join("");
    return '<section class="x-card ea-tbl" data-io><div class="x-ch"><h2>' + long(k) + " <small>" + e.length + "곳 · 누르면 기업 창</small></h2></div>" +
      '<div class="td-tw"><table class="td-tb ea-tb"><thead><tr><th class="num">순위</th><th>종목</th><th class="num">든 지</th><th class="num">시가총액</th><th class="num">그날</th>' + (now ? '<th class="num">지금<br><small>20분 지연</small></th>' : "") + '<th class="num">60일</th><th class="num">120일 저점 대비</th><th class="num">52주 고점 대비</th><th class="num">거래대금<br><small>20일 평균</small></th><th class="num">거래대금 증가<br><small>20일 ÷ 120일</small></th><th class="num">시장 비중<br><small>석 달 전 대비</small></th><th class="num">뉴스<br><small>20일 · 증가</small></th>' + (past ? '<th class="num">그날 뒤<br><small>지금까지</small></th>' : "") + "</tr></thead><tbody>" + rows + "</tbody></table></div>" +
      '<p class="td-foot">뉴스 = 네이버 종목 뉴스 최근 20거래일 건수, 아래 작은 숫자는 그 앞 두 달 대비 배수(네이버가 종목마다 한두 달 치만 줘서 기록이 쌓이기 전 날짜는 —). 시장 비중 = 이 종목 20일 평균 거래대금이 시장 전체에서 차지하는 몫이 석 달 전의 몇 배인지.</p></section>';
  }

  /* 장중 시세(2026-12-22 사용자: 20분 지연) — 마지막 날 표에 「지금」 칸. live.js */
  function liveFill(host) {
    if (!window.KRLIVE || !D) return;
    host.querySelectorAll("[data-lvb]").forEach(function (b) { b.innerHTML = KRLIVE.badge(); });
    var by = {}; (D.days[D.asof] || []).forEach(function (x) { by[x.c] = x; });
    host.querySelectorAll("[data-ea]").forEach(function (td) {
      var x = by[td.dataset.ea], q = x && KRLIVE.q(x.c, { c: x.px, pct: x.d1, d: D.asof });
      if (q) td.innerHTML = P(q.pct, 2) + "<small>" + Math.round(q.c).toLocaleString("ko-KR") + "</small>";
    });
  }
  function liveRun(host) { if (!window.KRLIVE || !D) return; KRLIVE.load((D.days[D.asof] || []).map(function (x) { return x.c; })).then(function () { liveFill(host); }, function () { liveFill(host); }); }

  function streakBox() {
    var ks = days(), last = ks[ks.length - 1], today = D.days[last] || [];
    var nw = today.filter(function (x) { return x.age === 1; }).length;
    return '<div class="nt-stk2"><span><em>오늘</em><b>' + today.length + "곳</b></span><span><em>오늘 새로 든 종목</em><b>" + nw + "곳</b></span><span><em>기록</em><b>" + md(ks[0]) + " ~ " + md(last) + "</b></span></div>";
  }

  function show(host, fin, tabs, date) {
    fin = fin || function (f) { f(); };
    var run = function () {
      var ks = days(), k = date && D.days[date] ? date : ks[ks.length - 1];
      if (date || !V.mo) V.mo = k.slice(0, 6);
      var draw = function () {
        host.innerHTML = (tabs || "") + '<header class="x-hero" data-io><div><div class="x-eyebrow">KRX · Early Movers</div><h1>초기 상승</h1><p>거래대금이 계단처럼 늘고, 주가가 급등 없이 완만하게 오르고, 뉴스가 붙기 시작한 종목. 잡주(작은 시가총액·적은 거래대금·저가주)는 뺐습니다. 기준일 ' + esc(D.asof.slice(0, 4) + "." + D.asof.slice(4, 6) + "." + D.asof.slice(6)) + ' <span class="x-live"><i></i>갱신 ' + esc(D.updated) + ' KST</span> <span data-lvb>' + (window.KRLIVE ? KRLIVE.badge() : "") + "</span></p>" + streakBox() + "</div></header>" +
          cal(k) + '<div id="ea-tbl">' + table(k) + "</div>";
        st(host); if (window.TA) TA.mount(host);
        host.querySelectorAll("[data-mo]").forEach(function (b) { b.onclick = function () { if (!b.dataset.mo) return; V.mo = b.dataset.mo; var y = window.scrollY; draw(); window.scrollTo(0, y); }; });
        host.querySelectorAll(".ea-chip").forEach(function (a) { a.addEventListener("click", function (ev) { if (ev.metaKey || ev.ctrlKey) return; ev.preventDefault(); V.hl = V.hl === a.dataset.c ? null : a.dataset.c; hl(); }); });
        host.querySelectorAll(".ea-r").forEach(function (r) { r.onclick = function () { if (window.KROpen) KROpen(r.dataset.c); }; });
        hl();
        liveFill(host); liveRun(host); if (window.KRLIVE) KRLIVE.every(function () { liveRun(host); });
      };
      var hl = function () {
        host.querySelectorAll(".ea-chip").forEach(function (a) { a.classList.toggle("hl", !!V.hl && a.dataset.c === V.hl); });
        host.querySelectorAll(".ea-cal").forEach(function (c) { c.classList.toggle("ea-hlon", !!V.hl); });
      };
      draw();
      fin(function () { if (date) { var a = document.getElementById("ea-tbl"); if (a) window.scrollTo(0, a.getBoundingClientRect().top + window.scrollY - 70); } else window.scrollTo(0, 0); });
    };
    if (D) return run();
    host.innerHTML = (tabs || "") + '<div class="loading">불러오는 중…</div>';
    fetch("data/kr/trade/early/index.json?t=" + Date.now(), { cache: "no-cache" }).then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
      .then(function (d) { D = d; run(); })
      .catch(function (e) { host.innerHTML = (tabs || "") + '<div class="td-empty">초기 상승 자료를 못 불러왔습니다(' + esc(e.message) + ")</div>"; });
  }
  window.EARLY = { show: show };
})();
