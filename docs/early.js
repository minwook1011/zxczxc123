/* early.js — 트레이딩 「초기 상승」 탭(#trd/early[/YYYYMMDD]) — 테마 단위(2026-12-22 사용자)
   테마 거래대금이 오랜만에 처음 터진 날을 달력에, 누르면 그 테마 종목들이 같이 올라오는지 표로.
   등급 s 강 · u 승격 · m 중 · w 관찰. 데이터 data/kr/trade/early/index.json(tools/build_early.py). 고르는 기준 숫자는 사이트에 안 올림. */
(function () {
  "use strict";
  var D = null, V = {};
  var esc = function (s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); };
  var cls = function (v) { return v == null ? "" : v > 0 ? "up" : v < 0 ? "dn" : ""; };
  var P = function (v, d) { return v == null ? '<span class="ea-na">—</span>' : '<span class="' + cls(v) + '">' + (v > 0 ? "+" : v < 0 ? "−" : "") + Math.abs(+v).toFixed(d == null ? 1 : d) + "%</span>"; };
  var X = function (v) { return v == null ? '<span class="ea-na">—</span>' : (+v).toFixed(1) + "배"; };
  var WD = ["일", "월", "화", "수", "목", "금", "토"];
  function dd(s) { return new Date(+s.slice(0, 4), +s.slice(4, 6) - 1, +s.slice(6, 8)); }
  function md(s) { var d = dd(s); return (d.getMonth() + 1) + "/" + d.getDate(); }
  function long(s) { var d = dd(s); return d.getFullYear() + "년 " + (d.getMonth() + 1) + "월 " + d.getDate() + "일 (" + WD[d.getDay()] + ")"; }
  function eok(v) { if (v == null) return "—"; return v >= 10000 ? (v / 10000).toFixed(v >= 100000 ? 0 : 1) + "조" : Math.round(v).toLocaleString("ko-KR") + "억"; }
  function st(root) { root.querySelectorAll("[data-st]").forEach(function (e) { e.style.cssText += ";" + e.getAttribute("data-st"); e.removeAttribute("data-st"); }); }
  var days = function () { return Object.keys(D.days).sort(); };

  var GR = { s: ["강", "슬금슬금 오르던 테마에 거래대금이 처음 터짐"], u: ["승격", "얼마 전 잡힌 테마가 더 오른 뒤 다시 터짐"], m: ["중", "조금 오르던 테마에서 터짐"], w: ["관찰", "바닥권에서 처음 터짐 — 새로 눈에 띈 테마"] };
  function gp(g) { return '<em class="ea-g ea-g-' + g + '">' + GR[g][0] + "</em>"; }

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
      var chips = e.map(function (x) {
        return '<a class="nt-chip ea-chip ea-b-' + x.g + (V.hl === x.id ? " hl" : "") + '" data-id="' + esc(x.id) + '" data-k="' + k + '" href="#trd/early/' + k + '" title="' + esc(md(k) + " " + x.n + " · " + GR[x.g][0] + " · 같이 터진 " + x.nb + "종목" + (x["with"].length ? " · 같이 잡힌 테마 " + x["with"].join(", ") : "")) + '">' + gp(x.g) + esc(x.n) + "</a>";
      }).join("");
      cells.push('<div class="nt-c ea-c' + (k === sel ? " on" : "") + '"><a class="nt-ch" href="#trd/early/' + k + '"><b>' + d + "</b>" + (e.length ? "<em>" + e.length + "개</em>" : "") + "</a>" + (chips || '<small class="ea-none">없음</small>') + "</div>");
    }
    return '<section class="x-card nt-cal ea-cal" data-io><div class="x-ch"><h2>' + y + "년 " + m + "월 <small>칸마다 그날 거래대금이 처음 터진 테마 · 테마를 누르면 아래에 종목이 열림</small></h2>" +
      '<div class="x-seg"><button data-mo="' + (months[mi - 1] || "") + '"' + (mi > 0 ? "" : " disabled") + '>‹ 이전 달</button><button data-mo="' + (months[mi + 1] || "") + '"' + (mi >= 0 && mi < months.length - 1 ? "" : " disabled") + ">다음 달 ›</button></div></div>" +
      '<div class="ea-lg">' + ["s", "u", "m", "w"].map(function (g) { return "<span>" + gp(g) + GR[g][1] + "</span>"; }).join("") + "</div>" +
      '<div class="nt-wd ea-wd">' + ["월", "화", "수", "목", "금"].map(function (w) { return "<span>" + w + "</span>"; }).join("") + '</div><div class="nt-grid ea-grid">' + cells.join("") + "</div></section>";
  }

  function theme(x, k, open) {
    var past = k !== D.asof, now = !past && window.KRLIVE && KRLIVE.open(), hot = x.mem.filter(function (r) { return r.b || r.ld; }), rest = x.mem.filter(function (r) { return !r.b && !r.ld; });
    var row = function (r) {
      return '<tr class="ea-r' + (r.b ? " hot" : "") + '" data-c="' + esc(r.c) + '"><td class="td-nm"><b>' + esc(r.n) + (r.ld ? ' <em class="ea-new">대장 ' + r.ld + "</em>" : "") + (r.b ? ' <em class="ea-pop">터짐</em>' : "") + "</b><small>" + esc(r.c) + " · " + (r.m === "KQ" ? "코스닥" : "코스피") + (r.s ? " · " + esc(r.s) : "") + "</small></td>" +
        '<td class="num">' + P(r.d1, 2) + "</td>" + (now ? '<td class="num ea-now" data-ea="' + esc(r.c) + '"><span class="ea-na">—</span></td>' : "") +
        '<td class="num">' + eok(r.amt) + '</td><td class="num">' + (r.x != null && r.x >= 2 ? "<b>" + X(r.x) + "</b>" : X(r.x)) + '</td><td class="num">' + P(r.r60) + '</td><td class="num">' + P(r.off) + '</td><td class="num">' + eok(r.mc) + "</td>" +
        '<td class="num">' + (r.n20 == null ? '<span class="ea-na">—</span>' : r.n20 + "건") + (r.nr != null ? "<small>" + X(r.nr) + "</small>" : "") + "</td>" + (past ? '<td class="num">' + P(r.aft) + "</td>" : "") + "</tr>";
    };
    var kv = function (a, b) { return "<span><em>" + a + "</em><b>" + b + "</b></span>"; };
    return '<details class="x-card ea-t ea-b-' + x.g + '" id="ea-t-' + esc(x.id) + '" data-id="' + esc(x.id) + '"' + (open ? " open" : "") + '><summary><div class="ea-th1">' + gp(x.g) + "<h3>" + esc(x.n) + "</h3>" + (x["with"].length ? '<small>같이 잡힌 테마 · ' + x["with"].map(esc).join(", ") + "</small>" : "") + "</div>" +
      '<div class="ea-kv">' + kv("같이 터진 종목", x.nb + " <i>/ " + x.nm + "</i>") + kv("테마 거래대금", eok(x.amt) + " <i>평소의 " + X(x.tb) + "</i>") + kv("그날 테마 평균", P(x.d1, 2)) + (now ? kv("지금 테마 평균", '<span data-eat="' + esc(x.id) + '"><span class="ea-na">—</span></span>') : "") + kv("터지기 전 60일", P(x.r0)) +
      (past ? kv("그날 뒤 테마", P(x.aft)) + kv("그날 뒤 대장", P(x.laft)) : "") + "</div>" +
      (x.prev ? '<p class="ea-pv">앞서 <a href="#trd/early/' + x.prev.d + '">' + md(x.prev.d) + "</a>에도 " + gp(x.prev.g) + "로 잡혔던 테마</p>" : "") + "</summary>" +
      '<div class="td-tw"><table class="td-tb ea-tb"><thead><tr><th>종목</th><th class="num">그날</th>' + (now ? '<th class="num">지금<br><small>20분 지연</small></th>' : "") + '<th class="num">거래대금</th><th class="num">평소 대비<br><small>60일 평균의</small></th><th class="num">60일</th><th class="num">52주 고점 대비</th><th class="num">시가총액</th><th class="num">뉴스<br><small>20일 · 증가</small></th>' + (past ? '<th class="num">그날 뒤<br><small>지금까지</small></th>' : "") + "</tr></thead><tbody>" + hot.map(row).join("") + "</tbody>" +
      (rest.length ? '<tbody class="ea-rest" hidden>' + rest.map(row).join("") + "</tbody>" : "") + "</table></div>" + (rest.length ? '<button type="button" class="ea-more" data-n="' + rest.length + '">아직 안 터진 종목 ' + rest.length + "개 보기</button>" : "") + "</details>";
  }

  function table(k) {
    var e = D.days[k] || [];
    if (!e.length) return '<section class="x-card" data-io><div class="x-eyebrow">' + long(k) + '</div><p class="x-empty">이날은 거래대금이 처음 터진 테마가 없습니다.</p></section>';
    var op = V.open && e.some(function (x) { return x.id === V.open; }) ? V.open : e[0].id;
    return '<div class="ea-hd"><h2>' + long(k) + "</h2><small>테마 " + e.length + "개 · 제목을 누르면 접고 펴기 · 종목을 누르면 기업 창</small></div>" + e.map(function (x) { return theme(x, k, x.id === op); }).join("") +
      '<p class="td-foot">테마와 구성 종목 = 네이버 증권 테마. 대장 = 그날 거래대금이 가장 큰 두 종목(잡주 제외). 터짐 = 그날 거래대금이 평소보다 크게 늘며 오른 종목. 뉴스 = 네이버 종목 뉴스 최근 20거래일 건수와 그 앞 두 달 대비 배수(최근 신호의 대장·터진 종목만).</p>';
  }

  function recent() {   // 최근 강·승격 — 드물어서 따로 모음
    var r = []; days().reverse().forEach(function (k) { D.days[k].forEach(function (x) { if ((x.g === "s" || x.g === "u") && r.length < 6) r.push([k, x]); }); });
    if (!r.length) return "";
    return '<section class="x-card ea-rc" data-io><h2>최근 강 · 승격 테마</h2><div>' + r.map(function (a) { var x = a[1]; return '<a href="#trd/early/' + a[0] + '" data-id="' + esc(x.id) + '" data-k="' + a[0] + '" class="ea-go">' + gp(x.g) + "<b>" + esc(x.n) + "</b><small>" + md(a[0]) + (x.laft != null ? " · 그 뒤 대장 " + P(x.laft) : "") + "</small></a>"; }).join("") + "</div></section>";
  }

  /* 장중 시세(2026-12-22 사용자: 20분 지연) — 마지막 날 표에 「지금」 칸. live.js */
  function liveFill(host) {
    if (!window.KRLIVE || !D) return;
    host.querySelectorAll("[data-lvb]").forEach(function (b) { b.innerHTML = KRLIVE.badge(); });
    (D.days[D.asof] || []).forEach(function (x) {
      var box = document.getElementById("ea-t-" + x.id), sum = 0, n = 0; if (!box) return;
      x.mem.forEach(function (r) {
        var q = KRLIVE.q(r.c, { c: r.px, pct: r.d1, d: D.asof }); if (!q) return; sum += q.pct; n++;
        var td = box.querySelector('[data-ea="' + r.c + '"]'); if (td) td.innerHTML = P(q.pct, 2) + "<small>" + Math.round(q.c).toLocaleString("ko-KR") + "</small>";
      });
      var t = box.querySelector("[data-eat]"); if (t && n) t.innerHTML = P(sum / n, 2);
    });
  }
  function liveRun(host) {
    if (!window.KRLIVE || !D) return;
    var o = {}; (D.days[D.asof] || []).forEach(function (x) { x.mem.forEach(function (r) { o[r.c] = 1; }); });
    var f = function () { liveFill(host); }; KRLIVE.load(Object.keys(o)).then(f, f);
  }

  function streakBox() {
    var ks = days(), last = ks[ks.length - 1], today = D.days[last] || [], c = function (g) { return today.filter(function (x) { return x.g === g; }).length; };
    return '<div class="nt-stk2"><span><em>' + md(last) + " 터진 테마</em><b>" + today.length + "개</b></span><span><em>강 · 승격</em><b>" + (c("s") + c("u")) + "개</b></span><span><em>기록</em><b>" + md(ks[0]) + " ~ " + md(last) + "</b></span></div>";
  }

  function show(host, fin, tabs, date) {
    fin = fin || function (f) { f(); };
    var run = function () {
      var ks = days(), k = date && D.days[date] ? date : ks[ks.length - 1];
      if (date || !V.mo) V.mo = k.slice(0, 6);
      var toTbl = function (id) { var a = (id && document.getElementById("ea-t-" + id)) || document.getElementById("ea-tbl"); if (a) window.scrollTo(0, a.getBoundingClientRect().top + window.scrollY - 70); };
      var draw = function () {
        host.innerHTML = (tabs || "") + '<header class="x-hero" data-io><div><div class="x-eyebrow">KRX · Early Themes</div><h1>초기 상승</h1><p>테마 거래대금이 오랜만에 처음 터지고, 그 안의 종목 여럿이 같이 오른 날을 잡습니다. 테마를 열어 종목들이 정말 같이 올라오는지 보세요. 기준일 ' + esc(D.asof.slice(0, 4) + "." + D.asof.slice(4, 6) + "." + D.asof.slice(6)) + ' <span class="x-live"><i></i>갱신 ' + esc(D.updated) + ' KST</span> <span data-lvb>' + (window.KRLIVE ? KRLIVE.badge() : "") + "</span></p>" + streakBox() + "</div></header>" +
          recent() + cal(k) + '<div id="ea-tbl">' + table(k) + "</div>";
        st(host); if (window.TA) TA.mount(host);
        host.querySelectorAll("[data-mo]").forEach(function (b) { b.onclick = function () { if (!b.dataset.mo) return; V.mo = b.dataset.mo; var y = window.scrollY; draw(); window.scrollTo(0, y); }; });
        host.querySelectorAll(".ea-chip, .ea-go").forEach(function (a) {
          a.addEventListener("click", function (ev) {
            if (ev.metaKey || ev.ctrlKey) return;
            V.open = V.hl = a.dataset.id;
            if (a.dataset.k === k) { ev.preventDefault(); var d = document.getElementById("ea-t-" + V.open); if (d) d.open = true; hl(); toTbl(V.open); }
          });
        });
        host.querySelectorAll(".ea-r").forEach(function (r) { r.onclick = function () { if (window.KROpen) KROpen(r.dataset.c); }; });
        host.querySelectorAll(".ea-more").forEach(function (b) { b.onclick = function () { var t = b.parentNode.querySelector(".ea-rest"); t.hidden = !t.hidden; b.textContent = t.hidden ? "아직 안 터진 종목 " + b.dataset.n + "개 보기" : "접기"; }; });
        hl();
        liveFill(host); liveRun(host); if (window.KRLIVE) KRLIVE.every(function () { liveRun(host); });
      };
      var hl = function () { host.querySelectorAll(".ea-chip").forEach(function (a) { a.classList.toggle("hl", !!V.hl && a.dataset.id === V.hl); }); };
      draw();
      fin(function () { if (date) toTbl(V.open); else window.scrollTo(0, 0); });
    };
    if (D) return run();
    host.innerHTML = (tabs || "") + '<div class="loading">불러오는 중…</div>';
    fetch("data/kr/trade/early/index.json?t=" + Date.now(), { cache: "no-cache" }).then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
      .then(function (d) { if (d.v !== 2) throw new Error("옛 형식"); D = d; run(); })
      .catch(function (e) { host.innerHTML = (tabs || "") + '<div class="td-empty">초기 상승 자료를 못 불러왔습니다(' + esc(e.message) + ")</div>"; });
  }
  window.EARLY = { show: show };
})();
