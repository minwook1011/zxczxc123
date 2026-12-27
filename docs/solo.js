/* solo.js — 한국 「개별 종목」 탭(#solo[/YYYYMMDD[/코드]]) (2026-12-27 사용자)
   테마와 상관없이 혼자 강하게 움직인 종목을 날마다 달력에 쌓고, 누르면 왜 올랐는지 읽는다.
   자료 data/kr/solo/index.json(달력) · data/kr/solo/<날짜>.json(그날 종목) — tools/build_solo.py, 이유 글 tools/solo_spec.md
   고르는 기준 숫자는 사이트에 안 올린다. window.SOLO = { show(host, sub), strip(host) } */
(function () {
  "use strict";
  var BASE = "data/kr/solo/", IX = null, NOW = {}, DAY = {}, V = { mo: "", kind: "", sec: "" }, SEQ = 0;
  var esc = function (s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); };
  var P = function (v, d) { return v == null ? '<span class="so-na">—</span>' : '<span class="' + (v > 0 ? "up" : v < 0 ? "dn" : "") + '">' + (v > 0 ? "+" : v < 0 ? "−" : "") + Math.abs(+v).toFixed(d == null ? 1 : d) + "%</span>"; };
  var WD = ["일", "월", "화", "수", "목", "금", "토"], NONE = "원인 확인 안 됨", WAIT = "이유 정리 전";
  var KC = { "실적": "a", "수주·계약": "b", "신제품·기술": "c", "임상·허가": "d", "정책": "e", "인수합병·지분": "f", "주주환원": "g", "자금조달": "h", "업황·가격": "i", "수급": "j", "기타": "k" };
  function dd(s) { return new Date(+s.slice(0, 4), +s.slice(4, 6) - 1, +s.slice(6, 8)); }
  function md(s) { s = String(s); return +s.slice(4, 6) + "/" + +s.slice(6, 8); }
  function long(s) { var d = dd(s); return d.getFullYear() + "년 " + (d.getMonth() + 1) + "월 " + d.getDate() + "일 (" + WD[d.getDay()] + ")"; }
  function eok(v) { return v == null ? "—" : v >= 10000 ? (v / 10000).toFixed(v >= 100000 ? 0 : 1) + "조" : Math.round(v).toLocaleString("ko-KR") + "억"; }
  function won(v) { return v == null ? "—" : Math.round(v).toLocaleString("ko-KR"); }
  function rich(s) { return esc(s).replace(/\*\*([^*]+)\*\*/g, "<b>$1</b>"); }
  function get(p) { return fetch(BASE + p + "?t=" + Date.now(), { cache: "no-cache" }).then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); }); }
  function index() { return IX ? Promise.resolve(IX) : Promise.all([get("index.json"), get("now.json").catch(function () { return null; })]).then(function (r) { IX = r[0]; NOW = r[1] && r[1].r || {}; return IX; }); }
  function kind(k, small) { return '<em class="so-k so-k-' + (k === NONE ? "x" : k ? KC[k] || "k" : "w") + (small ? " s" : "") + '">' + esc(k || WAIT) + "</em>"; }
  // 달력 자료 한 줄 = [코드, 이름, 등락률, 업종, 이유 종류, 며칠째, 한 줄 이유, 세부 섹터]
  function hit(r) { return (!V.kind || (V.kind === WAIT ? !r[4] : r[4] === V.kind)) && (!V.sec || r[3] === V.sec); }
  function days() { return Object.keys(IX.days).sort(); }

  /* ---------- 달력 ---------- */
  function cal(sel) {
    var ks = days(), mo = V.mo, y = +mo.slice(0, 4), m = +mo.slice(4, 6), f = V.kind || V.sec;
    var months = ks.map(function (k) { return k.slice(0, 6); }).filter(function (x, i, a) { return a.indexOf(x) === i; }), mi = months.indexOf(mo);
    var last = new Date(y, m, 0).getDate(), lead = (new Date(y, m - 1, 1).getDay() + 6) % 7, c = [];
    if (lead > 4) lead = 0;
    for (var i = 0; i < lead; i++) c.push('<div class="so-c off"></div>');
    for (var d = 1; d <= last; d++) {
      var wd = new Date(y, m - 1, d).getDay(); if (wd === 0 || wd === 6) continue;
      var k = mo + (d < 10 ? "0" : "") + d, e = IX.days[k];
      if (!e) { c.push('<div class="so-c none"><b class="so-d">' + d + "</b>" + (k < ks[0] || k > ks[ks.length - 1] ? "" : "<small>휴장</small>") + "</div>"); continue; }
      var it = e.it.filter(hit), t = it[0];
      c.push('<a class="so-c' + (k === sel ? " on" : "") + (f && !it.length ? " dim" : "") + '" href="#solo/' + k + '" aria-label="' + esc(long(k) + " 개별 종목 " + it.length + "개" + (t ? ", 가장 강한 종목 " + t[1] : "")) + '"><span class="so-ch"><b class="so-d">' + d + '</b><i class="so-n">' + it.length + "개</i></span>" +
        (t ? '<span class="so-top"><b>' + esc(t[1]) + "</b>" + P(t[2]) + "</span>" + it.slice(1, 3).map(function (r) { return '<span class="so-sub"><b>' + esc(r[1]) + "</b>" + P(r[2]) + "</span>"; }).join("") : '<small>없음</small>') +
        (e.live ? '<small class="so-lv">장중 집계</small>' : e.it.length && !e.w ? '<small class="so-wt">' + WAIT + "</small>" : "") + "</a>");
    }
    return '<section class="x-card so-cal"><div class="x-ch"><h2>' + y + "년 " + m + "월 <small>칸마다 그날 종목 수와 가장 강했던 종목 · 날짜를 누르면 아래에 열림</small></h2>" +
      '<div class="x-seg"><button type="button" data-mo="' + (months[mi - 1] || "") + '"' + (mi > 0 ? "" : " disabled") + '>‹ 이전 달</button><button type="button" data-mo="' + (months[mi + 1] || "") + '"' + (mi >= 0 && mi < months.length - 1 ? "" : " disabled") + ">다음 달 ›</button></div></div>" +
      '<div class="so-wd">' + ["월", "화", "수", "목", "금"].map(function (w) { return "<span>" + w + "</span>"; }).join("") + '</div><div class="so-grid">' + c.join("") + "</div></section>";
  }

  /* ---------- 골라 보기 ---------- */
  function filters() {
    var kn = {}, sn = {}, all = 0;
    days().forEach(function (d) { IX.days[d].it.forEach(function (r) { all++; var k = r[4] || WAIT; kn[k] = (kn[k] || 0) + 1; sn[r[3]] = (sn[r[3]] || 0) + 1; }); });
    var ks = (IX.kinds || []).concat([WAIT]).filter(function (k) { return kn[k]; }), ss = Object.keys(sn).sort(function (a, b) { return sn[b] - sn[a]; });
    return '<section class="x-card so-f"><div class="so-fr"><b class="so-fl">이유 종류</b><div class="so-ks"><button type="button" data-k=""' + (V.kind ? "" : ' class="on"') + ">전체 <i>" + all + "</i></button>" +
      ks.map(function (k) { return '<button type="button" data-k="' + esc(k) + '" class="so-k-' + (k === NONE ? "x" : k === WAIT ? "w" : KC[k] || "k") + (V.kind === k ? " on" : "") + '" aria-pressed="' + (V.kind === k) + '">' + esc(k) + " <i>" + kn[k] + "</i></button>"; }).join("") + "</div></div>" +
      '<div class="so-fr"><label class="so-fl" for="so-sec">업종</label><select id="so-sec"><option value="">모든 업종</option>' + ss.map(function (s) { return '<option value="' + esc(s) + '"' + (V.sec === s ? " selected" : "") + ">" + esc(s) + " (" + sn[s] + ")</option>"; }).join("") + "</select>" +
      (V.kind || V.sec ? '<button type="button" class="so-clr">골라 보기 지우기</button>' : "") + "</div></section>";
  }
  function found() {
    var R = [];
    days().reverse().forEach(function (d) { IX.days[d].it.forEach(function (r) { if (hit(r)) R.push([d, r]); }); });
    return '<div class="so-hd"><h2>' + esc([V.kind, V.sec].filter(Boolean).join(" · ")) + "</h2><small>전체 기간 " + R.length + "건" + (R.length > 80 ? " 중 최근 80건" : "") + " · 누르면 그날로</small></div>" +
      (R.length ? '<div class="x-card so-rows">' + R.slice(0, 80).map(function (x) { return row(x[0], x[1], true); }).join("") + "</div>" : '<section class="x-card"><p class="x-empty">조건에 맞는 종목이 없습니다.</p></section>');
  }
  function row(d, r, date) {
    return '<a class="so-row" href="#solo/' + d + "/" + esc(r[0]) + '">' + (date ? '<span class="so-rd">' + md(d) + "</span>" : "") + '<span class="so-rn"><b>' + esc(r[1]) + '</b><em class="so-s">' + esc(r[7] || r[3]) + "</em></span>" +
      '<span class="so-rp">' + P(r[2]) + "</span>" + kind(r[4], 1) + '<span class="so-rl">' + (r[6] ? esc(r[6]) : '<i>아직 이유를 정리하지 않았습니다</i>') + "</span></a>";
  }

  /* ---------- 3년 주가 ---------- */
  function chart(o, it, W, H, last, big) {
    var a = it.p || [], from = last ? Math.max(0, a.length - last) : 0, pts = [], i;
    for (i = from; i < a.length; i++) if (a[i] != null) pts.push([i, a[i]]);
    if (pts.length < 2) return '<div class="so-nc">주가 자료 없음</div>';
    var L = 4, R = big ? 74 : 58, T = 12, B = 24, fs = big ? 15 : 12.5, lo = Infinity, hi = -Infinity;
    pts.forEach(function (p) { lo = Math.min(lo, p[1]); hi = Math.max(hi, p[1]); });
    var pad = (hi - lo) * 0.06 || hi * 0.05; lo = Math.max(0, lo - pad); hi += pad;
    var x0 = pts[0][0], x1 = pts[pts.length - 1][0], X = function (v) { return L + (v - x0) / (x1 - x0 || 1) * (W - L - R); }, Y = function (v) { return T + (1 - (v - lo) / (hi - lo)) * (H - T - B); };
    var n = big ? 4 : 2, g = "", step = (hi - lo) / n, mag = Math.pow(10, Math.floor(Math.log(step) / Math.LN10)), s = [1, 2, 2.5, 5, 10].map(function (q) { return q * mag; }).filter(function (q) { return q >= step; })[0] || step;
    var e = pts[pts.length - 1], ey = Y(e[1]), nf = function (v) { return v >= 1e6 ? (v / 1e4).toFixed(0) + "만" : won(v); };
    for (var v = Math.ceil(lo / s) * s; v <= hi; v += s) { var yy = Y(v); g += '<line class="g" x1="' + L + '" x2="' + (W - R) + '" y1="' + yy.toFixed(1) + '" y2="' + yy.toFixed(1) + '"/>' + (Math.abs(yy - ey) < fs + 3 ? "" : '<text class="t" x="' + (W - R + 8) + '" y="' + (yy + fs / 3).toFixed(1) + '" font-size="' + fs + '">' + nf(v) + "</text>"); }
    var py = 0, lx = -99, by = x1 - x0 < 60;   // 짧은 기간은 달, 긴 기간은 해
    pts.forEach(function (p) {
      var w = String(o.wk[p[0]]), q = by ? w.slice(0, 6) : w.slice(0, 4); if (q === py) return;
      var f = !py; py = q; if (f) return; var x = X(p[0]); if (x - lx < (big ? 60 : 46) || x > W - R - 14) return; lx = x;
      g += '<line class="g v" x1="' + x.toFixed(1) + '" x2="' + x.toFixed(1) + '" y1="' + T + '" y2="' + (H - B) + '"/><text class="t" x="' + (x + 3).toFixed(1) + '" y="' + (H - 7) + '" font-size="' + fs + '">' + (by ? +q.slice(4) + "월" : q + "년") + "</text>";
    });
    var dl = pts.map(function (p, j) { return (j ? "L" : "M") + X(p[0]).toFixed(1) + " " + Y(p[1]).toFixed(1); }).join("");
    var pk = a[o.wi] != null && o.wi >= x0 ? '<line class="pk" x1="' + X(o.wi).toFixed(1) + '" x2="' + X(o.wi).toFixed(1) + '" y1="' + T + '" y2="' + (H - B) + '"/><circle class="pk" cx="' + X(o.wi).toFixed(1) + '" cy="' + Y(a[o.wi]).toFixed(1) + '" r="' + (big ? 6 : 4) + '"/>' : "";
    return '<svg class="so-svg" viewBox="0 0 ' + W + " " + H + '" role="img" aria-label="' + esc(it.n) + ' 주가 흐름">' + g + '<path class="ar" d="' + dl + "L" + X(x1).toFixed(1) + " " + (H - B) + "L" + X(x0).toFixed(1) + " " + (H - B) + 'Z"/><path class="ln" d="' + dl + '"/>' + pk +
      '<circle class="nw" cx="' + X(e[0]).toFixed(1) + '" cy="' + ey.toFixed(1) + '" r="' + (big ? 5 : 3.5) + '"/><text class="nw" x="' + (W - R + 8) + '" y="' + (ey + fs / 3).toFixed(1) + '" font-size="' + (fs + 0.5) + '">' + nf(e[1]) + "</text></svg>";
  }
  function zoom(o, i) {
    if (!window.ZOOM) return;
    ZOOM.open(o.items.map(function (it) {
      return { t: it.n + " 주가", sub: (it.why && it.why.sub || it.s) + " · 청록 세로선 = 잡힌 날 " + md(o.d) + " · 노란 점 = 가장 최근(" + md(o.wk[o.wk.length - 1]) + ")", cls: "so-z", rng: [["6개월", 27], ["1년", 53], ["3년", 0]],
        html: function (n) { return '<div class="so-zc">' + chart(o, it, 1200, 520, n || 0, true) + "</div>"; } };
    }), i);
  }

  /* ---------- 그날 종목 ---------- */
  function peer(it) {   // 왜 테마가 아니라 개별로 봤나 — 숫자로
    var s = it.ps, t = it.pt, a = [];
    if (s) a.push("같은 업종 <b>" + esc(s.n) + "</b> 나머지 " + s.k + "곳은 평균 " + P(s.avg) + ", 같이 크게 오른 곳 <b>" + s.up + "곳</b>");
    if (t) a.push("관련 테마 가운데 가장 나았던 <b>" + esc(t.n) + "</b>도 나머지 " + t.k + "곳 평균 " + P(t.avg) + ", 크게 오른 곳 <b>" + t.up + "곳</b>");
    return '<p class="so-pe"><em>개별로 본 근거</em>' + (a.length ? a.join(" · ") : "견줄 만한 같은 업종·테마 종목이 없습니다") + "</p>";
  }
  function card(o, it, i) {
    var w = it.why, kv = function (a, b, c) { return '<span><em>' + a + "</em><b>" + b + "</b>" + (c ? "<i>" + c + "</i>" : "") + "</span>"; }, af = (it.aft || []).slice(0, 3).concat((NOW[o.d] || {})[it.c]);
    var src = w ? w.src.filter(function (s) { return /^https?:\/\//.test(s.u); }) : [];
    return '<article class="x-card so-a so-l-' + (!w ? "w" : w.kind === NONE ? "x" : KC[w.kind] || "k") + '" id="so-' + esc(it.c) + '"><div class="so-m"><header class="so-ah"><button type="button" class="so-nm" data-co="' + esc(it.c) + '" title="기업 화면 열기">' + esc(it.n) + "</button>" +
      '<span class="so-pc">' + P(it.d1) + "</span>" + (it.nth > 1 ? '<em class="so-nth">' + it.nth + "번째 · 첫날 " + md(it.first) + "</em>" : "") + (it.nh ? '<em class="so-nh">52주 신고가</em>' : "") +
      '<div class="so-tg">' + (w && w.sub ? '<em class="so-s">' + esc(w.sub) + "</em>" : "") + '<em class="so-s2">' + esc(it.s) + "</em><small>" + esc(it.c) + " · " + (it.m === "KQ" ? "코스닥" : "코스피") + " · 종가 " + won(it.px) + "원</small></div></header>" +
      '<div class="so-w">' + (w ? '<p class="so-wl">' + kind(w.kind) + "<b>" + esc(w.line) + "</b></p>" + (w.text ? '<p class="so-tx">' + rich(w.text) + "</p>" : "") +
        (w.fresh || w.first ? '<p class="so-fs">' + (w.fresh ? '<em class="' + (w.fresh === "새 재료" ? "new" : "") + '">' + esc(w.fresh) + "</em>" : "") + (w.first ? "<span>처음 나온 날 " + md(w.first) + "</span>" : "") + "</p>" : "") +
        (src.length ? '<ul class="so-src">' + src.map(function (s) { return '<li><a href="' + esc(s.u) + '" target="_blank" rel="noopener noreferrer">' + esc(s.t || s.u) + "</a><small>" + esc(s.o) + (s.d ? " · " + md(s.d) : "") + "</small></li>"; }).join("") + "</ul>" : "")
        : '<p class="so-wl">' + kind("") + "</p><p class=\"so-tx\">숫자로는 잡혔지만 왜 올랐는지는 아직 찾아 적지 않았습니다.</p>") + "</div>" + peer(it) + "</div>" +
      '<div class="so-r"><div class="so-kv">' + kv("거래대금", eok(it.amt), "평소의 " + (it.x == null ? "—" : it.x + "배")) + kv("시가총액", eok(it.mc)) + kv("52주 고점 대비", P(it.off)) + "</div>" +
      '<div class="so-cb"><div class="so-ct"><span>최근 3년 주가</span><button type="button" data-z="' + i + '">확대</button></div>' + chart(o, it, 340, 150, 0, false) + "</div>" +
      '<div class="so-af"><em>잡힌 뒤</em>' + [["1일", af[0]], ["1주", af[1]], ["1개월", af[2]], ["지금까지", af[3]]].map(function (x) { return "<span><i>" + x[0] + "</i><b>" + (x[1] == null ? '<span class="so-na">아직</span>' : P(x[1])) + "</b></span>"; }).join("") + "</div></div></article>";
  }
  function day(o) {
    var ks = days(), i = ks.indexOf(o.d), n = o.items.length, w = o.items.filter(function (x) { return x.why; }).length, u = o.items.filter(function (x) { return x.why && x.why.kind === NONE; }).length;
    var nav = function (k, t) { return k ? '<a href="#solo/' + k + '">' + t.replace("%", md(k)) + "</a>" : ""; };
    return '<div class="so-hd"><h2>' + long(o.d) + "</h2><small>개별 종목 " + n + "개" + (n ? w < n ? " · 이유 정리 전 " + (n - w) + "개" : u ? " · 원인 확인 안 됨 " + u + "개" : "" : "") + (o.live ? " · 장중 집계라 마감 뒤 바뀔 수 있음" : "") + "</small><nav>" + nav(ks[i - 1], "‹ %") + nav(ks[i + 1], "% ›") + "</nav></div>" +
      (n ? o.items.map(function (it, j) { return card(o, it, j); }).join("") : '<section class="x-card"><p class="x-empty">이날은 혼자 강하게 움직인 종목이 없었습니다.</p></section>') +
      (o.out && o.out.length ? '<section class="x-card so-out"><h3>테마로 보여 뺀 종목</h3>' + o.out.map(function (x) { return "<p><b>" + esc(x.it.n) + "</b>" + P(x.it.d1) + "<span>" + esc(x.why) + "</span></p>"; }).join("") + "</section>" : "");
  }

  /* ---------- 화면 ---------- */
  function show(host, sub) {
    var my = ++SEQ, a = String(sub || "").split("/");
    if (!host.querySelector(".so-root")) host.innerHTML = '<div class="xv2 so-root"><div class="loading">불러오는 중…</div></div>';
    var root = host.querySelector(".so-root"), bad = function (e) { if (my === SEQ) root.innerHTML = '<div class="td-empty">개별 종목 자료를 못 불러왔습니다(' + esc(e.message) + ")</div>"; };
    index().then(function () {
      var ks = days(), k = IX.days[a[0]] ? a[0] : ks[ks.length - 1];
      if (!k) { root.innerHTML = '<div class="td-empty">아직 쌓인 자료가 없습니다.</div>'; return; }
      if (a[0] || !V.mo) V.mo = k.slice(0, 6);
      if (a[0]) V.kind = V.sec = "";   // 날짜로 들어오면 그날을 보여 준다
      return (DAY[k] ? Promise.resolve(DAY[k]) : get(k + ".json")).then(function (o) {
        DAY[k] = o; if (my !== SEQ) return;
        var t = IX.days[ks[ks.length - 1]], draw = function () {
          root.innerHTML = '<header class="x-hero"><div><div class="x-eyebrow">KRX · Single Movers</div><h1>개별 종목</h1><p>테마나 업종이 함께 오른 것이 아니라 혼자 강하게 움직인 종목을 날마다 모으고, 왜 올랐는지 찾아 적습니다. 기준일 ' + esc(IX.asof.slice(0, 4) + "." + IX.asof.slice(4, 6) + "." + IX.asof.slice(6)) + ' <span class="x-live"><i></i>갱신 ' + esc(IX.updated) + ' KST</span></p></div><div class="so-st"><span><em>' + md(ks[ks.length - 1]) + " 종목</em><b>" + t.it.length + "개</b></span><span><em>쌓인 날</em><b>" + ks.length + "일</b></span></div></header>" +
            cal(k) + filters() + '<div id="so-list">' + (V.kind || V.sec ? found() : day(o)) + "</div>" +
            '<p class="td-foot">자료: 거래소 정규장 종가·거래량, 업종과 테마 구성은 네이버 증권(지금 구성 기준이라 옛 날짜는 조금 다를 수 있음). 거래대금 = 종가 × 정규장 거래량, 「평소」 = 앞 60거래일 평균. 잡힌 뒤 수익률은 고르는 데 쓰지 않습니다. 매매 권유가 아닙니다.</p>';
          root.querySelectorAll("[data-mo]").forEach(function (b) { b.onclick = function () { if (b.dataset.mo) { V.mo = b.dataset.mo; keep(); } }; });
          root.querySelectorAll("[data-k]").forEach(function (b) { b.onclick = function () { V.kind = b.dataset.k; keep(); }; });
          root.querySelector("#so-sec").onchange = function () { V.sec = this.value; keep(); };
          var cl = root.querySelector(".so-clr"); if (cl) cl.onclick = function () { V.kind = V.sec = ""; keep(); };
          root.querySelectorAll("[data-co]").forEach(function (b) { b.onclick = function () { if (window.KROpen) KROpen(b.dataset.co); }; });
          root.querySelectorAll("[data-z]").forEach(function (b) { b.onclick = function () { zoom(o, +b.dataset.z); }; });
          root.querySelectorAll('.so-c.on, .so-row').forEach(function (e) { e.addEventListener("click", function () { if (e.getAttribute("href") === location.hash) { V.kind = V.sec = ""; draw(); go(); } }); });
        }, keep = function () { var y = window.scrollY; draw(); window.scrollTo(0, y); },
          go = function () { var e = a[1] && document.getElementById("so-" + a[1]) || document.getElementById("so-list"); if (e) window.scrollTo(0, e.getBoundingClientRect().top + window.scrollY - 100); };
        draw();
        if (a[0]) go(); else window.scrollTo(0, 0);
      });
    }).catch(bad);
  }

  /* 트레이딩 첫 화면 맨 아래 「오늘의 개별 종목」 */
  function strip(host) {
    if (!host) return;
    index().then(function () {
      var ks = days(), k = ks[ks.length - 1]; if (!k || !host.isConnected) return;
      var e = IX.days[k];
      host.innerHTML = '<section class="td-sec so-strip"><div class="td-sh"><h2>오늘의 개별 종목</h2><span class="td-note">' + md(k) + (e.live ? " 장중 집계" : " 마감") + ' · 테마와 상관없이 혼자 움직인 종목 · 누르면 왜 올랐는지</span><a class="so-more" href="#solo">개별 종목 달력 ›</a></div>' +
        (e.it.length ? '<div class="x-card so-rows">' + e.it.map(function (r) { return row(k, r); }).join("") + "</div>" : '<p class="x-empty">이날은 혼자 강하게 움직인 종목이 없었습니다.</p>') + "</section>";
    }).catch(function () { host.innerHTML = ""; });
  }
  window.SOLO = { show: show, strip: strip };
})();
