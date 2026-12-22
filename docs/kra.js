/* kra.js — 200억 「한국 전 종목」 탭(#kra). 2026-12-12 사용자: 「한국 전 종목 탭이 있으면 보기 편하겠지 … 일본기업처럼」.
   코스피·코스닥 보통주 전부(ETF·ETN·스팩·우선주 제외). 데이터: data/kr/all/index.json(tools/build_kr_all.py, 평일 장 마감 후).
   판: 전 종목 · ★ · 신고가 · 신고가 근접 · 200일선 돌파 · 턴어라운드 · 정배열 · 급등 · 흑자 전환 · 이익 급증.
   종목을 누르면 트레이딩과 같은 기업 창(app.js KROpen — 개요·주가·재무·상대강도). */
(function () {
  "use strict";
  var D = null, host = null;
  var FAV = {};
  function readFav() { try { FAV = JSON.parse(localStorage.getItem("kr-fav") || "{}"); } catch (e) { FAV = {}; } }   // 한국 스크리닝과 같은 저장소 — 쓰기 전에 다시 읽어 서로 지우지 않게
  readFav(); window.addEventListener("storage", function (e) { if (e.key === "kr-fav") { readFav(); if (D && host && /^#kra/.test(location.hash)) rerender(1); } });
  var BOARDS = [
    { k: "all", t: "전 종목", f: function () { return true; }, note: "코스피·코스닥 보통주 전부(ETF·ETN·스팩·우선주 제외). 종목을 누르면 기업 창(개요·1년 주가·분기·연간 실적·지수 대비 상대강도)." },
    { k: "amt", t: "거래대금 상위", f: function () { return true; }, note: "그날 거래대금(장 마감 기준) 큰 순. 위 칸에서 전체 · 코스피 · 코스닥을 바꿔 봅니다. 순위 옆 막대 = 그 시장 거래대금에서 차지하는 비중." },
    { k: "fav", t: "★ 즐겨찾기", f: function (o) { return FAV[o.c]; }, note: "☆ 를 누른 종목(이 브라우저에 저장)." },
    { k: "nh", t: "신고가", f: function (o) { return o.nh; }, note: "최근 5거래일 안에 52주 신고가(고가 기준)를 새로 쓴 종목." },
    { k: "near", t: "신고가 근접", f: function (o) { return !o.nh && o.off != null && o.off >= -10; }, note: "52주 최고가에서 10% 이내(신고가 종목 제외)." },
    { k: "x200", t: "200일선 돌파", f: function (o) { return o.x200; }, note: "최근 20거래일 안에 종가가 200일 지수이동평균(EMA) 아래에서 위로 올라선 종목. 돌파한 날이 최근인 순." },
    { k: "turn", t: "턴어라운드", f: function (o) { return o.turn; }, note: "최근 52주 안에 20·60·120일선이 역배열이었다가 지금 정배열로 바뀐 종목." },
    { k: "al5", t: "정배열", f: function (o) { return o.al5; }, note: "5>10>20>60>120일선(단순이동평균) 정배열 = 장기 상승 추세가 완성된 종목." },
    { k: "up8", t: "급등 +8%↑", f: function (o) { return (o.d1 || 0) >= 8; }, note: "그날 +8% 이상 오른 종목(29.5% 이상은 상한가 표시)." },
    { k: "tb", t: "흑자 전환", f: function (o) { return o.fos === "흑전"; }, note: "최근 분기 영업이익이 1년 전 같은 분기 적자에서 흑자로 돌아선 종목(네이버 재무 요약)." },
    { k: "og", t: "이익 급증", f: function (o) { return o.fog != null && o.fog >= 30; }, note: "최근 분기 영업이익 YoY +30% 이상." }
  ];
  var SORTS = [["mc", "시가총액"], ["d1", "오늘 등락"], ["w1", "1주"], ["m1", "1개월"], ["ytd", "연초 대비"], ["off", "고점과 가까운 순"], ["e200", "200일선 위로 먼 순"],
    ["amt", "거래대금"], ["vr", "거래량 배수"], ["frg", "매출 성장"], ["fog", "영업이익 성장"], ["fopm", "영업이익률"], ["fper", "PER 낮은 순"], ["fpbr", "PBR 낮은 순"]];
  var V = { b: "all", m: "", min: 0, sec: "", q: "", sort: "mc", n: 200 };
  try { var b0 = localStorage.getItem("kra-board"); if (BOARDS.some(function (x) { return x.k === b0; })) { V.b = b0; if (b0 === "amt") V.sort = "amt"; } } catch (e) {}

  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }
  function getJSON(p) { return fetch(p + "?t=" + Date.now(), { cache: "no-cache" }).then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); }); }
  function cls(v) { return v == null ? "na" : v > 0 ? "up" : v < 0 ? "dn" : ""; }
  function pct(v, d) { if (v == null || isNaN(v)) return '<span class="na">—</span>'; return '<span class="' + cls(v) + '">' + (v > 0 ? "+" : v < 0 ? "−" : "") + Math.abs(v).toFixed(d == null ? 1 : d) + "%</span>"; }
  function won(v) { return v == null ? "—" : Math.round(v).toLocaleString("ko-KR"); }
  function eok(v) { if (!v) return "—"; return v >= 10000 ? (v / 10000).toFixed(v >= 100000 ? 0 : 1) + "조" : Math.round(v).toLocaleString("ko-KR"); }
  function ymd(s) { return s ? s.slice(4, 6) + "/" + s.slice(6, 8) : ""; }
  function opTxt(o) {
    if (o.fos === "흑전") return '<span class="up">흑전</span>';
    if (o.fos === "적전") return '<span class="dn">적전</span>';
    if (o.fos === "적지") return '<span class="na">적지</span>';
    return pct(o.fog);
  }
  function val(o, k) {
    if (k === "fper" || k === "fpbr") return o[k] > 0 ? -o[k] : -1e9;
    var v = o[k]; return v == null ? -1e9 : typeof v === "string" ? +v.replace(/\D/g, "") : v;
  }
  function badges(o) {
    return (o.nh ? '<i class="cb new">신고가</i>' : !o.nh && o.off != null && o.off >= -10 ? '<i class="cb near">근접</i>' : "") +
      (o.x200 ? '<i class="cb x2">200선 ' + ymd(o.x200) + "</i>" : "") + (o.turn ? '<i class="cb turn">턴</i>' : "") + (o.al5 ? '<i class="cb al">정배열</i>' : "") +
      ((o.d1 || 0) >= 29.5 ? '<i class="cb up">상한가</i>' : (o.d1 || 0) >= 8 ? '<i class="cb up">+8%</i>' : "");
  }

  var HASAMT = true;
  function render() {
    if (V.b === "amt" && !HASAMT) { V.b = "all"; V.sort = "mc"; }
    var it = D.items, q = V.q.trim().toLowerCase(), bd = BOARDS.filter(function (x) { return x.k === V.b; })[0];
    var all = Object.keys(it).map(function (c) { var o = it[c]; o.c = c; return o; });
    var inB = all.filter(bd.f);
    var base = inB.filter(function (o) { return (!V.m || o.m === V.m) && (!V.min || (o.mc || 0) >= V.min) && (!q || (o.n + " " + o.c + " " + o.s).toLowerCase().indexOf(q) >= 0); });
    var secs = {}, SG = {}; base.forEach(function (o) {
      if (!o.s) return; secs[o.s] = (secs[o.s] || 0) + 1;
      var g = SG[o.s] || (SG[o.s] = { mc: 0, w: 0, wm: 0, amt: 0, up: 0, dn: 0, top: null });
      g.mc += o.mc || 0; g.amt += o.amt || 0; if (o.d1 != null) { g.w += (o.mc || 0) * o.d1; g.wm += o.mc || 0; if (o.d1 > 0) g.up++; else if (o.d1 < 0) g.dn++; }
      var tk = HASAMT ? "amt" : "mc"; if (!g.top || (o[tk] || 0) > (g.top[tk] || 0)) g.top = o;
    });
    var sl = Object.keys(secs).sort(V.b === "amt" ? function (a, b) { return SG[b].amt - SG[a].amt; } : function (a, b) { return SG[b].mc - SG[a].mc; });
    if (V.sec && !secs[V.sec]) V.sec = "";
    var rows = base.filter(function (o) { return !V.sec || o.s === V.sec; });
    var key = V.b === "x200" && V.sort === "mc" ? "x200" : V.b === "turn" && V.sort === "mc" ? "turn" : V.sort;
    rows.sort(function (a, b) { return key === "x200" || key === "turn" ? String(b[key] || "").localeCompare(String(a[key] || "")) : val(b, key) - val(a, key); });
    var cnt = function (b) { return all.filter(b.f).length; };
    var head = '<header class="jhd"><div class="hd"><div class="jbrand"><div class="eyebrow">KRX · KOSPI · KOSDAQ · All Common Stocks</div>' +
      '<h1><span class="kanji">全</span>한국 전 종목<a class="calbtn" href="#trd">트레이딩 · 시장 추세 ›</a></h1>' +
      '<div class="sub">코스피·코스닥 보통주 ' + D.n.toLocaleString("ko-KR") + '곳 &nbsp;|&nbsp; ' + esc(D.asof.slice(0, 4) + "." + D.asof.slice(4, 6) + "." + D.asof.slice(6, 8)) + ' 마감 · 갱신 <span class="mono">' + esc(D.updated) + "</span> KST</div></div>" +
      '<div class="stats"><div class="stat"><b>' + all.filter(function (o) { return o.m === "KS"; }).length + '</b><span>코스피</span></div><div class="stat"><b>' + all.filter(function (o) { return o.m === "KQ"; }).length + '</b><span>코스닥</span></div>' +
      '<div class="stat"><b>' + all.filter(function (o) { return o.e200 != null && o.e200 > 0; }).length + '</b><span>200일선 위</span></div><div class="stat"><b>' + all.filter(function (o) { return o.nh; }).length + "</b><span>신고가</span></div></div></div></header>";
    var tabs = '<nav class="boards" id="kboards">' + BOARDS.map(function (b) { return '<button data-kb="' + b.k + '" aria-pressed="' + (b.k === V.b) + '">' + b.t + "<span>" + cnt(b).toLocaleString("ko-KR") + "</span></button>"; }).join("") + "</nav>";
    var nT = V.secAll ? sl.length : 16, tot = 0; sl.forEach(function (s) { tot += SG[s].amt; });
    var tile = function (s) {
      var g = SG[s], ch = g.wm ? g.w / g.wm : null;
      return '<button class="kr-tile' + (V.sec === s ? " on" : "") + '" data-ks="' + esc(s) + '" data-ch="' + (ch == null ? "" : ch.toFixed(2)) + '" aria-pressed="' + (V.sec === s) + '">' +
        '<span class="kt-n">' + esc(s) + '</span><span class="kt-v">' + (ch == null ? "—" : (ch > 0 ? "+" : ch < 0 ? "−" : "") + Math.abs(ch).toFixed(2) + "%") + "</span>" +
        '<span class="kt-m"><em>' + secs[s] + "종목 · ▲" + g.up + " ▼" + g.dn + "</em><em>" + (V.b === "amt" ? "거래 " + eok(g.amt) : "시총 " + eok(g.mc)) + "</em></span>" +
        (g.top ? '<span class="kt-t">' + esc(g.top.n) + " " + (g.top.d1 == null ? "" : (g.top.d1 > 0 ? "+" : g.top.d1 < 0 ? "−" : "") + Math.abs(g.top.d1).toFixed(1) + "%") + "</span>" : "") + "</button>";
    };
    var chips = '<section class="kr-sec" aria-label="업종"><div class="kr-sec-h"><b>업종 지도</b><span>색 = 그날 시총 가중 등락(빨강 상승 · 파랑 하락) · ' + (V.b === "amt" ? "거래대금" : "시총") + ' 큰 순 · 맨 아래 = 업종 안 ' + (HASAMT ? "거래대금" : "시총") + ' 1위</span>' +
      (V.sec ? '<button class="kr-sec-x" data-ks="">업종 해제 · ' + esc(V.sec) + " ✕</button>" : "") + "</div>" +
      '<div class="kr-tiles">' + sl.slice(0, nT).map(tile).join("") + "</div>" +
      (sl.length > 16 ? '<button class="kr-sec-more" id="ksecall">' + (V.secAll ? "접기" : "업종 " + sl.length + "개 전부 보기") + "</button>" : "") + "</section>";
    var amk = "";
    if (V.b === "amt") {
      var mt = function (m) { var a = 0, n = 0; all.forEach(function (o) { if (!m || o.m === m) { a += o.amt || 0; n++; } }); return [a, n]; };
      amk = '<div class="kr-amk" id="kamk">' + [["", "전체"], ["KS", "코스피"], ["KQ", "코스닥"]].map(function (v) { var t = mt(v[0]);
        return '<button data-v="' + v[0] + '" aria-pressed="' + (V.m === v[0]) + '"><em>' + v[1] + "</em><b>" + eok(t[0]) + '</b><small>' + (t[0] >= 10000 ? "" : "억 · ") + t[1].toLocaleString("ko-KR") + "종목</small></button>"; }).join("") + "</div>";
    }
    var ctl = '<div class="ctl"><div class="fld"><label for="ksort">정렬 기준</label><select id="ksort">' + SORTS.map(function (s) { return '<option value="' + s[0] + '"' + (V.sort === s[0] ? " selected" : "") + ">" + s[1] + "</option>"; }).join("") + "</select></div>" +
      '<div class="fld"><span>시장</span><div class="seg" id="kmk">' + [["", "전체"], ["KS", "코스피"], ["KQ", "코스닥"]].map(function (v) { return '<button data-v="' + v[0] + '" aria-pressed="' + (V.m === v[0]) + '">' + v[1] + "</button>"; }).join("") + "</div></div>" +
      '<div class="fld"><span>최소 시총</span><div class="seg" id="kmin">' + [[0, "전체"], [1000, "1천억↑"], [5000, "5천억↑"], [10000, "1조↑"], [100000, "10조↑"]].map(function (v) { return '<button data-v="' + v[0] + '" aria-pressed="' + (V.min === v[0]) + '">' + v[1] + "</button>"; }).join("") + "</div></div>" +
      '<div class="fld q"><label for="kq">검색</label><input type="search" id="kq" placeholder="종목명 · 코드 · 업종" value="' + esc(V.q) + '"></div>' +
      '<div class="count"><b>' + rows.length.toLocaleString("ko-KR") + "</b>개 종목</div></div>";
    var note = '<p class="stage-note">' + bd.note + "</p>";
    SEQ = rows.map(function (x) { return x.c; });
    var shown = rows.slice(0, V.n), mAmt = 0;
    if (V.b === "amt") all.forEach(function (x) { if (!V.m || x.m === V.m) mAmt += x.amt || 0; });
    var body = !rows.length ? '<div class="empty">' + (V.b === "fav" ? "아직 즐겨찾기가 없습니다 — 표의 ☆ 를 누르세요." : "조건에 맞는 종목이 없습니다.") + "</div>" :
      '<div class="tbl-wrap"><table class="con-t all-t kr-t"><thead><tr><th class="fv"></th>' + (V.b === "amt" ? '<th class="r">순위</th><th class="r">거래대금(억)</th>' : "") + '<th>종목</th><th>업종</th><th class="r">시총(억)</th><th class="r">종가</th><th class="r">오늘</th><th class="r">1주</th><th class="r">1개월</th><th class="r">연초</th>' +
      '<th class="r" title="52주 최고가 대비">고점<br>대비</th><th class="r" title="종가 ÷ 200일 지수이동평균 − 1">200일선<br>대비</th><th class="r">거래대금</th><th class="r" title="최근 실적 분기">분기</th><th class="r">매출<br>YoY</th><th class="r">영업이익<br>YoY</th><th class="r">OPM</th><th class="r">PER</th><th class="r">PBR</th><th>표시</th></tr></thead><tbody>' +
      shown.map(function (o, i) {
        var rk = V.b === "amt" ? '<td class="r mono kr-rk">' + (i + 1) + '</td><td class="r kr-amt"><b class="mono">' + eok(o.amt) + '</b><span class="kr-sh" data-w="' + Math.min(100, (o.amt || 0) / (mAmt || 1) * 100 * 8).toFixed(1) + '"><i></i></span><small>' + ((o.amt || 0) / (mAmt || 1) * 100).toFixed(1) + "%</small></td>" : "";
        return '<tr data-kc="' + esc(o.c) + '" tabindex="0" class="hasch"><td class="fv"><button type="button" class="star' + (FAV[o.c] ? " on" : "") + '" data-kf="' + esc(o.c) + '" title="즐겨찾기">' + (FAV[o.c] ? "★" : "☆") + "</button></td>" + rk +
          "<td><b>" + esc(o.n) + '</b> <span class="mono na">' + esc(o.c) + '</span><span class="kr-mk ' + o.m + '">' + (o.m === "KQ" ? "코스닥" : "코스피") + "</span></td>" +
          '<td class="sc">' + esc(o.s || "—") + '</td><td class="r mono">' + eok(o.mc) + '</td><td class="r mono">' + won(o.c0 != null ? o.c0 : o.c_) + "</td>" +
          '<td class="r">' + pct(o.d1) + '</td><td class="r">' + pct(o.w1) + '</td><td class="r">' + pct(o.m1) + '</td><td class="r">' + pct(o.ytd) + "</td>" +
          '<td class="r">' + pct(o.off) + '</td><td class="r">' + pct(o.e200) + '</td><td class="r mono">' + eok(o.amt) + "</td>" +
          '<td class="r mono na">' + esc((o.fq || "").replace(/^20(\d\d)\.(\d\d)$/, function (m, y, mm) { return y + "." + Math.ceil(+mm / 3) + "Q"; })) + '</td><td class="r">' + pct(o.frg) + '</td><td class="r">' + opTxt(o) + "</td>" +
          '<td class="r mono">' + (o.fopm == null ? "—" : o.fopm.toFixed(1) + "%") + '</td><td class="r mono">' + (o.fper == null ? "—" : o.fper < 0 ? "적자" : o.fper.toFixed(1)) + '</td><td class="r mono">' + (o.fpbr == null ? "—" : o.fpbr.toFixed(2)) + "</td>" +
          "<td>" + badges(o) + "</td></tr>";
      }).join("") + "</tbody></table></div>" + (rows.length > V.n ? '<button class="kr-more" id="kmore">' + Math.min(200, rows.length - V.n) + "개 더 보기 (" + V.n + " / " + rows.length.toLocaleString("ko-KR") + ")</button>" : "");
    host.innerHTML = '<div class="wrap" id="view">' + head + tabs + amk + chips + ctl + note + body + "</div>";
    bind();
  }
  function rerender(keepY) { var y = window.scrollY; render(); if (keepY) window.scrollTo(0, y); }
  function bind() {
    host.querySelectorAll("[data-kb]").forEach(function (b) { b.onclick = function () { var was = V.b; V.b = b.dataset.kb; V.n = 200;
      if (V.b === "amt") V.sort = "amt"; else if (was === "amt" && V.sort === "amt") V.sort = "mc"; try { localStorage.setItem("kra-board", V.b); } catch (e) {} rerender(1); }; });
    host.querySelectorAll("[data-ks]").forEach(function (b) { b.onclick = function () { V.sec = b.dataset.ks; V.n = 200; rerender(1); }; });
    host.querySelectorAll("#kamk button").forEach(function (b) { b.onclick = function () { V.m = b.dataset.v; V.n = 200; rerender(1); }; });
    var sa = host.querySelector("#ksecall"); if (sa) sa.onclick = function () { V.secAll = !V.secAll; rerender(1); };
    host.querySelectorAll(".kr-tile").forEach(function (t) {   // CSP: style 속성 대신 CSSOM 으로 색칠
      var v = t.dataset.ch === "" ? null : +t.dataset.ch; if (v == null) return;
      var a = Math.min(1, Math.abs(v) / 4);
      t.style.background = "color-mix(in srgb, " + (v > 0 ? "var(--k-cup)" : v < 0 ? "var(--k-cdn)" : "#6B7D95") + " " + Math.round(14 + a * 56) + "%, #111720)";
      if (a > 0.55) t.classList.add("hot");
    });
    host.querySelectorAll(".kr-sh").forEach(function (e) { e.firstChild.style.width = e.dataset.w + "%"; });
    host.querySelectorAll("#kmk button").forEach(function (b) { b.onclick = function () { V.m = b.dataset.v; V.n = 200; rerender(1); }; });
    host.querySelectorAll("#kmin button").forEach(function (b) { b.onclick = function () { V.min = +b.dataset.v; V.n = 200; rerender(1); }; });
    var so = host.querySelector("#ksort"); so.onchange = function () { V.sort = so.value; rerender(1); };
    var kq = host.querySelector("#kq"), tm = null;
    kq.oninput = function (ev) { clearTimeout(tm); if (ev && ev.isComposing) return; tm = setTimeout(function () { V.q = kq.value; V.n = 200; rerender(1); var n = host.querySelector("#kq"); n.focus(); n.setSelectionRange(n.value.length, n.value.length); }, 250); };
    kq.addEventListener("compositionend", function () { kq.oninput(); });   // 한글 조합이 끝난 뒤에만 다시 그림
    var mo = host.querySelector("#kmore"); if (mo) mo.onclick = function () { V.n += 200; rerender(1); };
    host.querySelectorAll("[data-kf]").forEach(function (b) {
      b.onclick = function (e) { e.stopPropagation(); var c = b.dataset.kf; readFav(); if (FAV[c]) delete FAV[c]; else FAV[c] = 1; try { localStorage.setItem("kr-fav", JSON.stringify(FAV)); } catch (er) {} rerender(1); };
    });
    host.querySelectorAll("[data-kc]").forEach(function (tr) {
      var go = function () { if (window.KROpen) window.KROpen(tr.dataset.kc); };
      tr.onclick = function (e) { if (e.target.closest("a,button")) return; go(); };
      tr.onkeydown = function (e) { if (e.key === "Enter") go(); };
    });
  }
  function route(h, app) {
    host = app;
    if (D) { if (!app.querySelector(".kr-t") && !app.querySelector("#kboards")) render(); else render(); return; }
    app.innerHTML = '<div class="loading">불러오는 중…</div>';
    getJSON("data/kr/all/index.json").then(function (d) {
      D = d;
      Object.keys(D.items).forEach(function (c) { var o = D.items[c]; o.c_ = o.c; });   // 종가(c)와 코드가 같은 이름이라 종가를 c_ 로 옮겨 둠
      HASAMT = Object.keys(D.items).some(function (c) { return D.items[c].amt > 0; });
      if (!HASAMT) BOARDS = BOARDS.filter(function (b) { return b.k !== "amt"; });   // 거래대금이 비어 온 날은 그 보기를 감춘다
      if (/^#kra/.test(location.hash)) render();
    }).catch(function (e) { app.innerHTML = '<div class="empty">한국 전 종목 자료를 못 불러왔습니다(' + esc(e.message) + ")</div>"; });
  }
  var SEQ = [];   // 지금 걸러진 순서 전부 — 기업 창 이전·다음(cobar.js)
  window.KRA = { route: route, seq: function () { return SEQ; } };
})();
