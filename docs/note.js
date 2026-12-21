/* note.js — 테마 화면 안 「OO 현재 상황」 탭(#trd/t/<테마id>/s[/YYYYMMDD]) (2026-12-13 사용자)
   위: 달력 — 거래일마다 그날 상위 6 테마 칩. 이 테마만 진하게, 나머지는 연하게. 이 테마 칩 = 그날 이 테마 글, 다른 테마 칩 = 그 테마의 현재 상황 탭.
   아래: 그날 이 테마에 있었던 일을 한 편의 글(story)로. 노트는 평일 장 마감 후 예약 작업이 씀(tools/notes_spec.md). */
(function () {
  "use strict";
  var IX = null, NT = {}, V = { mo: {} };
  var esc = function (s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); };
  var cls = function (v) { return v == null ? "na" : v > 0 ? "up" : v < 0 ? "dn" : "na"; };
  var P = function (v, d) { return v == null ? "—" : '<span class="' + cls(v) + '">' + (v > 0 ? "+" : "") + (+v).toFixed(d == null ? 1 : d) + "%</span>"; };
  var WD = ["일", "월", "화", "수", "목", "금", "토"];
  function dd(s) { return new Date(+s.slice(0, 4), +s.slice(4, 6) - 1, +s.slice(6, 8)); }
  function md(s) { var d = dd(s); return (d.getMonth() + 1) + "/" + d.getDate(); }
  function long(s) { var d = dd(s); return d.getFullYear() + "년 " + (d.getMonth() + 1) + "월 " + d.getDate() + "일 (" + WD[d.getDay()] + ")"; }
  function tm(s) { return s && s.length >= 12 ? s.slice(4, 6) + "/" + s.slice(6, 8) + " " + s.slice(8, 10) + ":" + s.slice(10, 12) : ""; }
  function get(u) { return fetch(u, { cache: "no-cache" }).then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); }); }
  function st(root) { root.querySelectorAll("[data-st]").forEach(function (e) { e.style.cssText += ";" + e.getAttribute("data-st"); e.removeAttribute("data-st"); }); }
  function A(u, inner) { return /^https?:\/\//.test(u || "") ? '<a href="' + esc(u) + '" target="_blank" rel="noopener">' + inner + "</a>" : '<div class="nl">' + inner + "</div>"; }
  var days = function () { return Object.keys(IX.days).sort(); };
  var href = function (id, k) { return "#trd/t/" + encodeURIComponent(id) + "/s" + (k ? "/" + k : ""); };
  function rankOf(k, id) { var e = IX.days[k]; if (!e) return 0; for (var i = 0; i < e.top.length; i++) if (e.top[i].id === id) return i + 1; return 0; }
  // 그날 그 테마 글이 있나 — arts = {테마id: "first"(처음 든 날) | "stay"(머무는 날 짧은 글) | "wk"(누적 3·6·9번째 주말 정리) | "day"}. 옛 색인은 note 만 있음
  function art(k, id) { var e = IX.days[k]; if (!e || !e.note) return ""; if (!e.arts) return "day"; return e.arts[id] || ""; }
  function meta(id) { var ks = days(); for (var i = ks.length - 1; i >= 0; i--) { var r = rankOf(ks[i], id); if (r) return IX.days[ks[i]].top[r - 1]; } return null; }

  /* ---------- 달력 ---------- */
  function cal(id, sel, color) {
    var ks = days(), mo = V.mo[id] || sel.slice(0, 6), y = +mo.slice(0, 4), m = +mo.slice(4, 6);
    var months = Array.from(new Set(ks.map(function (k) { return k.slice(0, 6); }))).sort(), mi = months.indexOf(mo);
    var first = new Date(y, m - 1, 1), last = new Date(y, m, 0), cells = [];
    var lead = (first.getDay() + 6) % 7; if (lead > 4) lead = 0;
    for (var i = 0; i < lead; i++) cells.push('<div class="nt-c off"></div>');
    var lastWd = last.getDate(); while ([0, 6].indexOf(new Date(y, m - 1, lastWd).getDay()) >= 0) lastWd--;
    for (var d = 1; d <= last.getDate(); d++) {
      var dt = new Date(y, m - 1, d), wd = dt.getDay(); if (wd === 0 || wd === 6) continue;
      var k = mo + (d < 10 ? "0" : "") + d, e = IX.days[k];
      if (!e) cells.push('<div class="nt-c empty"><b>' + d + "</b>" + (k > ks[ks.length - 1] ? "" : "<small>휴장 · 자료 없음</small>") + "</div>");
      else {
        var r = rankOf(k, id);
        var chips = e.top.map(function (t, j) {
          var me = t.id === id;
          return '<a class="nt-chip' + (me ? " me" : "") + (V.hl === t.id ? " hl" : "") + '" data-tid="' + esc(t.id) + '" href="' + href(t.id, k) + '" data-st="--tc:' + esc(t.color) + '" title="' + esc(md(k) + " " + (j + 1) + "위 " + t.name + (me ? "" : " — 누르면 이 테마의 현재 상황")) + '"><i>' + (j + 1) + "</i>" + esc(t.name) + "</a>";
        }).join("");
        cells.push('<div class="nt-c' + (r ? " in" : "") + (k === sel ? " on" : "") + '" data-st="--tc:' + esc(color) + '"><a class="nt-ch" href="' + href(id, k) + '"><b>' + d + "</b>" + (r ? "<em>" + r + "위" + (art(k, id) ? " · 글" : "") + "</em>" : "") + "</a>" + chips + "</div>");
      }
      if (wd === 5 || d === lastWd) {   // 금요일(또는 달 마지막 평일) 뒤에 그 주 월~금 횟수 칸
        for (var q = wd + 1; q <= 5; q++) cells.push('<div class="nt-c off"></div>');
        cells.push(week(id, new Date(y, m - 1, d - (wd - 1))));
      }
    }
    return '<section class="x-card nt-cal" data-io><div class="x-ch"><h2>' + y + "년 " + m + "월 <small>칸마다 그날 추천 점수 상위 6 테마 · 진한 칩 = 이 테마 · 다른 테마를 누르면 그 테마의 현재 상황 · 오른쪽 = 그 주 월~금 상위 6에 든 횟수</small></h2>" +
      '<div class="x-seg"><button data-mo="' + (months[mi - 1] || "") + '"' + (mi > 0 ? "" : " disabled") + '>‹ 이전 달</button><button data-mo="' + (months[mi + 1] || "") + '"' + (mi >= 0 && mi < months.length - 1 ? "" : " disabled") + ">다음 달 ›</button></div></div>" +
      '<div class="nt-wd">' + ["월", "화", "수", "목", "금", "이번 주 횟수"].map(function (w) { return "<span>" + w + "</span>"; }).join("") + '</div><div class="nt-grid">' + cells.join("") + "</div></section>";
  }
  /* 주간 횟수(2026-12-17 사용자: 달력 옆에 주마다, 월~금) — mon = 그 주 월요일. 달이 걸친 주도 월~금 5일 전부 셈 */
  function week(id, mon) {
    var cnt = {}, ord = [], n = 0, lastK = {};
    for (var q = 0; q < 5; q++) {
      var dt = new Date(mon.getFullYear(), mon.getMonth(), mon.getDate() + q);
      var k = dt.getFullYear() + String(dt.getMonth() + 1).padStart(2, "0") + String(dt.getDate()).padStart(2, "0"), e = IX.days[k];
      if (!e) continue; n++;
      e.top.forEach(function (t, j) {
        var c = cnt[t.id]; if (!c) { c = cnt[t.id] = { t: t, n: 0, f: 0, best: 9 }; ord.push(c); }
        c.n++; if (j === 0) c.f++; if (j + 1 < c.best) c.best = j + 1; c.t = t; lastK[t.id] = k;
      });
    }
    if (!n) return '<div class="nt-c off"></div>';   // 아직 안 온 주·자료 없는 주는 비워 둠
    ord.sort(function (a, b) { return b.n - a.n || b.f - a.f || a.best - b.best; });
    var one = ord.length > 8 ? ord.filter(function (c) { return c.n === 1 && !c.f && c.t.id !== id; }) : [];
    var rows = ord.filter(function (c) { return one.indexOf(c) < 0; }).map(function (c) {
      var me = c.t.id === id;
      return '<div class="nt-wr' + (me ? " me" : "") + '" data-st="--tc:' + esc(c.t.color) + ';--w:' + Math.round(c.n / n * 100) + '%" title="' + esc(c.t.name + " — 이 주 " + n + "거래일 중 " + c.n + "일 상위 6" + (c.f ? " · 1위 " + c.f + "번" : "")) + '" data-tid="' + esc(c.t.id) + '" role="button" tabindex="0"><span>' + esc(c.t.name) + "</span><b>" + c.n + (c.f ? "<i>1위" + c.f + "</i>" : "") + "</b></div>";   // 누르면 달력에서 그 테마만 표시(이동 안 함), 이동은 달력 칸을 눌러서(2026-12-17 사용자)
    });
    if (one.length) rows.push('<div class="nt-wone" title="' + esc(one.map(function (c) { return c.t.name; }).join(" · ")) + '">1일만 든 테마 ' + one.length + "개 — " + esc(one.map(function (c) { return c.t.name; }).join(" · ")) + "</div>");
    return '<div class="nt-c nt-wk"><div class="nt-wkh">' + md(mon.getFullYear() + String(mon.getMonth() + 1).padStart(2, "0") + String(mon.getDate()).padStart(2, "0")) + " 주 · " + n + "거래일</div>" + rows.join("") + "</div>";
  }
  function streak(id) {
    var ks = days(), inn = ks.filter(function (k) { return rankOf(k, id); });
    if (!inn.length) return "";
    var run = 0; for (var i = ks.length - 1; i >= 0 && rankOf(ks[i], id); i--) run++;
    var seg = [], cur = null;
    ks.forEach(function (k) { if (rankOf(k, id)) { if (cur && ks.indexOf(k) === ks.indexOf(cur[1]) + 1) cur[1] = k; else { cur = [k, k]; seg.push(cur); } } });
    return '<div class="nt-stk2"><span><em>상위 6에 든 날</em><b>' + inn.length + "일</b> / " + ks.length + "거래일</span><span><em>처음</em><b>" + md(inn[0]) + "</b></span><span><em>지금</em><b>" + (run ? run + "일 연속" : "빠짐(마지막 " + md(inn[inn.length - 1]) + ")") + "</b></span>" +
      '<span class="nt-seg"><em>구간</em>' + seg.map(function (s) { return "<i>" + md(s[0]) + (s[0] === s[1] ? "" : "~" + md(s[1])) + "</i>"; }).join("") + "</span></div>";
  }

  /* ---------- 글 ---------- */
  function srcList(t) {
    var li = [];
    (t.news || []).forEach(function (a) { li.push("<li>" + A(a.u, "<b>뉴스</b><span>" + esc(a.t) + "</span><small>" + esc(a.o || "") + (a.d ? " · " + tm(a.d) : "") + "</small>") + "</li>"); });
    (t.x || []).forEach(function (a) { li.push("<li>" + A(a.u, "<b>X</b><span>" + esc(a.who ? a.who + " — " : "") + esc(a.t) + "</span>") + "</li>"); });
    (t.global || []).forEach(function (a) { li.push("<li>" + A(a.u, "<b>해외</b><span>" + esc(a.src ? a.src + " — " : "") + esc(a.t) + "</span>") + "</li>"); });
    return li.length ? '<details class="nt-refs"><summary>출처 ' + li.length + "개 — 뉴스 " + (t.news || []).length + " · X " + (t.x || []).length + " · 해외 " + (t.global || []).length + "</summary><ul>" + li.join("") + "</ul></details>" : "";
  }
  /* 문단마다 핵심 단어 굵게(2026-12-17 사용자: 최소 2개, 가독성). 글에 **단어** 표시가 있으면 그대로,
     없으면(예전 글) 그 글에 나온 종목 이름 첫 등장 → 모자라면 등락률·금액 숫자로 2개까지 자동 */
  function rich(p, names) {
    var h = esc(p);
    if (/\*\*[^*]+\*\*/.test(p)) return h.replace(/\*\*([^*]+)\*\*/g, "<b>$1</b>");
    var hit = [], used = {};
    names.forEach(function (n) { if (hit.length >= 2 || !n || n.length < 2) return; var e = esc(n), k = h.indexOf(e); if (k < 0 || hit.some(function (x) { return k < x[1] && k + e.length > x[0]; })) return; hit.push([k, k + e.length]); used[n] = 1; });
    if (hit.length < 2) { var re = /[+\-−]?\d[\d,.]*(%|조\s?\d*[\d,]*억?원?|억원|만원|원)/g, m; while (hit.length < 2 && (m = re.exec(h))) { var a = m.index, b = a + m[0].length; if (!hit.some(function (x) { return a < x[1] && b > x[0]; })) hit.push([a, b]); } }
    hit.sort(function (x, y) { return y[0] - x[0]; }).forEach(function (x) { h = h.slice(0, x[0]) + "<b>" + h.slice(x[0], x[1]) + "</b>" + h.slice(x[1]); });
    return h;
  }
  function article(id, k, n) {
    var e = IX.days[k], r = rankOf(k, id);
    if (!r) {
      return '<section class="x-card nt-art" data-io><div class="x-eyebrow">' + long(k) + "</div><h2>이날은 상위 6 테마가 아니었습니다</h2><p class=\"nt-lead\">이날 상위 6 테마:</p><nav class=\"nt-strip\">" +
        e.top.map(function (t, j) { return '<a href="' + href(t.id, k) + '" data-st="--tc:' + esc(t.color) + '"><i>' + (j + 1) + "</i>" + esc(t.name) + " " + P(t.d1) + "</a>"; }).join("") + "</nav></section>";
    }
    var x = e.top[r - 1], t = n && (n.themes || []).filter(function (z) { return z.id === id; })[0];
    var mk = n && n.market || {};
    var ctx = n ? '<div class="nt-ctx"><em>그날 시장</em><b>' + esc(n.headline || "") + "</b>" + (mk.kospi ? "<span>코스피 " + P(mk.kospi.d1, 2) + "</span>" : "") + (mk.kosdaq ? "<span>코스닥 " + P(mk.kosdaq.d1, 2) + "</span>" : "") + "</div>" : "";
    var kd = art(k, id), tt = n && (n.themes || []).filter(function (z) { return z.id === id; })[0];
    var top = '<div class="x-eyebrow">' + long(k) + " · 장 마감 기준" + (kd === "first" ? " · 상위 6 첫 진입" : kd === "wk" ? " · 주말 정리 — 상위 6 누적 " + ((tt && tt.nth) || "") + "번째" : kd === "stay" ? " · 상위 6 " + ((tt && tt.nth) ? tt.nth + "번째" : "연속") + " — 오늘 왜 또 떴나" : "") + "</div>";
    // 머무는 날 짧은 글 위 「첫 테마 형성」 카드 — 누르면 이번 흐름의 처음 글로(2026-12-21 사용자)
    if (kd === "stay") {
      var fa = days().filter(function (kk) { return kk < k && art(kk, id) === "first"; }).pop();
      if (fa) {
        var ftl = (IX.days[fa].ttl || {})[id] || "";
        top += '<a class="nt-origin" href="' + href(id, fa) + '"><em>첫 테마 형성 · ' + md(fa) + "</em>" + (ftl ? "<b>" + esc(ftl) + "</b>" : "<b>" + esc(x.name) + " — 처음 상위 6에 든 날</b>") +
          "<span>" + esc(x.name) + "이(가) 처음 왜 떴는지 보기 ›</span></a>";
      }
    }
    var nums = '<div class="nt-nums"><span><em>순위</em><b>' + r + "위</b></span><span><em>추천 점수</em><b>" + Math.round(x.score) + "</b></span><span><em>오늘</em><b>" + P(x.d1) + "</b></span><span><em>1주</em><b>" + P(x.w1) + "</b></span></div>";
    if (!t || !t.story && n.themes.some(function (z) { return z.story; }) && !art(k, id)) {
      var past = days().filter(function (kk) { return art(kk, id); }).reverse().slice(0, 6);
      return '<section class="x-card nt-art" data-io>' + top + "<h2>" + esc(x.name) + "</h2>" + nums +
        '<p class="x-empty">이날은 이 테마 글이 아직 없습니다. 상위 6에 든 날마다 장 마감 후에 씁니다 — 처음 든 날은 긴 글, 그 뒤로는 짧은 「오늘 왜 또 떴나」, 누적 3·6·9번째로 든 주에는 주말 정리.</p>' +
        (past.length ? '<p class="nt-lead">이 테마 글:</p><nav class="nt-strip">' + past.map(function (kk) { return '<a href="' + href(id, kk) + '" data-st="--tc:' + esc(x.color) + '">' + md(kk) + (art(kk, id) === "wk" ? " 주말 정리" : art(kk, id) === "first" ? " 처음" : art(kk, id) === "stay" ? " 또" : "") + "</a>"; }).join("") + "</nav>" : "") + "</section>";
    }
    var s = t.story, NM = (t.stocks || []).map(function (z) { return z.n; }).filter(Boolean).sort(function (a, b) { return b.length - a.length; });
    var R = function (p) { return rich(p, NM); };
    var body = s ? '<h2 class="nt-title">' + esc(s.title || "") + "</h2>" + nums + ctx + (s.lead ? '<p class="nt-lead">' + R(s.lead) + "</p>" : "") +
      (s.sections || []).map(function (sec) { return '<div class="nt-sec">' + (sec.h ? "<h3>" + esc(sec.h) + "</h3>" : "") + (sec.p || []).map(function (p) { return "<p>" + R(p) + "</p>"; }).join("") + "</div>"; }).join("")
      : "<h2 class=\"nt-title\">" + esc(t.name) + "</h2>" + nums + ctx + '<p class="nt-lead">' + R(t.why || "") + "</p>" + (t.points || []).map(function (p) { return "<p>" + R(p) + "</p>"; }).join("");
    var stocks = (t.stocks || []).map(function (z) { return '<button class="nt-stk' + (z.code ? "" : " nc") + '" data-code="' + esc(z.code || "") + '"><b>' + esc(z.n) + "</b>" + (z.note ? "<span>" + esc(z.note) + "</span>" : "") + "</button>"; }).join("");
    return '<article class="x-card nt-art" data-io data-st="--tc:' + esc(x.color) + '">' + top + body +
      (stocks ? '<div class="nt-sh">이 글에 나온 종목 <small>누르면 기업 창</small></div><div class="nt-stks">' + stocks + "</div>" : "") +
      (t.watch ? '<p class="nt-watch"><em>다음에 볼 것</em>' + esc(t.watch) + "</p>" : "") + srcList(t) +
      (n.written ? '<p class="x-foot">작성 ' + esc(n.written) + "</p>" : "") + "</article>";
  }

  /* pre = 테마 탭 줄 html. exists = 지금 트레이딩에 이 테마 화면이 있나 */
  function theme(host, id, date, fin, pre, exists) {
    fin = fin || function (f) { f(); };
    var run = function () {
      var ks = days(), m = meta(id);
      var name = m ? m.name : id, color = m ? m.color : "#888";
      var inn = ks.filter(function (k) { return rankOf(k, id); });
      var withNote = inn.filter(function (k) { return art(k, id); });
      var k = date && IX.days[date] ? date : (withNote[withNote.length - 1] || inn[inn.length - 1] || ks[ks.length - 1]);
      if (date || !V.mo[id]) V.mo[id] = k.slice(0, 6);
      var draw = function (n) {
        host.innerHTML = '<header class="x-hero nt-hero" data-io data-st="--tc:' + esc(color) + '"><div><a class="td-back" href="#trd">‹ 트레이딩</a>' + (typeof pre === "function" ? pre(name) : pre || "") +
          '<div class="x-eyebrow">Theme Now · 날짜별 현재 상황</div><h1>' + esc(name) + " 현재 상황</h1><p>그날 이 테마에 있었던 일을 한 편의 글로 — 국내 뉴스 · X · 섭스택 · 해외 얘기까지. 달력에서 날짜를 누르세요.</p>" + streak(id) + "</div></header>" +
          cal(id, k, color) + '<div id="nt-art">' + article(id, k, n) + "</div>";
        st(host); if (window.TA) TA.mount(host);
        host.querySelectorAll("[data-mo]").forEach(function (b) { b.onclick = function () { if (!b.dataset.mo) return; V.mo[id] = b.dataset.mo; var y = window.scrollY; draw(n); window.scrollTo(0, y); }; });
        var hl = function () {   // 이번 주 횟수 줄 → 달력에서 그 테마 칸만 밝힘(다시 누르면 끔)
          host.querySelectorAll(".nt-cal .nt-chip").forEach(function (a) { a.classList.toggle("hl", !!V.hl && a.dataset.tid === V.hl); });
          host.querySelectorAll(".nt-cal").forEach(function (c) { c.classList.toggle("nt-hlon", !!V.hl); });
          host.querySelectorAll(".nt-wr").forEach(function (r) { r.classList.toggle("hl", !!V.hl && r.dataset.tid === V.hl); });
        };
        host.querySelectorAll(".nt-wr[data-tid]").forEach(function (r) { r.onclick = r.onkeydown = function (e) { if (e.type === "keydown" && e.key !== "Enter") return; V.hl = V.hl === r.dataset.tid ? null : r.dataset.tid; hl(); }; });
        hl();
        host.querySelectorAll(".nt-stk").forEach(function (b) { b.onclick = function () { if (b.dataset.code && window.KROpen) KROpen(b.dataset.code); }; });
      };
      var done = function (n) { draw(n); fin(function () { if (date) { var a = document.getElementById("nt-art"); if (a) window.scrollTo(0, a.getBoundingClientRect().top + window.scrollY - 70); } else window.scrollTo(0, 0); }); };
      if (!IX.days[k] || !IX.days[k].note || !art(k, id)) return done(NT[k] || null);
      if (NT[k]) return done(NT[k]);
      host.innerHTML = '<div class="loading">불러오는 중…</div>';
      get("data/kr/trade/notes/" + k + ".json").then(function (n) { NT[k] = n; done(n); }).catch(function () { done(null); });
    };
    if (IX) return run();
    host.innerHTML = '<div class="loading">불러오는 중…</div>';
    get("data/kr/trade/notes/index.json").then(function (d) { IX = d; run(); }).catch(function (e) { host.innerHTML = '<div class="x-empty">현재 상황 자료를 못 불러왔습니다(' + esc(e.message) + ")</div>"; });
  }
  window.NOTE = { theme: theme };
})();
