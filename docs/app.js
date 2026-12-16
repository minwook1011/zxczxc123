/* 일본 리포트 아카이빙(옛 실적발표스크리너) — 일본 탭.
 *  1단계: 실적 발표 기업 이름·티커만 모아 둔 목록
 *  2~4단계: VANTAGE 스크리너 같은 표 + 기업마다 둘째 줄(최근 10개 분기 매출·영업이익 성장률)
 *  어느 기업이든 누르면 오른쪽 패널(주가 1년·분기 실적·텔레 카드·리서치)
 * 데이터: data/jp/stage1.json · pipeline.json · qyoy.json · ret.json(주가 수익률) · ircall.json(IR 설명회) · research/index.json · co/<코드>.json
 * 주소: #jp/1 · #jp/2 · #jp/3 · #jp/4 · #jp/c/<코드> · #jps · #jps/c/<코드> · #room/watch|res|pre|mo · #us · #kr */
(function () {
  "use strict";
  var STAGES = [
    { n: 1, lab: "1단계 · 퀵", hint: "실적 발표 기업 전체" },
    { n: 2, lab: "2단계 · 리포트", hint: "볼 후보 — 실적 브리프" },
    { n: 3, lab: "3단계", hint: "텔레 3단계 기록" },
    { n: 4, lab: "4단계", hint: "텔레 4단계 기록" },
    { n: "m", lab: "월차", hint: "월차 리포트 — 12개월 월차·주가 겹쳐 보기 + 2단계 본문" },   // 2026-11-02 사용자
    { n: "o", lab: "오프라인 스터디", hint: "팀 대시보드 3단계 종목 — 팀 점수·코멘트 + 내 코멘트" },   // 2026-11-16 사용자
    { n: "n", lab: "new 진단", hint: "분기 자료에 처음 나온 시도 — 새 사업·같은 사업 안 새 시도, 분기마다 단계 추적" }   // 2026-12-13 사용자
  ];
  function stg(n) { return STAGES.filter(function (s) { return s.n === n; })[0] || STAGES[1]; }
  function moDocs() {   // 월차 리포트(research/index.json 의 "m") — 최신 먼저
    return Object.keys((S.res && S.res.items) || {}).map(function (c) {
      var r = S.res.items[c].m;
      return r && r.status === "완료" && r.html ? { c: c, n: (S.cos[c] && (S.cos[c].tn || S.cos[c].n)) || String(r.title || "").replace(/\s*(월차|기업분석|실적 브리프).*$/, "") || c, kind: "월차 리포트", date: r.written || "", title: r.title || "", sum: r.verdict || "", html: r.html } : null;
    }).filter(Boolean).sort(function (a, b) { return a.date < b.date ? 1 : a.date > b.date ? -1 : 0; });
  }
  var NOTE = {
    1: "텔레그램 1단계 카드에 올라온 회사를 이름과 티커만 모았습니다. 누르면 주가와 실적이 열립니다. 텔레그램 1단계 카드에서 [볼 후보]를 누르면 2단계로 올라갑니다.",
    2: "텔레 2단계에 올라온 회사마다 실적 브리프를 바로 써서 붙입니다(3·4단계로 간 회사도 여기 남음). 둘째 줄은 최근 10개 분기의 매출액·영업이익(억엔)과 YoY(전년 같은 분기 대비 %)입니다. 분기 이름 위 노란 '인수' = 그 분기부터 인수한 회사가 실적에 더해짐.",
    3: "텔레 3단계로 간 회사와 팀 대시보드 3단계 종목(오프라인 스터디 탭과 같은 목록)입니다. 리포트는 2단계 실적 브리프를 봅니다.",
    4: "텔레 4단계로 간 회사 기록입니다. 다 같이 보고 살지 말지 정합니다."
  };
  var EMPTY = {
    2: "1단계 카드에서 [볼 후보]를 누르면 이곳으로 옵니다.",
    3: "텔레 2단계 카드에서 [3단계로]를 누르면 이곳에 기록됩니다.",
    4: "텔레 4단계로 간 회사가 이곳에 기록됩니다."
  };
  var GRADE_UP = { "서프라이즈": 1, "양호": 1, "호조": 1 }, GRADE_DN = { "부진": 1, "쇼크": 1, "미달": 1 };
  var S = { cos: {}, list: [], qy: {}, fs: {}, bm: {}, mo: {}, res: { items: {} }, pdf: { items: {} }, xl: {}, ret: { items: {} }, room: { watch: [], docs: [] }, roomTab: "watch", stage: 1, q: "", sort: "mc", dir: -1, view: "day", day: null };
  var app = document.getElementById("app");

  /* ---------- 도우미 ---------- */
  function getJSON(p) { return fetch(p, { cache: "no-cache" }).then(function (r) { if (!r.ok) throw new Error(p + " " + r.status); return r.json(); }); }
  function getText(p) { return fetch(p, { cache: "no-cache" }).then(function (r) { if (!r.ok) throw new Error(p + " " + r.status); return r.text(); }); }
  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }
  function num(v, d) { return v == null || isNaN(v) ? "—" : (+v).toLocaleString("ko-KR", { minimumFractionDigits: d || 0, maximumFractionDigits: d || 0 }); }
  function pctTxt(v) { if (v == null || isNaN(v)) return "—"; var a = Math.abs(v); return (v > 0 ? "+" : v < 0 ? "−" : "") + (a >= 1000 ? num(a) : a.toFixed(1)) + "%"; }
  function pct(v) { return '<span class="' + (v > 0 ? "up" : v < 0 ? "dn" : "na") + '">' + pctTxt(v) + "</span>"; }
  function mcap(v) { return v == null ? "—" : v >= 10000 ? num(v / 10000, 2) + "조" : num(v, v < 100 ? 1 : 0); }
  function md(s) { var m = /^(\d{4})-(\d{2})-(\d{2})/.exec(s || ""); return m ? m[2] + "/" + m[3] : ""; }
  function gtag(g) { return g ? '<span class="tag ' + (GRADE_UP[g] ? "gu" : GRADE_DN[g] ? "gd" : "") + '">' + esc(g) + "</span>" : ""; }
  function annDate(ann, ref) {
    var m = /^(\d{1,2})\/(\d{1,2})/.exec(ann || ""); if (!m) return null;
    return (+(ref || "").slice(0, 4) || new Date().getFullYear()) + "-" + ("0" + m[1]).slice(-2) + "-" + ("0" + m[2]).slice(-2);
  }
  function section(card, t) { var s = ((card && card.sections) || []).filter(function (x) { return x.t.indexOf(t) === 0; })[0]; return s ? s.lines : []; }

  /* ---------- 데이터 합치기 ---------- */
  function build(s1, pipe, res) {
    var cos = {};
    /* 1단계 = 텔레그램 '1단계 · 알림'에 올라온 회사만(2026-10-22 사용자). VANTAGE 실적 자료는 그 회사의 숫자를 채우는 데만 쓴다 */
    var vt = {}; (s1.rows || []).forEach(function (r) { vt[r.c] = r; });
    /* 발표 예정(JPX) 회사는 1단계에 넣지 않는다 — 1단계 = 실적 발표로 올라온 기업만(2026-10-22 사용자) */
    Object.keys(pipe.companies || {}).forEach(function (c) {
      var t = pipe.companies[c], card = t.cards[String(t.stage)] || t.cards["1"] || {};
      var o = cos[c] || (cos[c] = Object.assign({}, vt[c] || {}, { c: c, n: t.n, d: (vt[c] && vt[c].d) || annDate(card.ann, card.date), stage: 1 }));
      o.tn = t.n; o.stage = t.stage; o.tg = t; o.card = card; o.pre = false;
      o.by = card.by || null;
      ["mc", "per", "rev", "op", "d1"].forEach(function (k) { if (o[k] == null && card[k] != null) o[k] = card[k]; });
      o.vr = card.vr; o.tags = card.tags; o.lens = card.lens;
      o.bm = section(card, "비즈니스 모델")[0] || "";
    });
    /* 2단계 리포트가 완료된 회사는 텔레 단계 목록에 없거나 1단계로 남아 있어도 2단계로 보인다 — 요청 목록으로 쓴 리포트,
       회사 컴퓨터가 꺼져 텔레 동기화가 멈춘 동안 쓴 리포트(2026-11-01 사용자) */
    Object.keys(res.items || {}).forEach(function (c) {
      var r = res.items[c]["2"];
      if (!r || r.status !== "완료" || !r.html) return;
      var o = cos[c];
      if (!o) {
        var v = vt[c] || {}, x = ((S.scr || {}).items || {})[c] || {}, q = ((S.qy || {})[c] || []).slice(-1)[0] || {};
        o = cos[c] = Object.assign({}, v, { c: c, n: v.n || (r.title || c).replace(/\s*기업분석$/, ""), d: v.d || r.ann || (r.written || "").slice(0, 10) || null, stage: 2, card: {}, pre: false, mc: v.mc != null ? v.mc : x.mc, per: v.per != null ? v.per : x.per, rev: v.rev != null ? v.rev : q.r, op: v.op != null ? v.op : q.o });
        o.tn = o.n;
      }
      if (o.stage < 2) o.stage = 2;
    });
    /* 팀 대시보드 3단계 종목(data/jp/study.json)을 3단계 탭으로(2026-11-16 사용자) — 사이트에 없던 회사는 새로 만든다 */
    ((S.study || {}).items || []).forEach(function (x) {
      var o = cos[x.c];
      if (!o) {
        var v = vt[x.c] || {}, sx = ((S.scr || {}).items || {})[x.c] || {}, q = ((S.qy || {})[x.c] || []).slice(-1)[0] || {};
        o = cos[x.c] = Object.assign({}, v, { c: x.c, n: x.n, d: v.d || (x.pub || "").slice(0, 10) || null, stage: 3, card: {}, pre: false,
          mc: v.mc != null ? v.mc : sx.mc, per: v.per != null ? v.per : sx.per, rev: v.rev != null ? v.rev : q.r, op: v.op != null ? v.op : q.o, bm: x.bm || "" });
        o.tn = o.n;
      }
      if (!(o.stage >= 3)) o.stage = 3;
      if (!o.by) o.by = x.by || null;
      o.study = x;
    });
    Object.keys(cos).forEach(function (c) { var o = cos[c]; o.res = (res.items || {})[c] || {}; o.up = o.lens ? o.lens.up : null; });
    return cos;
  }

  /* ---------- 머리·레일 ---------- */
  function counts() { var n = { 1: 0, 2: 0, 3: 0, 4: 0, m: S.res ? moDocs().length : 0, o: S.study ? S.study.items.length : "", n: S.newdx ? (S.newdx.items || []).length : "" }; S.list.forEach(function (o) { if (!o.pre) n[1]++; if (o.stage >= 2) n[2]++; if (stOf(o) >= 3) n[stOf(o)]++; }); if (S.res && S.res.items) n[2] = Object.keys(S.res.items).filter(function (c) { var r = S.res.items[c]["2"]; return r && r.status === "완료" && r.html; }).length; return n; }   /* 2단계 숫자 = 올라간 2단계 리포트 수(= 전체 리포트 수, 2026-11-17 사용자). 리포트 없는 회사는 세지 않음 */
  function head() {
    var n = counts();
    return '<header class="jhd"><div class="hd"><div class="jbrand">' +
      '<div class="eyebrow">Tokyo Stock Exchange · Earnings</div>' +
      '<a class="qp-back" href="#jp">‹ 분기 선택</a><h1><span class="kanji">決</span>일본 실적 <span class="qp-badge">' + esc(S.jrq || "3Q26") + '</span><a class="calbtn" href="#jpcal">실적 발표 일정 ›</a></h1>' +
      '<div class="sub">2단계에 올라온 회사의 실적 리포트를 쌓아 둡니다 &nbsp;|&nbsp; 실적 <span class="mono">' + esc(S.upd1) + "</span> · 텔레 <span class=\"mono\">" + esc(S.upd2) + "</span></div></div>" +
      '<div class="stats"><div class="stat"><b>' + n[2] + "</b><span>리포트</span></div></div></div></header>" +
      // 2→3→4단계만, 1단계 퀵은 일단 뺌(2026-10-27 사용자: 사이트 = 일본 리포트 아카이빙)
      '<nav class="rail"><div class="rail-in">' + [1, 2, 3].map(function (i, k) { return (k ? '<span class="rail-sep">›</span>' : "") + cat(STAGES[i], n); }).join("") +
      '<span class="rail-sep mo">|</span>' + cat(STAGES[4], n) + cat(STAGES[5], n) + cat(STAGES[6], n) +
      '<span class="rail-hint">' + esc(stg(S.stage).hint) + "</span></div></nav>";
  }
  function cat(s, n) {
    return '<a class="cat s' + s.n + '" href="#jp/' + s.n + '" aria-pressed="' + (S.stage === s.n) + '"><i>' + (s.n === "m" ? "月" : s.n === "o" ? "習" : s.n === "n" ? "新" : s.n) + "</i>" + esc(s.lab) + '<span class="n">' + n[s.n] + "</span></a>";
  }

  /* ---------- 1단계: 주간 실적 캘린더(월~금, 주 단위로 넘기기) ---------- */
  var WD = "일월화수목금토", SHOW = 12;
  function ymd(t) { return t.getFullYear() + "-" + ("0" + (t.getMonth() + 1)).slice(-2) + "-" + ("0" + t.getDate()).slice(-2); }
  function monday(d) { var t = new Date(d + "T00:00:00"); t.setDate(t.getDate() - ((t.getDay() + 6) % 7)); return ymd(t); }
  function addDays(d, n) { var t = new Date(d + "T00:00:00"); t.setDate(t.getDate() + n); return ymd(t); }
  function dot(d) { return (+d.slice(5, 7)) + "." + d.slice(8, 10); }
  function weekName(mon) { var th = new Date(addDays(mon, 3) + "T00:00:00"); return (th.getMonth() + 1) + "월 " + Math.ceil(th.getDate() / 7) + "주차"; }
  function stage1() {
    var q = S.q.trim().toLowerCase(), today = ymd(new Date());
    var rows = S.list.filter(function (o) { return o.d && (!q || [o.n, o.en, o.tn, o.c].join(" ").toLowerCase().indexOf(q) >= 0); });
    var weeks = {};
    rows.forEach(function (o) { var w = monday(o.d); (weeks[w] = weeks[w] || []).push(o); });
    var keys = Object.keys(weeks).sort();
    if (!S.week || (!weeks[S.week] && keys.length)) {
      var cur = monday(today);
      S.week = weeks[cur] ? cur : keys.filter(function (k) { return k <= cur; }).pop() || keys[0];
    }
    var wi = keys.indexOf(S.week), mon = S.week;
    var chips = keys.map(function (k) {
      return '<button data-week="' + k + '" aria-pressed="' + (k === mon) + '"' + (k === monday(today) ? ' class="now"' : "") + "><b>" + weekName(k) + "</b><span>" + dot(k) + "~" + dot(addDays(k, 4)) + " · " + weeks[k].length + "</span></button>";
    }).join("");
    var cols = [0, 1, 2, 3, 4].map(function (i) {
      var d = addDays(mon, i), list = (weeks[mon] || []).filter(function (o) { return o.d === d; });
      list.sort(function (a, b) { return (b.stage - a.stage) || (b.mc || 0) - (a.mc || 0); });
      var open = S.openDay === d, shown = open ? list : list.slice(0, SHOW);
      return '<section class="cal-col' + (d === today ? " today" : d < today ? " past" : "") + '"><header><b>' + dot(d) + "(" + WD[new Date(d + "T00:00:00").getDay()] + ")</b><span>" + list.length + "개</span></header>" +
        (list.length ? '<ul class="cal-list">' + shown.map(function (o) {
          return '<li><button data-c="' + esc(o.c) + '" class="' + (o.stage > 1 ? "s" + o.stage + " lv" : "") + '" title="' + esc((o.n || "") + (o.en && o.en !== o.n ? " (" + o.en + ")" : "")) + '">' +
            '<b class="tkr">' + esc(o.c) + '</b><span class="cnm">' + esc(o.n || o.en) + "</span>" +
            (o.stage > 1 ? '<i class="stg">' + o.stage + "단계</i>" : o.pre && o.est ? '<i class="pre">예상</i>' : "") + "</button></li>";
        }).join("") + "</ul>" : '<p class="cal-empty">발표 없음</p>') +
        (list.length > SHOW ? '<button class="more" data-day="' + d + '">' + (open ? "접기" : "+" + (list.length - SHOW) + "개 더 보기") + "</button>" : "") + "</section>";
    }).join("");
    return '<div class="ctl"><div class="fld q"><label for="q">검색</label><input type="search" id="q" placeholder="회사 이름 · 티커" value="' + esc(S.q) + '"></div>' +
      '<div class="count"><b>' + counts()[1] + "</b>개 기업 발표 · 예정 <b>" + S.list.filter(function (o) { return o.pre; }).length + "</b>개</div></div>" +
      '<p class="stage-note">' + NOTE[1] + "</p>" +
      '<div class="cal"><div class="weeks" id="weeks">' + chips + "</div>" +
      '<div class="wnav"><button data-step="-1"' + (wi <= 0 ? " disabled" : "") + '>‹ 이전 주</button><b>' + weekName(mon) + "</b><span>" + dot(mon) + " ~ " + dot(addDays(mon, 4)) + " · " + ((weeks[mon] || []).length) + '개</span><button data-step="0">이번 주</button><button data-step="1"' + (wi >= keys.length - 1 ? " disabled" : "") + ">다음 주 ›</button></div>" +
      '<div class="cal-grid">' + cols + "</div>" +
      '<p class="note">텔레그램 「1단계 · 알림」에 올라온 회사만 나옵니다. 3분마다 확인해서 새 카드가 오면 발표일 칸에 추가됩니다.</p></div>';
  }

  /* ---------- 2~4단계: 표 + 분기 성장률 줄 ---------- */
  var COLS = [
    { k: "rk", t: "#", cls: "l ns" }, { k: "c", t: "코드", cls: "l" }, { k: "n", t: "종목", cls: "l" },
    { k: "d", t: "발표" }, { k: "mc", t: "시총(억엔)" }, { k: "per", t: "PER" },
    { k: "rev", t: "매출 YoY" }, { k: "op", t: "영업이익 YoY" }, { k: "d1", t: "다음 날" }, { k: "vr", t: "거래량" },
    { k: "by", t: "올린 사람", cls: "l" }, { k: "res", t: "리서치", cls: "l ns" }
  ];
  function sorted(rows) {
    var k = S.sort, dir = S.dir;
    return rows.slice().sort(function (a, b) {
      var x = a[k], y = b[k];
      if (k === "n" || k === "c" || k === "d" || k === "by") { x = x || ""; y = y || ""; return dir * String(x).localeCompare(String(y)); }
      /* 값이 없는 회사는 맨 아래 코드 순 — 둘 다 없을 때 1을 돌려 순서가 새로고침마다 흔들리던 것(2026-11-12 사용자) */
      if (x == null && y == null) return String(a.c).localeCompare(String(b.c));
      if (x == null) return 1; if (y == null) return -1;
      return dir * (x - y) || String(a.c).localeCompare(String(b.c));
    });
  }
  function votes(L) {
    if (!L) return '<span class="na">—</span>';
    var v = ""; for (var i = 0; i < 5; i++) v += '<i class="' + (i < L.up ? "u" : i < L.up + L.down ? "d" : "") + '"></i>';
    return '<span class="votes">' + v + '</span><span class="up">' + L.up + '</span><span class="na"> · </span><span class="dn">' + L.down + "</span>";
  }
  function resTag(o) {
    var st = 2, r = o.res["2"];
    if (!r) return '<span class="tag">없음</span>';
    return r.status === "완료" ? '<span class="tag ok">' + st + "단계 완료</span>" : '<span class="tag wait">' + st + "단계 " + esc(r.status) + "</span>";
  }
  /* 성장률 칸 — 바탕만 파스텔, 글자는 진하게. 인수 분기는 숫자 그대로 + '인수' 표시 */
  function heat(v, t, m) {
    var mg = "", tip = "";
    if (t) return '<span class="hc ' + (t === "흑전" ? "p2" : "n2") + '"' + tip + ">" + t + mg + "</span>";
    if (v == null) return '<span class="hc na">—</span>';
    var c = v >= 30 ? "p3" : v >= 10 ? "p2" : v > 0 ? "p1" : v > -10 ? "n1" : v > -30 ? "n2" : "n3";
    return '<span class="hc ' + c + '"' + tip + ">" + pctTxt(v).replace("%", "") + mg + "</span>";
  }
  function amt(v) { return '<span class="hc v">' + (v == null ? "—" : num(v, Math.abs(v) < 100 ? 1 : 0)) + "</span>"; }
  /* 주가 수익률 1D~12M — 기간마다 색 기준이 다르다(짧을수록 작은 움직임도 진하게) */
  var RET = [["d1", "1D", [1, 3, 6]], ["d5", "5D", [2, 5, 10]], ["d7", "7D", [3, 7, 12]], ["m1", "1M", [4, 10, 18]], ["m3", "3M", [6, 15, 30]], ["m12", "12M", [10, 30, 60]]];
  function rline(c) {
    var r = (S.ret.items || {})[c];
    if (!r) return "";
    return '<div class="qbox rbox"><div class="qcap">주가 수익률 · ' + esc(md(r.d)) + " 종가 " + num(r.px, r.px < 100 ? 1 : 0) + "엔</div><div class=\"rl\">" +
      RET.map(function (x) { return '<span class="ql-p">' + x[1] + "</span>"; }).join("") +
      RET.map(function (x) {
        var v = r[x[0]], t = x[2];
        if (v == null) return '<span class="hc na">—</span>';
        var a = Math.abs(v), k = (v >= 0 ? "p" : "n") + (a >= t[2] ? 3 : a >= t[1] ? 2 : a >= t[0] ? 1 : 0);
        return '<span class="hc ' + k + '">' + pctTxt(v) + "</span>";
      }).join("") + "</div></div>";
  }
  /* 1년 주가 미니 차트(ret.json sp = 5거래일 간격 종가) — 2026-10-25 사용자: 수익률 상자 대신 3단계로 버튼 밑 빈칸에 */
  function spark(c) {
    var r = (S.ret.items || {})[c], p = r && r.sp;
    if (!p || p.length < 2) return "";
    var W = 104, H = 40, lo = Math.min.apply(null, p), hi = Math.max.apply(null, p), k = hi > lo ? hi - lo : 1;
    var pts = p.map(function (v, i) { return (i * W / (p.length - 1)).toFixed(1) + "," + (2 + (H - 4) * (1 - (v - lo) / k)).toFixed(1); }).join(" ");
    var ch = (p[p.length - 1] / p[0] - 1) * 100, cls = ch >= 0 ? "up" : "dn";
    return '<div class="spark ' + cls + '" title="최근 1년 주가(주간) · ' + esc(md(r.d)) + " 종가 " + num(r.px, r.px < 100 ? 1 : 0) + '엔"><svg viewBox="0 0 ' + W + " " + H + '" width="' + W + '" height="' + H + '" aria-hidden="true"><polyline points="' + pts + '"/></svg>' +
      '<span class="sp-l">1년 <b>' + pctTxt(Math.round(ch * 10) / 10) + "</b></span></div>";
  }
  /* 결산설명회(IR 콜) 일정 — 3단계로 버튼 밑 빈칸(2026-10-26 사용자, ircall.json · 평일 15:30·16:30·17:30 갱신) */
  function irc(c) {
    var x = ((S.irc || {}).items || {})[c], t = x && x.t;
    if (!t) return "";
    var d = /^\d{1,2}\/\d{1,2}/.test(t), p = t.split(" · ");
    return '<div class="irc' + (d ? " on" : "") + '" title="결산설명회(IR 콜)' + (x.src && /^https?:/.test(x.src) ? " · " + esc(x.src) : "") + '"><span>IR 설명회</span><b>' +
      esc(d ? p[0] : t === "없음" ? "없음" : "날짜 미확인") + "</b>" + (d && p[1] ? "<small>" + esc(p.slice(1).join(" · ")) + "</small>" : "") + "</div>";
  }
  function qline(c) {
    var q = (S.qy[c] || []).slice(-10);
    if (!q || !q.length) return '<div class="ql-empty">분기 성장률 자료 없음 — 다음 갱신 때 채웁니다</div>';
    var pad = []; for (var i = q.length; i < 10; i++) pad.push(null);
    var cells = pad.concat(q);
    function row(lab, f) { return "<span class=\"ql-l\">" + lab + "</span>" + cells.map(function (x) { return x ? f(x) : '<span class="hc na"></span>'; }).join(""); }
    // 분기 머리줄 = 회색 띠(2026-10-27 사용자: 가독성)
    var head = '<span class="ql-l qh">억엔</span>' + cells.map(function (x) { return '<span class="ql-p qh">' + (x ? (x.m ? '<i class="mgh" title="' + esc(x.m) + '">인수</i>' : "") + esc(x.p) : "") + "</span>"; }).join("");
    return '<div class="qbox"><div class="qcap">최근 10개 분기</div><div class="ql">' + head +
      row("매출액", function (x) { return amt(x.s); }) + row("YoY", function (x) { return heat(x.r, null, x.m); }) +
      row("영업이익", function (x) { return amt(x.op); }) + row("YoY", function (x) { return heat(x.o, x.ot, x.m); }) + "</div></div>" +
      (q.some(function (x) { return x.m; }) ? '<div class="ql-m">인수 = ' + esc(q.filter(function (x) { return x.m; }).map(function (x) { return x.m; }).filter(function (v, i, a) { return a.indexOf(v) === i; }).join(" · ")) + " — 그 분기부터 인수한 회사가 실적에 더해짐</div>" : "");
  }
  /* 오늘 날짜 — 한국 시각, 하루는 오전 6시에 바뀜(2026-10-22 사용자) */
  function todayKo() {
    var t = new Date(Date.now() + 9 * 3600000 - 6 * 3600000);
    return (t.getUTCMonth() + 1) + "월 " + t.getUTCDate() + "일 (" + "일월화수목금토"[t.getUTCDay()] + ")";
  }
  function cl(t) { return '<span class="cl">' + t + "</span>"; }
  /* 1·2·3·4 분류(4 = 보라, 2026-11-15 사용자 추가 — 저장된 기존 분류는 그대로) — 2단계 목록에서 회사마다 1(파랑)·2(초록)·3(빨강)을 매기면 그 순서(1→2→3→없음)로 정렬되고 이 브라우저에 저장(es-grade). 같은 번호를 다시 누르면 지움. 옛 「3단계로」 버튼은 없앰(2026-11-12 사용자) */
  function load(k) { try { return JSON.parse(localStorage.getItem(k) || "{}") || {}; } catch (e) { return {}; } }
  var GRADE = load("es-grade");
  function stOf(o) { return o.stage; }
  function grOf(c) { return GRADE[c] ? 5 - GRADE[c] : 9; }   // 4 → 3 → 2 → 1 → 분류 안 함 순으로 위에(2026-11-24 사용자)
  function byGrade(rows) { return rows.map(function (o, i) { return [o, i]; }).sort(function (a, b) { return grOf(a[0].c) - grOf(b[0].c) || a[1] - b[1]; }).map(function (x) { return x[0]; }); }
  function mehBtn(c) {
    var o = S.cos[c] || {}, g = GRADE[c] || 0;
    if (!(o.stage >= 2)) return "";
    return '<span class="picks grades">' + [1, 2, 3, 4].map(function (n) {
      return '<button type="button" class="gr g' + n + (g === n ? " on" : "") + '" data-pick="' + n + '" data-pc="' + esc(c) + '" aria-pressed="' + (g === n) + '" title="' + (g === n ? "다시 누르면 " + n + " 분류를 지웁니다" : n + "로 분류 — 목록에서 4·3·2·1 순서로 올라갑니다") + '">' + n + "</button>";
    }).join("") + "</span>";
  }
  /* 메모 — 2단계 목록 시총·PER 아래 작은 글씨 메모 칸, 이 브라우저에 저장(es-memo, 2026-11-12 사용자) */
  var MEMO = load("es-memo");
  (function () {   // 오프라인 스터디 내 코멘트를 2단계 메모와 한 칸으로(2026-11-16 사용자) — 따로 쓴 "o:<코드>" 는 합쳐 옮김
    var ch = false;
    Object.keys(MEMO).forEach(function (k) { if (k.indexOf("o:") !== 0) return; var c = k.slice(2); MEMO[c] = MEMO[c] ? MEMO[c] + "<br>" + MEMO[k] : MEMO[k]; delete MEMO[k]; ch = true; });
    if (ch) try { localStorage.setItem("es-memo", JSON.stringify(MEMO)); } catch (e) {}
  })();
  window.addEventListener("storage", function (e) { if (e.key === "es-memo") MEMO = load("es-memo"); });   // 다른 탭에서 쓴 메모를 바로 받음
  (function memoRestore() {   // 한 번만: 날짜별 사본에는 있는데 지금 없는 회사 메모를 되살림(덮어쓰기 버그로 사라진 것, 2026-11-17)
    try {
      if (localStorage.getItem("es-memo-restored-1117")) return;
      var ks = []; for (var i = 0; i < localStorage.length; i++) { var k = localStorage.key(i); if (/^es-memo-bak-/.test(k)) ks.push(k); }
      ks.sort().reverse(); var n = 0;
      ks.forEach(function (k) { var b = {}; try { b = JSON.parse(localStorage.getItem(k)) || {}; } catch (e) {} Object.keys(b).forEach(function (c) { if (!MEMO[c] && b[c]) { MEMO[c] = b[c]; n++; } }); });
      if (n) localStorage.setItem("es-memo", JSON.stringify(MEMO));
      localStorage.setItem("es-memo-restored-1117", String(n));
    } catch (e) {}
  })();
  /* 저장할 때마다 사본(es-memo-hist, 최근 200개 · 2분 안 연속 입력은 한 개로) + 파일 내보내기/불러오기(2026-11-17 사용자 — 메모는 절대 사라지면 안 됨) */
  function memoHist() {
    try {
      var h = JSON.parse(localStorage.getItem("es-memo-hist") || "[]"), now = Date.now(), raw = JSON.stringify(MEMO);
      if (h.length && h[h.length - 1].m === raw) return;
      if (h.length && now - h[h.length - 1].t < 120000) h[h.length - 1] = { t: now, m: raw }; else h.push({ t: now, m: raw });
      while (h.length > 200) h.shift();
      localStorage.setItem("es-memo-hist", JSON.stringify(h));
    } catch (e) {}
  }
  function memoAll() {   // 지금 메모 + 모든 사본에서 회사마다 가장 최근 글(지운 것도 남김 — 내보내기용)
    var all = {}, add = function (m) { Object.keys(m || {}).forEach(function (c) { if (m[c] && !all[c]) all[c] = m[c]; }); };
    add(load("es-memo"));
    try { JSON.parse(localStorage.getItem("es-memo-hist") || "[]").reverse().forEach(function (x) { add(JSON.parse(x.m)); }); } catch (e) {}
    try { var ks = []; for (var i = 0; i < localStorage.length; i++) { var k = localStorage.key(i); if (/^es-memo-bak-/.test(k)) ks.push(k); } ks.sort().reverse().forEach(function (k) { add(JSON.parse(localStorage.getItem(k))); }); } catch (e) {}
    return all;
  }
  document.addEventListener("click", function (e) {
    var b = e.target.closest && e.target.closest("[data-memoio]"); if (!b) return;
    if (b.dataset.memoio === "out") {
      var t = new Date(), d = t.getFullYear() + ("0" + (t.getMonth() + 1)).slice(-2) + ("0" + t.getDate()).slice(-2);
      var a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([JSON.stringify({ memo: load("es-memo"), all: memoAll(), grade: GRADE }, null, 1)], { type: "application/json" }));
      a.download = "메모백업-" + d + ".json"; document.body.appendChild(a); a.click(); a.remove();
    } else {
      var f = document.createElement("input"); f.type = "file"; f.accept = ".json,application/json";
      f.onchange = function () {
        var r = new FileReader(); r.onload = function () {
          try {
            var j = JSON.parse(r.result), src = j.memo || j, cur = load("es-memo"), n = 0;
            Object.keys(src).forEach(function (c) { if (src[c] && !cur[c]) { cur[c] = src[c]; n++; } });   // 비어 있는 칸만 채움 — 지금 메모는 안 덮어씀
            localStorage.setItem("es-memo", JSON.stringify(cur)); MEMO = cur; memoHist();
            alert("메모 " + n + "개를 불러왔습니다(이미 있는 메모는 그대로 둠)."); location.reload();
          } catch (x) { alert("메모 파일을 읽지 못했습니다."); }
        }; r.readAsText(f.files[0]);
      };
      f.click();
    }
  });
  (function memoBackup() {   // 메모 날짜별 사본(es-memo-bak-YYYY-MM-DD, 최근 14일) — 사라져도 되살릴 수 있게(2026-11-15 사용자)
    try {
      var raw = localStorage.getItem("es-memo"); if (!raw || raw === "{}") return;
      var t = new Date(), d = t.getFullYear() + "-" + ("0" + (t.getMonth() + 1)).slice(-2) + "-" + ("0" + t.getDate()).slice(-2);
      if (!localStorage.getItem("es-memo-bak-" + d)) localStorage.setItem("es-memo-bak-" + d, raw);
      var ks = []; for (var i = 0; i < localStorage.length; i++) { var k = localStorage.key(i); if (/^es-memo-bak-/.test(k)) ks.push(k); }
      ks.sort().slice(0, Math.max(0, ks.length - 14)).forEach(function (k) { localStorage.removeItem(k); });
    } catch (e) {}
  })();
  /* Ctrl+B 굵게(2026-11-15 사용자) — 칸을 글자 서식이 되는 편집 칸으로. 저장은 <b>·<br> 만 남긴 HTML(예전 글자 메모도 그대로 읽힘) */
  function memoHtml(v) { v = String(v || ""); return v.indexOf("<") < 0 ? esc(v).replace(/\n/g, "<br>") : v; }
  function memoClean(el) {   // 굵게·줄바꿈만 남기고 나머지 태그·속성은 버린다(붙여 넣은 서식 포함)
    var out = "";
    (function walk(n) {
      n.childNodes.forEach(function (k) {
        if (k.nodeType === 3) { out += esc(k.nodeValue); return; }
        if (k.nodeType !== 1) return;
        var t = k.tagName, fw = k.style && k.style.fontWeight, bold = t === "B" || t === "STRONG" || fw === "bold" || +fw >= 600;
        if (t === "BR") { out += "<br>"; return; }
        var blk = t === "DIV" || t === "P";
        if (blk && out && !/<br>$/.test(out)) out += "<br>";
        if (bold) out += "<b>"; walk(k); if (bold) out += "</b>";
      });
    })(el);
    return out.replace(/<b><\/b>/g, "").replace(/(<br>)+$/, "");
  }
  function memoIndent(out) {   // 커서가 있는 줄(<br>·줄 칸 사이) 맨 앞에 탭을 넣거나 뺀다 — 여러 줄을 고르면 고른 줄 모두
    var sel = window.getSelection(); if (!sel.rangeCount) return;
    var rg = sel.getRangeAt(0), root = rg.commonAncestorContainer;
    while (root && !(root.nodeType === 1 && root.hasAttribute("data-memo"))) root = root.parentNode;
    if (!root) return;
    var w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT | NodeFilter.SHOW_ELEMENT), n, starts = [], fresh = true;
    while ((n = w.nextNode())) {   // 줄마다 첫 글자 칸(줄의 시작 위치)을 모은다
      if (n.nodeType === 1) { if (n.tagName === "BR" || ((n.tagName === "DIV" || n.tagName === "P") && n !== root)) fresh = true; continue; }
      if (fresh) { starts.push(n); fresh = false; }
    }
    var lines = starts.filter(function (x) { return rg.intersectsNode(x) || x === rg.startContainer; });
    if (!lines.length) {   // 빈 줄·글자 칸 밖 — 커서 자리에 탭만
      if (!out) document.execCommand("insertText", false, "\t"); return;
    }
    var sc = rg.startContainer, so = rg.startOffset, ec = rg.endContainer, eo = rg.endOffset;
    lines.forEach(function (x) {
      if (out) {
        if (x.nodeValue.charAt(0) === "\t") { x.nodeValue = x.nodeValue.slice(1); if (x === sc) so = Math.max(0, so - 1); if (x === ec) eo = Math.max(0, eo - 1); }
      } else { x.nodeValue = "\t" + x.nodeValue; if (x === sc) so++; if (x === ec) eo++; }
    });
    try { var r2 = document.createRange(); r2.setStart(sc, Math.min(so, sc.nodeType === 3 ? sc.nodeValue.length : so)); r2.setEnd(ec, Math.min(eo, ec.nodeType === 3 ? ec.nodeValue.length : eo)); sel.removeAllRanges(); sel.addRange(r2); } catch (er) {}
  }
  function memoBox(c) { return '<div class="memo" contenteditable="true" role="textbox" aria-multiline="true" data-memo="' + esc(c) + '" data-ph="메모 (Ctrl+B 굵게 · Tab 들여쓰기)" aria-label="메모">' + memoHtml(MEMO[c]) + "</div>"; }
  function fitMemo() {}
  function togglePick(c, n) {
    n = +n;
    if (GRADE[c] === n) delete GRADE[c]; else GRADE[c] = n;
    try { localStorage.setItem("es-grade", JSON.stringify(GRADE)); } catch (e) {}
  }
  /* 오늘(한국 시각, 오전 6시에 바뀜) — YYYY-MM-DD */
  function kstYmd() { var t = new Date(Date.now() + 3 * 3600000); return t.toISOString().slice(0, 10); }
  function dlab(d) { return md(d) + "(" + "일월화수목금토"[new Date(d + "T00:00:00").getDay()] + ")"; }
  /* 2단계 = 2단계 이상 전부(리포트 목록) — 날짜별(기본)·전체(발표순). 3·4단계 = 텔레 기록(2026-10-25 사용자) */
  function vselHtml() {
    return '<div class="fld"><span>보기</span><div class="seg" id="vw">' + [["day", "날짜별"], ["all", "전체"]].map(function (v) {
      return '<button data-v="' + v[0] + '" aria-pressed="' + (S.view === v[0]) + '">' + v[1] + "</button>";
    }).join("") + "</div></div>";
  }

  /* ---------- 2단계 스크리닝 — 100억 사이트 일본 스크리너와 같은 표(2026-10-26 사용자). 2단계 이상 전부 누적, 숫자는 data/jp/scr.json(build_scr.py) ---------- */
  var SC = [
    { k: "mc", t: "시총(억엔)", s: "시가총액" }, { k: "rev", t: "매출(억엔)", s: "매출" }, { k: "revg", t: "매출성장", s: "매출성장률 (TTM YoY)" },
    { k: "py", t: "1Y", s: "주가수익률 (1년)" }, { k: "ytd", t: "YTD", s: "주가수익률 (YTD)" }, { k: "per", t: "PER", s: "PER (낮은 순)", lo: 1 },
    { k: "roe", t: "ROE", s: "ROE" }, { k: "opm", t: "OPM", s: "영업이익률" }, { k: "d", t: "실적발표", s: "실적발표 (최근 순)" }
  ];
  var FAV = load("es-fav");
  function scv(o, k) { var x = (S.scr.items || {})[o.c] || {}; return k === "d" ? o.d || null : k === "mc" ? (x.mc != null ? x.mc : o.mc) : k === "per" ? (x.per != null ? x.per : o.per) : x[k]; }
  /* 조건 검색 — '시총 1000억 이상, 매출성장 10% 이상, 영업이익률 15% 이상 순' */
  var SM = [["mc", /시총|시가총액/], ["revg", /매출\s*성장|성장률/], ["rev", /매출|규모/], ["ytd", /ytd|연초/i], ["py", /주가|상승률|수익률|1년/], ["per", /per/i], ["roe", /roe/i], ["opm", /영업이익률|opm|이익률/i]];
  function parseSmart(t) {
    var conds = [], sort = null;
    String(t || "").split(/[,，]|그리고/).forEach(function (part) {
      var p = part.trim(); if (!p) return;
      var m = SM.filter(function (x) { return x[1].test(p); })[0]; if (!m) return;
      var n = /(-?\d+(?:\.\d+)?)\s*(조|억|%)?/.exec(p.replace(/,/g, ""));
      if (n) {
        var v = +n[1]; if (m[0] === "mc" || m[0] === "rev") v = n[2] === "조" ? v * 10000 : v;
        conds.push({ k: m[0], v: v, lo: /이하|미만|아래|낮/.test(p) });
      }
      if (/순\s*$/.test(p)) sort = m[0];
    });
    return conds.length || sort ? { conds: conds, sort: sort } : null;
  }
  function scrQ(o) {
    var q = S.qy[o.c] || [], r = S.s1rows[o.c] || {}, cur = r.fy && r.p ? r.fy.slice(2, 4) + "." + r.p : null;
    var cells = q.slice(-10);   // 빈 칸으로 채우지 않음(2026-10-26 사용자)
    function row(lab, f) { return '<span class="ql-l">' + lab + "</span>" + cells.map(f).join(""); }
    if (!q.length) return '<div class="ql-empty">분기 자료 없음 — 다음 갱신 때 채웁니다</div>';
    // 실적발표 분기 = 세로 한 줄을 노란 네모로 감쌈(2026-10-27 사용자: ✓ 대신)
    function nw(h, x, k) { return x.p === cur ? h.replace('class="hc', 'class="hc nw ' + k) : h; }
    return '<div class="qbox sq"><div class="qcap">분기 YoY · %</div><div class="ql c' + cells.length + '">' +   // CSP가 인라인 style을 막으므로 칸 수는 클래스로

      row("", function (x) { var on = x.p === cur; return '<span class="ql-p' + (on ? " now nw nw-t" : "") + '">' + (on && o.d ? '<i class="qd">' + esc(md(o.d)) + "</i>" : "") + (x.m ? '<i class="mgh" title="' + esc(x.m) + '">인수</i>' : "") + esc(x.p) + "</span>"; }) +
      row("매출액", function (x) { return nw(heat(x.r, null, x.m), x, ""); }) + row("영업이익", function (x) { return nw(heat(x.o, x.ot, x.m), x, "nw-b"); }) + "</div></div>";
  }
  /* 스크리닝 둘째 줄 왼쪽 — 별·순번·코드·종목 칸 밑을 꽉 채우는 1년 주가(2026-10-26 사용자) */
  function bigSpark(c) {
    var r = (S.ret.items || {})[c], p = r && r.sp;
    if (!p || p.length < 2) return "";
    var W = 300, H = 80, lo = Math.min.apply(null, p), hi = Math.max.apply(null, p), k = hi > lo ? hi - lo : 1;
    var xy = p.map(function (v, i) { return [(i * W / (p.length - 1)).toFixed(1), (3 + (H - 6) * (1 - (v - lo) / k)).toFixed(1)]; });
    var ch = (p[p.length - 1] / p[0] - 1) * 100;
    return '<div class="bsp ' + (ch >= 0 ? "up" : "dn") + '" title="최근 1년 주가(주간) · ' + esc(md(r.d)) + " 종가 " + cur(r.px) + '"><svg viewBox="0 0 ' + W + " " + H + '" preserveAspectRatio="none" aria-hidden="true">' +
      '<polygon points="0,' + H + " " + xy.map(function (a) { return a.join(","); }).join(" ") + " " + W + "," + H + '"/><polyline points="' + xy.map(function (a) { return a.join(","); }).join(" ") + '"/></svg>' +
      '<span class="bsp-l">1년 <b>' + pctTxt(Math.round(ch * 10) / 10) + "</b> · " + esc(md(r.d)) + " " + cur(r.px) + "</span></div>";
  }
  /* 스크리닝 판 4개 — 표 · 신고가 · 신고가 근접 · 턴어라운드(2026-10-29 사용자). 판정은 data/jp/px/index.json(build_px.py, 매일 10:00·15:30) */
  var BOARDS = [
    { k: "q3", t: "3Q26 일본 스크리닝" },
    { k: "tbl", t: "스크리닝 표" },
    { k: "new", t: "신고가", f: function (p) { return p && p.new; }, note: "최근 5거래일 안에 52주 신고가(고가 기준)를 새로 쓴 종목." },
    { k: "near", t: "신고가 근접", f: function (p) { return p && p.near; }, note: "52주 최고가에서 15% 이내까지 올라온 종목(신고가 종목 제외)." },
    { k: "turn", t: "턴어라운드", f: function (p) { return p && p.turn; }, note: "최근 52주 안에 이동평균 20·60·120일이 역배열이었다가 지금 정배열로 바뀐 종목. 세로 점선이 바뀐 날. 차트는 2년치, 10일선도 함께." },
    { k: "jx", t: "전 종목 기준 통과" },   // 2026-12-11 사용자: 전 종목 실적 스크리닝 탭을 지우고 그 기준을 3Q26 일본 스크리닝 안으로
    { k: "up10", t: "10% 이상 상승" },   // 2026-12-11 사용자: 하루 10% 이상 오른 회사 — 달별로 쌓고 안에서 날짜별로
    { k: "fav", t: "★ 즐겨찾기 목록" }
  ];
  /* 즐겨찾기 목록 — ★ 종목을 내가 만든 목록에 나눠 담고 끌어서 옮김(2026-10-29 사용자). 이 브라우저에 저장(es-favg) */
  function loadFG(k) { try { var g = JSON.parse(localStorage.getItem(k) || "null"); if (g && g.length) return g; } catch (e) {} return [{ id: "u", n: "미분류", c: [] }]; }
  var FG = loadFG("es-favg");
  function saveFG() { try { localStorage.setItem(MK.fgk, JSON.stringify(FG)); } catch (e) {} }
  /* ---------- 미국 전체 종목 = 일본 스크리닝 탭과 같은 틀(2026-12-09 사용자: "미국 기업으로, 디자인만 저렇게", 클릭 패널도 똑같이).
     일본 스크리닝 화면 함수를 그대로 쓰고, 자료(S.list·S.q3·S.px …)와 단위만 시장별로 바꿔 끼운다. 미국 자료 = data/us/sc/(tools/build_us_sc.py) ---------- */
  var MKU = {
    jp: { m: "jp", cur: "엔", big: "억엔", ex: "TSE", favk: "es-fav", fgk: "es-favg", bk: "es-board", hash: "jps", co: "data/jp/co/", pxd: "data/jp/px/", xl: "data/jp/xlsx/" },
    us: { m: "us", cur: "달러", big: "억달러", ex: "US", favk: "us-fav", fgk: "us-favg", bk: "us-board", hash: "usa", co: "data/us/sc/co/", pxd: "data/us/sc/px/", xl: "data/us/xlsx/" },
    // 한국 스크리닝(#krs) = 같은 틀(2026-12-13 사용자: "그거 한국까지 해줘 일본이랑 똑같은 프레임으로"). 자료 data/kr/sc/(tools/build_kr_sc.py)
    kr: { m: "kr", cur: "원", big: "억원", ex: "KRX", favk: "kr-fav", fgk: "kr-favg", bk: "kr-board", hash: "krs", co: "data/kr/sc/co/", pxd: "data/kr/sc/px/", xl: "data/kr/xlsx/" }
  };
  var MK = MKU.jp, MKS = {};
  var MKK = ["list", "cos", "q3", "px", "scr", "qy", "fs", "ret", "s1rows", "res", "sec", "pdf", "xl", "bm", "mo", "irc", "board", "q", "q3s", "q3d", "q3f", "ssort", "sdir", "smart", "sq", "minmc", "favonly"];
  function usBlank(m) {
    var M = MKU[m || "us"], b = "q3"; try { b = localStorage.getItem(M.bk) || "q3"; } catch (e) {}
    return { list: [], cos: {}, q3: null, px: { items: {} }, scr: { items: {} }, qy: {}, fs: {}, ret: { items: {} }, s1rows: {}, res: { items: {} }, sec: { items: {} }, pdf: { items: {} }, xl: {}, bm: {}, mo: {}, irc: { items: {} },
      board: BOARDS.some(function (x) { return x.k === b; }) ? b : "q3", q: "", q3s: "d", q3d: -1, q3f: "sc", ssort: "mc", sdir: 0, smart: null, sq: "", minmc: 0, favonly: false, FAV: load(M.favk), FG: loadFG(M.fgk) };
  }
  function useMkt(m) {
    if ((S.mkt || "jp") === m) return;
    var cur = { FAV: FAV, FG: FG }; MKK.forEach(function (k) { cur[k] = S[k]; }); MKS[S.mkt || "jp"] = cur;
    var nx = MKS[m] || usBlank(m); MKK.forEach(function (k) { S[k] = nx[k]; }); FAV = nx.FAV; FG = nx.FG;
    S.mkt = m; MK = MKU[m]; window.MKCUR = m === "us" ? "$" : m === "kr" ? "원" : "엔";
  }
  function pdp(v) { return S.mode === "trd" || MK.m === "kr" ? 0 : MK.m === "us" ? 2 : v < 100 ? 1 : 0; }
  function cur(v) { return v == null ? "—" : S.mode === "trd" || MK.m === "kr" ? num(v, 0) + "원" : MK.m === "us" ? "$" + num(v, 2) : num(v, v < 100 ? 1 : 0) + "엔"; }
  function syncFG() {   // ★ 와 맞춤: 새 ★ 는 첫 목록 끝에, ★ 뺀 종목은 지움
    var seen = {};
    FG.forEach(function (g) { g.c = g.c.filter(function (c) { if (!FAV[c] || seen[c]) return false; seen[c] = 1; return true; }); });
    Object.keys(FAV).forEach(function (c) { if (!seen[c] && S.cos[c]) FG[0].c.push(c); });
    saveFG();
  }
  function favView() {
    syncFG();
    var n = FG.reduce(function (a, g) { return a + g.c.length; }, 0);
    return boardTabs() + '<p class="stage-note">★ 를 누른 종목이 여기 모입니다. 카드를 끌어 다른 목록으로 옮기거나 순서를 바꾸고, 목록 이름은 눌러서 고칩니다. 이 브라우저에 저장됩니다.</p>' +
      (n ? "" : '<div class="empty">아직 즐겨찾기가 없습니다 — 표나 카드의 ☆ 를 누르세요.</div>') +
      '<div class="fgwrap">' + FG.map(function (g, gi) {
        return '<section class="fg" data-g="' + esc(g.id) + '"><header><input class="fg-n" data-gn="' + esc(g.id) + '" value="' + esc(g.n) + '" aria-label="목록 이름"><span class="fg-k">' + g.c.length + "</span>" +
          (gi ? '<button type="button" class="fg-del" data-gdel="' + esc(g.id) + '" title="목록 지우기(종목은 첫 목록으로)">✕</button>' : "") + "</header>" +
          '<div class="fg-list pgrid" data-drop="' + esc(g.id) + '">' + g.c.map(function (c) { return S.cos[c] ? pcard(S.cos[c]) : ""; }).join("") +
          '<div class="fg-end">여기로 끌어 놓기</div></div></section>';
      }).join("") + '<button type="button" class="fg-add" id="fgadd">+ 목록 추가</button></div>';
  }
  function bindFav() {
    var drag = null;
    app.querySelectorAll(".fg-list .pcard").forEach(function (el) {
      el.setAttribute("draggable", "true");
      el.ondragstart = function (e) { drag = el.dataset.px; el.classList.add("dragging"); e.dataTransfer.effectAllowed = "move"; try { e.dataTransfer.setData("text/plain", drag); } catch (er) {} };
      el.ondragend = function () { el.classList.remove("dragging"); app.querySelectorAll(".drop-at").forEach(function (x) { x.classList.remove("drop-at", "after"); }); };
    });
    function spot(list, x, y) {   // 놓을 자리 = 커서에 가장 가까운 카드 앞(카드 오른쪽 절반이면 그 뒤)
      var cards = [].filter.call(list.querySelectorAll(".pcard"), function (c) { return c.dataset.px !== drag; }), best = null, bd = 1e9, after = false;
      cards.forEach(function (c) { var r = c.getBoundingClientRect(), cx = r.left + r.width / 2, cy = r.top + r.height / 2, d = Math.hypot(x - cx, y - cy); if (d < bd) { bd = d; best = c; after = x > cx; } });
      var end = list.querySelector(".fg-end").getBoundingClientRect();
      if (best && Math.hypot(x - (end.left + end.width / 2), y - (end.top + end.height / 2)) < bd) best = null;
      return { el: best, after: after };
    }
    app.querySelectorAll(".fg-list").forEach(function (list) {
      list.ondragover = function (e) {
        if (!drag) return; e.preventDefault();
        app.querySelectorAll(".drop-at").forEach(function (x) { x.classList.remove("drop-at", "after"); });
        var s = spot(list, e.clientX, e.clientY); (s.el || list.querySelector(".fg-end")).classList.add("drop-at"); if (s.el && s.after) s.el.classList.add("after");
      };
      list.ondrop = function (e) {
        e.preventDefault(); if (!drag) return;
        var s = spot(list, e.clientX, e.clientY), g = FG.filter(function (x) { return x.id === list.dataset.drop; })[0];
        FG.forEach(function (x) { x.c = x.c.filter(function (c) { return c !== drag; }); });
        var i = s.el ? g.c.indexOf(s.el.dataset.px) + (s.after ? 1 : 0) : g.c.length;
        g.c.splice(i, 0, drag); drag = null; saveFG(); rerender();
      };
    });
    app.querySelectorAll("[data-gn]").forEach(function (inp) {
      inp.onchange = function () { var g = FG.filter(function (x) { return x.id === inp.dataset.gn; })[0]; g.n = inp.value.trim() || g.n; saveFG(); };
      inp.onkeydown = function (e) { if (e.key === "Enter") inp.blur(); };
    });
    app.querySelectorAll("[data-gdel]").forEach(function (b) {
      b.onclick = function () { var i = FG.map(function (x) { return x.id; }).indexOf(b.dataset.gdel); if (i < 1) return; FG[0].c = FG[0].c.concat(FG[i].c); FG.splice(i, 1); saveFG(); rerender(); };
    });
    var add = document.getElementById("fgadd");
    if (add) add.onclick = function () { FG.push({ id: "g" + Date.now().toString(36), n: "새 목록 " + FG.length, c: [] }); saveFG(); rerender(); var ins = app.querySelectorAll("[data-gn]"); ins[ins.length - 1].focus(); ins[ins.length - 1].select(); };
  }
  S.mkt = "jp"; S.board = (function () { try { var b = localStorage.getItem("es-board"); return BOARDS.some(function (x) { return x.k === b; }) ? b : "q3"; } catch (e) { return "q3"; } })();
  function boardTabs() {
    var all = S.list.filter(inScr);
    if (!S.u10l && MK.m === "jp") { S.u10l = 1; getJSON("data/jp/px/up10.json").then(function (d) { S.u10 = d; if (S.mode === "jps") rerender(); }).catch(function () { S.u10 = { items: [] }; }); }
    return '<nav class="boards" id="boards">' + BOARDS.filter(function (b) { return (b.k !== "up10" && b.k !== "jx") || MK.m === "jp"; }).map(function (b) {
      var n = b.k === "jx" ? (S.jx ? Object.keys(S.jx.items || {}).filter(function (c) { return S.jx.items[c].st === "pass"; }).length : "") : b.k === "up10" ? (S.u10 ? up10Month(S.u10.items[0] ? S.u10.items[0].d.slice(0, 7) : "").length : "") : b.k === "q3" ? (MK.m === "jp" && S.jq === "4Q26" ? (S.q4 ? Object.keys(S.q4.items || {}).length : "") : S.q3 ? Object.keys(S.q3.items || {}).length : "") : b.k === "fav" ? all.filter(function (o) { return FAV[o.c]; }).length : b.f ? all.filter(function (o) { return b.f((S.px.items || {})[o.c]); }).length : all.length;
      return '<button data-board="' + b.k + '" aria-pressed="' + (S.board === b.k) + '">' + (b.k === "q3" && MK.m !== "jp" ? ((S.q3 && S.q3.cq) || "3Q26") + (MK.m === "kr" ? " 한국 스크리닝" : " 미국 스크리닝") : b.k === "q3" && S.jq === "4Q26" ? "4Q26 일본 스크리닝" : b.t) + "<span>" + n + "</span></button>";
    }).join("") + "</nav>";
  }
  /* 카드 차트 — 1년 종가(2거래일 간격). 신고가·근접 = 52주 고가 점선, 턴어라운드 = 20·60·120일선 + 바뀐 날 */
  function pchart(p, B) {
    var c = p.cl || [], W = 300, H = 200, all = c.slice();
    if (B === "turn") all = all.concat((p.m10 || []).filter(Boolean), (p.m20 || []).filter(Boolean), (p.m60 || []).filter(Boolean), (p.m120 || []).filter(Boolean));
    if (B !== "turn") all.push(p.hi);
    var lo = Math.min.apply(null, all), hi = Math.max.apply(null, all), k = hi > lo ? hi - lo : 1;
    function X(i) { return (i * W / Math.max(1, c.length - 1)).toFixed(1); }
    function Y(v) { return (6 + (H - 12) * (1 - (v - lo) / k)).toFixed(1); }
    function line(a, cls) { var pts = []; a.forEach(function (v, i) { if (v != null) pts.push(X(i) + "," + Y(v)); }); return '<polyline class="' + cls + '" vector-effect="non-scaling-stroke" points="' + pts.join(" ") + '"/>'; }
    var up = c[c.length - 1] >= c[0], g = "";
    g += '<polygon class="pa" points="0,' + H + " " + c.map(function (v, i) { return X(i) + "," + Y(v); }).join(" ") + " " + W + "," + H + '"/>';
    if (B !== "turn") g += '<line class="phi" vector-effect="non-scaling-stroke" x1="0" x2="' + W + '" y1="' + Y(p.hi) + '" y2="' + Y(p.hi) + '"/>';
    if (B === "turn") {
      g += line(p.m120 || [], "pm120") + line(p.m60 || [], "pm60") + line(p.m20 || [], "pm20") + line(p.m10 || [], "pm10");
      if (p.tix != null) g += '<line class="ptx" vector-effect="non-scaling-stroke" x1="' + X(p.tix) + '" x2="' + X(p.tix) + '" y1="0" y2="' + H + '"/>';
    }
    g += line(c, "pl");
    var gr = '<g class="pgr">' + [0.25, 0.5, 0.75].map(function (f) { var y = (H * f).toFixed(1); return '<line vector-effect="non-scaling-stroke" x1="0" x2="' + W + '" y1="' + y + '" y2="' + y + '"/>'; }).join("") + "</g>";
    return '<svg class="' + (up ? "up" : "dn") + '" viewBox="0 0 ' + W + " " + H + '" preserveAspectRatio="none" aria-hidden="true">' + gr + g + "</svg>" +
      '<i class="plast-d" data-y="' + (Y(c[c.length - 1]) / H * 100).toFixed(1) + '"></i>';
  }
  /* 카드 아래 분기 매출·영업이익 YoY 꺾은선(점선 + 동그라미) — 2026-11-18 사용자, 우선 반다이남코(7832)만 */
  var QYC_ON = { "7832": 1 };
  function ymd2(d) { return d ? d.slice(2, 4) + "." + d.slice(5, 7) + "." + d.slice(8, 10) : ""; }
  function pxSpan(p) {   // 카드 주가 차트 기간 — 처음 · 가운데 · 끝 날짜
    if (!p.d0 || !p.d) return null;
    var t0 = Date.parse(p.d0), t1 = Date.parse(p.d);
    return { t0: t0, t1: t1, a: p.d0, m: new Date((t0 + t1) / 2).toISOString().slice(0, 10), b: p.d };
  }
  function pcDx(p) { var sp = pxSpan(p); return sp ? '<div class="pc-dx"><span>' + ymd2(sp.a) + "</span><span>" + ymd2(sp.m) + "</span><span>" + ymd2(sp.b) + "</span></div>" : ""; }
  function yoyTxt(v) { return (v > 0 ? "+" : v < 0 ? "−" : "") + (Math.abs(v) >= 1000 ? Math.round(Math.abs(v) / 100) / 10 + "k" : Math.round(Math.abs(v))); }
  function qper(e) {   // "2026-09" → "26.07-09"
    if (!e) return "";
    var y = +e.slice(0, 4), m = +e.slice(5, 7), i = y * 12 + m - 1 - 2, y0 = Math.floor(i / 12), m0 = i % 12 + 1;
    return String(y0 % 100).padStart(2, "0") + "." + String(m0).padStart(2, "0") + "-" + String(m).padStart(2, "0");
  }
  function qyc(c, p, wide) {   // 카드 아래 — 최근 10분기(턴어라운드 넓은 카드는 16분기) YoY, 결산기 분기 같은 간격. 띠 = 위 주가 차트 기간
    var q = (S.qy[c] || []).slice(wide ? -16 : -10);
    if (q.length < 3) return "";   // 2026-11-18 사용자: 모든 카드에
    // y축 따로 — 매출은 왼쪽 눈금, 영업이익은 오른쪽 눈금(2026-11-23 사용자: 영업이익 폭이 커서 매출이 납작해짐)
    var W = wide ? 600 : 300, H = wide ? 78 : 96, L = 30, R = 62, T = 12, Bm = 26, CL = 120;
    function cl(v) { return v == null ? null : Math.max(-CL, Math.min(CL, v)); }
    var rg = {};
    ["r", "o"].forEach(function (key) {
      var vs = [0];
      q.forEach(function (x) { if (x[key] != null) vs.push(cl(x[key])); });
      var lo = Math.min.apply(null, vs), hi = Math.max.apply(null, vs), pad = Math.max(2, (hi - lo) * 0.06);
      rg[key] = { lo: lo < 0 ? lo - pad : 0, hi: hi + pad };
    });
    var st = (W - L - R) / (q.length - 1);
    function X(i) { return L + i * st; }
    function Y(v, key) { var g = rg[key]; return T + (g.hi - cl(v)) / ((g.hi - g.lo) || 1) * (H - T - Bm); }
    function ser(key, cls) {
      var pts = [], dots = "";
      q.forEach(function (x, i) {
        var v = x[key];
        if (v == null) return;
        pts.push(X(i).toFixed(1) + "," + Y(v, key).toFixed(1));
        dots += '<circle class="' + (Math.abs(v) > CL ? "out" : "") + '" cx="' + X(i).toFixed(1) + '" cy="' + Y(v, key).toFixed(1) + '" r="2.6"><title>' + esc(x.p) + " (" + esc(qper(x.e)) + ")" + (key === "r" ? " 매출 YoY " : " 영업이익 YoY ") + esc(pctTxt(v)) + "</title></circle>";
      });
      var ok = key === "r" ? "o" : "r", last = q[q.length - 1][key], ly = last == null ? 0 : Y(last, key) + 3.5, oth = q[q.length - 1][ok];
      if (last != null && oth != null && Math.abs(Y(last, key) - Y(oth, ok)) < 10) ly += (Y(last, key) <= Y(oth, ok) ? -5 : 5) * (key === "r" && Y(last, key) === Y(oth, ok) ? -1 : 1);
      var lab = last == null ? "" : '<text x="' + (W - R + 5) + '" y="' + ly.toFixed(1) + '">' + esc(yoyTxt(last) + "%") + "</text>";
      return '<g class="' + cls + '"><polyline points="' + pts.join(" ") + '"/>' + dots + lab + "</g>";
    }
    var band = "", sp = pxSpan(p || {});
    if (sp) {
      var ins = [];
      q.forEach(function (x, i) { var t = x.e ? Date.parse(x.e + "-28") : NaN; if (t >= sp.t0 && t <= sp.t1) ins.push(i); });
      if (ins.length) {
        var bx0 = Math.max(0, X(ins[0]) - st / 2), bx1 = Math.min(W - R + 4, X(ins[ins.length - 1]) + st / 2);
        band = '<rect class="bd" x="' + bx0.toFixed(1) + '" y="2" width="' + (bx1 - bx0).toFixed(1) + '" height="' + (H - Bm + 2) + '" rx="4"/><text class="bdt" x="' + ((bx0 + bx1) / 2).toFixed(1) + '" y="9" text-anchor="middle">위 주가 차트 기간</text>';
      }
    }
    var ax = [0, q.length - 1].map(function (i) {
      var x = q[i], an = i ? "end" : "start", xx = (i ? X(i) + 4 : X(i) - 4).toFixed(1);
      return '<text class="ax" text-anchor="' + an + '" x="' + xx + '" y="' + (H - 16) + '">' + esc(x.p) + '</text><text class="ax2" text-anchor="' + an + '" x="' + xx + '" y="' + (H - 6) + '">' + esc(qper(x.e)) + "</text>";
    }).join("");
    function tk(key, x, an) {   // 축 눈금 — 위·0·아래(0 과 겹치면 뺌)
      var g = rg[key], vs = [Math.round(g.hi), 0].concat(g.lo < 0 ? [Math.round(g.lo)] : []), out = "";
      vs.forEach(function (v, j) { var y = Y(v, key); if (j !== 1 && Math.abs(y - Y(0, key)) < 8) return; out += '<text class="tk" text-anchor="' + an + '" x="' + x + '" y="' + (y + 3).toFixed(1) + '">' + (v > 0 ? "+" : "") + v + "</text>"; });
      return '<g class="' + key + '">' + out + "</g>";
    }
    var zr = Y(0, "r").toFixed(1), zo = Y(0, "o").toFixed(1);
    var zl = '<line class="z r" x1="' + (L - 4) + '" x2="' + (W - R) + '" y1="' + zr + '" y2="' + zr + '"/>' + (Math.abs(zr - zo) > 1 ? '<line class="z o" x1="' + (L - 4) + '" x2="' + (W - R) + '" y1="' + zo + '" y2="' + zo + '"/>' : "") +
      tk("r", L - 6, "end");
    // 마우스 올리면 그 분기 매출·영업이익 YoY(2026-11-18 사용자)
    var hv = q.map(function (x, i) {
      var xx = X(i), rx = Math.max(0, xx - st / 2), rw = Math.min(W, xx + st / 2) - rx, left = xx > W / 2, tx = left ? xx - 112 : xx + 6;
      function ln(key, lab, y) { var v = x[key]; return '<text class="' + key + '" x="' + (tx + 6) + '" y="' + y + '">' + lab + " " + esc(v == null ? "—" : pctTxt(v)) + "</text>"; }
      var dt = ["r", "o"].map(function (key) { var v = x[key]; return v == null ? "" : '<circle class="hd ' + key + '" cx="' + xx.toFixed(1) + '" cy="' + Y(v, key).toFixed(1) + '" r="4.2"/>'; }).join("");
      return '<g class="hv"><rect class="hit" x="' + rx.toFixed(1) + '" y="0" width="' + rw.toFixed(1) + '" height="' + H + '"/><line class="gl" x1="' + xx.toFixed(1) + '" x2="' + xx.toFixed(1) + '" y1="2" y2="' + (H - Bm + 2) + '"/>' + dt +
        '<g class="tp"><rect x="' + tx.toFixed(1) + '" y="2" width="106" height="42" rx="4"/><text class="hq" x="' + (tx + 6) + '" y="14">' + esc(x.p) + " · " + esc(qper(x.e)) + "</text>" + ln("r", "매출", 26) + ln("o", "영업이익", 38) + "</g></g>";
    }).join("");
    return '<div class="pc-qy"><div class="pc-qyh"><b>분기 YoY</b><span class="r">매출</span><span class="o">영업이익</span><small>왼쪽 눈금 매출 · 오른쪽 영업이익 · ±' + CL + '% 밖은 빈 점</small></div>' +
      '<svg viewBox="0 0 ' + W + " " + H + '" aria-hidden="true">' + band + zl + tk("o", W, "end") +
      ser("r", "r") + ser("o", "o") + ax + hv + "</svg></div>";
  }
  function qyov(c, p) {   // 주가 차트 위에 겹침 — 차트 기간 안에 끝난 분기만, 점 = 분기가 끝난 달 말, 차트 아래쪽 띠(45~92%)에 따로 눈금
    var sp = pxSpan(p || {});
    if (!QYC_ON[c] || !sp) return "";
    var q = (S.qy[c] || []).filter(function (x) { if (!x.e) return false; x._t = Date.parse(x.e + "-28"); return x._t >= sp.t0 && x._t <= sp.t1; });
    if (q.length < 2) return "";
    var CL = 120, Y0 = 45, Y1 = 92;
    function cl(v) { return Math.max(-CL, Math.min(CL, v)); }
    var vs = [0];
    q.forEach(function (x) { if (x.r != null) vs.push(cl(x.r)); if (x.o != null) vs.push(cl(x.o)); });
    var lo = Math.min.apply(null, vs), hi = Math.max.apply(null, vs), k = (hi - lo) || 1;
    function X(t) { return (t - sp.t0) / (sp.t1 - sp.t0) * 100; }
    function Y(v) { return Y0 + (hi - cl(v)) / k * (Y1 - Y0); }
    var svg = "", ds = "";
    ["r", "o"].forEach(function (key) {
      var pts = [];
      q.forEach(function (x) {
        var v = x[key];
        if (v == null) return;
        pts.push(X(x._t).toFixed(2) + "," + Y(v).toFixed(2));
        var other = x[key === "r" ? "o" : "r"], up = other == null || cl(v) >= cl(other);
        ds += '<i class="ovd ' + key + (Math.abs(v) > CL ? " out" : "") + (up ? " up" : " dn") + '" data-x="' + X(x._t).toFixed(2) + '" data-y="' + Y(v).toFixed(2) + '" title="' + esc(x.p) + (key === "r" ? " 매출 YoY " : " 영업이익 YoY ") + esc(pctTxt(v)) + '"><b>' + esc(yoyTxt(v)) + "</b></i>";
      });
      svg += '<polyline class="' + key + '" vector-effect="non-scaling-stroke" points="' + pts.join(" ") + '"/>';
    });
    return '<div class="pc-ov"><svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true"><line vector-effect="non-scaling-stroke" x1="0" x2="100" y1="' + Y(0).toFixed(2) + '" y2="' + Y(0).toFixed(2) + '"/>' + svg + "</svg>" + ds +
      '<span class="pc-ovl"><em class="r">매출 YoY</em><em class="o">영업이익 YoY</em></span></div>';
  }
  function pcard(o) {
    var p = (S.px.items || {})[o.c] || {}, x = (S.scr.items || {})[o.c] || {}, mc = scv(o, "mc") != null ? scv(o, "mc") : ((((S.sec || {}).items || {})[o.c] || {}).mc != null ? S.sec.items[o.c].mc : p.mc), q = (S.qy[o.c] || []).slice(-1)[0] || {}, per = scv(o, "per"), B = S.board;
    var tag = B === "turn" ? "정배열 전환 " + md(p.turn) : B === "new" ? "52주 신고가 " + md(p.hid) : "고점 대비 " + pctTxt(p.off);
    if (B === "turn" && p.cl2) p = Object.assign({}, p, { cl: p.cl2, m10: p.a10, m20: p.a20, m60: p.a60, m120: p.a120, tix: p.tix2, d0: p.d02 });
    var mal = B === "turn" ? '<span class="pc-mal"><em class="m10">10일선</em><em class="m20">20일선</em><em class="m60">60일선</em><em class="m120">120일선</em></span>' : "";
    return '<div class="pcard" data-px="' + esc(o.c) + '" tabindex="0" role="button"><button type="button" class="star pc-star' + (FAV[o.c] ? " on" : "") + '" data-fav="' + esc(o.c) + '" aria-pressed="' + !!FAV[o.c] + '" title="즐겨찾기">' + (FAV[o.c] ? "★" : "☆") + "</button>" +
      '<div class="pc-ch">' + pchart(p, B) + mal + '<span class="pc-tag">' + esc(tag) + "</span></div>" + pcDx(p) +
      // 이름 · 티커 · 섹터, 오른쪽은 주가 대신 시가총액(2026-11-23 사용자)
      '<div class="pc-nm"><b>' + esc(o.n) + '<i class="pc-tk">' + esc(o.c) + "</i>" + (secOf(o.c) ? '<em class="pc-sec2">' + esc(secOf(o.c)) + "</em>" : "") + "</b><span>" + (mc == null ? "" : "시총 " + mcap(mc) + (mc >= 10000 ? MK.cur : MK.big)) + "</span></div>" +
      '<div class="pc-st"><span><i>YTD</i>' + pct(x.ytd) + "</span><span" + (q.p ? ' title="최근 분기 ' + esc(q.p) + ' 매출 YoY"' : "") + "><i>매출성장" + (q.p ? "<small>" + esc(q.p) + (q.e ? " <u>" + esc(qper(q.e)) + "</u>" : "") + "</small>" : "") + "</i>" + (q.r == null ? "—" : pct(q.r)) + "</span>" +
      "<span><i>PER</i>" + (per == null ? "—" : per < 0 ? '<b class="na">적자</b>' : per.toFixed(1)) + "</span></div>" + qyc(o.c, p, B === "turn") + "</div>";
  }
  /* ---------- 일본 주요 전 종목 — 100억 사이트 일본 종목 전부(2026-10-29 사용자). data/jp/pxall/index.json(build_pxall.py, 10:00·15:30 · 상한가는 19:00 카부탄도) ---------- */
  var ABOARDS = [
    { k: "all", t: "전 종목", f: function () { return true; }, note: "100억 사이트 일본 종목 + 일본 소비재 전 종목. 섹터를 골라 보고, 판(신고가·근접·턴·+8%)에 걸린 종목은 누르면 5년 차트." },
    { k: "fav", t: "★ 즐겨찾기", f: function () { return true; }, note: "☆ 를 누른 종목. 일본 스크리닝 탭의 ★ 와 같은 목록이고 이 브라우저에 저장됩니다." },
    { k: "new", t: "신고가", f: function (p) { return p.new; }, note: "최근 5거래일 안에 52주 신고가(고가 기준)를 새로 쓴 종목." },
    { k: "near", t: "신고가 근접", f: function (p) { return p.near; }, note: "52주 최고가에서 15% 이내(신고가 종목 제외)." },
    { k: "turn", t: "턴어라운드", f: function (p) { return p.turn; }, note: "최근 52주 안에 20·60·120일선이 역배열이었다가 지금 정배열. 세로 점선이 바뀐 날." },
    { k: "up", t: "상한가 · +8%↑", f: function (p) { return p.up; }, note: "그날 +8% 이상 오른 종목(장중 종가 기준 + 시간외 PTS). 카부탄 상승률 순위로 확인, ‘상한가’ 표시는 카부탄 ストップ高." }
  ];
  S.aboard = (function () { try { var b = localStorage.getItem("es-aboard"); return ABOARDS.some(function (x) { return x.k === b; }) ? b : "all"; } catch (e) { return "all"; } })();
  S.aq = ""; S.amin = 0; S.asort = "mc"; S.asec = "";
  /* 섹터 — data/jp/sectors.json(tools/sector.py, 2026-10-30 사용자). 종목마다 섹터 하나, 맨 앞 '전체' = 모든 섹터 */
  function secOf(c) { var t = S.sec || {}; return ((t.items || {})[c] || {}).s || (t.x || {})[c] || ""; }   // x = 100억 목록 밖 사이트 회사(JPX 업종)
  /* 최근·다음 실적 발표일 — 최근 = 카부탄 결산 발표일(ann.json, tools/build_ann.py)과 JPX 캘린더 중 늦은 날, 다음 = JPX 캘린더(cal.json)에서 오늘 뒤 첫 날 */
  function calIdx() {
    if (S.cidx) return S.cidx;
    var m = {}, dd = (S.cal || {}).days || {};
    Object.keys(dd).forEach(function (d) { dd[d].forEach(function (o) { (m[o.c] = m[o.c] || []).push([d, o.q]); }); });
    return (S.cidx = m);
  }
  function annOf(c) {
    var a = ((S.ann || {}).items || {})[c] || {}, t = kstYmd(), r = { ld: a.ld || "", lp: a.lp || "", nd: "", nq: "" };
    (calIdx()[c] || []).forEach(function (x) {
      if (x[0] <= t) { if (x[0] > r.ld) { r.ld = x[0]; r.lp = x[1] || ""; } }
      else if (!r.nd || x[0] < r.nd) { r.nd = x[0]; r.nq = x[1] || ""; }
    });
    return r;
  }
  function annTxt(d, q, t) { return d ? '<b class="mono">' + esc(dlab(d)) + "</b>" + (d === t ? '<i class="an-t">오늘</i>' : "") + (q ? "<small>" + esc(String(q).replace(/^\d\d\.(\d\d)-(\d\d)$/, function (m, x, y) { return +x + "~" + +y + "월"; })) + "</small>" : "") : '<span class="na">—</span>'; }
  function renderAll() {
    if (!S.pxa || !S.sec || !S.cal || !S.ann) {
      app.innerHTML = '<div class="loading">불러오는 중…</div>';
      Promise.all([S.pxa || getJSON("data/jp/pxall/index.json"), S.sec || getJSON("data/jp/sectors.json").catch(function () { return { sectors: [], items: {} }; }),
        S.cal || getJSON("data/jp/cal.json").catch(function () { return { days: {} }; }), S.ann || getJSON("data/jp/ann.json").catch(function () { return { items: {} }; })])
        .then(function (r) { S.pxa = r[0]; S.sec = r[1]; S.cal = r[2]; S.ann = r[3]; S.cidx = null; if (S.mode === "jpa") renderAll(); })
        .catch(function (e) { app.innerHTML = '<div class="empty">전 종목 자료를 못 불러왔습니다(' + esc(e.message) + ")</div>"; });
      return;
    }
    var it = S.pxa.items || {}, si = S.sec.items || {};
    var pool = Object.keys(si).length ? si : it;   // 전 종목 판 = sectors.json 1,389곳(판에 걸린 종목은 차트 자료를 덧붙임)
    var bd = ABOARDS.filter(function (x) { return x.k === S.aboard; })[0], q = S.aq.trim().toLowerCase(), isAll = bd.k === "all" || bd.k === "fav";
    var all = isAll ? Object.keys(pool).filter(function (c) { return bd.k === "all" || FAV[c]; }).map(function (c) { return Object.assign({ c: c }, si[c] || {}, it[c] || {}, { s: secOf(c), pa: !!it[c] }, annOf(c)); })
      : Object.keys(it).map(function (c) { return Object.assign({ c: c }, it[c], { s: secOf(c), pa: true }, annOf(c)); }).filter(bd.f);
    var base = all.filter(function (o) { return (!S.amin || (o.mc || 0) >= S.amin) && (!q || [o.n, o.en, o.c, o.cat, o.s].join(" ").toLowerCase().indexOf(q) >= 0); });
    var secs = (S.sec.sectors || []).filter(function (s) { return base.some(function (o) { return o.s === s; }); });
    if (S.asec && secs.indexOf(S.asec) < 0) S.asec = "";
    var rows = base.filter(function (o) { return !S.asec || o.s === S.asec; });
    var key = S.aboard === "up" && S.asort === "mc" ? "upv" : S.asort;
    function upv(o) { return o.up ? Math.max(o.up.day || -99, o.up.pts || -99) : -99; }
    rows.sort(function (a, b) { return key === "upv" ? upv(b) - upv(a) : key === "off" ? (b.off || -99) - (a.off || -99) : key === "turn" ? String(b.turn || "").localeCompare(String(a.turn || "")) : key === "per" ? ((a.per > 0 ? a.per : 1e9) - (b.per > 0 ? b.per : 1e9)) : key === "nd" ? String(a.nd || "9").localeCompare(String(b.nd || "9")) : key === "ld" ? String(b.ld || "").localeCompare(String(a.ld || "")) : (b[key] == null ? -1e9 : b[key]) - (a[key] == null ? -1e9 : a[key]); });
    var head = '<header class="jhd"><div class="hd"><div class="jbrand"><div class="eyebrow">Tokyo Stock Exchange · All Majors</div>' +
      '<h1><span class="kanji">全</span>일본 주요 전 종목<a class="calbtn" href="#jpcal">실적 발표 캘린더 ›</a></h1>' +
      '<div class="sub">100억 사이트 일본 종목 + 일본 소비재 ' + (S.pxa.n_universe || "—") + '개 전부 &nbsp;|&nbsp; 주가 <span class="mono">' + esc(S.pxa.updated || "") + '</span> · 카부탄 <span class="mono">' + esc(S.pxa.kabutan || "") + "</span></div></div>" +
      '<div class="stats"><div class="stat"><b>' + Object.keys(pool).length + '</b><span>전 종목</span></div><div class="stat"><b>' + Object.keys(it).length + "</b><span>판에 오른 종목</span></div></div></div></header>";
    var tabs = '<nav class="boards" id="aboards">' + ABOARDS.map(function (b) { var n = b.k === "all" ? Object.keys(pool).length : b.k === "fav" ? Object.keys(pool).filter(function (c) { return FAV[c]; }).length : Object.keys(it).filter(function (c) { return b.f(it[c]); }).length; return '<button data-ab="' + b.k + '" aria-pressed="' + (S.aboard === b.k) + '">' + b.t + "<span>" + n + "</span></button>"; }).join("") + "</nav>";
    var chips = '<nav class="secs" id="asecs" aria-label="섹터"><button data-sec="" aria-pressed="' + !S.asec + '">전체<span>' + base.length + "</span></button>" +
      secs.map(function (s) { return '<button data-sec="' + esc(s) + '" aria-pressed="' + (S.asec === s) + '">' + esc(s) + "<span>" + base.filter(function (o) { return o.s === s; }).length + "</span></button>"; }).join("") + "</nav>";
    var sorts = (isAll ? [["mc", "시가총액"], ["ytd", "YTD"], ["py", "1년 주가"], ["revg", "매출성장"], ["opm", "영업이익률"], ["per", "PER 낮은 순"], ["nd", "다음 실적 빠른 순"], ["ld", "최근 실적 최근 순"]]
      : [["mc", S.aboard === "up" ? "상승률" : "시가총액"], ["ytd", "YTD"], ["revg", "매출성장"], ["off", "고점과 가까운 순"]].concat(S.aboard === "turn" ? [["turn", "최근 전환 순"]] : [], [["nd", "다음 실적 빠른 순"], ["ld", "최근 실적 최근 순"]]));
    if (!sorts.some(function (s) { return s[0] === S.asort; })) S.asort = "mc";
    var ctl = '<div class="ctl"><div class="fld"><label for="asort">정렬 기준</label><select id="asort">' + sorts.map(function (s) { return '<option value="' + s[0] + '"' + (S.asort === s[0] ? " selected" : "") + ">" + s[1] + "</option>"; }).join("") + "</select></div>" +
      '<div class="fld"><span>최소 시총</span><div class="seg" id="amin">' + [[0, "전체"], [1000, "1천억엔↑"], [5000, "5천억엔↑"], [10000, "1조엔↑"]].map(function (v) { return '<button data-v="' + v[0] + '" aria-pressed="' + (S.amin === v[0]) + '">' + v[1] + "</button>"; }).join("") + "</div></div>" +
      '<div class="fld q"><label for="aq">검색</label><input type="search" id="aq" placeholder="종목명 · 코드 · 업종 · 섹터" value="' + esc(S.aq) + '"></div>' +
      '<div class="count"><b>' + rows.length + "</b>개 종목</div></div>";
    var note = '<p class="stage-note">' + bd.note + (isAll ? "" : " 카드를 누르면 5년 큰 차트(Alt+H 수평선 · Alt+T 추세선).") + "</p>";
    var today = kstYmd();
    function astar(c) { return '<button type="button" class="star' + (FAV[c] ? " on" : "") + '" data-afav="' + esc(c) + '" aria-pressed="' + !!FAV[c] + '" title="즐겨찾기">' + (FAV[c] ? "★" : "☆") + "</button>"; }
    function badges(o) { return o.pa ? (o.new ? '<i class="cb new">신고가</i>' : "") + (o.near ? '<i class="cb near">근접</i>' : "") + (o.turn ? '<i class="cb turn">턴</i>' : "") + (o.up ? '<i class="cb up">' + (o.up.stop ? "상한가" : "+8%") + "</i>" : "") : ""; }
    var body = !rows.length ? '<div class="empty">' + (bd.k === "fav" && !all.length ? "아직 즐겨찾기가 없습니다 — 전 종목 표나 카드의 ☆ 를 누르세요." : "조건에 맞는 종목이 없습니다.") + "</div>" : !isAll ? '<div class="pgrid">' + rows.map(acard).join("") + "</div>" :
      '<div class="tbl-wrap"><table class="con-t all-t"><thead><tr><th class="fv"></th><th>종목</th><th>섹터</th><th>최근 실적</th><th>다음 실적</th><th class="r">시총(억엔)</th><th class="r">YTD</th><th class="r">1년</th><th class="r">매출성장</th><th class="r">OPM</th><th class="r">PER</th><th>판</th><th></th></tr></thead><tbody>' +
      rows.map(function (o) {
        return "<tr" + (o.pa ? ' data-pa="' + esc(o.c) + '" class="hasch" tabindex="0"' : "") + '><td class="fv">' + astar(o.c) + "</td><td><b>" + esc(o.n || o.c) + '</b> <span class="mono na">' + esc(o.c) + "</span>" + (o.cat && o.cat !== o.s ? '<span class="jp">' + esc(o.cat) + "</span>" : "") + "</td>" +
          '<td class="sc">' + esc(o.s || "—") + '</td><td class="an">' + annTxt(o.ld, o.lp, today) + '</td><td class="an nx">' + annTxt(o.nd, o.nq, today) + '</td><td class="r mono">' + mcap(o.mc) + '</td><td class="r">' + (o.ytd == null ? "—" : pct(o.ytd)) + '</td><td class="r">' + (o.py == null ? "—" : pct(o.py)) + "</td>" +
          '<td class="r">' + (o.revg == null ? "—" : pct(o.revg)) + '</td><td class="r mono">' + (o.opm == null ? "—" : (+o.opm).toFixed(1) + "%") + '</td><td class="r mono">' + (o.per == null ? "—" : o.per < 0 ? "적자" : (+o.per).toFixed(1)) + "</td>" +
          "<td>" + badges(o) + '</td><td><a class="kbl" href="https://kabutan.jp/stock/?code=' + encodeURIComponent(o.c) + '" target="_blank" rel="noopener noreferrer">카부탄↗</a></td></tr>';
      }).join("") + "</tbody></table></div>";
    app.innerHTML = '<div class="wrap" id="view">' + head + tabs + chips + ctl + note + body + "</div>";
    dots();
    app.querySelectorAll("#aboards button").forEach(function (b) { b.onclick = function () { S.aboard = b.dataset.ab; try { localStorage.setItem("es-aboard", S.aboard); } catch (e) {} renderAll(); }; });
    app.querySelectorAll("#asecs button").forEach(function (b) { b.onclick = function () { S.asec = b.dataset.sec; renderAll(); }; });
    app.querySelectorAll("#amin button").forEach(function (b) { b.onclick = function () { S.amin = +b.dataset.v; renderAll(); }; });
    var so = document.getElementById("asort"); so.onchange = function () { S.asort = so.value; renderAll(); };
    var aq = document.getElementById("aq");
    function ago() { S.aq = aq.value; renderAll(); var n = document.getElementById("aq"); n.focus(); n.setSelectionRange(n.value.length, n.value.length); }
    typing(aq, ago);
    app.querySelectorAll("[data-pa]").forEach(function (el) {
      // 텔레 단계 밖이라도 2단계 리포트만 쓴 회사는 '리포트·재무'가 리포트를 바로 연다(2026-10-30 사용자: 마스그룹)
      function go() { var c = el.dataset.pa, o = it[c] || {}, inSite = S.cos[c], r = ((S.res.items || {})[c] || {})["2"], rep = r && r.status === "완료" && r.html;
        window.PXC && PXC.open(c, o.n || c, inSite ? function () { location.hash = "jp/c/" + c; } : rep ? function () { window.open(ver(r.html, r.written), "_blank", "noopener"); } : null, "data/jp/pxall/"); }
      el.onclick = function (e) { if (e.target.closest("a,button")) return; go(); }; el.onkeydown = function (e) { if (e.key === "Enter") go(); };
    });
    app.querySelectorAll("[data-afav]").forEach(function (b) {
      b.onclick = function (e) { e.stopPropagation(); var c = b.dataset.afav; if (FAV[c]) delete FAV[c]; else FAV[c] = 1; try { localStorage.setItem("es-fav", JSON.stringify(FAV)); } catch (er) {} var y = window.scrollY; renderAll(); window.scrollTo(0, y); };
    });
  }
  /* ---------- 일본 스몰캡 스크리닝(#jpsm) — 2026-12-04 사용자. 일본 상장사 전부 중 PER 15배 미만 · 시총 1,000억 엔 미만.
     목적: 턴어라운드 기업 찾기 → 나중엔 지표가 튈 때 사기. data/jp/small/index.json(tools/build_small.py) · 차트는 data/jp/small/<코드>.json 을 보일 때 받음 ---------- */
  var SMB = [
    { k: "all", t: "전체", f: function () { return true; }, note: "PER 15배 미만(회사 예상 기준) · 시총 1,000억 엔 미만인 일본 상장사 전부." },
    { k: "tb", t: "흑자 전환", f: function (o) { return o.tb; }, note: "최근 분기 영업이익이 흑자로 돌아선 회사(전년 같은 분기 적자, 또는 직전 2개 분기 연속 적자)." },
    { k: "op", t: "이익 급증", f: function (o) { var q = lastQ(o); return q && q[5] != null && q[5] >= 30; }, note: "최근 분기 영업이익 YoY +30% 이상." },
    { k: "rv", t: "매출 성장", f: function (o) { var q = lastQ(o); return q && q[2] != null && q[2] >= 10; }, note: "최근 분기 매출 YoY +10% 이상." },
    { k: "acc", t: "이익 가속", f: function (o) { var q = o.q || [], a = q[q.length - 1], b = q[q.length - 2]; return a && b && a[5] != null && b[5] != null && a[5] > 0 && a[5] - b[5] >= 20; }, note: "최근 분기 영업이익 YoY 가 직전 분기보다 20%p 이상 빨라진 회사." },
    { k: "fav", t: "★ 즐겨찾기", f: function (o) { return FAV[o.c]; }, note: "☆ 를 누른 종목(다른 탭 ★ 와 같은 목록)." }
  ];
  var SM = { b: "all", sec: "", q: "", sort: "mc", n: 60 };
  try { var smb0 = localStorage.getItem("es-smb"); if (SMB.some(function (x) { return x.k === smb0; })) SM.b = smb0; } catch (e) {}
  function lastQ(o) { var q = o.q || []; return q[q.length - 1]; }
  function eok(v) { return v == null ? "—" : num(v / 100, Math.abs(v) < 1000 ? 1 : 0); }   // 백만엔 → 억엔
  function smPct(v, st) {
    if (st === "흑전") return '<span class="up">흑전</span>';
    if (st === "적전") return '<span class="dn">적전</span>';
    if (st === "적지") return '<span class="na">적지</span>';
    return v == null ? '<span class="na">—</span>' : pct(v);
  }
  function smTable(o) {
    var q = o.q || [];
    if (!q.length) return '<div class="sm-t na">분기 실적 없음</div>';
    function hd(p) { return "<th>" + esc(p.slice(0, 2) + "." + p.slice(3)) + "</th>"; }
    function row(lab, f, cls) { return '<tr class="' + (cls || "") + '"><td>' + lab + "</td>" + q.map(function (r) { return "<td>" + f(r) + "</td>"; }).join("") + "</tr>"; }
    return '<table class="sm-t"><thead><tr><th>억엔</th>' + q.map(function (r) { return hd(r[0]); }).join("") + "</tr></thead><tbody>" +
      row("매출", function (r) { return eok(r[1]); }, "b") + row("YoY", function (r) { return smPct(r[2]); }, "y") +
      row("영업이익", function (r) { return '<span class="' + (r[3] < 0 ? "dn" : "") + '">' + eok(r[3]) + "</span>"; }, "b") +
      row("OPM", function (r) { return r[4] == null ? "—" : r[4].toFixed(1) + "%"; }, "m") +
      row("YoY", function (r) { return smPct(r[5], r[6]); }, "y") + "</tbody></table>";
  }
  function smMA(c, n) { var o = [], s = 0; for (var i = 0; i < c.length; i++) { s += c[i]; if (i >= n) s -= c[i - n]; o.push(i >= n - 1 ? s / n : null); } return o; }
  function smChart(d) {   // 2년 종가(2거래일 간격) + 10·20·60·120일선 — 일본 스크리닝 턴어라운드 카드와 같은 그림
    var c = d.c || [], m10 = smMA(c, 10), m20 = smMA(c, 20), m60 = smMA(c, 60), m120 = smMA(c, 120);
    var cut = Math.max(0, c.length - 490), idx = [];
    for (var i = cut; i < c.length; i += 2) idx.push(i);
    if (idx[idx.length - 1] !== c.length - 1) idx.push(c.length - 1);
    function pick(a) { return idx.map(function (i) { return a[i]; }); }
    var start = new Date(Date.parse(d.d1) - (c.length - 1 - cut) / 245 * 365 * 864e5).toISOString().slice(0, 10);
    var p = { cl: pick(c), m10: pick(m10), m20: pick(m20), m60: pick(m60), m120: pick(m120), d0: start, d: d.d1 };
    return { svg: pchart(p, "turn"), dx: pcDx(p) };
  }
  function smCard(o) {
    var q = lastQ(o) || [], tag = o.tb ? "흑자 전환 " + esc((q[0] || "").slice(0, 2) + "." + (q[0] || "").slice(3)) : "PER " + o.per.toFixed(1);
    return '<div class="pcard sm-card' + (o.tb ? " tb" : "") + '" data-sm="' + esc(o.c) + '"><button type="button" class="star pc-star' + (FAV[o.c] ? " on" : "") + '" data-smfav="' + esc(o.c) + '" aria-pressed="' + !!FAV[o.c] + '" title="즐겨찾기">' + (FAV[o.c] ? "★" : "☆") + "</button>" +
      '<div class="pc-ch" data-smch="' + esc(o.c) + '"><span class="pc-mal"><em class="m10">10일선</em><em class="m20">20일선</em><em class="m60">60일선</em><em class="m120">120일선</em></span><span class="pc-tag">' + tag + "</span></div><div class=\"sm-dx\"></div>" +
      '<div class="pc-nm"><b><a class="sm-kb" href="https://kabutan.jp/stock/finance?code=' + encodeURIComponent(o.c) + '" target="_blank" rel="noopener noreferrer">' + esc(o.n) + '</a><i class="pc-tk">' + esc(o.c) + "</i>" + (o.s ? '<em class="pc-sec2">' + esc(o.s) + "</em>" : "") + "</b><span>시총 " + mcap(o.mc) + "억엔</span></div>" +
      '<div class="pc-st"><span><i>YTD</i>' + (o.ytd == null ? "—" : pct(o.ytd)) + "</span><span><i>1년</i>" + (o.py == null ? "—" : pct(o.py)) + "</span><span><i>PER</i>" + o.per.toFixed(1) + "</span></div>" +
      smTable(o) + "</div>";
  }
  function smLazy() {
    var io = window.IntersectionObserver ? new IntersectionObserver(function (es) { es.forEach(function (e) { if (e.isIntersecting) { io.unobserve(e.target); smLoad(e.target); } }); }, { rootMargin: "300px" }) : null;
    app.querySelectorAll("[data-smch]").forEach(function (el) { if (io) io.observe(el); else smLoad(el); });
  }
  function smLoad(el) {
    var c = el.dataset.smch;
    (S.smc[c] ? Promise.resolve(S.smc[c]) : getJSON("data/jp/small/" + c + ".json")).then(function (d) {
      S.smc[c] = d;
      if (!d.c || d.c.length < 30) return;
      var r = smChart(d);
      el.insertAdjacentHTML("afterbegin", r.svg);
      var dx = el.parentNode.querySelector(".sm-dx"); if (dx) dx.outerHTML = r.dx;
      dots(el.parentNode);
    }).catch(function () {});
  }
  /* 스몰캡 = 일본 스크리닝(3Q26)과 같은 표(2026-12-11 사용자: 업종 묶음 빼고, 한국어 이름, 완전히 똑같이). data/jp/small/index.json(tools/build_small.py) */
  function smCq(lab) {   // "26.06-08" → 끝 달의 달력 분기 "3Q26"
    var m = /^(\d\d)\.(\d\d)-(\d\d)$/.exec(lab || ""); if (!m) return lab || "";
    var y = +m[1] + (+m[2] > +m[3] ? 1 : 0), e = +m[3];
    return Math.ceil(e / 3) + "Q" + ("0" + y).slice(-2);
  }
  function smAdapt(d) {
    var items = {}, cnt = {};
    Object.keys(d.items || {}).forEach(function (c) {
      var o = d.items[c], q = o.q || [], L = q[q.length - 1];
      var x = { n: o.n, cat: o.s, mc: o.mc, t1: o.t1, t3: o.t3, tw: o.tw, tm: o.tm, t3m: o.t3m, ty: o.ty != null ? o.ty : o.ytd, sp: o.sp, c3: o.c3, p0: o.p0, pd: o.pd, px: o.px, d: o.ld, pe: o.per };
      if (L) {
        x.h = q.slice(0, -1).map(function (r) { return [smCq(r[0]), r[2], r[5], r[6] && r[6] !== "적지" ? r[6] : r[6] === "적지" ? "적지" : null]; });
        x.cq = smCq(L[0]); x.r = L[2]; x.o = L[5]; x.ot = L[6] || null; x.opm = L[4]; x.per = L[0].replace(".", "년 ").replace("-", "~") + "월";
        if (q.length >= 5) x.opm0 = q[q.length - 5][4];
        cnt[x.cq] = (cnt[x.cq] || 0) + 1;
      }
      items[c] = x;
    });
    var cq = Object.keys(cnt).sort(function (a, b) { return cnt[b] - cnt[a]; })[0] || "3Q26";
    return { cq: cq, updated: d.updated, items: items };
  }
  function renderSmall() {
    if (!S.sm) {
      app.innerHTML = '<div class="loading">불러오는 중…</div>';
      getJSON("data/jp/small/index.json").then(function (d) { S.sm = d; S.smq = smAdapt(d); if (S.mode === "jpsm") renderSmall(); })
        .catch(function (e) { app.innerHTML = '<div class="empty">스몰캡 자료를 못 불러왔습니다(' + esc(e.message) + ")</div>"; });
      return;
    }
    var n = Object.keys(S.sm.items || {}).length, tb = Object.keys(S.sm.items || {}).filter(function (c) { return S.sm.items[c].tb; }).length;
    app.innerHTML = '<header class="jhd"><div class="hd"><div class="jbrand"><div class="eyebrow">Tokyo Stock Exchange · Small Cap Screening</div>' +
      '<h1><span class="kanji">小</span>일본 스몰캡 스크리닝 <span class="qp-badge">' + esc(S.smq.cq) + "</span></h1>" +
      '<div class="sub">PER ' + S.sm.rule.per_max + "배 미만 · 시총 " + num(S.sm.rule.mc_max) + '억 엔 미만 &nbsp;|&nbsp; 카부탄 · 야후 <span class="mono">' + esc(S.sm.updated) + "</span></div></div>" +
      '<div class="stats"><div class="stat"><b>' + num(n) + '</b><span>종목</span></div><div class="stat"><b>' + tb + "</b><span>흑자 전환</span></div></div></div></header>" +
      '<div class="wrap" id="view">' + q3View() + "</div>";
    bindView();
  }
  /* ---------- 일본 소비재 — 소형주까지 소비하는 모든 업종을 분류해 훑어보는 칸(2026-10-30 사용자). data/jp/consumer_all.json ---------- */
  S.ccat = ""; S.cq = "";
  /* 일본 주요 전 종목 실적 스크리닝(#jpx) — 다음 실적 시즌부터 전 종목에 돌릴 1단계 기준(2026-11-24 사용자). 지금은 기준만 */
  var JPX = {
    send: [["매출 성장", "당분기 매출 +20% 이상, 영업이익은 작년보다 안 줄어듦"],
      ["이익 성장", "당분기 영업이익 +30% 이상, 매출 +5% 이상"],
      ["성장 가속", "당분기 영업이익 +10~30%이고, 증가율이 직전 분기보다 20%p 이상 빨라짐"],
      ["턴어라운드", "매출 +10% 이상이면서 흑자 전환(전년 같은 분기, 또는 직전 2개 분기 연속 적자)"]],
    drop: ["매출 증가율과 영업이익 증가율이 둘 다 직전 분기보다 낮아진 회사", "매출이 2개 분기 연속 직전 분기보다 줄어든 회사",
      "당분기 GPM(매출총이익률) 20% 미만", "분기 영업이익 1억 엔 미만"],
    exc: ["SW 업종은 분기 매출 5억 엔 이상이면 봄"],
    sec: [["금융", "은행·증권·보험·기타 금융"], ["의약품", "제약·바이오"], ["철강", ""], ["펄프·종이", "제지·포장재"], ["목재", ""], ["화학", "반도체 소재 관련과 생활용품·화장품만 남김"]]
  };
  var JXS = { st: "pass", q: "", prev: false, sort: "d", n: 200 };
  var JXST = { pass: ["통과", "기준 충족 · 제외 조건 없음"], drop: ["충족했지만 제외", "발송 기준은 맞지만 제외 조건에 걸림"], none: ["기준 미달", "발송 기준 하나도 안 맞음"],
    exsec: ["제외 섹터", "금융·의약품·철강·펄프종이·목재·화학"], nodata: ["자료 없음", "결산단신 XBRL 을 못 읽음"], all: ["전체", ""] };
  var JXH = { 1: "① 매출 성장", 2: "② 이익 성장", 3: "③ 성장 가속", 4: "④ 턴어라운드" };
  var JXD = { a: "ⓐ 매출·이익 증가율 둘 다 둔화", b: "ⓑ 매출 2분기 연속 감소", c: "ⓒ GPM 20% 미만", d: "ⓓ 분기 영업이익 1억 엔 미만" };
  function ol(a, f) { return '<ol class="jx-ol">' + a.map(function (x) { return "<li>" + f(x) + "</li>"; }).join("") + "</ol>"; }
  /* 1단계 기준 상자 — 전 종목 기준 통과 칸과 3Q26 일본 스크리닝 첫 화면에 같이(2026-12-12 사용자) */
  function jxCrit(open) {
    return '<details class="jx-det"' + (open ? " open" : "") + '><summary>스크리닝 기준 보기</summary><div class="jx">' +
      '<section class="jx-c jx-send"><h3>1단계 발송 기준 <small>하나라도 맞으면 발송</small></h3>' + ol(JPX.send, function (x) { return "<b>" + esc(x[0]) + "</b> — " + esc(x[1]); }) + "</section>" +
      '<section class="jx-c jx-drop"><h3>제외 조건 <small>하나라도 해당하면 뺌</small></h3>' + ol(JPX.drop, esc) + '<h3 class="jx-h2">예외</h3>' + ol(JPX.exc, esc) + "</section>" +
      '<section class="jx-c jx-sec"><h3>제외 섹터</h3>' + ol(JPX.sec, function (x) { return "<b>" + esc(x[0]) + "</b>" + (x[1] ? " — " + esc(x[1]) : ""); }) + "</section>" +
      '<section class="jx-c"><h3>계산 방법</h3><p class="jx-n">회사마다 가장 최근 결산단신(XBRL)의 누계를 분기 단독으로 바꿔 계산합니다. 증가율은 전년 같은 분기 대비(YoY), "직전 분기보다 빨라짐·둔화"는 직전 분기의 YoY 와 비교. 분기 이름(3Q26)은 그 분기가 끝난 달의 달력 분기. 매일 새 결산단신이 올라온 회사만 다시 계산합니다.</p></section></div></details>';
  }
  function renderJpx() {
    var tgt = document.getElementById("jxv");
    if (!tgt) return;
    if (!S.jx) {
      getJSON("data/jp/jx.json").catch(function () { return { items: {} }; }).then(function (d) { S.jx = d; if (S.mode === "jps" && S.board === "jx") renderJpx(); else if (S.mode === "jps") { var bt = app.querySelector('[data-board="jx"] span'); if (bt) bt.textContent = Object.keys(d.items || {}).filter(function (c) { return d.items[c].st === "pass"; }).length; } });
      return;
    }
    var D = S.jx, it = D.items || {}, codes = Object.keys(it), q = JXS.q.trim().toLowerCase();
    var cnt = { all: codes.length }; codes.forEach(function (c) { var t = it[c].st; cnt[t] = (cnt[t] || 0) + 1; });
    var prevN = codes.filter(function (c) { return it[c].prev && (JXS.st === "all" || it[c].st === JXS.st); }).length;
    var rows = codes.filter(function (c) { var o = it[c]; return (JXS.st === "all" || o.st === JXS.st) && (!JXS.prev || o.prev) && (!q || [o.n, c, o.s, o.ind].join(" ").toLowerCase().indexOf(q) >= 0); })
      .map(function (c) { return Object.assign({ c: c }, it[c]); });
    var K = JXS.sort;
    rows.sort(function (a, b) { return K === "mc" ? (b.mc || 0) - (a.mc || 0) : K === "gs" ? (b.gs == null ? -1e9 : b.gs) - (a.gs == null ? -1e9 : a.gs) : K === "go" ? (b.go == null ? -1e9 : b.go) - (a.go == null ? -1e9 : a.go) : String(b.d || "").localeCompare(String(a.d || "")) || (b.mc || 0) - (a.mc || 0); });
    var head = '<header class="jhd"><div class="hd"><div class="jbrand"><div class="eyebrow">Tokyo Stock Exchange · All Majors · Earnings Screen</div>' +
      '<h1><span class="kanji">選</span>전 종목 실적 스크리닝<a class="calbtn" href="#jpa">‹ 일본 주요 전 종목</a></h1>' +
      '<div class="sub">일본 주요 전 종목 ' + (D.n_universe || codes.length) + '개의 가장 최근 분기 결산단신에 1단계 기준을 돌린 결과 &nbsp;|&nbsp; 갱신 <span class="mono">' + esc(D.updated || "—") + "</span></div></div>" +
      '<div class="stats"><div class="stat"><b>' + (cnt.pass || 0) + '</b><span>통과</span></div><div class="stat"><b>' + codes.filter(function (c) { return it[c].prev && it[c].st === "pass"; }).length + "</b><span>통과 중 " + esc(D.prev_label || "3Q26") + " 스크리닝과 겹침</span></div></div></div></header>";
    var crit = jxCrit(!codes.length);
    var ctl = '<div class="ctl"><div class="fld"><span>판정</span><div class="seg" id="jxst">' + ["pass", "drop", "none", "exsec", "nodata", "all"].map(function (k) { return '<button data-v="' + k + '" aria-pressed="' + (JXS.st === k) + '" title="' + esc(JXST[k][1]) + '">' + JXST[k][0] + " " + (cnt[k] || 0) + "</button>"; }).join("") + "</div></div>" +
      '<div class="fld"><label for="jxsort">정렬</label><select id="jxsort">' + [["d", "발표일 최근 순"], ["mc", "시가총액"], ["gs", "매출 YoY"], ["go", "영업이익 YoY"]].map(function (x) { return '<option value="' + x[0] + '"' + (K === x[0] ? " selected" : "") + ">" + x[1] + "</option>"; }).join("") + "</select></div>" +
      '<label class="ovchk jx-pv"><input type="checkbox" id="jxprev"' + (JXS.prev ? " checked" : "") + "> " + esc(D.prev_label || "3Q26") + " 스크리닝과 겹친 곳만 (" + prevN + ")</label>" +
      '<div class="fld q"><label for="jxq">검색</label><input type="search" id="jxq" placeholder="종목명 · 코드 · 섹터" value="' + esc(JXS.q) + '"></div>' +
      '<div class="count"><b>' + rows.length + "</b>개 종목</div></div>";
    function yy(v) { return v == null ? '<span class="na">—</span>' : pct(v); }
    function ok(v) { return v == null ? "—" : num(v / 100, Math.abs(v) < 1000 ? 1 : 0); }
    var shown = rows.slice(0, JXS.n);
    var body = !codes.length ? '<div class="empty">아직 스크리닝을 돌리지 않았습니다.</div>' : !rows.length ? '<div class="empty">조건에 맞는 종목이 없습니다.</div>' :
      '<div class="tbl-wrap"><table class="con-t jx-t"><thead><tr><th>종목</th><th>섹터</th><th>분기 · 발표일</th><th class="r">매출 YoY</th><th class="r">영업이익 YoY</th><th class="r">직전 분기 YoY<br><small>매출 · 영업이익</small></th><th class="r">GPM</th><th class="r">분기 영업이익<br><small>억엔</small></th><th>걸린 기준 · 제외 사유</th><th>결산단신</th></tr></thead><tbody>' +
      shown.map(function (o) {
        var tags = (o.hit || []).map(function (h) { return '<i class="jx-h">' + JXH[h] + "</i>"; }).join("") + (o.drop || []).map(function (d) { return '<i class="jx-x">' + JXD[d] + "</i>"; }).join("") +
          (o.cum ? '<i class="jx-x" title="직전 분기 결산단신이 없어 단독 분기 대신 누계끼리 비교">누계 YoY</i>' : "") + (o.st === "exsec" ? '<i class="jx-x">제외 섹터 · ' + esc(o.why) + "</i>" : o.st === "nodata" ? '<i class="jx-x">' + esc(o.why || "자료 없음") + "</i>" : "");
        return "<tr><td><b>" + esc(o.n || o.c) + '</b> <span class="mono na">' + esc(o.c) + "</span>" + (o.prev ? ' <i class="jx-pvb" title="일본 스크리닝 ' + esc(D.prev_label || "3Q26") + ' 판에도 있던 회사">' + esc(D.prev_label || "3Q26") + " 겹침</i>" : "") + "</td>" +
          '<td class="sc">' + esc(o.s || "—") + "</td>" +
          '<td class="an">' + (o.cq ? "<b>" + esc(o.cq) + "</b> " : "") + '<span class="mono na">' + (o.d ? esc(o.d.slice(5).replace("-", "/")) : "—") + "</span></td>" +
          '<td class="r mono">' + yy(o.gs) + '</td><td class="r mono">' + yy(o.go) + '</td><td class="r mono na">' + (o.gs1 == null ? "—" : (o.gs1 > 0 ? "+" : "") + o.gs1.toFixed(1)) + " · " + (o.go1 == null ? "—" : (o.go1 > 0 ? "+" : "") + o.go1.toFixed(1)) + "</td>" +
          '<td class="r mono">' + (o.gpm == null ? "—" : o.gpm.toFixed(1) + "%") + '</td><td class="r mono">' + ok(o.o0) + "</td>" +
          '<td class="jx-tags">' + (tags || '<span class="na">—</span>') + "</td>" +
          "<td>" + (o.pdf ? '<a class="kbl" href="' + esc(o.pdf) + '" target="_blank" rel="noopener noreferrer" download>PDF ↓</a>' : "") + ' <a class="kbl" href="https://kabutan.jp/stock/?code=' + encodeURIComponent(o.c) + '" target="_blank" rel="noopener noreferrer">카부탄↗</a></td></tr>';
      }).join("") + "</tbody></table></div>" + (rows.length > JXS.n ? '<button class="more jx-more" id="jxmore">+' + Math.min(300, rows.length - JXS.n) + "개 더 보기 (" + (rows.length - JXS.n) + "개 남음)</button>" : "");
    tgt.innerHTML = '<p class="stage-note">일본 주요 전 종목 ' + (D.n_universe || codes.length) + "개의 가장 최근 분기 결산단신에 1단계 기준을 돌린 결과입니다. 갱신 " + esc(D.updated || "—") + "</p>" + crit + ctl + body;
    app.querySelectorAll("#jxst button").forEach(function (b) { b.onclick = function () { JXS.st = b.dataset.v; JXS.n = 200; renderJpx(); }; });
    document.getElementById("jxsort").onchange = function () { JXS.sort = this.value; renderJpx(); };
    document.getElementById("jxprev").onchange = function () { JXS.prev = this.checked; JXS.n = 200; renderJpx(); };
    var qi = document.getElementById("jxq"), comp = false;
    qi.addEventListener("compositionstart", function () { comp = true; });
    qi.addEventListener("compositionend", function () { comp = false; JXS.q = qi.value; renderJpx(); var n = document.getElementById("jxq"); n.focus(); n.setSelectionRange(n.value.length, n.value.length); });
    qi.oninput = function () { if (comp) return; JXS.q = qi.value; renderJpx(); var n = document.getElementById("jxq"); n.focus(); n.setSelectionRange(n.value.length, n.value.length); };
    var mb = document.getElementById("jxmore"); if (mb) mb.onclick = function () { JXS.n += 300; renderJpx(); };
  }

  function renderCon() {
    if (!S.con || !S.pxa) {
      app.innerHTML = '<div class="loading">불러오는 중…</div>';
      Promise.all([S.con || getJSON("data/jp/consumer_all.json"), S.pxa || getJSON("data/jp/pxall/index.json").catch(function () { return { items: {} }; })]).then(function (r) { S.con = r[0]; S.pxa = r[1]; if (S.mode === "jpc") renderCon(); })
        .catch(function () { app.innerHTML = '<div class="empty">소비재 전 종목 분류를 아직 만드는 중입니다.</div>'; });
      return;
    }
    var it = S.con.items || {}, pa = S.pxa.items || {}, all = Object.keys(it).map(function (c) { return Object.assign({ c: c }, it[c]); });
    var cats = (S.con.cats || []).slice(); all.forEach(function (o) { if (cats.indexOf(o.cat) < 0) cats.push(o.cat); });
    var q = S.cq.trim().toLowerCase();
    var rows = all.filter(function (o) { return (!S.ccat || o.cat === S.ccat) && (!q || [o.n, o.jp, o.c, o.cat, o.note].join(" ").toLowerCase().indexOf(q) >= 0); })
      .sort(function (a, b) { return (b.mc || 0) - (a.mc || 0); });
    function cnt(k) { return all.filter(function (o) { return o.cat === k; }).length; }
    function badges(c) { var p = pa[c]; if (!p) return ""; return (p.new ? '<i class="cb new">신고가</i>' : "") + (p.near ? '<i class="cb near">근접</i>' : "") + (p.turn ? '<i class="cb turn">턴</i>' : "") + (p.up ? '<i class="cb up">' + (p.up.stop ? "상한가" : "+8%") + "</i>" : ""); }
    var head = '<header class="jhd"><div class="hd"><div class="jbrand"><div class="eyebrow">Tokyo Stock Exchange · Consumer</div><h1><span class="kanji">消</span>일본 소비재</h1>' +
      '<div class="sub">먹는 것·입는 것·장난감·뽑기·화장품·시계·백화점… 소비하는 모든 업종, 소형주 포함 &nbsp;|&nbsp; 분류 <span class="mono">' + esc(S.con.updated || "") + "</span></div></div>" +
      '<div class="stats"><div class="stat"><b>' + all.length + "</b><span>종목</span></div></div></div></header>";
    var chips = '<nav class="boards" id="ccats"><button data-cc="" aria-pressed="' + !S.ccat + '">전체<span>' + all.length + "</span></button>" + cats.map(function (k) { return '<button data-cc="' + esc(k) + '" aria-pressed="' + (S.ccat === k) + '">' + esc(k) + "<span>" + cnt(k) + "</span></button>"; }).join("") + "</nav>";
    var ctl = '<div class="ctl"><div class="fld q"><label for="cq">검색</label><input type="search" id="cq" placeholder="종목명 · 코드 · 분류" value="' + esc(S.cq) + '"></div><div class="count"><b>' + rows.length + "</b>개 종목</div></div>";
    var tb = '<div class="tbl-wrap"><table class="con-t"><thead><tr><th>종목</th><th>코드</th><th>분류</th><th class="r">시총(억엔)</th><th class="r">YTD</th><th>판</th><th>메모</th></tr></thead><tbody>' +
      rows.map(function (o) { var p = pa[o.c]; return '<tr' + (p ? ' data-cp="' + esc(o.c) + '" class="hasch"' : "") + "><td><b>" + esc(o.n) + "</b>" + (o.jp && o.jp !== o.n ? '<span class="jp">' + esc(o.jp) + "</span>" : "") + '</td><td class="mono">' + esc(o.c) + "</td><td>" + esc(o.cat) + '</td><td class="r mono">' + num(o.mc) + '</td><td class="r">' + (p && p.ytd != null ? pct(p.ytd) : "—") + "</td><td>" + badges(o.c) + '</td><td class="nt">' + esc(o.note || "") + "</td></tr>"; }).join("") + "</tbody></table></div>";
    app.innerHTML = '<div class="wrap" id="view">' + head + chips + ctl + '<p class="stage-note">판(신고가·근접·턴어라운드·상한가)에 걸린 종목은 줄을 누르면 5년 차트가 열립니다.</p>' + tb + "</div>";
    app.querySelectorAll("#ccats button").forEach(function (b) { b.onclick = function () { S.ccat = b.dataset.cc; renderCon(); }; });
    var cq = document.getElementById("cq");
    function cgo() { S.cq = cq.value; renderCon(); var n = document.getElementById("cq"); n.focus(); n.setSelectionRange(n.value.length, n.value.length); }
    typing(cq, cgo);
    app.querySelectorAll("[data-cp]").forEach(function (tr) { tr.onclick = function () { var c = tr.dataset.cp; window.PXC && PXC.open(c, (it[c] || {}).n || c, S.cos[c] ? function () { location.hash = "jp/c/" + c; } : null, "data/jp/pxall/"); }; });
  }
  /* ---------- 일본 주요 전 종목 실적 발표 캘린더 — JPX 決算発表予定日(2026-10-30 사용자). 한 번에 한 주(월~금), 주 단위로 넘김 ----------
   *  종목마다 실발 후 주가(발표 20분쯤 뒤 카부탄 등락, data/jp/rx.json · tools/rx.py) + 카부탄 링크, 누르면 요약 재무 */
  var CAL_SHOW = 999;
  S.calq = ""; S.calopen = {}; S.calweek = null;
  function kb(c, path) { return "https://kabutan.jp/stock/" + (path || "") + "?code=" + encodeURIComponent(c); }
  function rxOf(o, day) { var r = ((S.rx || {}).items || {})[o.c]; return r && r.v != null && (!r.d || r.d >= day) ? r : null; }
  function renderCal() {
    if (!S.cal || !S.pxa || !S.rx) {
      app.innerHTML = '<div class="loading">불러오는 중…</div>';
      Promise.all([S.cal || getJSON("data/jp/cal.json"), S.pxa || getJSON("data/jp/pxall/index.json").catch(function () { return { items: {} }; }), S.rx || getJSON("data/jp/rx.json").catch(function () { return { items: {} }; })])
        .then(function (r) { S.cal = r[0]; S.pxa = r[1]; S.rx = r[2]; if (S.mode === "jpcal") renderCal(); })
        .catch(function (e) { app.innerHTML = '<div class="empty">캘린더를 못 불러왔습니다(' + esc(e.message) + ")</div>"; });
      return;
    }
    var days = S.cal.days || {}, q = S.calq.trim().toLowerCase(), today = kstYmd();
    function hit(o) { return !q || [o.n, o.c, o.cat].join(" ").toLowerCase().indexOf(q) >= 0; }
    var weeks = {};
    Object.keys(days).forEach(function (d) { var n = days[d].filter(hit).length; if (n) { var w = monday(d); weeks[w] = (weeks[w] || 0) + n; } });
    var keys = Object.keys(weeks).sort(), cur = monday(today);
    if (!S.calweek || !weeks[S.calweek]) S.calweek = weeks[cur] ? cur : keys.filter(function (k) { return k >= cur; })[0] || keys[keys.length - 1];
    var mon = S.calweek, wi = keys.indexOf(mon);
    if (!keys.length) { app.innerHTML = '<div class="wrap" id="view"><div class="empty">' + (q ? "검색과 맞는 종목이 없습니다." : "캘린더 자료가 없습니다.") + "</div></div>"; return; }
    var chips = keys.map(function (k) {
      return '<button data-cw="' + k + '" aria-pressed="' + (k === mon) + '"' + (k === cur ? ' class="now"' : "") + "><b>" + weekName(k) + "</b><span>" + dot(k) + "~" + dot(addDays(k, 4)) + " · " + weeks[k] + "</span></button>";
    }).join("");
    function item(o, d) {
      var r = rxOf(o, d), pre = d > today;
      return '<li><button class="ce" data-cc="' + esc(o.c) + '" data-cd="' + d + '" title="' + esc(o.c + " · " + (o.cat || "") + " · 눌러서 재무 보기") + '">' +
        '<span class="ce-n"><b>' + esc(o.n || o.c) + '</b><i class="mono">' + esc(o.c) + "</i>" + (o.q ? '<em class="ce-q">' + esc(o.q) + "</em>" : "") + "</span>" +
        '<span class="ce-m">' + (o.mc != null ? "시총 " + mcap(o.mc) + "억엔" : "") + (o.cat ? " · " + esc(o.cat) : "") + "</span></button>" +
        (pre ? "" : '<div class="ce-rx"><span>실발 후 주가:</span>' + (r ? '<b class="' + (r.v > 0 ? "up" : r.v < 0 ? "dn" : "na") + '" title="' + esc(md(r.d) + " " + (r.t || "") + " 카부탄 기준") + '">' + pctTxt(r.v) + "</b>" : '<b class="na">' + (d === today ? "대기" : "—") + "</b>") +
          '<a class="kbl" href="' + kb(o.c) + '" target="_blank" rel="noopener noreferrer">카부탄↗</a></div>') + "</li>";
    }
    var cols = [0, 1, 2, 3, 4].map(function (i) {
      var d = addDays(mon, i), list = (days[d] || []).filter(hit), open = S.calopen[d] || q, shown = open ? list : list.slice(0, CAL_SHOW);
      var nrx = list.filter(function (o) { return rxOf(o, d); }).length;
      return '<section class="cal-col' + (d === today ? " today" : d < today ? " past" : "") + '"><header><b>' + dot(d) + "(" + WD[new Date(d + "T00:00:00").getDay()] + ")</b><span>" + list.length + "곳" + (nrx ? " · 반응 " + nrx : "") + "</span></header>" +
        (list.length ? '<ul class="cal-list ce-list">' + shown.map(function (o) { return item(o, d); }).join("") + "</ul>" : '<p class="cal-empty">발표 없음</p>') +
        (list.length > CAL_SHOW && !q ? '<button class="more" data-more="' + d + '">' + (open ? "접기" : "+" + (list.length - CAL_SHOW) + "곳 더 보기") + "</button>" : "") + "</section>";
    }).join("");
    var head = '<header class="jhd"><div class="hd"><div class="jbrand"><div class="eyebrow">Tokyo Stock Exchange · Earnings Calendar</div><h1><span class="kanji">暦</span>실적 발표 캘린더<a class="calbtn" href="#jp">‹ 일본 실적</a></h1>' +
      '<div class="sub">일본 주요 전 종목 ' + (S.cal.n_universe || "—") + '개 · JPX 결산 발표 예정일 <span class="mono">' + esc(S.cal.updated || "") + "</span>" + (S.rx.updated ? ' &nbsp;|&nbsp; 실발 후 주가 <span class="mono">' + esc(S.rx.updated) + "</span>" : "") + "</div></div></div></header>";
    var ctl = '<div class="ctl"><div class="fld q"><label for="calq">검색</label><input type="search" id="calq" placeholder="종목명 · 코드 · 업종" value="' + esc(S.calq) + '"></div>' +
      '<div class="count"><span class="today">' + todayKo() + "</span> · 이 주 <b>" + (weeks[mon] || 0) + "</b>곳</div></div>";
    app.innerHTML = '<div class="wrap" id="view">' + head + ctl +
      '<p class="stage-note">하루 칸은 시가총액 큰 순. <b>실발 후 주가</b> = 실적 발표 20분쯤 뒤 카부탄에서 본 등락(보통 15:30 발표 → 15:50 확인). 종목을 누르면 요약 재무가 열립니다.</p>' +
      '<div class="cal"><div class="weeks" id="weeks">' + chips + "</div>" +
      '<div class="wnav"><button data-step="-1"' + (wi <= 0 ? " disabled" : "") + ">‹ 이전 주</button><b>" + weekName(mon) + "</b><span>" + dot(mon) + " ~ " + dot(addDays(mon, 4)) + "</span>" +
      '<button data-step="0"' + (mon === cur ? " disabled" : "") + '>이번 주</button><button data-step="1"' + (wi >= keys.length - 1 ? " disabled" : "") + ">다음 주 ›</button></div>" +
      '<div class="cal-grid">' + cols + "</div></div></div>";
    app.querySelectorAll("[data-cw]").forEach(function (b) { b.onclick = function () { S.calweek = b.dataset.cw; renderCal(); }; });
    app.querySelectorAll("[data-step]").forEach(function (b) {
      b.onclick = function () { var st = +b.dataset.step; S.calweek = st ? keys[wi + st] : (weeks[cur] ? cur : S.calweek); renderCal(); };
    });
    var wk = document.getElementById("weeks"), on = wk && wk.querySelector('[aria-pressed="true"]'); if (on) wk.scrollLeft = on.offsetLeft - wk.clientWidth / 2 + on.clientWidth / 2;
    app.querySelectorAll("[data-more]").forEach(function (b) { b.onclick = function () { S.calopen[b.dataset.more] = !S.calopen[b.dataset.more]; renderCal(); }; });
    app.querySelectorAll("[data-cc]").forEach(function (el) {
      el.onclick = function () { var d = el.dataset.cd, o = (days[d] || []).filter(function (x) { return x.c === el.dataset.cc; })[0]; if (o) calFin(o, d); };
    });
    var cq = document.getElementById("calq");
    function go() { S.calq = cq.value; renderCal(); var n = document.getElementById("calq"); n.focus(); n.setSelectionRange(n.value.length, n.value.length); }
    typing(cq, go);
  }
  /* ---------- 월차 업데이트(2026-11-24 사용자) — 월차 내는 회사 전부. 발표일 순으로 한눈에, 누르면 24개월 표·차트(한 줄에 두 개)·실적 사업 지표 ----------
     data/jp/monthly/hub.json(tools/build_monthly.py) · <코드>.json · kd(실적에서 딴 사업 지표, kd.js) */
  S.moq = ""; S.mosort = "pub";
  var MO_KEY = [/기존점.*매출/, /기존점.*객수/, /기존점.*객단가/, /전점.*매출|전사.*매출|^매출/];
  function moShort(s) { return String(s || "").replace(/\s*전년\s*대비\s*$/, "").replace(/\s+/g, " ").trim(); }
  function moPick(h) {   // 목록에 보일 칸 — 기존점 매출·객수·객단가·전점 매출 먼저, 없으면 앞에서 4개
    var out = [];
    MO_KEY.forEach(function (re) { for (var i = 0; i < h.cols.length; i++) if (out.indexOf(i) < 0 && h.k[i] != null && re.test(h.cols[i])) { out.push(i); return; } });
    for (var i = 0; i < h.cols.length && out.length < 4; i++) if (out.indexOf(i) < 0 && h.k[i] != null) out.push(i);
    return out.slice(0, 4);
  }
  function moYoy(h, i) { var v = h.k[i]; if (v == null) return null; if (h.ratio[i]) return v - 100; var p = h.p && h.p[i]; return p ? (v / p - 1) * 100 : null; }
  function moNum(v) { var a = Math.abs(v); return a >= 1e8 ? num(v / 1e8, a >= 1e10 ? 0 : 1) + "억" : a >= 1e4 ? num(v / 1e4, a >= 1e6 ? 0 : 1) + "만" : num(v, v % 1 ? 1 : 0); }
  function moMon(m) { return m ? +m.slice(5) + "월" : ""; }
  /* 월차 탭 = 100억 「일본 소비재 월차」와 같은 화면(2026-12-11 사용자) — docs/jpm.js. 회사를 펼친 뒤 「그래프·재무제표」를 누르면 moPanel */
  function renderMo() {
    app.innerHTML = '<div class="wrap jpm-wrap" id="view"><div id="jpm-workspace"></div></div>';
    window.JPMOpen = moPanel;
    if (window.JPM) window.JPM.mount();
  }
  /* 한 지표 24개월 차트(2026-12-11 사용자: 노란 선·점 그래프가 안 읽힘) —
     전년 대비(100 기준)는 「+%」 막대로 바꿔 0 위는 빨강·아래는 파랑, 축은 값 범위에 맞춤. 금액·개수는 값 범위에 맞춘 선 + 점.
     눈금 3줄, 3개월마다 달 이름, 최신 값은 글자로. 막대·점에 마우스를 올리면 그 달 값 */
  function moChart(m, i) {
    var rows = m.rows, W = 460, H = 210, L = 40, R = 12, T = 16, B = 26, n = rows.length, rat = m.ratio[i];
    var vs = rows.map(function (r) { var v = r[i + 1]; return v == null ? null : rat ? v - 100 : v; }), ok = vs.filter(function (v) { return v != null; });
    if (ok.length < 2) return "";
    var lo = Math.min.apply(null, ok), hi = Math.max.apply(null, ok);
    if (rat) { lo = Math.min(lo, 0); hi = Math.max(hi, 0); }
    var pad = (hi - lo) * 0.14 || Math.abs(hi) * 0.06 || 1; lo -= pad; hi += pad;
    var cw = (W - L - R) / n;
    function X(j) { return L + cw * j + cw / 2; }
    function Y(v) { return T + (hi - v) / (hi - lo) * (H - T - B); }
    function lab(v) { return rat ? (v > 0 ? "+" : v < 0 ? "−" : "") + Math.abs(v).toFixed(Math.abs(v) < 10 ? 1 : 0) + "%" : moNum(v); }
    var g = "";
    [0, 0.5, 1].forEach(function (f) { var v = lo + (hi - lo) * f, y = Y(v).toFixed(1); g += '<line class="gl" x1="' + L + '" x2="' + (W - R) + '" y1="' + y + '" y2="' + y + '"/><text class="ax" x="' + (L - 5) + '" y="' + (+y + 3) + '" text-anchor="end">' + lab(v) + "</text>"; });
    if (rat) {
      var z = Y(0).toFixed(1);
      g += '<line class="z" x1="' + L + '" x2="' + (W - R) + '" y1="' + z + '" y2="' + z + '"/>';
      vs.forEach(function (v, j) { if (v == null) return; var y = Y(Math.max(v, 0)), h = Math.abs(Y(v) - Y(0)), bw = Math.max(3, cw * 0.66);
        g += '<rect class="' + (v >= 0 ? "up" : "dn") + '" x="' + (X(j) - bw / 2).toFixed(1) + '" y="' + y.toFixed(1) + '" width="' + bw.toFixed(1) + '" height="' + Math.max(1, h).toFixed(1) + '" rx="1.5"><title>' + esc(rows[j][0]) + " 전년 대비 " + lab(v) + "</title></rect>"; });
    } else {
      var pts = [];
      vs.forEach(function (v, j) { if (v != null) pts.push(X(j).toFixed(1) + "," + Y(v).toFixed(1)); });
      g += '<polyline class="ln" points="' + pts.join(" ") + '"/>';
      vs.forEach(function (v, j) { if (v == null) return; g += '<circle class="pt" cx="' + X(j).toFixed(1) + '" cy="' + Y(v).toFixed(1) + '" r="2.6"><title>' + esc(rows[j][0]) + " " + moNum(v) + "</title></circle>"; });
    }
    var lj = vs.length - 1; while (lj > 0 && vs[lj] == null) lj--;
    var lv = vs[lj], ly = Y(rat ? (lv >= 0 ? lv : lv) : lv) + (rat && lv < 0 ? 12 : -6);
    g += '<text class="lv ' + (rat ? (lv >= 0 ? "up" : "dn") : "") + '" x="' + Math.min(W - R, X(lj) + 2).toFixed(1) + '" y="' + Math.max(10, Math.min(H - B - 2, ly)).toFixed(1) + '" text-anchor="end">' + lab(lv) + "</text>";
    rows.forEach(function (r, j) { if ((n - 1 - j) % 3) return; g += '<text class="xl" x="' + X(j).toFixed(1) + '" y="' + (H - 8) + '" text-anchor="middle">' + esc(r[0].slice(2).replace("-", ".")) + "</text>"; });
    return '<figure class="mo-ch"><figcaption>' + esc(moShort(m.cols[i])) + "<small>" + (rat ? "전년 같은 달 대비 증감(%)" : esc(m.units && m.units[i] || "")) + "</small></figcaption>" +
      '<svg viewBox="0 0 ' + W + " " + H + '" class="' + (rat ? "rat" : "abs") + '" role="img" aria-label="' + esc(moShort(m.cols[i])) + '">' + g + "</svg></figure>";
  }
  /* 지역별 묶음(2026-11-26 사용자) — 해외 지역으로 시작하는 지표는 지역마다 접어 둔다. 펼치면 그 묶음 위에 '2025년 11월' 처럼 연·월 줄을 다시 */
  var MO_REG = /^(동남아·오세아니아|동아시아|중국 대륙|중국|대만|홍콩|한국|유럽·미주|유럽|북미|미국|해외|전 세계|글로벌)( 사업)?\s/;
  function moGroups(cols) {
    var main = { key: "", idx: [] }, out = [main], by = {};
    cols.forEach(function (k, i) {
      var r = MO_REG.exec(k);
      if (!r) { main.idx.push(i); return; }
      var key = r[0].trim();
      if (!by[key]) { by[key] = { key: key, idx: [] }; out.push(by[key]); }
      by[key].idx.push(i);
    });
    return out;
  }
  function moPanel(c) {
    if (!S.moh) { getJSON("data/jp/monthly/hub.json").then(function (d) { S.moh = d; moPanel(c); }).catch(function () { S.moh = { items: [] }; moPanel(c); }); return; }
    var h = (S.moh.items || []).filter(function (x) { return x.c === c; })[0] || { c: c, n: c };
    pin.innerHTML = '<div class="ptop"><div><div class="dtk">TSE : ' + esc(c) + "</div>" + '<h2 class="dnm" id="d-title">' + esc(h.n) + "</h2>" +
      '<div class="chips">' + (h.sec ? '<span class="chip k">' + esc(h.sec) + "</span>" : "") + '<span class="chip">' + esc(moMon(h.m)) + "분" + (h.pub ? " · " + esc(dlab(h.pub)) + " 발표" : "") + (h.pre ? " · 속보" : "") + "</span>" +
      (h.src && /^https:\/\//.test(h.src) ? '<a class="chip" href="' + esc(h.src) + '" target="_blank" rel="noopener noreferrer">월차 원문 ↗</a>' : "") +
      '<a class="chip" href="' + kb(c) + '" target="_blank" rel="noopener noreferrer">카부탄 ↗</a></div></div><button class="x" id="px" aria-label="닫기">✕</button></div>' +
      '<div class="dsec">월차 · 최근 24개월<span class="hint">전년 같은 달 = 100 · 오른쪽이 최근</span></div><div id="mo24"><p class="na">불러오는 중…</p></div>' +
      '<div class="dsec">그래프</div><div id="mo-ch"></div>' +
      '<div id="mo-kdw"><div class="dsec">실적에서 딴 사업 지표<span class="hint">결산단신·설명회 자료</span></div><div class="charts" id="kd-key"></div><div id="kd-main"><p class="na">불러오는 중…</p></div></div>';
    panel.classList.add("on"); scrim.classList.add("on"); document.body.style.overflow = "hidden"; panel.focus();
    document.getElementById("px").onclick = closePanel;
    getJSON("data/jp/monthly/" + c + ".json").then(function (m) {
      var rows = m.rows, box = document.getElementById("mo24"); if (!box) return;
      var hd = '<tr><th class="l"></th>' + rows.map(function (r) { return "<th>" + esc(r[0].slice(2).replace("-", ".")) + "</th>"; }).join("") + "</tr>";
      var gs = moGroups(m.cols);
      function tr(i, key) {
        return '<tr' + (key ? ' class="mo-gr" data-gk="' + esc(key) + '" hidden' : "") + '><th class="l">' + esc(moShort(key ? m.cols[i].slice(key.length) : m.cols[i])) + (m.ratio[i] ? "" : "<small>" + esc(m.units && m.units[i] || "") + "</small>") + "</th>" + rows.map(function (r) {
          var v = r[i + 1];
          return v == null ? '<td class="na">—</td>' : m.ratio[i] ? '<td class="mo-c ' + (v > 100 ? "up" : v < 100 ? "dn" : "") + (Math.abs(v - 100) >= 10 ? " big" : "") + '">' + v.toFixed(1) + "</td>" : "<td>" + moNum(v) + "</td>";   // 바탕색 없이 글자색만(2026-12-11 사용자)
        }).join("") + "</tr>";
      }
      var bd = gs.map(function (g) {
        var body = g.idx.map(function (i) { return tr(i, g.key); }).join("");
        if (!g.key) return body;
        return '<tr class="mo-gh"><th class="l"><button type="button" data-g="' + esc(g.key) + '" aria-expanded="false">▸ ' + esc(g.key) + " <small>" + g.idx.length + "개</small></button></th><td colspan=\"" + rows.length + '"></td></tr>' +
          '<tr class="mo-gm" data-gk="' + esc(g.key) + '" hidden><th class="l"></th>' + rows.map(function (r) { return "<th>" + esc("20" + r[0].slice(2, 4) + "년 " + (+r[0].slice(5)) + "월") + "</th>"; }).join("") + "</tr>" + body;
      }).join("");
      box.innerHTML = '<div class="mo-wrap"><table class="mo-t"><thead>' + hd + "</thead><tbody>" + bd + "</tbody></table></div>" + (m.note ? '<p class="note">' + esc(m.note) + "</p>" : "");
      var w = box.querySelector(".mo-wrap"); w.scrollLeft = w.scrollWidth;
      box.querySelectorAll(".mo-gh button").forEach(function (b) {
        b.onclick = function () {
          var on = b.getAttribute("aria-expanded") !== "true", g = b.dataset.g;
          b.setAttribute("aria-expanded", on); b.firstChild.nodeValue = (on ? "▾ " : "▸ ") + g + " ";
          box.querySelectorAll("[data-gk]").forEach(function (r) { if (r.dataset.gk === g) r.hidden = !on; });
        };
      });
      // 그래프도 지역별로 접어 둔다 — 국내·전사는 늘 펼침
      document.getElementById("mo-ch").innerHTML = gs.map(function (g) {
        var ch = g.idx.map(function (i) { return moChart(m, i); }).join("");
        if (!ch) return "";
        return g.key ? '<details class="mo-gch"><summary>' + esc(g.key) + " <small>" + g.idx.length + "개</small></summary><div class=\"mo-grid\">" + ch + "</div></details>" : '<div class="mo-grid">' + ch + "</div>";
      }).join("") || '<p class="na">그릴 값이 모자랍니다.</p>';
    }).catch(function () { var b = document.getElementById("mo24"); if (b) b.innerHTML = '<p class="na">월차를 못 불러왔습니다.</p>'; });
    getJSON("data/jp/kd/index.json").catch(function () { return {}; }).then(function (ix) {
      var w = document.getElementById("mo-kdw"); if (!w) return;
      if (!ix[c] || !window.KD) { w.innerHTML = '<div class="dsec">실적에서 딴 사업 지표</div><p class="na">아직 이 회사 자료가 없습니다.</p>'; return; }
      document.getElementById("kd-main").innerHTML = "";
      KD.mount(c, document.getElementById("kd-key"), document.getElementById("kd-main"), { nomo: 1 });
    });
  }
  /* 캘린더 종목 요약 재무 — 오른쪽 패널. 100억 스크리너 숫자(시총·매출·성장·OPM·ROE·PER·YTD·1Y) + 분기 자료가 있으면 10개 분기 */
  function calFin(o, d) {
    var r = rxOf(o, d), p = (S.pxa.items || {})[o.c];
    function f1(v, u) { return v == null ? "—" : num(v, Math.abs(v) < 100 ? 1 : 0) + (u || ""); }
    var kv = [["시가총액", o.mc != null ? mcap(o.mc) + "억엔" : "—"], ["매출(연)", f1(o.sales, "억엔")], ["매출성장(TTM)", o.revg == null ? "—" : pct(o.revg)],
      ["영업이익률", f1(o.opm, "%")], ["ROE", f1(o.roe, "%")], ["PER", o.per == null ? "—" : o.per < 0 ? "적자" : o.per.toFixed(1) + "배"],
      ["YTD", o.ytd == null ? "—" : pct(o.ytd)], ["1년 주가", o.py == null ? "—" : pct(o.py)]];
    if (o.sales && o.opm != null) kv.splice(3, 0, ["영업이익(연, 어림)", f1(o.sales * o.opm / 100, "억엔")]);
    pin.innerHTML = '<div class="ptop"><div><div class="dtk">TSE : ' + esc(o.c) + "</div>" +
      '<h2 class="dnm" id="d-title">' + esc(o.n || o.c) + "</h2>" +
      '<div class="chips">' + (o.cat ? '<span class="chip k">' + esc(o.cat) + "</span>" : "") + '<span class="chip">' + esc(dlab(d)) + " 발표" + (o.q ? " · " + esc(o.q) : "") + "</span>" +
      '<a class="chip" href="' + kb(o.c) + '" target="_blank" rel="noopener noreferrer">카부탄 ↗</a><a class="chip" href="' + kb(o.c, "finance") + '" target="_blank" rel="noopener noreferrer">카부탄 결산 ↗</a></div>' +
      (d <= kstYmd() ? '<div class="react"><span class="rx ' + (r ? (r.v > 0 ? "up" : r.v < 0 ? "dn" : "") : "") + '">실발 후 주가: ' + (r ? pctTxt(r.v) + " · " + esc(md(r.d) + " " + (r.t || "")) : "아직 없음") + "</span></div>" : "") +
      '</div><button class="x" id="px" aria-label="닫기">✕</button></div>' +
      '<div class="dsec">요약 재무<span class="hint">100억 스크리너 · 억엔</span></div><div class="kmini">' + kv.map(function (k) { return "<div><span>" + k[0] + "</span><b>" + k[1] + "</b></div>"; }).join("") + "</div>" +
      (S.qy[o.c] && S.qy[o.c].length ? '<div class="dsec">최근 10개 분기</div>' + qline(o.c) : '<div id="cf-kq"><p class="na">분기 실적 불러오는 중…</p></div>') +
      '<div class="cf-act">' + (p ? '<button class="rbtn" id="cf-ch">5년 차트</button>' : "") + (S.cos[o.c] ? '<a class="rbtn ghost" href="#jp/c/' + esc(o.c) + '">상세 패널</a>' : "") + "</div>";
    panel.classList.add("on"); scrim.classList.add("on"); document.body.style.overflow = "hidden"; panel.focus();
    document.getElementById("px").onclick = closePanel;
    var ch = document.getElementById("cf-ch"); if (ch) ch.onclick = function () { window.PXC && PXC.open(o.c, o.n || o.c, null, "data/jp/pxall/"); };
    if (document.getElementById("cf-kq")) (S.kq ? Promise.resolve(S.kq) : getJSON("data/jp/kq.json")).then(function (k) {
      S.kq = k; var box = document.getElementById("cf-kq"); if (!box) return;
      box.innerHTML = kqTable(k[o.c]);
      var w = box.querySelector(".fswrap"); if (w) w.scrollLeft = w.scrollWidth;
    }).catch(function () { var box = document.getElementById("cf-kq"); if (box) box.innerHTML = '<p class="note">분기별 실적은 카부탄 결산 페이지에서 볼 수 있습니다.</p>'; });
  }
  /* 카부탄 3ヵ月決算 최근 8개 분기(kq.json, tools/build_ann.py) — 칸 색 = 전년 같은 분기 대비 */
  function kqTable(q) {
    if (!q || !q.length) return '<p class="note">분기별 실적은 카부탄 결산 페이지에서 볼 수 있습니다.</p>';
    function yoy(i, k) { var a = q[i][k], b = i >= 4 ? q[i - 4][k] : null; return a != null && b ? (a / Math.abs(b) - 1) * 100 * (b < 0 ? -1 : 1) : null; }
    var names = [["매출", 1], ["영업이익", 2], ["순이익", 3]];
    var head = '<tr><th class="l"></th>' + q.map(function (x, i) { return "<th><b>" + esc(x[0].replace(/^(\d\d)\.(\d\d)-(\d\d)$/, "$1.$2~$3")) + "</b><small>" + esc(md(x[4])) + " 발표</small>" + (i === q.length - 1 ? '<span class="fs-now">최근</span>' : "") + "</th>"; }).join("") + "</tr>";
    var body = names.map(function (nm) {
      return '<tr><th class="l">' + nm[0] + "</th>" + q.map(function (x, i) {
        var v = x[nm[1]], y = yoy(i, nm[1]);
        var opm = nm[1] === 2 && x[1] && v != null ? '<span class="fs-g"><i>OPM</i><em>' + (v / x[1] * 100).toFixed(1) + "%</em></span>" : "";
        return '<td class="fs-c ' + tone(y) + '"><b>' + (v == null ? "—" : num(v, Math.abs(v) < 100 ? 1 : 0)) + "</b>" + opm + sg("YoY", y) + "</td>";
      }).join("") + "</tr>";
    }).join("");
    return '<div class="dsec">최근 8개 분기<span class="hint">억엔 · 3개월 실적 · 칸 색 = YoY</span></div><div class="fswrap"><table class="fs"><thead>' + head + "</thead><tbody>" + body + "</tbody></table></div>" +
      '<p class="note">원천: 카부탄 결산 페이지 「3ヵ月決算」. 분기 = 그 회사 결산월 기준 3개월.</p>';
  }
  function acard(o) {
    var B = S.aboard, u = o.up || {};
    var tag = B === "turn" ? "정배열 전환 " + md(o.turn) : B === "new" ? "52주 신고가 " + md(o.hid) : B === "up" ? (u.stop ? "상한가 " : "") + (u.day != null ? "장중 " + pctTxt(u.day) : "") + (u.pts != null ? (u.day != null ? " · " : "") + "PTS " + pctTxt(u.pts) : "") : "고점 대비 " + pctTxt(o.off);
    return '<div class="pcard' + (B === "up" && u.stop ? " stop" : "") + '" data-pa="' + esc(o.c) + '" tabindex="0" role="button"><button type="button" class="star pc-star' + (FAV[o.c] ? " on" : "") + '" data-afav="' + esc(o.c) + '" aria-pressed="' + !!FAV[o.c] + '" title="즐겨찾기">' + (FAV[o.c] ? "★" : "☆") + "</button>" +
      '<div class="pc-ch">' + pchart(o, B === "up" ? "near" : B) + '<span class="pc-tag">' + esc(tag) + "</span></div>" +
      '<div class="pc-nm"><b>' + esc(o.n) + "</b><span>" + esc(o.c) + " · " + num(o.px, o.px < 100 ? 1 : 0) + "엔" + (o.s ? ' · <em class="pc-sec">' + esc(o.s) + "</em>" : "") + "</span></div>" +
      '<div class="pc-an"><span><i>최근 실적</i>' + annTxt(o.ld, o.lp, kstYmd()) + "</span><span><i>다음 실적</i>" + annTxt(o.nd, o.nq, kstYmd()) + "</span></div>" +
      '<div class="pc-st"><span><i>YTD</i>' + pct(o.ytd) + "</span><span><i>매출성장</i>" + pct(o.revg) + "</span>" +
      "<span><i>PER</i>" + (o.per == null ? "—" : o.per < 0 ? '<b class="na">적자</b>' : (+o.per).toFixed(1)) + "</span></div></div>";
  }
  /* 스크리닝 대상 = 2단계 이상 + 2단계 리포트를 쓴 회사(1단계 포함, 2026-10-29 사용자) */
  function inScr(o) { var r = (o.res || {})["2"]; return o.stage >= 2 || !!(r && r.status === "완료" && r.html); }
  /* ---------- 3Q26 일본 스크리닝 — 2단계 리포트를 쓴 회사 전부를 빠르게 훑는 표(2026-11-17 사용자). data/jp/px/q3.json(tools/build_q3.py) ---------- */
  // 성장률 칸 색 — 7단계, 클수록 진한 빨강·작을수록 진한 파랑. 매출과 영업이익은 기준이 다름(영업이익이 더 크게 움직임)
  var HX = { r: [3, 7, 12, 20, 30, 50], o: [5, 15, 30, 50, 80, 150], t1: [1, 2, 3, 5, 8, 12], t3: [2, 4, 6, 9, 13, 20], tw: [2, 4, 7, 10, 15, 25], tm: [3, 6, 10, 15, 25, 40], t3m: [5, 10, 15, 25, 40, 60], ty: [5, 10, 20, 35, 60, 100] };
  function hx(v, t, kind) {
    if (t) return '<span class="hx ' + (t === "흑전" ? "p7" : t === "적전" ? "n7" : "n3") + '">' + t + "</span>";
    if (v == null) return '<span class="hx na">—</span>';
    var a = Math.abs(v), th = HX[kind], lv = 1; th.forEach(function (x) { if (a >= x) lv++; });
    return '<span class="hx ' + (v > 0 ? "p" : v < 0 ? "n" : "z") + (v ? lv : "") + '">' + pctTxt(v) + "</span>";
  }
  function q3spark(o) {
    var p = o.sp; if (!p || p.length < 2) return '<span class="na">—</span>';
    var W = 120, H = 30, n = p.length - 1, up = (o.c3 || 0) >= 0, id = "q3g" + o.c;
    var pts = p.map(function (v, i) { return (i * W / n).toFixed(1) + "," + (2 + (H - 4) * (1 - v / 100)).toFixed(1); });
    return '<span class="q3sp ' + (up ? "up" : "dn") + '" title="최근 3년 주가 · ' + esc(md(o.p0)) + " → " + esc(md(o.pd)) + " " + cur(o.px) + '"><svg viewBox="0 0 ' + W + " " + H + '" preserveAspectRatio="none" aria-hidden="true">' +
      '<defs><linearGradient id="' + id + '" x1="0" y1="0" x2="0" y2="1"><stop offset="0" class="g0"/><stop offset="1" class="g1"/></linearGradient></defs>' +
      '<polygon fill="url(#' + id + ')" points="0,' + H + " " + pts.join(" ") + " " + W + "," + H + '"/><polyline vector-effect="non-scaling-stroke" points="' + pts.join(" ") + '"/>' +
      '<circle r="2.2" cx="' + W + '" cy="' + pts[n].split(",")[1] + '"/></svg><b>' + pctTxt(o.c3) + "</b></span>";
  }
  function q3hist(o) {   // 직전 11개 분기 + 이번 분기 = 12칸, 위 매출 · 아래 영업이익
    var h = (o.h || []).concat(o.cq ? [[o.cq, o.r, o.o, o.ot]] : []);
    while (h.length && h[0][1] == null && h[0][2] == null && !h[0][3]) h.shift();   // YoY 못 구한 앞 분기는 뺌
    if (!h.length) return '<span class="na">—</span>';
    function cell(x, i, k) { var v = x[i], t = k === "o" ? x[3] : null, lv = "na";
      if (t) lv = t === "흑전" ? "p7" : t === "적전" ? "n7" : "n3";
      else if (v != null) { var a = Math.abs(v), l = 1; HX[k].forEach(function (y) { if (a >= y) l++; }); lv = (v > 0 ? "p" : v < 0 ? "n" : "z") + (v ? l : ""); }
      var tx = t || (v == null ? "·" : Math.abs(v) >= 1000 ? (v > 0 ? "+1k↑" : "−1k") : (Math.round(v) > 0 ? "+" : Math.round(v) < 0 ? "−" : "") + Math.round(Math.abs(v)));
      return '<i class="hx ' + lv + '" title="' + esc(x[0]) + (k === "r" ? " 매출 " : " 영업이익 ") + esc(t || pctTxt(v)) + '">' + esc(tx) + '</i>'; }
    return '<span class="q3h"><span class="ql"><b class="lb"></b>' + h.map(function (x) { return "<em>" + esc(x[0]) + "</em>"; }).join("") + '</span><span><b class="lb">매출 YoY</b>' + h.map(function (x) { return cell(x, 1, "r"); }).join("") + '</span><span><b class="lb">영업이익 YoY</b>' + h.map(function (x) { return cell(x, 2, "o"); }).join("") + "</span></span>";
  }
  var Q3C = [["mc", "시총(억엔)"], ["t1", "1D"], ["t3", "3D"], ["tw", "1W"], ["tm", "1M"], ["t3m", "3M"], ["ty", "YTD"], ["opm", "OPM"], ["d", "발표"], ["c3", "3년 주가"]];
  S.q3s = "d"; S.q3d = -1; S.q3f = "all";
  function q3View() {
    var SM_ = S.mode === "jpsm", Q4_ = !SM_ && MK.m === "jp" && S.mode === "jps" && S.jq === "4Q26", Q3 = SM_ ? S.smq : Q4_ ? S.q4 : S.q3, BT = SM_ ? "" : boardTabs();
    if (!Q3 && (MK.m !== "jp" || Q4_)) { if (Q4_) loadQ4(function () { if (S.mode === "jps" && S.jq === "4Q26") rerender(); }); return boardTabs() + '<div class="loading">불러오는 중…</div>'; }
    if (!Q3) {
      if (!S.q3l) { S.q3l = 1; getJSON("data/jp/px/q3.json").then(function (d) { S.q3 = d; if (S.mode === "jps" && S.board === "q3") rerender(); }).catch(function () { S.q3 = { items: {} }; if (S.mode === "jps") rerender(); }); }
      return boardTabs() + '<div class="loading">불러오는 중…</div>';
    }
    var it = Q3.items || {}, CQ = Q3.cq || "3Q26", q = S.q.trim().toLowerCase();
    var all = Object.keys(it).map(function (c) { var o = it[c], co = S.cos[c]; return Object.assign({ c: c }, o, { nm: String((co && co.n) || o.n || c).replace(/&amp;/g, "&"), en: co && co.en }); });
    var rows = all.filter(function (o) {
      if (q && [o.nm, o.en, o.c, o.cat].join(" ").toLowerCase().indexOf(q) < 0) return false;
      if (S.q3f === "sc") return !!o.sc;
      if (S.q3f === "q3") return o.cq === CQ;
      if (S.q3f === "up") return (o.r || 0) > 0 && ((o.o || 0) > 0 || o.ot === "흑전");
      if (S.q3f === "hot") return (o.r || 0) >= 10 && ((o.o || 0) >= 30 || o.ot === "흑전");
      if (S.q3f === "dn") return (o.r != null && o.r < 0) || (o.o != null && o.o < 0) || o.ot === "적전";
      return true;
    });
    var k = S.q3s, dir = S.q3d;
    function val(o) { return k === "d" ? o.d || "" : k === "o" ? (o.ot === "흑전" ? 1e6 : o.ot === "적전" ? -1e6 : o.ot ? -5e5 : o.o) : o[k]; }
    rows.sort(function (a, b) { var x = val(a), y = val(b); if (x == null || x === "") return 1; if (y == null || y === "") return -1; return k === "d" ? dir * String(x).localeCompare(String(y)) : dir * (x - y); });
    var nq = all.filter(function (o) { return o.cq === CQ; }).length;
    var head = BT + (S.mode === "jps" && MK.m === "jp" ? jxCrit(false) : MK.m === "kr" && !SM_ ? krCrit() : "") +
      '<div class="ctl"><div class="fld"><span>보기</span><div class="seg" id="q3f">' + ((MK.m !== "jp" || Q4_) && !SM_ ? [["sc", "◎ " + CQ + " 실적 스크리닝 통과 " + all.filter(function (o) { return o.sc; }).length]] : []).concat([["all", "전체 " + all.length], ["q3", CQ + " 분기만 " + nq], ["up", "매출·이익 둘 다 ↑"], ["hot", "매출 10%↑ · 이익 30%↑"], ["dn", "어느 쪽이든 ↓"]]).map(function (v) { return '<button data-v="' + v[0] + '" aria-pressed="' + (S.q3f === v[0]) + '">' + v[1] + "</button>"; }).join("") + "</div></div>" +
      '<div class="fld q"><label for="q">검색</label><input type="search" id="q" placeholder="종목명 · 코드 · 업종" value="' + esc(S.q) + '"></div>' +
      '<div class="count"><span class="today">' + todayKo() + "</span> · <b>" + rows.length + "</b>개 종목</div></div>" +
      '<p class="stage-note">' + (SM_ ? "일본 상장사 " + num(S.sm.n_universe) + "곳 중 PER " + S.sm.rule.per_max + "배 미만 · 시총 " + num(S.sm.rule.mc_max) + "억 엔 미만인 회사입니다(카부탄 3개월 실적 · 야후 주가 " + esc(S.sm.updated) + "). 분기는 결산 끝 달로 달력 분기에 맞췄고(6~8월 → 3Q26), 영업이익 YoY 는 최근 4개 분기까지만 나옵니다(카부탄 유료 구간). 주가 차트는 최근 2.6년. 줄을 누르면 카부탄이 열립니다. " : MK.m === "kr" ? "한국 시가총액 상위 500 · 코스피 거래대금 상위 500 · 코스닥 거래대금 상위 500(20거래일 평균) " + num(Q3.n_universe || all.length) + "곳입니다(◎ = " + esc(CQ) + " 실적이 일본·미국과 같은 1단계 기준 통과). 분기는 네이버 증권 재무 요약의 분기 단독 실적(연결 우선), 매출총이익은 와이즈리포트 손익계산서, 발표일은 거래소 공시(잠정실적·손익구조 30% 변경)와 DART 정기보고서 접수일 중 분기 끝 뒤 첫 날. 금액은 억원, 주가는 원(전 영업일 종가). " : MK.m === "us" ? "미국 전체 종목(100억 사이트 메가캡 · 미국 실적 기업 + NYSE·나스닥 전수 " + esc(CQ) + " 실적 스크리닝 통과 ◎)입니다. 분기는 SEC 10-Q·10-K 단독 3개월(4분기 = 연간 − 9개월 누계), 영업이익을 따로 안 내는 회사는 세전이익. 금액은 억달러, 주가는 미 동부 종가. " : Q4_ ? "일본 주요 전 종목 " + num(Q3.n_universe || 1758) + "곳 가운데 4Q26 분기(10~12월에 끝난 분기) 결산단신이 위 1단계 발송 기준을 통과하고 제외 조건에 안 걸린 회사(◎)와 4Q26 리포트를 쓴 회사입니다. 결산단신이 나오는 대로 하루 여러 번 다시 돌립니다(판정 " + esc(Q3.jx_updated || "—") + "). 금액은 억엔, 분기는 결산단신 XBRL 분기 단독. " : "2단계 리포트를 쓴 회사 전부입니다. ") + '1D·3D·1W·1M·3M·YTD 는 주가 수익률(1D·3D 는 거래일, YTD 는 작년 마지막 종가 대비) — 칸이 진한 빨강일수록 크게 오르고, 진한 파랑일수록 크게 내렸습니다. ' +
      '‘최근 12분기’는 분기 단독 매출·영업이익의 전년 같은 분기 대비 YoY(%)입니다. ' + (SM_ ? "머리칸을 누르면 정렬합니다." : "3년 주가는 10거래일 간격 종가. 머리칸을 누르면 정렬, 줄을 누르면 재무·리포트가 열립니다.") + '</p>' +
      '<div class="q3leg"><span>색</span><i class="hx n7"></i><i class="hx n5"></i><i class="hx n3"></i><i class="hx n1"></i><i class="hx p1"></i><i class="hx p3"></i><i class="hx p5"></i><i class="hx p7"></i><em>감소 ← → 증가</em><small>주가 ' + esc(Q3.updated || "") + " 기준</small></div>";
    if (!rows.length) return head + '<div class="empty">조건에 맞는 종목이 없습니다.</div>';
    var th = '<tr><th class="l ns">#</th><th class="l ns">종목</th>' + Q3C.map(function (x) { return '<th data-q3="' + x[0] + '"' + (k === x[0] ? ' class="on"' : "") + ">" + x[1].replace("억엔", MK.big) + (k === x[0] ? '<span class="ar">' + (dir < 0 ? "▼" : "▲") + "</span>" : "") + "</th>"; }).join("").replace('<th data-q3="opm"', '<th class="ns c">최근 12분기</th><th data-q3="opm"') + '<th class="ns"></th></tr>';
    var body = rows.map(function (o, i) {
      var r2 = ((S.res.items || {})[o.c] || {})["2"] || {}, other = o.cq && o.cq !== CQ, dpp = o.opm != null && o.opm0 != null ? o.opm - o.opm0 : null;
      var go = SM_ ? ' data-smc="' + esc(o.c) + '"' : S.cos[o.c] ? ' data-q3c="' + esc(o.c) + '"' : r2.html ? ' data-rep="' + esc(ver(r2.html, r2.written)) + '"' : "";
      return "<tr" + go + ' tabindex="0"><td class="l rk">' + (i + 1) + "</td>" +
        '<td class="l nmc"><div class="nmw"><button type="button" class="star' + (FAV[o.c] ? " on" : "") + '" data-fav="' + esc(o.c) + '" aria-pressed="' + !!FAV[o.c] + '" title="즐겨찾기">' + (FAV[o.c] ? "★" : "☆") + "</button>" +
        '<span class="q3n"><b>' + esc(o.nm) + (o.sc ? ' <i class="jx-pvb" title="「전 종목 실적 스크리닝」 1단계 기준 통과 — ' + esc((o.sc.hit || []).map(function (h) { return JXH[h]; }).join(" · ")) + " · 매출 YoY " + pctTxt(o.sc.gs) + " · 영업이익 YoY " + pctTxt(o.sc.go) + '">◎ ' + esc(CQ) + "</i>" : "") + '</b><small><span class="tkc">' + esc(o.c) + "</span>" + (o.cat ? " · " + esc(o.cat) : "") + "</small></span></div></td>" +
        '<td class="v mc">' + mcap(o.mc) + "</td>" +
        ["t1", "t3", "tw", "tm", "t3m", "ty"].map(function (t) { return '<td class="rt" data-l="' + { t1: "1D", t3: "3D", tw: "1W", tm: "1M", t3m: "3M", ty: "YTD" }[t] + '">' + hx(o[t], null, t) + "</td>"; }).join("") +
        "<td>" + q3hist(o) + (o.m ? '<i class="mgh" title="' + esc(o.m) + '">인수</i>' : "") + "</td>" +
        '<td class="v">' + (o.opm == null ? "—" : o.opm.toFixed(1) + "%") + (dpp == null ? "" : '<small class="' + (dpp > 0 ? "up" : dpp < 0 ? "dn" : "na") + '">' + (dpp > 0 ? "+" : dpp < 0 ? "−" : "") + Math.abs(dpp).toFixed(1) + "%p</small>") + "</td>" +
        '<td class="dd"><b>' + (o.d ? esc(dlab(o.d)) : "—") + "</b>" + (o.cq ? '<small class="cq' + (other ? " ot" : "") + '">' + esc(o.cq) + (o.per ? " · " + esc(o.per) : "") + "</small>" : o.p ? '<small class="cq ot">' + esc(o.p) + (MK.m !== "jp" ? "" : " · 카부탄") + "</small>" : "") + "</td>" +
        "<td>" + q3spark(o) + "</td>" +
        "<td>" + (r2.html ? '<a class="q3r" href="' + esc(ver(r2.html, r2.written)) + '" target="_blank" rel="noopener noreferrer" title="' + esc(r2.verdict || "") + '">리포트</a>' : "") + "</td></tr>";
    }).join("");
    return head + '<div class="tblwrap"><table class="q3-t"><thead>' + th + "</thead><tbody>" + body + "</tbody></table></div>";
  }
  /* ---------- 10% 이상 상승(2026-12-11 사용자) — data/jp/px/up10.json(tools/build_up10.py). 달을 고르면 그 달을 날짜별로 ---------- */
  function up10Month(m) { return ((S.u10 || {}).items || []).filter(function (x) { return x.d.slice(0, 7) === m; }); }
  /* 10% 이상 상승 — 달 분석(2026-12-12 사용자: 달을 누르면 섹터별로 어디가 좋은지). 날짜별 목록 위에 요약·섹터 막대·날짜 막대·달×섹터 흐름표 */
  S.u10k = "n"; S.u10s = "";
  function u10Ana(all, months, L) {
    var q3 = (S.q3 && S.q3.items) || {}, uni = {};
    Object.keys(q3).forEach(function (c) { var k = secOf(c) || "기타"; uni[k] = (uni[k] || 0) + 1; });
    function agg(list) {
      var m = {};
      list.forEach(function (x) { var k = secOf(x.c) || "기타", o = m[k] || (m[k] = { s: k, co: {}, ev: 0, sum: 0, best: {} }); o.ev++; o.sum += x.r; o.co[x.c] = 1; if (!o.best[x.c] || o.best[x.c].r < x.r) o.best[x.c] = x; });
      return Object.keys(m).map(function (k) { var o = m[k]; o.n = Object.keys(o.co).length; o.avg = o.sum / o.ev; o.u = uni[k] || 0; o.rate = o.u ? o.n / o.u * 100 : 0; o.top = Object.keys(o.best).map(function (c) { return o.best[c]; }).sort(function (a, b) { return b.r - a.r; }); return o; });
    }
    var co = {}, rep = 0, best = null, sum = 0;
    L.forEach(function (x) { co[x.c] = (co[x.c] || 0) + 1; sum += x.r; if (!best || x.r > best.r) best = x; });
    Object.keys(co).forEach(function (c) { if (co[c] > 1) rep++; });
    var rows = agg(L), K = S.u10k;
    rows.sort(function (a, b) { return K === "rate" ? b.rate - a.rate || b.n - a.n : K === "avg" ? b.avg - a.avg : b.n - a.n || b.ev - a.ev; });
    var mx = Math.max.apply(null, rows.map(function (o) { return K === "rate" ? o.rate : K === "avg" ? o.avg : o.n; }).concat([1]));
    var lead = rows.slice().sort(function (a, b) { return b.n - a.n || b.ev - a.ev; })[0];
    var tile = function (v, l, sub) { return '<div class="u10a-t"><b>' + v + "</b><span>" + l + "</span>" + (sub ? "<small>" + sub + "</small>" : "") + "</div>"; };
    var h = '<section class="u10a"><header class="u10a-hd"><h3>' + (+S.u10m.slice(5)) + "월 한눈에</h3><span>섹터를 누르면 아래 날짜별 목록이 그 섹터만 남습니다</span></header>" +
      '<div class="u10a-tiles">' + tile(L.length + "건", "10% 이상 상승") + tile(Object.keys(co).length + "곳", "오른 회사") + tile("+" + (L.length ? (sum / L.length).toFixed(1) : "0") + "%", "평균 상승률") + tile(rep + "곳", "두 번 이상 오름") +
      (lead ? tile(esc(lead.s), "가장 많이 오른 섹터", lead.n + "곳 · 섹터 안 " + lead.rate.toFixed(0) + "%") : "") + (best ? tile("+" + best.r.toFixed(1) + "%", "가장 크게 오름", esc(best.n) + " · " + esc(md(best.d))) : "") + "</div>";
    // 섹터 막대
    h += '<div class="u10a-blk"><div class="u10a-bh"><h4>섹터별 10% 이상 오른 회사</h4><div class="seg u10a-sort">' + [["n", "회사 수"], ["rate", "섹터 안 비율"], ["avg", "평균 상승률"]].map(function (x) { return '<button data-u10k="' + x[0] + '" aria-pressed="' + (K === x[0]) + '">' + x[1] + "</button>"; }).join("") + "</div></div>" +
      '<p class="u10a-note">섹터 안 비율 = 이 달 오른 회사 ÷ 일본 스크리닝 종목 중 그 섹터 회사 수. 막대 길이 = 고른 기준.</p><div class="u10a-bars">' +
      rows.map(function (o) {
        var v = K === "rate" ? o.rate : K === "avg" ? o.avg : o.n, w = Math.max(1.5, v / mx * 100);
        return '<button class="u10a-r' + (S.u10s === o.s ? " on" : "") + '" data-u10s="' + esc(o.s) + '" aria-pressed="' + (S.u10s === o.s) + '"><span class="u10a-s">' + esc(o.s) + "</span>" +
          '<span class="u10a-bar"><svg viewBox="0 0 100 10" preserveAspectRatio="none" aria-hidden="true"><rect class="bg" x="0" y="0" width="100" height="10"/><rect class="v" x="0" y="0" width="' + w.toFixed(1) + '" height="10"/></svg></span>' +
          '<span class="u10a-v"><b>' + o.n + "곳</b><i>" + o.ev + "건</i></span>" +
          '<span class="u10a-v"><b>' + o.rate.toFixed(1) + "%</b><i>섹터 안 " + o.u + "곳 중</i></span>" +
          '<span class="u10a-v"><b class="up">+' + o.avg.toFixed(1) + "%</b><i>평균</i></span>" +
          '<span class="u10a-top">' + o.top.slice(0, 3).map(function (x) { return esc(x.n) + ' <em>+' + x.r.toFixed(0) + "%</em>"; }).join(" · ") + (o.top.length > 3 ? " 외 " + (o.top.length - 3) + "곳" : "") + "</span></button>";
      }).join("") + "</div></div>";
    // 날짜별 막대
    var days = [], by = {};
    L.forEach(function (x) { if (!by[x.d]) { by[x.d] = {}; days.push(x.d); } by[x.d][x.c] = 1; });
    days.sort();
    var dm = Math.max.apply(null, days.map(function (d) { return Object.keys(by[d]).length; }).concat([1]));
    h += '<div class="u10a-blk"><div class="u10a-bh"><h4>날짜별 오른 회사 수</h4><span class="u10a-note">막대를 누르면 그날로 내려갑니다</span></div><div class="u10a-days">' +
      days.map(function (d) { var n = Object.keys(by[d]).length, hh = Math.max(3, n / dm * 100); return '<button class="u10a-d" data-u10d="' + d + '" title="' + esc(dlab(d)) + " " + n + '곳"><b>' + n + '</b><svg viewBox="0 0 10 100" preserveAspectRatio="none" aria-hidden="true"><rect x="0" y="' + (100 - hh).toFixed(1) + '" width="10" height="' + hh.toFixed(1) + '"/></svg><span>' + (+d.slice(8)) + "</span><small>" + "일월화수목금토"[new Date(d + "T00:00:00").getDay()] + "</small></button>"; }).join("") + "</div></div>";
    // 달×섹터 흐름표
    var mons = months.slice().sort(), cell = {}, tot = {}, cm = 1;
    mons.forEach(function (m) { agg(up10Month(m)).forEach(function (o) { cell[o.s + "|" + m] = o.n; tot[o.s] = (tot[o.s] || 0) + o.n; if (o.n > cm) cm = o.n; }); });
    var secs = Object.keys(tot).sort(function (a, b) { return (cell[b + "|" + S.u10m] || 0) - (cell[a + "|" + S.u10m] || 0) || tot[b] - tot[a]; });
    h += '<div class="u10a-blk"><div class="u10a-bh"><h4>섹터 흐름 — 달별 오른 회사 수</h4><span class="u10a-note">진할수록 많음 · 칸을 누르면 그 달·섹터로</span></div><div class="u10a-hmw"><table class="u10a-hm"><colgroup><col class="sc">' + mons.map(function () { return "<col>"; }).join("") + '<col class="tc"></colgroup><thead><tr><th></th>' +
      mons.map(function (m) { return '<th class="' + (m === S.u10m ? "on" : "") + '"><button data-u10m="' + m + '">' + (m.slice(5) === "01" || m === mons[0] ? "<small>" + m.slice(2, 4) + "년</small>" : "") + (+m.slice(5)) + "월</button></th>"; }).join("") + '<th class="tot">합계</th></tr></thead><tbody>' +
      secs.map(function (k) {
        return "<tr" + (S.u10s === k ? ' class="on"' : "") + '><th scope="row">' + esc(k) + "</th>" + mons.map(function (m) { var n = cell[k + "|" + m] || 0, lv = n ? Math.min(5, Math.ceil(n / cm * 5)) : 0; return '<td class="lv' + lv + (m === S.u10m ? " on" : "") + '"><button data-u10m="' + m + '" data-u10hs="' + esc(k) + '"' + (n ? "" : " tabindex=\"-1\"") + ">" + (n || "") + "</button></td>"; }).join("") + '<td class="tot">' + tot[k] + "</td></tr>";
      }).join("") + "</tbody></table></div></div></section>";
    return h;
  }
  function up10View() {
    if (!S.u10) {
      if (!S.u10l) { S.u10l = 1; getJSON("data/jp/px/up10.json").then(function (d) { S.u10 = d; if (S.mode === "jps" && S.board === "up10") rerender(); }).catch(function () { S.u10 = { items: [] }; if (S.mode === "jps") rerender(); }); }
      return boardTabs() + '<div class="loading">불러오는 중…</div>';
    }
    var all = S.u10.items || [], months = [];
    all.forEach(function (x) { var m = x.d.slice(0, 7); if (months.indexOf(m) < 0) months.push(m); });
    if (!S.u10m || months.indexOf(S.u10m) < 0) S.u10m = months[0];
    if (!S.q3 && !S.q3l) { S.q3l = 1; getJSON("data/jp/px/q3.json").then(function (d) { S.q3 = d; if (S.mode === "jps" && S.board === "up10") rerender(); }).catch(function () { S.q3 = { items: {} }; }); }
    if (!S.sec && !S.secl) { S.secl = 1; getJSON("data/jp/sectors.json").catch(function () { return { sectors: [], items: {} }; }).then(function (d) { S.sec = d; if (S.mode === "jps" && S.board === "up10") rerender(); }); }
    var LM = up10Month(S.u10m), L = S.u10s ? LM.filter(function (x) { return (secOf(x.c) || "기타") === S.u10s; }) : LM, days = [], by = {};
    L.forEach(function (x) { if (!by[x.d]) { by[x.d] = []; days.push(x.d); } by[x.d].push(x); });
    var q3 = (S.q3 && S.q3.items) || {};
    var mlab = function (m) { return (+m.slice(5)) + "월"; };
    var h = boardTabs() +
      '<p class="stage-note">일본 스크리닝 종목이 <b>하루에 10% 이상</b>(종가 기준, 전날 종가 대비) 오른 날을 달별로 모았습니다. 달을 고르면 날짜별로 보입니다. 거래량 배수 = 그날 거래량 ÷ 직전 20일 평균. 줄을 누르면 재무·리포트가 열립니다. 기록 ' + esc(md(S.u10.updated)) + " " + esc((S.u10.updated || "").slice(11)) + "</p>" +
      '<div class="u10-ms">' + months.map(function (m) {
        var x = up10Month(m), nc = {}; x.forEach(function (y) { nc[y.c] = 1; });
        return '<button class="u10-m" data-u10m="' + m + '" aria-pressed="' + (m === S.u10m) + '"><small>' + m.slice(0, 4) + "</small><b>" + mlab(m) + "</b><span>" + x.length + "건 · " + Object.keys(nc).length + "곳</span></button>";
      }).join("") + "</div>";
    if (LM.length) h += u10Ana(all, months, LM);
    if (S.u10s) h += '<div class="u10a-flt">섹터 <b>' + esc(S.u10s) + "</b> 만 보는 중 · " + L.length + '건 <button data-u10s="">✕ 전체 보기</button></div>';
    if (!days.length) return h + '<div class="empty">이 달에는 10% 이상 오른 날이 없습니다.</div>';
    h += days.map(function (d) {
      return '<section class="u10-day" id="u10d-' + d + '"><header><b>' + esc(dlab(d)) + "</b><span>" + by[d].length + "곳</span></header>" +
        '<div class="u10-list">' + by[d].map(function (x) {
          var o = q3[x.c] || {};
          return '<div class="u10-row" data-q3c="' + esc(x.c) + '" tabindex="0" role="button"><span class="u10-nm"><b>' + esc(x.n) + '</b><i class="mono">' + esc(x.c) + " · " + esc(secOf(x.c) || "기타") + "</i></span>" +
            '<span class="u10-r">+' + x.r.toFixed(1) + "%</span>" +
            '<span class="u10-k"><i>종가</i>' + num(x.cl, x.cl < 100 ? 1 : 0) + "엔</span>" +
            '<span class="u10-k"><i>거래량</i>' + (x.vx != null ? x.vx.toFixed(1) + "배" : "—") + "</span>" +
            '<span class="u10-k"><i>시총</i>' + (o.mc != null ? mcap(o.mc) + "억엔" : "—") + "</span>" +
            '<span class="u10-sp">' + (o.sp ? q3spark(Object.assign({ c: x.c }, o)) : "") + "</span></div>";
        }).join("") + "</div></section>";
    }).join("");
    return h;
  }
  function scrView() {
    // 4Q26 판 = 스크리닝 표와 같은 모양(2026-12-16 사용자: 3Q26 판처럼 말고 스크리닝 표처럼, 기준 상자는 접어서)
    var Q4T = S.board === "q3" && MK.m === "jp" && S.jq === "4Q26";
    if (Q4T && !S.q4) { loadQ4(function () { if (S.mode === "jps" && S.jq === "4Q26") rerender(); }); return boardTabs() + '<div class="loading">불러오는 중…</div>'; }
    if (S.board === "q3" && !Q4T) return q3View();
    if (S.board === "fav") return favView();
    if (S.board === "up10") return up10View();
    if (S.board === "jx") return boardTabs() + '<div id="jxv"><div class="loading">불러오는 중…</div></div>';
    var q = S.q.trim().toLowerCase(), sm = S.smart, minmc = S.minmc || 0;
    var pool = Q4T ? Object.keys(S.q4.items || {}).map(function (c) { return S.cos[c]; }).filter(Boolean) : S.list;
    var rows = pool.filter(function (o) {
      if (!Q4T && !inScr(o)) return false;
      if (q && [o.n, o.en, o.tn, o.c, o.cat, o.bm].join(" ").toLowerCase().indexOf(q) < 0) return false;
      if (minmc && !((scv(o, "mc") || 0) >= minmc)) return false;
      if (S.favonly && !FAV[o.c]) return false;
      return !sm || sm.conds.every(function (c) { var v = scv(o, c.k); return v != null && (c.lo ? v <= c.v : v >= c.v); });
    });
    var k = (sm && sm.sort) || S.ssort || "mc", lo = (SC.filter(function (x) { return x.k === k; })[0] || {}).lo, dir = S.sdir || (lo ? 1 : -1);
    rows.sort(function (a, b) {
      var x = scv(a, k), y = scv(b, k);
      if (x == null) return 1; if (y == null) return -1;
      if (k === "d") return dir * String(x).localeCompare(String(y));
      if (k === "per") { if (x < 0) return 1; if (y < 0) return -1; }
      return dir * (x - y);
    });
    var nF = Object.keys(FAV).filter(function (c) { return S.cos[c] && inScr(S.cos[c]); }).length;
    var B = S.board, bd = BOARDS.filter(function (x) { return x.k === B; })[0];
    if (bd.f) rows = rows.filter(function (o) { return bd.f((S.px.items || {})[o.c]); });
    var head = boardTabs() + '<div class="ctl">' +
      '<div class="fld"><label for="ssort">정렬 기준</label><select id="ssort">' + SC.map(function (c) { return '<option value="' + c.k + '"' + (k === c.k ? " selected" : "") + ">" + c.s + "</option>"; }).join("") + "</select></div>" +
      '<div class="fld"><span>최소 시총</span><div class="seg" id="minmc">' + (MK.m === "us" ? [[0, "전체"], [100, "100억달러↑"], [1000, "1천억달러↑"], [10000, "1조달러↑"]] : MK.m === "kr" ? [[0, "전체"], [1000, "1천억원↑"], [10000, "1조원↑"], [100000, "10조원↑"]] : [[0, "전체"], [500, "500억엔↑"], [1000, "1천억엔↑"], [5000, "5천억엔↑"]]).map(function (v) { return '<button data-v="' + v[0] + '" aria-pressed="' + (minmc === v[0]) + '">' + v[1] + "</button>"; }).join("") + "</div></div>" +
      '<div class="fld"><span>즐겨찾기</span><div class="seg" id="favflt"><button data-v="0" aria-pressed="' + !S.favonly + '">전체</button><button data-v="1" aria-pressed="' + !!S.favonly + '">★만 ' + nF + "</button></div></div>" +
      '<div class="fld q"><label for="q">검색</label><input type="search" id="q" placeholder="종목명 · 코드 · 업종" value="' + esc(S.q) + '"></div>' +
      '<div class="count"><span class="today">' + todayKo() + "</span> · <b>" + rows.length + "</b>개 종목</div></div>" +
      '<div class="smart"><div class="smart-in"><span class="smart-ic">⌕</span><input type="text" id="sq" placeholder="조건으로 검색 — 예: 시총 1000억 이상, 매출성장 10% 이상, 주가 상승률 30% 이상, 영업이익률 15% 이상 순" value="' + esc(S.sq || "") + '"><button id="sqgo">검색</button>' + (sm ? '<button id="sqclear">해제</button>' : "") + "</div>" +
      '<div class="smart-hint">' + (sm ? "적용: " + sm.conds.map(function (c) { var x = SC.filter(function (y) { return y.k === c.k; })[0]; return "<b>" + esc(x.t) + " " + c.v + (c.lo ? " 이하" : " 이상") + "</b>"; }).join(" · ") + (sm.sort ? " · " + esc(SC.filter(function (y) { return y.k === sm.sort; })[0].t) + " 순" : "") : "시총·매출·매출성장·주가 상승률(1년·YTD)·PER·ROE·영업이익률 조건을 알아듣습니다. “~순”을 붙이면 그 기준으로 정렬합니다.") + "</div></div>" +
      '<p class="stage-note">' + (bd.f ? bd.note + " 주가 " + esc(md(S.px.updated)) + " " + esc((S.px.updated || "").slice(11)) + " 기준 · 카드를 누르면 큰 차트가 열립니다(Alt+H 수평선 · Alt+T 추세선)." : MK.m === "kr" ? '한국 스크리너입니다(시총 500 · 코스피·코스닥 거래대금 각 500). 매출·이익은 최근 4개 분기 합(TTM), 매출성장은 8개 분기가 모이기 전까지 연간 매출 성장률, PER·ROE 는 네이버 증권 값, 금액은 억원. 둘째 줄은 1년 주가와 분기별 매출액·영업이익 YoY — 노란 네모가 최근 실적 분기입니다. 회사를 누르면 재무제표·주가가 열립니다.' : MK.m === "us" ? '미국 전체 종목 스크리너입니다. 매출·이익은 SEC 분기 단독 최근 4개 분기 합(TTM), ROE = 최근 4개 분기 순이익 ÷ 최근 자기자본, 금액은 억달러. 둘째 줄은 1년 주가와 분기별 매출액·영업이익 YoY — 노란 네모가 최근 실적 분기입니다. 회사를 누르면 재무제표·주가가 열립니다.' : '텔레 2단계에 올라온 회사와 2단계 리포트를 쓴 회사를 모두 쌓아 둔 스크리너입니다. 매출·이익은 최근 4개 분기 합(TTM), ROE = 최근 4개 분기 순이익 ÷ 분기말 자기자본. 둘째 줄은 1년 주가와 분기별 매출액·영업이익 YoY — 노란 네모가 최근 실적발표 분기입니다. 회사를 누르면 리포트·재무제표·주가가 열립니다.') + "</p>";
    if (Q4T) head = head.replace('<div class="ctl">', jxCrit(false) + '<div class="ctl">').replace(/<p class="stage-note">[\s\S]*?<\/p>/, '<p class="stage-note">일본 주요 전 종목 ' + num(S.q4.n_universe || 1758) + "곳 가운데 4Q26 분기(10~12월에 끝난 분기) 결산단신이 1단계 발송 기준을 통과하고 제외 조건에 안 걸린 회사와 4Q26 리포트를 쓴 회사입니다. 결산단신이 나오는 대로 평일 15:40·16:10·16:45·17:10·18:00에 다시 돌립니다(판정 " + esc(S.q4.jx_updated || "—") + "). 줄을 누르면 재무·리포트가 열립니다.</p>");
    if (!rows.length) return head + '<div class="empty">조건에 맞는 종목이 없습니다.</div>';
    if (bd.f) return head + '<div class="pgrid' + (bd.k === "turn" ? " wide" : "") + '">' + rows.map(pcard).join("") + "</div>";
    var maxmc = Math.max.apply(null, rows.map(function (o) { return scv(o, "mc") || 0; })) || 1;
    var th = '<tr><th class="ns"></th><th class="l ns">#</th><th class="l ns">코드</th><th class="l ns">종목</th>' + SC.map(function (c) {
      return '<th data-sk="' + c.k + '"' + (k === c.k ? ' class="on"' : "") + ">" + c.t.replace("억엔", MK.big) + (k === c.k ? '<span class="ar">' + (dir < 0 ? "▼" : "▲") + "</span>" : "") + "</th>";
    }).join("") + "</tr>";
    var body = rows.map(function (o, i) {
      var x = (S.scr.items || {})[o.c] || {}, mc = scv(o, "mc"), w = Math.max(6, Math.round(60 * Math.sqrt((mc || 0) / maxmc)));
      var per = scv(o, "per"), en = (o.en && o.en !== o.n ? o.en.replace(/,? (Co\.,? )?(Ltd|Inc|Corporation|Holdings)\.?/g, "") : "");
      return '<tr class="main" data-c="' + esc(o.c) + '"><td class="fv"><button type="button" class="star' + (FAV[o.c] ? " on" : "") + '" data-fav="' + esc(o.c) + '" aria-pressed="' + !!FAV[o.c] + '" title="즐겨찾기">' + (FAV[o.c] ? "★" : "☆") + "</button></td>" +
        '<td class="l rk">' + (i + 1) + '</td><td class="l tk"><span class="tkc">' + esc(o.c) + "</span>" + (o.stage >= 3 ? '<span class="stgtag s' + o.stage + '">' + o.stage + "단계</span>" : "") + "</td>" +
        '<td class="l"><span class="nmrow"><span class="nm">' + esc(o.n) + (en ? "<small>(" + esc(en) + ")</small>" : "") + "</span></span>" + '<span class="ind">' + esc([x.cat || o.cat, o.bm].filter(Boolean).join(" · ")) + "</span></td>" +
        '<td class="mc">' + cl("시총(" + MK.big + ")") + mcap(mc) + '<i class="mcb" data-w="' + w + '"></i></td>' +
        "<td>" + cl("매출(" + MK.big + ")") + num(x.rev, x.rev != null && x.rev < 100 ? 1 : 0) + "</td>" +
        "<td>" + cl("매출성장") + pct(x.revg) + "</td><td>" + cl("1Y") + pct(x.py) + "</td><td>" + cl("YTD") + pct(x.ytd) + "</td>" +
        "<td>" + cl("PER") + (per == null ? "—" : per < 0 ? '<span class="na">적자</span>' : per.toFixed(1)) + "</td>" +
        "<td>" + cl("ROE") + (x.roe == null ? "—" : x.roe.toFixed(1)) + "</td><td>" + cl("OPM") + (x.opm == null ? "—" : x.opm.toFixed(1)) + "</td>" +
        '<td class="sd">' + cl("실적발표") + (o.d ? '<b class="ann">' + esc(md(o.d)) + "</b>" : "—") + "</td></tr>" +
        '<tr class="qrow" data-c="' + esc(o.c) + '"><td colspan="4" class="sp-big">' + bigSpark(o.c) + '</td><td colspan="9"><div class="qwrap">' + scrQ(o) + "</div></td></tr>";
    }).join("");
    return head + '<div class="tblwrap"><table class="main-t scr-t"><thead>' + th + "</thead><tbody>" + body + "</tbody></table></div>";
  }

  /* 2단계 발표일 — 달력은 늘 위에, 그 아래 한 주(월~토, 일요일은 발표 있을 때만). 달력에서 날을 누르면 그 주·그 날로(2026-11-24 사용자) */
  function wkMon(d) { var t = new Date(d + "T00:00:00"), w = (t.getDay() + 6) % 7; return addDays(d, -w); }
  function dayWeek(keys, dates) {
    S.dkeys = keys;
    var mon = wkMon(S.day || kstYmd()), td = kstYmd(), sun = addDays(mon, 6);
    var prev = keys.filter(function (k) { return k < mon; }).pop(), next = keys.filter(function (k) { return k > sun; })[0];
    if (prev) { var pm0 = wkMon(prev); prev = keys.filter(function (k) { return k >= pm0; })[0]; }   // 이전 주로 가면 그 주 첫 발표일
    var days = [0, 1, 2, 3, 4, 5, 6].map(function (i) { return addDays(mon, i); }).filter(function (d, i) { return i < 6 || dates[d]; });   // 월~토 항상, 일요일은 발표 있을 때만
    var tot = days.reduce(function (a, d) { return a + (dates[d] || 0); }, 0);
    return '<div class="dwk"><button class="dwk-n" data-dgo="' + (prev || "") + '"' + (prev ? "" : " disabled") + '>‹ 이전 주</button>' +
      '<div class="dwk-d">' + days.map(function (d) {
        var n = dates[d] || 0;
        return "<button " + (n ? 'data-dd="' + d + '"' : "disabled") + ' aria-pressed="' + (d === S.day) + '"' + (d === td ? ' class="now"' : "") + "><b>" + dlab(d) + "</b><span>" + n + "개</span></button>";
      }).join("") + "</div>" +
      '<button class="dwk-n" data-dgo="' + (next || "") + '"' + (next ? "" : " disabled") + '>다음 주 ›</button>' +
      '<span class="dwk-t">' + md(mon) + " ~ " + md(sun) + " · " + tot + "개</span></div>";
  }
  function dayMonth(dates) {
    var ym = S.dcalM || (S.day || kstYmd()).slice(0, 7), y = +ym.slice(0, 4), m = +ym.slice(5, 7);
    var start = wkMon(ym + "-01"), td = kstYmd(), mx = 0;
    Object.keys(dates).forEach(function (k) { if (k.slice(0, 7) === ym && dates[k] > mx) mx = dates[k]; });
    var pm = m === 1 ? (y - 1) + "-12" : y + "-" + ("0" + (m - 1)).slice(-2), nm = m === 12 ? (y + 1) + "-01" : y + "-" + ("0" + (m + 1)).slice(-2);
    var mtot = 0, cells = "";
    for (var i = 0; i < 42; i++) {
      var d = addDays(start, i);
      if (i % 7 === 0 && i > 0 && d.slice(0, 7) !== ym) break;
      var n = dates[d] || 0, inm = d.slice(0, 7) === ym; if (inm) mtot += n;
      var lv = n ? Math.min(4, 1 + Math.floor(3 * n / Math.max(1, mx))) : 0;
      cells += '<button class="dm-c' + (inm ? "" : " out") + (d === td ? " now" : "") + (lv ? " lv" + lv : "") + '"' + (n ? ' data-dd="' + d + '"' : " disabled") + ' aria-pressed="' + (d === S.day) + '"><b>' + (+d.slice(8)) + "</b>" + (n ? "<span>" + n + "개</span>" : "") + "</button>";
    }
    return '<div class="dmon"><div class="dmon-h"><button data-dcm="' + pm + '" aria-label="이전 달">‹</button><b>' + y + "년 " + m + "월</b><span>" + mtot + '개 발표</span><button data-dcm="' + nm + '" aria-label="다음 달">›</button></div>' +
      '<div class="dmon-g">' + "월화수목금토일".split("").map(function (w, i) { return "<i" + (i > 4 ? ' class="we"' : "") + ">" + w + "</i>"; }).join("") + cells + "</div></div>";
  }

  /* 일본 실적 분기(2026-12-16 사용자: 4Q26 도 일본 실적 첫 탭에) — 리포트 분기("2q", tools/res_quarters.py)로 나눔.
     4Q26 = 4Q26 리포트가 있는 회사. 3Q26 = 그 밖(4Q26 리포트만 있는 회사는 뺌) */
  function inJrq(o, q) {
    q = q || S.jrq || "3Q26";
    var q2 = (o.res || {})["2q"] || {};
    if (q === "4Q26") return !!q2["4Q26"];
    var ks = Object.keys(q2);
    return !ks.length || ks.some(function (k) { return k !== "4Q26"; });
  }
  function stageN(st) {
    var q = S.q.trim().toLowerCase();
    var rows = S.list.filter(function (o) { return (st === 2 ? o.stage >= 2 && inJrq(o) : stOf(o) === st) && (!q || [o.n, o.en, o.tn, o.c].join(" ").toLowerCase().indexOf(q) >= 0); });
    var day = st === 2 && S.view === "day" && !q, all = st === 2 && !day, nav = "";
    if (st === 2) {
      var dates = {}; S.list.forEach(function (o) { if (o.stage >= 2 && inJrq(o)) dates[o.d || "-"] = (dates[o.d || "-"] || 0) + 1; });
      var keys = Object.keys(dates).filter(function (k) { return k !== "-"; }).sort();
      if (!S.day) { try { S.day = sessionStorage.getItem("es-day"); } catch (e) {} }
      if (!S.day || !dates[S.day]) { var td = kstYmd(); S.day = keys.filter(function (k) { return k <= td; }).pop() || keys[keys.length - 1] || null; }
      var di = keys.indexOf(S.day);
      if (day) {
        rows = byGrade(sorted(rows.filter(function (o) { return o.d === S.day; })));
        nav = '<div class="cal">' + dayMonth(dates) + dayWeek(keys, dates) +
          '<div class="wnav"><button data-dstep="-1"' + (di <= 0 ? " disabled" : "") + ">‹ 이전 날</button><b>" + (S.day ? dlab(S.day) + " 발표" : "발표일 없음") + "</b><span>" + rows.length + '개</span><button data-dstep="1"' + (di >= keys.length - 1 ? " disabled" : "") + ">다음 날 ›</button></div></div>";
      } else {
        rows = rows.slice().sort(function (a, b) { return S.dir * String(a.d || "0").localeCompare(String(b.d || "0")) || grOf(a.c) - grOf(b.c) || (b.mc || 0) - (a.mc || 0); });
      }
    } else rows = sorted(rows);
    var vsel = st === 2 ? vselHtml() : "";
    var head = '<div class="ctl">' + vsel + (all ? "" : '<div class="fld"><span>정렬</span><select id="sort">' +
      COLS.filter(function (c) { return !/ns/.test(c.cls || ""); }).map(function (c) { return '<option value="' + c.k + '"' + (S.sort === c.k ? " selected" : "") + ">" + c.t + "</option>"; }).join("") +
      "</select></div>") + '<div class="fld"><span>순서</span><div class="seg" id="dir"><button data-v="-1" aria-pressed="' + (S.dir === -1) + '">' + (all ? "최근 발표 먼저" : "큰 순") + '</button><button data-v="1" aria-pressed="' + (S.dir === 1) + '">' + (all ? "오래된 발표 먼저" : "작은 순") + "</button></div></div>" +
      '<div class="fld q"><label for="q">검색</label><input type="search" id="q" placeholder="회사 이름 · 티커" value="' + esc(S.q) + '"></div>' +
      '<div class="count"><span class="today">' + todayKo() + "</span> · <b>" + rows.length + "</b>개 기업 · <button type=\"button\" class=\"chip\" data-memoio=\"out\">메모 내보내기</button> <button type=\"button\" class=\"chip\" data-memoio=\"in\">메모 불러오기</button></div></div>" + '<p class="stage-note">' + NOTE[st] + "</p>" + nav;
    if (!rows.length) return head + (q ? '<div class="empty">검색과 맞는 기업이 없습니다.</div>' : '<div class="empty-stage"><b>아직 ' + st + "단계 기업이 없습니다</b>" + EMPTY[st] + "</div>");
    var th = COLS.map(function (c) {
      var ar = S.sort === c.k ? '<span class="ar">' + (S.dir < 0 ? "▼" : "▲") + "</span>" : "";
      return '<th class="' + (c.cls || "") + '" data-k="' + c.k + '">' + c.t + ar + "</th>";
    }).join("");
    var maxmc = Math.max.apply(null, rows.map(function (o) { return o.mc || 0; })) || 1;
    function row(o, i) {
      var w = Math.max(6, Math.round(60 * Math.sqrt((o.mc || 0) / maxmc)));
      return '<tr class="main" data-c="' + esc(o.c) + '">' +
        '<td class="l rk">' + (i + 1) + '</td><td class="l tk"><span class="tkc">' + esc(o.c) + "</span>" + (o.d ? '<span class="ann">' + md(o.d) + "(" + "일월화수목금토"[new Date(o.d + "T00:00:00").getDay()] + ") 발표</span>" : "") + (st === 2 && o.stage >= 3 ? '<span class="stgtag s' + o.stage + '">' + o.stage + "단계</span>" : "") + mehBtn(o.c) + "</td>" +
        '<td class="l"><span class="nmrow"><span class="nm">' + esc(o.n) + (o.en && o.en !== o.n ? "<small>(" + esc(o.en.replace(/,? (Co\.,? )?(Ltd|Inc|Corporation|Holdings)\.?/g, "")) + ")</small>" : "") + "</span></span>" + '<span class="ind">' + esc(o.bm || o.cat || "") + "</span></td>" +
        '<td class="mc">' + cl("시총(억엔)") + mcap(o.mc) + "</td>" +
        "<td>" + cl("PER") + (o.per != null ? o.per.toFixed(1) : "—") + "</td>" +
        "<td>" + cl("매출 YoY") + pct(o.rev) + "</td><td>" + cl("영업이익 YoY") + pct(o.op) + "</td><td>" + cl("다음 날") + pct(o.d1) + "</td>" +
        "<td>" + cl("거래량") + (o.vr ? o.vr.toFixed(1) + "배" : "—") + "</td>" +
        '<td class="l by">' + cl("올린 사람") + (o.by ? esc(o.by) : '<span class="na" title="봇이 [볼 후보]를 누른 사람을 아직 기록하지 않습니다">—</span>') + '</td><td class="l">' + cl("리서치") + resTag(o) + "</td></tr>" +
        '<tr class="qrow" data-c="' + esc(o.c) + '"><td></td><td class="sp-td">' + irc(o.c) + spark(o.c) + "</td>" +
        (S.qy[o.c] && S.qy[o.c].length ? '<td colspan="9"><div class="qwrap">' + qline(o.c) + '<div class="memo-side">' + memoBox(o.c) + "</div></div></td></tr>"
          : '<td class="ql-td">' + qline(o.c) + '</td><td colspan="8" class="memo-td">' + memoBox(o.c) + "</td></tr>");
    }
    var last = null, body = rows.map(function (o, i) {
      var sep = all && o.d !== last ? '<tr class="dsep"><td colspan="11">' + (o.d ? dlab(o.d) + " 발표" : "발표일 모름") + "</td></tr>" : "";
      last = o.d; return sep + row(o, i);
    }).join("");
    return head + '<div class="tblwrap"><table class="main-t"><tbody>' + body + "</tbody></table></div>";
  }

  /* ---------- 상세 패널 ---------- */
  var panel = document.getElementById("panel"), pin = document.getElementById("pin"), scrim = document.getElementById("scrim");
  var CO = {};
  function openCo(c) {
    var o = S.cos[c];
    if (!o) return closePanel();
    pin.innerHTML = '<div class="loading">불러오는 중…</div>';
    panel.classList.add("on"); scrim.classList.add("on"); document.body.style.overflow = "hidden";
    var ck = MK.co + c;
    (CO[ck] ? Promise.resolve(CO[ck]) : getJSON(ck + ".json").catch(function () { return {}; })).then(function (d) { CO[ck] = d; drawPanel(o, d); panel.focus(); });
  }
  /* 카드 맨 위 링크 줄(2026-11-13 사용자): 트레이딩뷰 · 카부탄 · (M/D) 실적설명회 PDF · 한글 번역 — PDF 목록은 data/jp/pdf.json(tools/pdf_index.py) */
  function docChips(c) {
    var ce = encodeURIComponent(c), p = (S.pdf.items || {})[c], h = "";
    if (MK.m === "kr") {   // 한국: 네이버 증권 · 트레이딩뷰 · DART 공시
      var ok = S.cos[c] || {};
      return '<a class="chip" href="https://finance.naver.com/item/main.naver?code=' + ce + '" target="_blank" rel="noopener noreferrer">네이버 증권 ↗</a>' +
        '<a class="chip" href="https://www.tradingview.com/chart/?symbol=KRX%3A' + ce + '" target="_blank" rel="noopener noreferrer">트레이딩뷰 ↗</a>' +
        (ok.rcp ? '<a class="chip" href="https://dart.fss.or.kr/dsaf001/main.do?rcpNo=' + encodeURIComponent(ok.rcp) + '" target="_blank" rel="noopener noreferrer">DART ' + esc(ok.cq || "") + ' 정기보고서 ↗</a>' : "") +
        '<a class="chip" href="https://dart.fss.or.kr/dsab007/main.do?option=corp&amp;textCrpNm=' + encodeURIComponent(ok.n || c) + '" target="_blank" rel="noopener noreferrer">DART 공시 ↗</a>';
    }
    if (MK.m === "us") {   // 미국: 트레이딩뷰 · 야후 · SEC 공시
      var o = S.cos[c] || {};
      return '<a class="chip" href="https://www.tradingview.com/chart/?symbol=' + encodeURIComponent(c.replace(".", "_")) + '" target="_blank" rel="noopener noreferrer">트레이딩뷰 ↗</a>' +
        '<a class="chip" href="https://finance.yahoo.com/quote/' + encodeURIComponent(c.replace(".", "-")) + '" target="_blank" rel="noopener noreferrer">야후 ↗</a>' +
        (o.cik ? '<a class="chip" href="https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&amp;CIK=' + encodeURIComponent(o.cik) + '&amp;type=10-Q" target="_blank" rel="noopener noreferrer">SEC 10-Q ↗</a>' : "");
    }
    h += '<a class="chip" href="https://www.tradingview.com/chart/?symbol=TSE%3A' + ce + '" target="_blank" rel="noopener noreferrer">트레이딩뷰 ↗</a>';
    h += '<a class="chip" href="https://kabutan.jp/stock/?code=' + ce + '" target="_blank" rel="noopener noreferrer">카부탄 ↗</a>';
    if (p && p.s) {   // 실적설명회 자료(2026-11-15 사용자 — 결산단신 말고 이것, 번역도 이것)
      var base = "research/" + ce + "/";
      h += '<a class="chip" href="' + base + 'setsumei.pdf" target="_blank" rel="noopener">(' + md(p.s) + ") 실적설명회 PDF</a>";
      h += p.sko ? '<a class="chip k" href="' + base + 'setsumei_ko.pdf" target="_blank" rel="noopener">한글 번역</a>'
        : '<button type="button" class="chip off" data-tr="' + esc(c) + '" title="번역본이 아직 없습니다. 누르면 Claude에 붙여 넣을 번역 요청 문구가 복사됩니다(자동 번역 안 함)">한글 번역 요청</button>';
    } else if (p && p.t) {
      h += '<span class="chip off" title="이 회사는 아직 실적설명회 자료를 받지 못했습니다(안 냈거나 아직 안 올라옴)">실적설명회 PDF 없음</span>';
    }
    return h;
  }
  function drawPanel(o, d) {
    var rec = d.rec || {}, card = o.card || {};
    var rx = [];
    if (o.d1 != null) rx.push(['다음 날 ' + pctTxt(o.d1), o.d1]);
    if (rec.px && rec.px.d5 != null) rx.push(["5일 " + pctTxt(rec.px.d5), rec.px.d5]);
    if (o.vr) rx.push(["거래량 " + o.vr.toFixed(1) + "배", 0]);
    if (rec.cons && rec.cons.pct != null) rx.push(["컨센 대비 " + pctTxt(rec.cons.pct), rec.cons.pct]);
    if (rec.beat && rec.beat.pct != null) rx.push(["회사 예상 대비 " + pctTxt(rec.beat.pct), rec.beat.pct]);
    (o.tags || []).filter(function (t) { return t !== "실적 호조"; }).forEach(function (t) { rx.push([t, /상향/.test(t) ? 1 : /하향/.test(t) ? -1 : 0]); });
    var hist = (o.tg && o.tg.hist) || [], at = {};
    hist.forEach(function (h) { if (h.ev === "카드") at[h.stage] = h.date; });
    var track = STAGES.map(function (s) {
      var cls = s.n < o.stage ? "done" : s.n === o.stage ? "cur" : "";
      var when = s.n === 1 ? (o.d ? md(o.d) + " 발표" : "") : at[s.n] ? at[s.n].slice(5, 10).replace("-", "/") + " 진입" : "—";
      return '<div class="s' + s.n + " " + cls + '"><b>' + esc(s.lab) + "</b>" + esc(when) + "</div>";
    }).join("");
    var US = MK.m !== "jp";   // 미국·한국 = 단계 대신 실적 스크리닝 판정
    var head0 = '<div class="ptop"><div><div class="dtk">' + MK.ex + " : " + esc(o.c) + "</div>" +
      '<h2 class="dnm" id="d-title">' + esc(o.n || o.en) + (o.en && o.en !== o.n ? "<small>(" + esc(o.en) + ")</small>" : "") + (US ? "" : mehBtn(o.c)) + "</h2>" +
      '<div class="chips">' + (o.cat ? '<span class="chip k">' + esc(o.cat) + "</span>" : "") +
      (US ? (o.sc ? '<span class="chip st s2">◎ ' + esc(o.scl || "3Q26") + " 스크리닝 통과</span>" : "") : '<span class="chip st s' + o.stage + '">' + o.stage + "단계</span>") +
      (o.g ? '<span class="chip ' + (GRADE_UP[o.g] ? "gu" : GRADE_DN[o.g] ? "gd" : "") + '">' + esc(o.g) + "</span>" : "") +
      (o.d ? '<span class="chip">' + md(o.d) + (o.pre ? " 발표 " + (o.est ? "예상" : "예정") : " 발표") + (o.p || o.q ? " · " + esc(o.p || o.q) : "") + "</span>" : "") +
      (o.by ? '<span class="chip">올린 사람 · ' + esc(o.by) + "</span>" : "") +
      (o.card && o.card.memo ? '<span class="chip k">메모 · ' + esc(o.card.memo) + "</span>" : "") +
      docChips(o.c) + "</div>" +
      (rx.length ? '<div class="react">' + rx.map(function (r) { return '<span class="rx ' + (r[1] > 0 ? "up" : r[1] < 0 ? "dn" : "") + '">' + esc(r[0]) + "</span>"; }).join("") + "</div>" : "") +
      (d.note && d.note.headline ? '<p class="headline">' + esc(d.note.headline) + "</p>" : "") +
      '</div><button class="x" id="px" aria-label="닫기">✕</button></div>' +
      (US ? usJudge(o) : '<div class="track">' + track + "</div>");
    var rec = d.rec, last = d.px && d.px.length ? d.px[d.px.length - 1][1] : o.px;
    var kv = US ? usKv(o, last) : [["종가", num(last, last < 100 ? 1 : 0) + "엔"], ["시가총액", mcap(o.mc) + "억엔"], ["PER", o.per != null ? o.per.toFixed(1) + "배" : "—"],
      ["다음 날 주가", pct(o.d1)], ["매출 YoY", pct(o.rev)], ["영업이익 YoY", pct(o.op)]];
    if (rec && rec.progress && rec.progress.pct != null) kv.push(["진척률 차(%p)", pct(rec.progress.diff != null ? rec.progress.diff : o.prog)]);
    if (rec && rec.next_guide && rec.next_guide.op_g != null) kv.push(["다음 해 영업이익 예상", pct(rec.next_guide.op_g)]);
    if (o.vr) kv.push(["거래량(평소 대비)", o.vr.toFixed(1) + "배"]);
    var bm = S.bm[o.c], sum = (bm && bm.sum) || (d.note && d.note.about) || (US ? [o.about, o.bm].filter(Boolean).join(" · ") : o.bm) || "";
    var fr = fsRows(o, d);
    var moDone = o.res.m && o.res.m.status === "완료" && o.res.m.html ? o.res.m : null;
    pin.innerHTML = head0 +
      (sum ? '<div class="dsec">기업 개요</div><div class="box"><p>' + esc(sum) + "</p></div>" : "") +
      (o.res["2"] || (!US && o.stage >= 2 && !o.study && !o.res.m) || moDone ? '<div class="dsec">2단계 리서치</div><div id="r2"></div>' +
        (moDone ? '<div class="box"><p><b>월차 리포트</b> · <a href="' + esc(ver(moDone.html, moDone.written)) + '" target="_blank" rel="noopener">리포트 전문 열기 ↗</a></p></div>' : "") : "") +   // 월차 리포트도 2단계 리서치 아래(2026-11-17 사용자)
      '<div class="dsec">주가 · 1년<span class="hint">점선 = 실적 발표일</span></div>' + chart(d.px, o.pre ? null : o.d) +   // 순서: 주가 → 재무제표 → 데이터(2026-11-13 사용자)
      '<div class="dsec"><span>분기 재무제표' + (S.xl[o.c] ? ' <a class="xl" href="' + MK.xl + esc(o.c) + '.xlsx?v=' + encodeURIComponent(S.xl[o.c]) + '" download>xlsx 다운로드</a>' : '') + '</span><span class="hint">' + MK.big + ' · 오른쪽이 최근</span></div>' + fsGrid(o, d) +
      (fr.length > 1 ? '<div class="charts" id="fsc">' + barLine(fr, 0, "매출액") + barLine(fr, 1, "영업이익") + "</div>" : "") +
      '<div class="charts" id="kd-key"></div><div id="kd-main"></div>' +   // 기업 데이터 차트(kd.js · data/jp/kd/<코드>.json) — 자료 있는 회사만 채워짐
      (S.mo[o.c] ? '<details class="mo" id="mo"><summary><b>월차</b><span id="mo-sum">' + esc(S.mo[o.c]) + ' 까지 · 눌러서 펼치기</span></summary><div id="mo-body" class="mo-body"><p class="na">불러오는 중…</p></div></details>' : "") +
      '<div class="dsec">기본 정보</div><div class="kmini">' + kv.map(function (k) { return "<div><span>" + k[0] + "</span><b>" + k[1] + "</b></div>"; }).join("") + "</div>" +
      bmBlock(bm);
    document.getElementById("px").onclick = function () { location.hash = back(); };
    pin.querySelectorAll("[data-tr]").forEach(function (b) {   // 번역본 없음 → 요청 문구 복사(번역은 사용자가 따로 요청, 2026-11-13)
      b.onclick = function () {
        var c = b.dataset.tr, t = (o.n || c) + "(" + c + ") 실적설명회 자료 한글 번역해줘 — 실적 스크리너 docs/research/" + c + "/setsumei.pdf → setsumei_ko.pdf";
        var ok = function () { b.textContent = "요청 문구 복사됨"; setTimeout(function () { b.textContent = "한글 번역 요청"; }, 2000); };
        if (navigator.clipboard) navigator.clipboard.writeText(t).then(ok, function () { window.prompt("복사해서 Claude에 붙여 넣으세요", t); });
        else window.prompt("복사해서 Claude에 붙여 넣으세요", t);
      };
    });
    pin.querySelectorAll("[data-pick]").forEach(function (b) {
      b.onclick = function () { togglePick(b.dataset.pc, b.dataset.pick); drawPanel(o, d); if (app.querySelector("#view")) render(); };
    });
    pin.querySelectorAll(".bm-bar i[data-w]").forEach(function (i) { i.style.width = i.dataset.w + "%"; });
    bindChart(pin);
    if (window.KD && !US) KD.mount(o.c, document.getElementById("kd-key"), document.getElementById("kd-main"));
    var fw = pin.querySelector(".fswrap"); if (fw) fw.scrollLeft = fw.scrollWidth;
    /* 2단계 요청이 없는 회사(오프라인 스터디로만 들어왔거나 월차만 있는 곳)는 「2단계 리서치 대기」를 띄우지 않음(2026-11-17 사용자) */
    if (o.res["2"] || (!US && o.stage >= 2 && !o.study && !o.res.m)) research(o, 2, document.getElementById("r2"));
    if (S.mo[o.c]) monthly(o.c);
  }
  /* 월차 — 접어 두고, 펼치면 최근 13개월 표(전년 대비 칸은 100 기준 색) */
  function monthly(c) {
    getJSON("data/jp/monthly/" + c + ".json").then(function (m) {
      var rows = m.rows.slice(-13), sum = document.getElementById("mo-sum"), body = document.getElementById("mo-body");
      if (!body) return;
      var last = rows[rows.length - 1], k = m.ratio.indexOf(true);
      if (k >= 0 && last[k + 1] != null) sum.textContent = last[0].replace("-", "년 ") + "월 " + m.cols[k] + " " + last[k + 1] + "% · 눌러서 펼치기";
      var head = '<tr><th class="l"></th>' + rows.map(function (r) { return "<th>" + esc(r[0].slice(2).replace("-", ".")) + "</th>"; }).join("") + "</tr>";
      var body2 = m.cols.map(function (col, i) {
        return '<tr><th class="l">' + esc(col) + "</th>" + rows.map(function (r) {
          var v = r[i + 1];
          if (v == null) return '<td class="na">—</td>';
          return m.ratio[i] ? '<td class="mo-c ' + tone(v - 100) + '">' + v.toFixed(1) + "</td>" : "<td>" + num(v, v % 1 ? 1 : 0) + "</td>";
        }).join("") + "</tr>";
      }).join("");
      body.innerHTML = '<div class="mo-wrap"><table class="mo-t"><thead>' + head + "</thead><tbody>" + body2 + "</tbody></table></div>" +
        '<p class="note">전년 대비는 전년 같은 달 = 100. 칸 색: 100보다 크면 빨강, 작으면 파랑.' + (m.note ? " " + esc(m.note) + "." : "") +
        (m.src && /^https:\/\//.test(m.src) ? ' <a href="' + esc(m.src) + '" target="_blank" rel="noopener noreferrer">원문 ↗</a>' : "") + "</p>";
      var w = body.querySelector(".mo-wrap"); document.getElementById("mo").addEventListener("toggle", function () { w.scrollLeft = w.scrollWidth; });
    }).catch(function () { var b = document.getElementById("mo-body"); if (b) b.innerHTML = '<p class="na">월차를 못 불러왔습니다.</p>'; });
  }
  /* BM — 사업부문별 매출 비중 + 2~3줄 설명 */
  function bmBlock(bm) {
    if (!bm || !bm.seg || !bm.seg.length) return "";
    var mx = Math.max.apply(null, bm.seg.map(function (s) { return s.p || 0; })) || 1;
    return '<div class="dsec">BM · 사업부문<span class="hint">매출 비중 · ' + esc(bm.asof || "") + "</span></div>" +
      '<div class="bm">' + bm.seg.map(function (s) {
        return '<div class="bm-r"><div class="bm-h"><b>' + esc(s.n) + '</b><span class="bm-p">' + (s.p != null ? s.p.toFixed(1) + "%" : "—") +
          '</span></div><div class="bm-bar"><i data-w="' + (s.p != null ? (s.p / mx * 100).toFixed(1) : 0) + '"></i></div><p>' + esc(s.d || "") + "</p></div>";
      }).join("") + "</div>";
  }
  /* 막대(금액) + 꺾은선(YoY) — 최근 10개 분기 */
  function barLine(rows, k, title) {
    var r = rows.slice(-10), W = 440, H = 190, L = 34, R = 38, T = 22, B = 26, n = r.length;
    var vals = r.map(function (x) { return x.v[k]; }), ys = r.map(function (x) { return x.yoy[k]; });
    var vmax = Math.max.apply(null, vals.map(function (v) { return Math.max(0, v || 0); })), vmin = Math.min(0, Math.min.apply(null, vals.map(function (v) { return v || 0; })));
    if (vmax === vmin) vmax = vmin + 1;
    var yv = ys.filter(function (v) { return v != null; }), ymax = Math.max.apply(null, yv.concat([10])), ymin = Math.min.apply(null, yv.concat([0]));
    var pad = (ymax - ymin) * 0.12; ymax += pad; ymin -= pad;
    var bw = (W - L - R) / n, x = function (i) { return L + bw * i + bw / 2; };
    var yb = function (v) { return T + (H - T - B) * (1 - (v - vmin) / (vmax - vmin)); };
    var yl = function (v) { return T + (H - T - B) * (1 - (v - ymin) / (ymax - ymin)); };
    var bars = r.map(function (xq, i) {
      var v = vals[i] || 0, y0 = yb(0), y1 = yb(v);
      return '<rect class="b' + (xq.m ? " m" : "") + (v < 0 ? " neg" : "") + '" x="' + (x(i) - bw * 0.32).toFixed(1) + '" y="' + Math.min(y0, y1).toFixed(1) + '" width="' + (bw * 0.64).toFixed(1) + '" height="' + Math.max(1, Math.abs(y1 - y0)).toFixed(1) + '"><title>' + esc(xq.p + " " + num(v, Math.abs(v) < 100 ? 1 : 0) + "억엔" + (xq.m ? " · 인수" : "")) + "</title></rect>" +
        '<text class="bl" x="' + x(i).toFixed(1) + '" y="' + (H - 9) + '">' + esc(xq.p) + "</text>";
    }).join("");
    var pts = [], dots = "";
    ys.forEach(function (v, i) {
      if (v == null) return;
      pts.push(x(i).toFixed(1) + "," + yl(v).toFixed(1));
      dots += '<circle class="yd" cx="' + x(i).toFixed(1) + '" cy="' + yl(v).toFixed(1) + '" r="3.6"><title>' + esc(r[i].p + " YoY " + pctTxt(v)) + "</title></circle>" +
        '<text class="yt ' + (v >= 0 ? "u" : "d") + '" x="' + x(i).toFixed(1) + '" y="' + (yl(v) - 7).toFixed(1) + '">' + (v > 0 ? "+" : v < 0 ? "−" : "") + (Math.abs(v) >= 1000 ? Math.round(Math.abs(v) / 100) / 10 + "k" : Math.round(Math.abs(v))) + "%</text>";
    });
    var z = ymin < 0 && ymax > 0 ? '<line class="z" x1="' + L + '" x2="' + (W - R) + '" y1="' + yl(0).toFixed(1) + '" y2="' + yl(0).toFixed(1) + '"/>' : "";
    return '<figure class="bl-chart"><figcaption><b>' + title + '</b><span><i class="kb"></i>금액(' + MK.big + ') <i class="kl"></i>YoY(%)</span></figcaption>' +
      '<svg viewBox="0 0 ' + W + " " + H + '" role="img" aria-label="' + title + ' 10개 분기">' +
      '<text class="ax" x="' + (L - 4) + '" y="' + (T - 8) + '" text-anchor="end">' + num(vmax, vmax < 100 ? 1 : 0) + "</text>" +
      '<text class="ax" x="' + (W - R + 4) + '" y="' + (T - 8) + '">' + Math.round(ymax) + "%</text>" + z + bars +
      (pts.length > 1 ? '<polyline class="yl" points="' + pts.join(" ") + '"/>' : "") + dots + "</svg></figure>";
  }
  /* 2단계 리서치 분기 탭(2026-12-16 사용자): 2026 3Q·4Q … 내년까지 줄 세우고, 리포트가 있는 분기만 누를 수 있게. 자료 research/index.json "2q"(tools/res_quarters.py) */
  function qOrd(k) { return +k.slice(2) * 10 + +k.charAt(0); }
  function research(o, st, box) {
    var r = o.res[String(st)], qtabs = "";
    var Q2 = st === 2 && o.res["2q"];
    if (Q2 && Object.keys(Q2).length) {
      var ql = ["3Q26", "4Q26", "1Q27", "2Q27", "3Q27", "4Q27"];
      Object.keys(Q2).forEach(function (k) { if (ql.indexOf(k) < 0) ql.push(k); });
      ql.sort(function (a, b) { return qOrd(a) - qOrd(b); });
      var have = ql.filter(function (k) { return Q2[k]; }), sel = box.dataset.q && Q2[box.dataset.q] ? box.dataset.q : have[have.length - 1];
      r = Q2[sel];
      qtabs = '<div class="rq-tabs" role="tablist">' + ql.map(function (k) {
        var lab = "20" + k.slice(2) + " " + k.slice(0, 2) + " 리포트";
        return Q2[k] ? '<button type="button" role="tab" data-rq="' + k + '" aria-pressed="' + (k === sel) + '">' + lab + "</button>" : '<span class="rq-off" title="아직 리포트 없음">' + lab + "</span>";
      }).join("") + "</div>";
    }
    if (!r || r.status !== "완료") {
      box.innerHTML = '<div class="box wait"><span class="dot"></span><div><b>' + st + "단계 리서치 " + esc((r && r.status) || "대기") + "</b><p class=\"na\">" +
        (o.q4 && st === 2 ? "4Q26 1단계 기준 통과 — 리포트는 아직 쓰지 않았습니다(요청하면 결산단신·설명회 자료로 작성해 이곳에 붙습니다)." : (st === 2 ? "2단계 실적 분석 리서치" : "3단계 딥 리포트") + "가 자동으로 돌아 이곳에 붙습니다.") + (r && r.queued ? " 대기열 등록 " + esc(r.queued) : "") + "</p></div></div>";
      return;
    }
    var link = r.html && /^research\/(?:[0-9A-Z]{4}|us\/[A-Z][A-Z.\-]{0,9})\/stage[23](?:_[1-4]Q\d\d)?\.html$/.test(r.html)
      ? '<a class="art" href="' + esc(ver(r.html, r.written)) + '" target="_blank" rel="noopener">리서치 전문 열기 ↗</a>'
      : r.artifact && /^https:\/\/claude\.ai\//.test(r.artifact)
      ? '<a class="art" href="' + esc(r.artifact) + '" target="_blank" rel="noopener noreferrer">리서치 전문 보기 ↗</a>'
      : '<button class="art" data-md="' + esc(r.file) + '">리서치 전문 펼치기</button>';
    box.innerHTML = qtabs + '<div class="box rsum"><div class="rs-top"><span class="tag ok">' + st + "단계 완료</span><b>" + esc(r.verdict || r.title || "") + "</b></div>" +
      '<p class="na">' + esc(r.kind || "") + " · " + esc(r.written || "") + "</p>" + link + '<div class="rs-md"></div></div>';
    box.querySelectorAll("[data-rq]").forEach(function (b) { b.onclick = function () { box.dataset.q = b.dataset.rq; research(o, st, box); }; });
    var btn = box.querySelector("button.art");
    if (btn) btn.onclick = function () {
      var mdBox = box.querySelector(".rs-md");
      if (mdBox.innerHTML) { mdBox.innerHTML = ""; btn.textContent = "리서치 전문 펼치기"; return; }
      getText("data/jp/" + btn.dataset.md).then(function (txt) { mdBox.innerHTML = '<div class="md">' + mdRender(txt) + "</div>"; btn.textContent = "접기"; });
    };
  }
  /* 분기 재무제표 — 열 = 분기(오른쪽이 최근), 행 = 매출·영업이익(이익률)·순이익, 칸마다 값·전 분기 대비·전년 대비 */
  /* ---------- 스몰캡 기업 창(2026-12-11 사용자: 일본 스크리닝처럼) — data/jp/small/co/<코드>.json(tools/build_small_co.py, 카부탄 결산·개요) ---------- */
  function openSmall(c) {
    var it = S.sm && S.sm.items && S.sm.items[c];
    pin.innerHTML = '<div class="loading">불러오는 중…</div>';
    panel.classList.add("on"); scrim.classList.add("on"); document.body.style.overflow = "hidden";
    var ck = "data/jp/small/co/" + c;
    (CO[ck] ? Promise.resolve(CO[ck]) : getJSON(ck + ".json").catch(function () { return null; })).then(function (d) {
      if (!d) { pin.innerHTML = '<div class="ptop"><div><h2 class="dnm">' + esc((it && it.n) || c) + '</h2><p class="na">상세 자료가 아직 없습니다(tools/build_small_co.py). <a href="https://kabutan.jp/stock/finance?code=' + encodeURIComponent(c) + '" target="_blank" rel="noopener">카부탄 결산 ↗</a></p></div><button class="x" id="px" aria-label="닫기">✕</button></div>'; document.getElementById("px").onclick = function () { location.hash = back(); }; return; }
      CO[ck] = d; drawSmall(c, it || {}, d); panel.focus();
    });
  }
  /* ---------- 한국 기업 창(트레이딩 탭, 2026-12-11 사용자: 일본 스크리닝 창처럼 + 상대강도 칸) — data/kr/trade/co/<코드>.json(tools/build_trade.py) ---------- */
  function openKr(c, tid, toRs) {
    pin.innerHTML = '<div class="loading">불러오는 중…</div>';
    panel.classList.add("on"); scrim.classList.add("on"); document.body.style.overflow = "hidden";
    var ck = "data/kr/trade/co/" + c;
    var ak = "data/kr/all/co/" + c;   // 테마 밖 종목 = 한국 전 종목 기업 창
    (CO[ck] ? Promise.resolve(CO[ck]) : CO[ak] ? Promise.resolve(CO[ak]) : getJSON(ck + ".json").catch(function () { return getJSON(ak + ".json").then(function (x) { CO[ak] = x; return x; }); }).catch(function () { return null; })).then(function (d) {
      if (!d) { pin.innerHTML = '<div class="ptop"><div><h2 class="dnm">' + esc(c) + '</h2><p class="na">기업 자료가 아직 없습니다.</p></div><button class="x" id="px" aria-label="닫기">✕</button></div>'; document.getElementById("px").onclick = closePanel; return; }
      CO[ck] = d; drawKr(c, d, tid); panel.focus();
      if (toRs) { var r = document.getElementById("kr-rs"); if (r) r.scrollIntoView({ block: "start" }); } else panel.scrollTop = 0;
    });
  }
  window.KROpen = openKr;
  function krRel(r, lab, unit) {
    if (!r) return '<p class="na">비교할 거래일이 모자랍니다.</p>';
    var u = r.up || {}, dn = r.dn || {};
    var pc = function (v) { return v == null ? "—" : (v > 0 ? "+" : "") + v.toFixed(2) + "%"; };
    var card = function (t, x, good) {
      if (!x || !x.n) return "";
      var cap = x.cap, ok = good(cap);
      return '<div class="kr-rc ' + (ok ? "ok" : "bad") + '"><div class="kr-rc-h">' + t + ' <small>' + x.n + "일</small></div>" +
        '<div class="kr-rc-v"><div><em>' + lab + "</em><b class=\"" + (x.b > 0 ? "up" : "dn") + '">' + pc(x.b) + '</b></div><i>→</i><div><em>이 종목</em><b class="' + (x.s > 0 ? "up" : "dn") + '">' + pc(x.s) + "</b></div></div>" +
        '<div class="kr-rc-f"><span>' + (t.indexOf("오른") >= 0 ? "따라 오른 정도" : "따라 빠진 정도") + " <b>" + (cap == null ? "—" : cap + "%") + "</b></span><span>" + lab + "보다 " + (t.indexOf("오른") >= 0 ? "더 오른" : "덜 빠진") + " 날 <b>" + x.win + "%</b></span></div></div>";
    };
    var bk = r.buckets.filter(function (b) { return b.n; }), mx = 0.5;
    bk.forEach(function (b) { mx = Math.max(mx, Math.abs(b.b || 0), Math.abs(b.s || 0)); });
    var bl = function (b) { return b.lo === -99 ? "−3% 아래" : b.hi === 99 ? "+3% 넘게" : (b.lo > 0 ? "+" : b.lo < 0 ? "−" : "") + Math.abs(b.lo) + " ~ " + (b.hi > 0 ? "+" : b.hi < 0 ? "−" : "") + Math.abs(b.hi) + "%"; };
    var bar = function (v, cls) { var w = Math.abs(v || 0) / mx * 50; return '<span class="kr-bb ' + cls + '"><i class="' + (v >= 0 ? "p" : "n") + '" data-w="' + w.toFixed(1) + '"></i></span>'; };
    var rows = bk.map(function (b) {
      return '<div class="kr-br"><span class="kr-bl">' + bl(b) + "<small>" + b.n + "일</small></span>" +
        '<span class="kr-bv">' + bar(b.b, "b") + '<em class="' + (b.b > 0 ? "up" : "dn") + '">' + pc(b.b) + "</em></span>" +
        '<span class="kr-bv">' + bar(b.s, "s") + '<em class="' + (b.s > 0 ? "up" : "dn") + '">' + pc(b.s) + "</em></span></div>";
    }).join("");
    // 날마다 점: x = 기준, y = 종목
    var P = r.pts, W = 300, H = 220, L = 30, R = 8, T = 8, B = 22, lim = 1;
    var av = []; P.forEach(function (p) { av.push(Math.abs(p[0]), Math.abs(p[1])); }); av.sort(function (a, b) { return a - b; }); lim = Math.max(1, Math.ceil(av[Math.floor(av.length * 0.95)] || 1));   // 상위 5% 튀는 날은 가장자리에 붙임
    var cl = function (v) { return Math.max(-lim, Math.min(lim, v)); };
    var X = function (v) { return L + (cl(v) + lim) / (2 * lim) * (W - L - R); }, Y = function (v) { return T + (1 - (cl(v) + lim) / (2 * lim)) * (H - T - B); };
    var sv = '<line class="kr-ax" x1="' + L + '" x2="' + (W - R) + '" y1="' + Y(0) + '" y2="' + Y(0) + '"/><line class="kr-ax" x1="' + X(0) + '" x2="' + X(0) + '" y1="' + T + '" y2="' + (H - B) + '"/>' +
      '<line class="kr-eq" x1="' + X(-lim) + '" y1="' + Y(-lim) + '" x2="' + X(lim) + '" y2="' + Y(lim) + '"/>';
    if (r.beta != null) sv += '<line class="kr-beta" x1="' + X(-lim) + '" y1="' + Y(Math.max(-lim, Math.min(lim, -lim * r.beta))) + '" x2="' + X(lim) + '" y2="' + Y(Math.max(-lim, Math.min(lim, lim * r.beta))) + '"/>';
    sv += P.map(function (p) { return '<circle class="' + (p[1] > p[0] ? "w" : "l") + '" cx="' + X(p[0]).toFixed(1) + '" cy="' + Y(p[1]).toFixed(1) + '" r="3"><title>' + dstr(p[2]) + " · " + lab + " " + pc(p[0]) + " · 종목 " + pc(p[1]) + "</title></circle>"; }).join("");
    sv += '<text class="kr-tx" x="' + (W - R) + '" y="' + (H - 6) + '" text-anchor="end">' + lab + " → </text>" + '<text class="kr-tx" x="' + (L + 2) + '" y="' + (T + 9) + '">↑ 종목</text>' +
      '<text class="kr-tx" x="' + L + '" y="' + (Y(0) - 3) + '" text-anchor="end">0</text><text class="kr-tx" x="' + (L - 3) + '" y="' + (T + 9) + '" text-anchor="end">+' + lim + "</text>";
    return '<div class="kr-rel"><div class="kr-rcs">' + card(lab + "이 오른 날", u, function (v) { return v != null && v >= 100; }) + card(lab + "이 빠진 날", dn, function (v) { return v != null && v <= 100; }) +
      '<div class="kr-rc sum"><div class="kr-rc-h">60거래일 합계</div><div class="kr-rc-v"><div><em>' + lab + '</em><b class="' + (r.cum.b > 0 ? "up" : "dn") + '">' + pc(r.cum.b) + '</b></div><i>vs</i><div><em>이 종목</em><b class="' + (r.cum.s > 0 ? "up" : "dn") + '">' + pc(r.cum.s) + "</b></div></div>" +
      '<div class="kr-rc-f"><span>베타 <b>' + (r.beta == null ? "—" : r.beta.toFixed(2)) + '</b></span><span>같이 움직인 정도(상관) <b>' + (r.corr == null ? "—" : r.corr.toFixed(2)) + "</b></span></div></div></div>" +
      '<div class="kr-rg"><div><div class="kr-st">' + lab + " 등락 구간별 평균 <small>왼쪽 막대 = " + lab + " · 오른쪽 = 이 종목</small></div>" +
      '<div class="kr-br kr-bh"><span class="kr-bl">' + lab + ' 하루 등락</span><span class="kr-bv">' + lab + '</span><span class="kr-bv">이 종목</span></div>' + rows + "</div>" +
      '<div><div class="kr-st">날마다 <small>점선 = 똑같이 움직임 · 실선 = 베타 · 빨간 점 = ' + lab + "보다 나은 날</small></div><svg class=\"kr-sc\" viewBox=\"0 0 " + W + " " + H + '">' + sv + "</svg></div></div></div>";
  }
  function drawKr(c, d, tid) {
    var st = d.st || {}, inf = d.info || {}, th = d.themes || [];
    var cur0 = th.filter(function (x) { return x.id === tid; })[0] || th[0];
    var rx = [["1일 ", st.d1], ["1주 ", st.w1], ["1개월 ", st.m1], ["3개월 ", st.m3], ["연초 대비 ", st.ytd]].filter(function (r) { return r[1] != null; });
    var head = '<div class="ptop"><div><div class="dtk">' + esc(d.mkt === "KOSDAQ" ? "KOSDAQ" : "KOSPI") + " : " + esc(c) + "</div>" +
      '<h2 class="dnm" id="d-title">' + esc(d.n) + "</h2>" +
      '<div class="chips">' + (d.wics ? '<span class="chip k">' + esc(d.wics) + "</span>" : "") +
      th.map(function (x) { return '<a class="chip st s2" href="#trd/t/' + esc(x.id) + '">' + esc(x.t) + " · " + esc(x.g) + (x.lead ? " · 대장 후보" : "") + "</a>"; }).join("") +
      (st.nh ? '<span class="chip gu">오늘 52주 신고가</span>' : st.nh20 ? '<span class="chip gu">' + st.nhd + "일 전 52주 신고가</span>" : "") +
      '<a class="chip" href="https://m.stock.naver.com/domestic/stock/' + encodeURIComponent(c) + '/total" target="_blank" rel="noopener">네이버 증권 ↗</a></div>' +
      (rx.length ? '<div class="react">' + rx.map(function (r) { return '<span class="rx ' + (r[1] > 0 ? "up" : r[1] < 0 ? "dn" : "") + '">' + esc(r[0] + pctTxt(r[1])) + "</span>"; }).join("") + "</div>" : "") +
      '</div><button class="x" id="px" aria-label="닫기">✕</button></div>';
    var about = (d.about || []).map(function (x) { return "<p>" + esc(x.replace(/^동사는\s*/, "")) + "</p>"; }).join("");
    // 분기 표 — 네이버 재무 요약(억원). 마지막 열이 컨센서스면 「컨센서스」
    var fq = d.fq || { cols: [], rows: {} }, R = fq.rows || {}, cols = [], rows = [];
    var last = -1; fq.cols.forEach(function (k, i) { if (!k.e) last = i; });
    fq.cols.forEach(function (k, i) {
      var s0 = (R["매출액"] || [])[i], op = (R["영업이익"] || [])[i], ni = (R["당기순이익"] || [])[i];
      if (s0 == null && op == null) return;
      var j = i - 4, sy = j >= 0 && (R["매출액"] || [])[j] > 0 && s0 != null ? (s0 / R["매출액"][j] - 1) * 100 : null, oy = j >= 0 && (R["영업이익"] || [])[j] > 0 && op != null ? (op / R["영업이익"][j] - 1) * 100 : null;
      var q = i > 0 ? i - 1 : -1, sq = q >= 0 && (R["매출액"] || [])[q] > 0 && s0 != null ? (s0 / R["매출액"][q] - 1) * 100 : null, oq = q >= 0 && (R["영업이익"] || [])[q] > 0 && op != null ? (op / R["영업이익"][q] - 1) * 100 : null;
      var p = k.t.slice(2, 4) + "." + Math.ceil(+k.t.slice(5, 7) / 3) + "Q";
      cols.push({ p: p, now: i === last, plan: k.e, s: s0, op: op, ni: ni, sy: sy, oy: oy });
      rows.push({ p: p + (k.e ? "E" : ""), v: [s0, op, ni], yoy: [sq, oq, null] });
    });
    var fa = d.fa || { cols: [], rows: {} }, A = fa.rows || {};
    var arow = function (lab, key, f, b) { if (!A[key]) return ""; return '<tr class="' + (b ? "b" : "") + '"><td>' + lab + "</td>" + fa.cols.map(function (k, i) { var v = A[key][i], pv = i ? A[key][i - 1] : null, y = b && v != null && pv > 0 ? (v / pv - 1) * 100 : null;
      return "<td" + (k.e ? ' class="fc"' : "") + ">" + (v == null ? "—" : f(v)) + (y != null ? '<small class="' + (y > 0 ? "up" : y < 0 ? "dn" : "") + '">' + pctTxt(y) + "</small>" : "") + "</td>"; }).join("") + "</tr>"; };
    var eok = function (v) { return num(v, Math.abs(v) < 10 ? 1 : 0); }, pc1 = function (v) { return v.toFixed(1) + "%"; }, x1 = function (v) { return v.toFixed(1) + "배"; }, wn = function (v) { return num(v, 0); };
    var at = fa.cols.length ? '<div class="fswrap"><table class="ft sm-ann"><thead><tr><th>결산기</th>' + fa.cols.map(function (k) { return "<th" + (k.e ? ' class="fc"' : "") + ">" + esc(k.t.replace(".", "년 ") + "월") + (k.e ? "<small>컨센서스</small>" : "") + "</th>"; }).join("") + "</tr></thead><tbody>" +
      arow("매출액", "매출액", eok, 1) + arow("영업이익", "영업이익", eok, 1) + arow("순이익", "당기순이익", eok, 1) + arow("영업이익률", "영업이익률", pc1) + arow("ROE", "ROE", pc1) + arow("부채비율", "부채비율", pc1) +
      arow("EPS(원)", "EPS", wn) + arow("PER", "PER", x1) + arow("PBR", "PBR", x1) + arow("주당배당금(원)", "주당배당금", wn) + "</tbody></table></div>" : "";
    // 상대강도
    var rsd = d.rsd || {}, tabs = th.filter(function (x) { return rsd[x.id]; });
    var sc = cur0 && d.rs ? d.rs[cur0.id] : null;
    var rsHead = sc ? '<div class="kr-sc0"><div class="kr-sc0-n"><em>' + esc(cur0.t) + ' 안 상대강도 점수</em><b>' + sc.sc + '</b><small>/ 100</small></div>' +
      [["하락일 방어", sc.pd, "테마가 빠진 날 덜 빠진 순위(백분위)"], ["상승일 탄력", sc.pu, "테마가 오른 날 더 오른 순위(백분위)"], ["신고가", sc.hs, "52주 최고가에 붙은 정도 + 최근 20일 신고가"]].map(function (x) {
        return '<div class="kr-sb" title="' + esc(x[2]) + '"><em>' + x[0] + '</em><span><i data-w="' + x[1] + '"></i></span><b>' + x[1] + "</b></div>"; }).join("") +
      '<p class="kr-note">점수 = 하락일 방어 35% + 상승일 탄력 35% + 신고가 30%. 세 항목 모두 같은 테마 종목들 사이의 순위(0~100)라 50 = 테마 안 중간. 테마 안 1·2등이 「대장 후보」.</p></div>' : "";
    var rsBody = tabs.map(function (x, i) { return '<div class="kr-rp" data-rp="t' + i + '"' + (x === cur0 || (!cur0 && i === 0) ? "" : " hidden") + ">" + krRel(rsd[x.id], "테마") + "</div>"; }).join("") +
      '<div class="kr-rp" data-rp="m"' + (tabs.length ? " hidden" : "") + ">" + krRel(d.rsm, d.mkt === "KOSDAQ" ? "코스닥" : "코스피") + "</div>";
    var rsTabs = '<div class="kr-tabs">' + tabs.map(function (x, i) { return '<button data-rt="t' + i + '"' + (x === cur0 ? ' class="on"' : "") + ">vs " + esc(x.t) + " 테마</button>"; }).join("") +
      '<button data-rt="m"' + (tabs.length ? "" : ' class="on"') + ">vs " + (d.mkt === "KOSDAQ" ? "코스닥" : "코스피") + " 지수</button></div>";
    var kv = [["종가", num(st.c, 0) + "원"], ["시가총액", mcap(inf.mc) + "억"], ["PER", inf.per != null ? inf.per.toFixed(1) + "배" : "—"], ["추정 PER", inf.cper != null ? inf.cper.toFixed(1) + "배" : "—"],
      ["PBR", inf.pbr != null ? inf.pbr.toFixed(2) + "배" : "—"], ["배당수익률", inf.dy != null ? inf.dy.toFixed(2) + "%" : "—"], ["52주 최고 / 최저", num(inf.hi52, 0) + " / " + num(inf.lo52, 0)],
      ["목표주가(평균)", inf.tp ? num(inf.tp, 0) + "원" + (st.c ? " (" + pctTxt((inf.tp / st.c - 1) * 100) + ")" : "") : "—"], ["외국인 보유", inf.fr != null ? inf.fr.toFixed(1) + "%" : "—"],
      ["외국인 5일 / 20일", num(st.f5, 0) + " / " + num(st.f20, 0) + "억"], ["기관 5일 / 20일", num(st.i5, 0) + " / " + num(st.i20, 0) + "억"], ["거래량(평소 대비)", st.vr != null ? st.vr.toFixed(1) + "배" : "—"]];
    if (d.all) kv = kv.filter(function (k) { return k[0].indexOf("외국인") < 0 && k[0].indexOf("기관") < 0 && k[0] !== "추정 PER" && k[0] !== "목표주가(평균)" && k[0] !== "배당수익률"; });
    var res = (d.res || []).map(function (r) { return '<a class="kr-li" href="https://finance.naver.com/research/company_read.naver?nid=' + encodeURIComponent(r.id) + '" target="_blank" rel="noopener"><span>' + esc((r.d || "").replace(/(\d{4})(\d\d)(\d\d)/, "$1.$2.$3")) + "</span><b>" + esc(r.t) + "</b><em>" + esc(r.b) + "</em></a>"; }).join("");
    var nw = (d.news || []).map(function (x) { return '<a class="kr-li" href="' + esc(x.u) + '" target="_blank" rel="noopener"><span>' + esc(x.d.slice(4, 6) + "." + x.d.slice(6, 8) + " " + x.d.slice(8, 10) + ":" + x.d.slice(10, 12)) + "</span><b>" + esc(x.t) + "</b><em>" + esc(x.o || "") + "</em></a>"; }).join("");
    pin.innerHTML = head +
      (about ? '<div class="dsec">기업 개요' + (d.wics ? '<span class="hint">업종 ' + esc(d.wics) + "</span>" : "") + '</div><div class="box">' + about + "</div>" : "") +
      '<div class="dsec" id="kr-rs">상대강도<span class="hint">최근 60거래일 · 하루하루 등락 비교</span></div><div class="box kr-rsbox">' + rsHead + rsTabs + rsBody + "</div>" +
      '<div class="dsec">주가 · 1년</div>' + chart(d.px, null) +
      (d.fl ? '<div class="dsec"><span>외국인 · 기관 순매수 60일</span><span class="hint">억원 · 하루씩</span></div><div class="box" id="kr-fl"></div>' : "") +
      (cols.length ? '<div class="dsec"><span>분기 재무제표</span><span class="hint">억원 · 오른쪽 끝 = 다음 분기 컨센서스</span></div>' + ftable(cols, { unit: "억원", planLab: "컨센서스" }) +
        '<p class="note">네이버 증권 재무 요약(연결 우선). YoY 는 1년 전 분기가 표 안에 있을 때만.</p>' +
        (rows.length > 1 ? '<div class="charts">' + barLine(rows, 0, "매출액") + barLine(rows, 1, "영업이익") + "</div><p class=\"note\">막대 위 선 = 전 분기 대비(%)</p>" : "") : "") +
      '<div id="kr-f10"></div>' +
      (at ? '<div class="dsec"><span>연간 실적 · 컨센서스</span><span class="hint">억원 · 작은 글씨 = 전년 대비</span></div>' + at : "") +
      '<div class="dsec">기본 정보</div><div class="kmini">' + kv.map(function (k) { return "<div><span>" + k[0] + "</span><b>" + k[1] + "</b></div>"; }).join("") + "</div>" +
      (res ? '<div class="dsec">증권사 리포트</div><div class="box kr-list">' + res + "</div>" : "") +
      (nw ? '<div class="dsec">최근 뉴스</div><div class="box kr-list">' + nw + "</div>" : "") +
      '<p class="note">갱신 ' + esc(d.upd || "") + " · 개요 = 와이즈리포트 기업 개요 · 재무·리포트 = 네이버 증권</p>";
    document.getElementById("px").onclick = closePanel;
    bindChart(pin);
    pin.querySelectorAll("[data-w]").forEach(function (i) { i.style.width = i.dataset.w + "%"; });
    var fl = document.getElementById("kr-fl"); if (fl && window.TRD && TRD.flowBars) { fl.innerHTML = TRD.flowBars(d.fl || [], { h: 130 }); TRD.bind(fl); }
    pin.querySelectorAll("[data-rt]").forEach(function (b) {
      b.onclick = function () { pin.querySelectorAll("[data-rt]").forEach(function (x) { x.classList.toggle("on", x === b); }); pin.querySelectorAll("[data-rp]").forEach(function (p) { p.hidden = p.dataset.rp !== b.dataset.rt; }); };
    });
    pin.querySelectorAll(".fswrap").forEach(function (fw) { fw.scrollLeft = fw.scrollWidth; });
    krF10(c);
  }
  /* 10년 연간 재무(DART · tools/kr_fin10.py, 2026-12-12 사용자) — data/kr/fin10/<코드>.json 이 있는 기업만 */
  function krF10(c) {
    var k = "data/kr/fin10/" + c;
    (CO[k] !== undefined ? Promise.resolve(CO[k]) : getJSON(k + ".json").catch(function () { return null; })).then(function (f) {
      CO[k] = f; var box = document.getElementById("kr-f10"); if (!f || !box || !f.p || !f.p.length) return;
      var n = f.p.length, ix = []; for (var i = n - 1; i >= 0; i--) ix.push(i);   // 오래된 해 → 최근
      var g = function (key, i) { return f[key] ? f[key][i] : null; };
      var yo = function (key, i) { var v = g(key, i), pv = i + 1 < n ? g(key, i + 1) : null; return v != null && pv > 0 ? (v / pv - 1) * 100 : null; };
      var rt = function (a, b) { return a != null && b ? a / b * 100 : null; };
      var am = function (v) { return v == null ? "—" : num(v, Math.abs(v) < 10 ? 1 : 0); }, pc = function (v) { return v == null ? "—" : v.toFixed(1) + "%"; };
      var R = [["매출액", "b", function (i) { return am(g("rev", i)); }, function (i) { return yo("rev", i); }], ["영업이익", "b", function (i) { return am(g("op", i)); }, function (i) { return yo("op", i); }],
        ["영업이익률", "r", function (i) { return pc(rt(g("op", i), g("rev", i))); }], ["순이익", "", function (i) { return am(g("ni", i)); }], ["지배주주순이익", "", function (i) { return am(g("cni", i)); }],
        ["자산총계", "", function (i) { return am(g("ta", i)); }], ["부채총계", "", function (i) { return am(g("tl", i)); }], ["자본총계", "", function (i) { return am(g("te", i)); }],
        ["부채비율", "r", function (i) { return pc(rt(g("tl", i), g("te", i))); }], ["ROE(지배)", "r", function (i) { return pc(rt(g("cni", i), g("ce", i))); }],
        ["영업활동현금흐름", "", function (i) { return am(g("ocf", i)); }], ["설비투자(capex)", "", function (i) { return am(g("capex", i)); }],
        ["잉여현금흐름(FCF)", "b", function (i) { var o = g("ocf", i), cx = g("capex", i); return o == null || cx == null ? "—" : am(o - cx); }]];
      var t = '<div class="fswrap"><table class="ft sm-ann"><thead><tr><th>결산기</th>' + ix.map(function (i) { return "<th>" + esc(f.p[i]) + "</th>"; }).join("") + "</tr></thead><tbody>" +
        R.map(function (r) { if (r[0] !== "영업이익률" && r[0] !== "부채비율" && r[0] !== "ROE(지배)" && r[0] !== "잉여현금흐름(FCF)" && ix.every(function (i) { return r[2](i) === "—"; })) return "";
          return '<tr class="' + r[1] + '"><td>' + r[0] + "</td>" + ix.map(function (i) { var y = r[3] ? r[3](i) : null; return "<td>" + r[2](i) + (y != null ? '<small class="' + (y > 0 ? "up" : y < 0 ? "dn" : "") + '">' + pctTxt(y) + "</small>" : "") + "</td>"; }).join("") + "</tr>"; }).join("") + "</tbody></table></div>";
      var rows = ix.map(function (i) { return { p: f.p[i].slice(2), v: [g("rev", i), g("op", i), g("ni", i)], yoy: [yo("rev", i), yo("op", i), null] }; });
      box.innerHTML = '<div class="dsec"><span>연간 실적 10년</span><span class="hint">억원 · DART 사업보고서(' + (f.basis === "OFS" ? "별도" : "연결") + ") · 작은 글씨 = 전년 대비</span></div>" + t +
        (rows.length > 1 ? '<div class="charts">' + barLine(rows, 0, "매출액") + barLine(rows, 1, "영업이익") + "</div>" : "");
      box.querySelectorAll(".fswrap").forEach(function (fw) { fw.scrollLeft = fw.scrollWidth; });
    });
  }
  function drawSmall(c, it, d) {
    var qs = d.qs || [], lq = qs[qs.length - 1] || {}, last = d.px && d.px.length ? d.px[d.px.length - 1][1] : it.px;
    var o = { c: c, n: it.n || d.n, rev: (lq.yoy || {}).rev, op: (lq.yoy || {}).op };
    var rx = [["1일 " + pctTxt(it.t1), it.t1], ["1주 " + pctTxt(it.tw), it.tw], ["1개월 " + pctTxt(it.tm), it.tm], ["3개월 " + pctTxt(it.t3m), it.t3m], ["연초 대비 " + pctTxt(it.ytd), it.ytd]].filter(function (r) { return r[1] != null; });
    var st = lq.yoy && lq.yoy.op == null && lq.op != null && qs.length > 4 ? (qs[qs.length - 5].op <= 0 && lq.op > 0 ? "흑자 전환" : "") : "";
    var head = '<div class="ptop"><div><div class="dtk">TSE : ' + esc(c) + "</div>" +
      '<h2 class="dnm" id="d-title">' + esc(o.n) + (d.jn ? "<small>(" + esc(d.jn) + ")</small>" : "") + "</h2>" +
      '<div class="chips"><span class="chip k">' + esc(it.s || d.s || "") + '</span><span class="chip st s2">스몰캡 · ' + esc(lq.cq || "") + "</span>" +
      (lq.d ? '<span class="chip">' + md(lq.d) + " 발표 · " + esc(lq.label || "") + "</span>" : "") + (st ? '<span class="chip gu">' + st + "</span>" : "") +
      '<a class="chip" href="https://kabutan.jp/stock/finance?code=' + encodeURIComponent(c) + '" target="_blank" rel="noopener">카부탄 결산 ↗</a></div>' +
      (rx.length ? '<div class="react">' + rx.map(function (r) { return '<span class="rx ' + (r[1] > 0 ? "up" : r[1] < 0 ? "dn" : "") + '">' + esc(r[0]) + "</span>"; }).join("") + "</div>" : "") +
      '</div><button class="x" id="px" aria-label="닫기">✕</button></div>';
    var about = (d.about ? "<p>" + esc(d.about) + "</p>" : "") + (d.th && d.th.length ? '<div class="sm-th">' + d.th.map(function (t) { return "<span>" + esc(t) + "</span>"; }).join("") + "</div>" : "");
    var ann = d.ann || [], at = ann.length ? '<div class="fswrap"><table class="ft sm-ann"><thead><tr><th>결산기</th>' + ann.map(function (a) { return "<th" + (a.f ? ' class="fc"' : "") + ">" + esc(a.p.replace(".", "년 ") + "월") + (a.f ? "<small>회사 예상</small>" : "") + "</th>"; }).join("") + "</tr></thead><tbody>" +
      [["매출액", "rev", 1], ["영업이익", "op", 1], ["경상이익", "od", 0], ["순이익", "ni", 1]].map(function (r) {
        return '<tr class="' + (r[2] ? "b" : "") + '"><td>' + r[0] + "</td>" + ann.map(function (a, i) { var v = a[r[1]], pv = i ? ann[i - 1][r[1]] : null, y = v != null && pv > 0 ? (v / pv - 1) * 100 : null;
          return "<td" + (a.f ? ' class="fc"' : "") + ">" + (v == null ? "—" : num(v / 100, Math.abs(v) < 10000 ? 1 : 0)) + (y != null ? '<small class="' + (y > 0 ? "up" : y < 0 ? "dn" : "") + '">' + pctTxt(y) + "</small>" : "") + "</td>"; }).join("") + "</tr>"; }).join("") +
      "<tr><td>영업이익률</td>" + ann.map(function (a) { return "<td" + (a.f ? ' class="fc"' : "") + ">" + (a.rev && a.op != null ? (a.op / a.rev * 100).toFixed(1) + "%" : "—") + "</td>"; }).join("") + "</tr>" +
      "<tr><td>EPS(엔)</td>" + ann.map(function (a) { return "<td" + (a.f ? ' class="fc"' : "") + ">" + (a.eps == null ? "—" : num(a.eps, 1)) + "</td>"; }).join("") + "</tr>" +
      "<tr><td>배당(엔)</td>" + ann.map(function (a) { return "<td" + (a.f ? ' class="fc"' : "") + ">" + (a.dps == null ? "—" : num(a.dps, a.dps % 1 ? 1 : 0)) + "</td>"; }).join("") + "</tr></tbody></table></div>" : "";
    var fr = fsRows(o, d);
    var kv = [["종가", num(last, last < 100 ? 1 : 0) + "엔"], ["시가총액", mcap(it.mc || d.mc) + "억엔"], ["PER(회사 예상)", (it.per || d.per) != null ? (+(it.per || d.per)).toFixed(1) + "배" : "—"],
      ["최근 분기 매출 YoY", pct(o.rev)], ["최근 분기 영업이익 YoY", pct(o.op)], ["최근 분기 OPM", lq.opm != null ? lq.opm.toFixed(1) + "%" : "—"]];
    if (ann.length && ann[ann.length - 1].f && ann.length > 1) { var fa = ann[ann.length - 1], pa = ann[ann.length - 2]; kv.push(["올해 영업이익 회사 예상", pct(fa.op != null && pa.op > 0 ? (fa.op / pa.op - 1) * 100 : null)]); }
    pin.innerHTML = head +
      (about ? '<div class="dsec">기업 개요</div><div class="box">' + about + "</div>" : "") +
      '<div class="dsec">주가 · 1년<span class="hint">점선 = 최근 실적 발표일</span></div>' + chart(d.px, lq.d || null) +
      '<div class="dsec"><span>분기 재무제표</span><span class="hint">억엔 · 달력 분기 · 오른쪽이 최근</span></div>' + fsGrid(o, d).replace(/<p class="note">[\s\S]*?<\/p>/, '<p class="note">분기는 끝나는 달 기준 달력 분기(26.06-08 = 3Q26). 원천: 카부탄 3개월 결산(8개 분기) — 영업이익·순이익 YoY 는 8개 분기 안에서만, 매출 YoY 는 성장성 표의 옛 분기 매출로 계산.</p>') +
      (fr.length > 1 ? '<div class="charts" id="fsc">' + barLine(fr, 0, "매출액") + barLine(fr, 1, "영업이익") + "</div>" : "") +
      (at ? '<div class="dsec"><span>연간 실적 · 회사 예상</span><span class="hint">억엔 · 작은 글씨 = 전년 대비</span></div>' + at : "") +
      '<div class="charts" id="kd-key"></div><div id="kd-main"></div>' +
      '<div class="dsec">기본 정보</div><div class="kmini">' + kv.map(function (k) { return "<div><span>" + k[0] + "</span><b>" + k[1] + "</b></div>"; }).join("") + "</div>" +
      '<p class="note">갱신 ' + esc(d.upd || "") + " · 개요·테마는 카부탄 일본어를 자동 번역</p>";
    document.getElementById("px").onclick = function () { location.hash = back(); };
    bindChart(pin);
    if (window.KD) KD.mount(c, document.getElementById("kd-key"), document.getElementById("kd-main"));
    pin.querySelectorAll(".fswrap").forEach(function (fw) { fw.scrollLeft = fw.scrollWidth; });
  }
  function fsRows(o, d) {
    var f = S.fs[o.c];
    if (f && f.length) return f;
    if (!d.qs || !d.qs.length) return [];
    var k = d.unit === "백만엔" ? 100 : 1;
    return d.qs.map(function (x) {
      var y = x.yoy || {}, q = x.qoq || {};
      return { p: x.cq || x.label, sub: x.label, v: [x.rev / k, x.op / k, x.ni != null ? x.ni / k : null], yoy: [y.rev, y.op, y.ni], qoq: [q.rev, q.op, q.ni] };
    });
  }
  function tone(v) {
    if (v == null || isNaN(v)) return "";
    return v >= 30 ? "p3" : v >= 10 ? "p2" : v > 0 ? "p1" : v > -10 ? "n1" : v > -30 ? "n2" : "n3";
  }
  function sg(lab, v) { return '<span class="fs-g"><i>' + lab + '</i><em class="' + (v > 0 ? "up" : v < 0 ? "dn" : "na") + '">' + (v == null ? "—" : (v > 0 ? "+" : "") + Math.round(v) + "%") + "</em></span>"; }
  /* 재무제표 표 — 항목·순서는 사용자 지정(2026-11-13): 매출액·YoY·매출총이익·GPM·판관비·판관비율·영업이익·OPM·YoY·순이익.
     매출액·매출총이익·순이익은 굵게, YoY·비율은 작게, 가장 최근 열은 빨간 테두리. 칸 배경색은 쓰지 않음. 연간 표(kd.js)도 같은 틀 */
  function ftable(cols, opt) {
    // cols: [{p, now, plan, m, s, g, sg, op, ni, sy, oy}] — 금액 억엔, sy·oy = 매출·영업이익 YoY(%)
    var has = function (k) { return cols.some(function (c) { return c[k] != null; }); };
    var amt = function (v) { return v == null ? "—" : num(v, Math.abs(v) < 100 ? 1 : 0); };
    var rat = function (a, b) { return a == null || !b ? null : a / b * 100; };
    var pc = function (v, sign) { return v == null || !isFinite(v) ? "—" : (sign && v > 0 ? "+" : "") + (Math.abs(v) >= 1000 ? Math.round(v).toLocaleString("ko-KR") : v.toFixed(1)) + "%"; };
    // 세부 항목(opt.det = {cogs:[[키, 이름]], sga:[[키, 이름]]}, 값은 c.d[키]) — 공시가 있는 기간에만 숫자, 나머지는 —
    var det = opt.det || {}, dv = function (k) { return function (c) { return amt(c.d ? c.d[k] : null); }; };
    var items = function (list) { return (list || []).filter(function (it) { return cols.some(function (c) { return c.d && c.d[it[0]] != null; }); }).map(function (it) { return [["· " + it[1], "d", dv(it[0])], ["of sales", "ds", function (c) { return pc(rat(c.d ? c.d[it[0]] : null, c.s)); }]]; }); };
    var kids = function (list, g) { return [].concat.apply([], list).map(function (r) { return r.concat([null, null, g]); }); };   // r[3]·r[4] 비움, r[5] = 접히는 묶음
    var cogsI = items(det.cogs), sgaI = items(det.sga);
    var R = [
      ["매출액", "b", function (c) { return amt(c.s); }],
      ["YoY", "r", function (c) { return pc(c.sy, 1); }, function (c) { return c.sy; }]]
      .concat(cogsI.length ? [["매출원가", "tg", function (c) { return amt(c.d ? c.d.cogs : null); }, null, "cogs"],
        ["원가율", "r", function (c) { return pc(rat(c.d ? c.d.cogs : null, c.s)); }]].concat(kids(cogsI, "cogs")) : [])
      .concat([
      has("g") && ["매출총이익", "b", function (c) { return amt(c.g); }],
      has("g") && ["GPM", "r", function (c) { return pc(rat(c.g, c.s)); }],
      has("sg") && ["판매관리비", sgaI.length ? "tg" : "", function (c) { return amt(c.sg); }, null, sgaI.length ? "sga" : null],
      has("sg") && ["판관비율", "r", function (c) { return pc(rat(c.sg, c.s)); }]]).concat(kids(sgaI, "sga")).concat([
      ["영업이익", "", function (c) { return amt(c.op); }],
      ["OPM", "r", function (c) { return pc(rat(c.op, c.s)); }],
      ["YoY", "r", function (c) { return pc(c.oy, 1); }, function (c) { return c.oy; }],
      ["순이익", "b", function (c) { return amt(c.ni); }]
    ]).filter(Boolean);
    var cl = function (c, last) { return (c.now ? " now" : "") + (c.plan ? " plan" : "") + (last ? " end" : ""); };
    var head = '<tr><th class="l">' + esc(opt.unit || "억엔") + "</th>" + cols.map(function (c) {
      return '<th class="' + cl(c) + '">' + (c.m ? '<i class="mgh" title="' + esc(c.m) + '">인수</i>' : "") + "<b>" + esc(c.p) + "</b>" +
        (c.now ? '<span class="ft-now">✓ 최근</span>' : c.plan ? '<span class="ft-sub">' + esc(opt.planLab || "회사 계획") + "</span>" : "") + "</th>";
    }).join("") + "</tr>";
    var body = R.map(function (r, ri) {
      var last = ri === R.length - 1;
      var tg = r[4] ? ' data-g="' + r[4] + '" title="눌러서 세부 항목 펼치기·접기"' : "";   // 누르면 펼침(아래 문서 클릭 핸들러)
      return '<tr class="' + r[1] + (r[5] ? " gk g-" + r[5] : "") + '"' + tg + '><th class="l">' + (r[4] ? '<i class="car"></i>' : "") + r[0] + "</th>" + cols.map(function (c) {
        var tv = r[3] ? r[3](c) : null, tone = tv == null ? "" : tv > 0 ? " up" : tv < 0 ? " dn" : "";
        return '<td class="' + cl(c, last) + tone + '">' + r[2](c) + "</td>";
      }).join("") + "</tr>";
    }).join("");
    return '<div class="fswrap ftw"><table class="ft"><thead>' + head + "</thead><tbody>" + body + "</tbody></table></div>";
  }
  window.FTABLE = ftable;
  document.addEventListener("click", function (e) {   // 재무제표 매출원가·판관비 줄 → 세부 항목 펼치기·접기
    var tr = e.target.closest && e.target.closest("table.ft tr.tg");
    if (tr) tr.closest("table").classList.toggle("o-" + tr.getAttribute("data-g"));
  });
  function fsGrid(o, d) {
    var rows = fsRows(o, d);
    if (!rows.length) return '<div class="box"><p class="na">' + (MK.m === "kr" ? "분기 실적 자료가 없습니다(네이버 증권 재무 요약에 매출 항목 없음 — 금융·지주 등)." : MK.m === "us" ? "SEC 분기 실적 자료가 없습니다(외국 기업 · 펀드이거나 XBRL 매출 항목 없음)." : "분기 실적 자료가 아직 없습니다. 2단계로 올라가면 채워집니다.") + "</p></div>";
    var cols = rows.map(function (x, i) {
      return { p: x.p, m: x.m, now: i === rows.length - 1, s: x.v[0], op: x.v[1], ni: x.v[2], g: x.g,
        sg: x.sg != null ? x.sg : x.g != null && x.v[1] != null ? +(x.g - x.v[1]).toFixed(2) : null, sy: x.yoy[0], oy: x.yoy[1] };
    });
    var mg = rows.filter(function (x) { return x.m; }).map(function (x) { return x.m; }).filter(function (v, i, a) { return a.indexOf(v) === i; });
    var xs = rows.filter(function (x) { return x.x; }).map(function (x) { return x.p; });
    if (MK.m === "kr") return ftable(cols, { unit: MK.big }) +
      '<p class="note">분기는 달력 기준(26.3Q = 2026년 7~9월). 원천: 네이버 증권 재무 요약(분기 단독, 연결 우선) · 매출총이익은 와이즈리포트 손익계산서. 네이버는 최근 5개 분기만 주므로 이 표는 갱신 때마다 분기가 쌓입니다.</p>';
    if (MK.m === "us") return ftable(cols, { unit: MK.big }) +
      '<p class="note">분기는 달력 기준(끝난 날짜에서 한 달 전이 속한 분기 — 26.3Q = 2026년 7~9월 무렵에 끝난 분기, 10월 말 결산도 3Q). 원천: SEC 10-Q·10-K XBRL, 4분기 = 연간 − 9개월 누계.' + (rows[rows.length - 1].ob ? " 최근 분기 영업이익 = 세전이익(영업이익 항목 없음)." : "") + "</p>";
    return ftable(cols, { unit: "억엔" }) +
      '<p class="note">분기는 결산기 기준(27.2Q = 2027년 결산기 2분기). 원천: 결산단신' + (xs.length ? "(" + esc(xs[0]) + "~" + esc(xs[xs.length - 1]) + "는 결산설명자료 분기 추이)" : "") + "." + (mg.length ? " 인수 = " + esc(mg.join(" · ")) + " — 그 분기부터 인수한 회사가 실적에 더해짐." : "") + "</p>";
  }
  function closePanel() { panel.classList.remove("on"); scrim.classList.remove("on"); document.body.style.overflow = ""; }
  function back() { return S.mode === "jps" ? "jps/" + (S.jq || "3Q26") : S.mode === "usa" ? "usa" : S.mode === "krs" ? "krs" : S.mode === "jpsm" ? "jpsm" : "jp/" + S.stage; }
  function shut() { if (/^#(jps?|jpsm|usa|krs)\/c\//.test(location.hash)) location.hash = back(); else closePanel(); }   // 일본 회사(#jp/c/…)만 주소로 열림 — 캘린더·미국 전체 종목 패널은 주소 없이 열려 그냥 닫는다(2026-11-24 사용자: 미국에서 esc → 일본으로 넘어감)
  scrim.onclick = shut;
  document.addEventListener("keydown", function (e) { if (e.key === "Escape" && panel.classList.contains("on")) shut(); });

  /* ---------- 주가 차트(SVG) ---------- */
  function dstr(day) { var t = new Date(day * 86400000); return t.getUTCFullYear() + "-" + ("0" + (t.getUTCMonth() + 1)).slice(-2) + "-" + ("0" + t.getUTCDate()).slice(-2); }
  var PXG = { W: 900, H: 230, L: 10, R: 62, T: 26, B: 24 };   // 주가 차트 틀(그리기·마우스 같이 씀)
  function chart(px, ann) {
    var trimmed = false;
    if (px) {   // 상장 전 구간 빼기 — 값이 없거나, 같은 값이 10거래일 넘게 그대로인 앞부분(거래 없던 시장의 묵은 가격)
      var k0 = 0; while (k0 < px.length && !(px[k0][1] > 0)) k0++;
      var k1 = k0; while (k1 + 1 < px.length && px[k1 + 1][1] === px[k0][1]) k1++;
      if (k1 - k0 >= 10) k0 = k1 + 1;
      if (k0) { px = px.slice(k0); trimmed = true; }
    }
    if (!px || px.length < 5) return '<div class="chartbox"><p class="note">주가 자료가 없습니다.</p></div>';
    var W = PXG.W, H = PXG.H, L = PXG.L, R = PXG.R, T = PXG.T, B = PXG.B;
    var lo = Infinity, hi = -Infinity, hiI = 0; px.forEach(function (p, i) { lo = Math.min(lo, p[1]); if (p[1] > hi) { hi = p[1]; hiI = i; } });
    var vhi = hi, pad = (hi - lo) * 0.08 || 1; lo = Math.max(0, lo - pad); hi += pad;
    var x = function (i) { return L + (W - L - R) * i / (px.length - 1); }, y = function (v) { return T + (H - T - B) * (1 - (v - lo) / (hi - lo)); };
    var pts = px.map(function (p, i) { return x(i).toFixed(1) + "," + y(p[1]).toFixed(1); }).join(" ");
    var grid = "", lab = "";
    for (var g = 0; g <= 3; g++) { var v = lo + (hi - lo) * g / 3, yy = y(v).toFixed(1); grid += '<line class="gl' + (g ? "" : " z") + '" x1="' + L + '" x2="' + (W - R) + '" y1="' + yy + '" y2="' + yy + '"/>'; lab += '<text class="ax" x="' + (W - R + 6) + '" y="' + (+yy + 3) + '">' + num(v, MK.m === "us" && hi < 100 ? 1 : 0) + "</text>"; }
    var lastM = "";
    px.forEach(function (p, i) { var m = dstr(p[0]).slice(0, 7); if (m !== lastM && i > 3 && i < px.length - 4) { lab += '<text class="ax xm" x="' + x(i).toFixed(1) + '" y="' + (H - 6) + '">' + (+m.slice(5)) + "월</text>"; } lastM = m; });
    var ev = "";
    if (ann) { var ai = px.findIndex(function (p) { return dstr(p[0]) >= ann; }); if (ai > 0) ev = '<line class="ev" x1="' + x(ai).toFixed(1) + '" x2="' + x(ai).toFixed(1) + '" y1="' + (T - 6) + '" y2="' + (H - B) + '"/><text class="evt" x="' + (x(ai) - 4).toFixed(1) + '" y="' + (T - 9) + '" text-anchor="end">' + md(ann) + " 발표</text>"; }
    var first = px[0][1], n1 = px.length - 1, lastv = px[n1][1], chg = (lastv / first - 1) * 100;
    var dp = pdp(lastv);
    var marks = '<circle class="pd" cx="' + x(n1).toFixed(1) + '" cy="' + y(lastv).toFixed(1) + '" r="3.6"/>' +
      '<text class="pv" x="' + (x(n1) - 6).toFixed(1) + '" y="' + (y(lastv) - 8).toFixed(1) + '" text-anchor="end">' + num(lastv, dp) + "</text>" +
      (hiI < n1 - 8 ? '<text class="ph" x="' + x(hiI).toFixed(1) + '" y="' + (y(vhi) - 7).toFixed(1) + '" text-anchor="middle">고점 ' + num(vhi, dp) + "</text>" : "");
    return '<div class="chartbox kdpx" data-px="' + esc(JSON.stringify(px.map(function (p) { return p[1]; }))) + '" data-d0="' + px[0][0] + '" data-days="' + esc(JSON.stringify(px.map(function (p) { return p[0]; }))) + '">' +
      '<div class="pxcap"><b>주가</b><span><i class="kd-sw ln c0"></i>종가(' + (MK.m === "us" ? "$" : MK.m === "kr" ? "원" : "엔") + ')' + (ev ? '<i class="evk"></i>실적 발표일' : "") + "</span></div>" +
      '<svg viewBox="0 0 ' + W + " " + H + '" role="img" aria-label="주가">' + grid +
      '<polygon class="ar" points="' + x(0) + "," + (H - B) + " " + pts + " " + x(n1) + "," + (H - B) + '"/>' +
      '<polyline class="ln" points="' + pts + '"/>' + ev + lab + marks +
      '<line class="cross" x1="0" x2="0" y1="' + T + '" y2="' + (H - B) + '" visibility="hidden"/><circle class="dot" r="4" cx="0" cy="0" visibility="hidden"/></svg>' +
      '<div class="tip"></div><div class="chart-note">' + (trimmed ? "상장 후 " : "1년 ") + pct(chg) + " · " + dstr(px[0][0]) + " ~ " + dstr(px[n1][0]) + " · 출처: 일별 종가</div></div>";
  }
  function bindChart(root) {
    var box = root.querySelector(".chartbox[data-px]"); if (!box) return;
    var vals = JSON.parse(box.dataset.px), days = JSON.parse(box.dataset.days), svg = box.querySelector("svg");
    var cross = svg.querySelector(".cross"), dot = svg.querySelector(".dot"), tip = box.querySelector(".tip");
    var W = PXG.W, H = PXG.H, L = PXG.L, R = PXG.R, T = PXG.T, B = PXG.B, lo = Math.min.apply(null, vals), hi = Math.max.apply(null, vals), pad = (hi - lo) * 0.08 || 1; lo = Math.max(0, lo - pad); hi += pad;
    svg.addEventListener("mousemove", function (e) {
      var r = svg.getBoundingClientRect(), fx = (e.clientX - r.left) / r.width * W;
      var i = Math.round((fx - L) / (W - L - R) * (vals.length - 1)); i = Math.max(0, Math.min(vals.length - 1, i));
      var cx = L + (W - L - R) * i / (vals.length - 1), cy = T + (H - T - B) * (1 - (vals[i] - lo) / (hi - lo));
      cross.setAttribute("x1", cx); cross.setAttribute("x2", cx); cross.setAttribute("visibility", "visible");
      dot.setAttribute("cx", cx); dot.setAttribute("cy", cy); dot.setAttribute("visibility", "visible");
      tip.textContent = dstr(days[i]) + "  " + cur(vals[i]);
      var px = cx / W * r.width; tip.style.left = Math.min(r.width - 150, Math.max(4, px + 10)) + "px"; tip.classList.add("on");
    });
    svg.addEventListener("mouseleave", function () { cross.setAttribute("visibility", "hidden"); dot.setAttribute("visibility", "hidden"); tip.classList.remove("on"); });
  }

  /* ---------- 아주 작은 마크다운 ---------- */
  function inline(s) {
    return esc(s).replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>").replace(/`(.+?)`/g, "<code>$1</code>")
      .replace(/\[([^\]]+)\]\((https?:[^)\s]+)\)/g, '<a href="$2" target="_blank" rel="noopener noreferrer">$1</a>');
  }
  function mdRender(src) {
    var Ls = String(src).replace(/\r/g, "").split("\n"), out = [], i = 0;
    while (i < Ls.length) {
      var l = Ls[i];
      if (!l.trim()) { i++; continue; }
      var h = /^(#{1,3})\s+(.*)$/.exec(l);
      if (h) { out.push("<h" + h[1].length + ">" + inline(h[2]) + "</h" + h[1].length + ">"); i++; continue; }
      if (/^---+\s*$/.test(l)) { out.push("<hr>"); i++; continue; }
      if (/^\|/.test(l)) {
        var rows = []; while (i < Ls.length && /^\|/.test(Ls[i])) { rows.push(Ls[i]); i++; }
        var cells = function (r) { return r.replace(/^\||\|$/g, "").split("|").map(function (x) { return x.trim(); }); };
        var hd = cells(rows[0]), body = rows.slice(/^\|[\s:|-]+\|$/.test(rows[1] || "") ? 2 : 1);
        out.push('<div class="tw"><table><thead><tr>' + hd.map(function (c) { return "<th>" + inline(c) + "</th>"; }).join("") + "</tr></thead><tbody>" +
          body.map(function (r) { return "<tr>" + cells(r).map(function (c) { return "<td>" + inline(c) + "</td>"; }).join("") + "</tr>"; }).join("") + "</tbody></table></div>");
        continue;
      }
      if (/^\s*[-*]\s+/.test(l) || /^\s*\d+\.\s+/.test(l)) {
        var ol = /^\s*\d+\./.test(l), items = [];
        while (i < Ls.length && (ol ? /^\s*\d+\.\s+/ : /^\s*[-*]\s+/).test(Ls[i])) { items.push(Ls[i].replace(/^\s*(?:[-*]|\d+\.)\s+/, "")); i++; }
        out.push((ol ? "<ol>" : "<ul>") + items.map(function (x) { return "<li>" + inline(x) + "</li>"; }).join("") + (ol ? "</ol>" : "</ul>"));
        continue;
      }
      var para = []; while (i < Ls.length && Ls[i].trim() && !/^(#|\||---|\s*[-*]\s|\s*\d+\.\s)/.test(Ls[i])) { para.push(Ls[i]); i++; }
      out.push("<p>" + inline(para.join(" ")) + "</p>");
    }
    return out.join("");
  }

  /* ---------- 화면 ---------- */
  /* 월차 탭 — 월차 리포트 쓴 회사(또는 월차 기업 전체)의 최근 12개월 월차를 빨강·파랑 그라데이션으로(2026-11-03 사용자) */
  var MOD = {};
  function moLoad(cs) {
    var need = cs.filter(function (c) { return !MOD[c]; });
    if (!need.length) return;
    need.forEach(function (c) { MOD[c] = { loading: 1 }; });
    Promise.all(need.map(function (c) { return getJSON("data/jp/monthly/" + c + ".json").then(function (d) { MOD[c] = d; }).catch(function () { MOD[c] = { rows: [] }; }); }))
      .then(function () { if (S.stage === "m" && S.mode === "jp") rerender(); });
  }
  function moSeries(d) {   // 기존점 매출 → 같은 묶음 객수·객단가 순, 증감률(%)로
    var cols = d.cols || [], rt = d.ratio || [], lab = cols.map(function (x) { return String(x).replace(/\s*전년\s*대비.*$/, "").replace(/ 계 /, " ").trim(); });
    var ix = lab.map(function (l, i) { return i; }).filter(function (i) { return rt[i] !== false && (d.rows || []).some(function (r) { return r[i + 1] != null; }); });
    var k = ix.filter(function (i) { return /기존점/.test(lab[i]) && /매출/.test(lab[i]); })[0];
    if (k == null) k = ix.filter(function (i) { return /매출/.test(lab[i]); })[0];
    if (k == null) k = ix[0];
    if (k == null) return [];
    var g = lab[k].replace("매출", "").trim(), pick = [k];
    ["객수", "객단가"].forEach(function (w) { var j = ix.filter(function (i) { return lab[i] === (g + " " + w).trim(); })[0]; if (j != null) pick.push(j); });
    ix.forEach(function (i) { if (pick.length < 3 && pick.indexOf(i) < 0 && /매출/.test(lab[i])) pick.push(i); });
    var rows = (d.rows || []).slice().sort(function (a, b) { return a[0] < b[0] ? -1 : 1; }).slice(-12);
    return pick.map(function (i) { return { lab: lab[i], m: rows.map(function (r) { return r[0]; }), v: rows.map(function (r) { return r[i + 1] == null ? null : +(r[i + 1] - 100).toFixed(1); }) }; });
  }
  function gcell(v) {   // 값이 클수록 진하게 — 1.5%마다 한 단계, 15% 이상이 가장 진함(10단계). 인라인 style 은 CSP 가 막아 클래스로
    if (v == null) return '<span class="gc na">—</span>';
    var lv = Math.max(1, Math.min(10, Math.ceil(Math.abs(v) / 1.5)));
    return '<span class="gc ' + (v > 0 ? "gp" : v < 0 ? "gn" : "g0") + (v ? lv : "") + '">' + (v > 0 ? "+" : "") + v.toFixed(1).replace("-", "−") + "</span>";
  }
  function moView() {
    var docs = {}; moDocs().forEach(function (d) { docs[d.c] = d; });
    var nm = {}; ((S.s1 && S.s1.upcoming) || []).concat((S.s1 && S.s1.rows) || []).forEach(function (u) { if (u.n) nm[u.c] = u.n; });
    var all = !!S.moAll, q = (S.q || "").trim().toLowerCase();
    var cs = all ? Object.keys(S.mo || {}) : Object.keys(docs);
    moLoad(cs);
    var list = cs.map(function (c) {
      var d = MOD[c] || {}, ser = d.rows ? moSeries(d) : null, k = ser && ser[0];
      var last = k ? k.v[k.v.length - 1] : null, l3 = k ? k.v.slice(-3).filter(function (v) { return v != null; }) : [];
      return { c: c, n: (docs[c] && docs[c].n) || (S.cos[c] && (S.cos[c].tn || S.cos[c].n)) || nm[c] || c, ser: ser, last: last,
        avg3: l3.length ? l3.reduce(function (a, b) { return a + b; }, 0) / l3.length : null, mon: k ? k.m[k.m.length - 1] : (S.mo || {})[c] || "", doc: docs[c], loading: !d.rows };
    }).filter(function (x) { return !q || (x.n + " " + x.c).toLowerCase().indexOf(q) >= 0; });
    var key = S.moSort || "last";
    list.sort(function (a, b) {
      if (key === "doc") return ((b.doc && b.doc.date) || "") < ((a.doc && a.doc.date) || "") ? -1 : 1;
      var x = a[key], y = b[key]; return (y == null ? -1e9 : y) - (x == null ? -1e9 : x);
    });
    var ctl = '<div class="ctl"><div class="fld"><span>보기</span><div class="seg" id="moall"><button data-v="0" aria-pressed="' + !all + '">월차 리포트 ' + Object.keys(docs).length +
      '</button><button data-v="1" aria-pressed="' + all + '">월차 기업 전체 ' + Object.keys(S.mo || {}).length + "</button></div></div>" +
      '<div class="fld"><span>정렬</span><div class="seg" id="mosort">' + [["last", "최근 달 기존점 매출"], ["avg3", "최근 3개월 평균"], ["doc", "리포트 최신"]].map(function (o) {
        return '<button data-v="' + o[0] + '" aria-pressed="' + (key === o[0]) + '">' + o[1] + "</button>"; }).join("") + "</div></div>" +
      '<div class="fld q"><label for="q">검색</label><input type="search" id="q" placeholder="회사 이름 · 티커" value="' + esc(S.q) + '"></div>' +
      '<div class="count"><b>' + list.length + "</b>개 기업</div></div>" +
      '<p class="stage-note">최근 12개월 월차를 전년 같은 달 대비 %로 보여 줍니다. 빨강 = 증가, 파랑 = 감소, 값이 클수록(15% 가까이) 진합니다. 이름을 누르면 재무·주가, 「월차 리포트 열기」는 월차 토글이 붙은 리포트입니다.</p>';
    if (!list.length) return ctl + '<div class="empty-stage"><b>' + (q ? "검색과 맞는 기업이 없습니다" : "월차 리포트가 아직 없습니다") + "</b></div>";
    return ctl + '<div class="mlist">' + list.map(function (x, i) {
      var grid = x.loading ? '<div class="ql-empty">월차 불러오는 중…</div>' : !x.ser.length ? '<div class="ql-empty">월차 자료 없음</div>' :
        '<div class="mgrid-w"><div class="mgrid"><span class="ql-l qh">전년 대비 %</span>' +
        x.ser[0].m.map(function (m) { return '<span class="ql-p qh">' + esc(m.slice(2, 4) + "." + m.slice(5, 7)) + "</span>"; }).join("") +
        x.ser.map(function (s) { return '<span class="ql-l">' + esc(s.lab) + "</span>" + s.v.map(gcell).join(""); }).join("") + "</div></div>";
      return '<article class="mcard"><div class="mhd"><span class="rk">' + (i + 1) + '</span><a class="mnm" data-c="' + esc(x.c) + '">' + esc(x.n) + ' <span class="mono">' + esc(x.c) + "</span></a>" +
        '<span class="mlast">' + esc(x.mon ? x.mon.slice(2, 4) + "." + x.mon.slice(5, 7) + " 월차" : "") + (x.last != null ? " " + gcell(x.last).replace('class="gc ', 'class="gc big ') : "") + "</span>" +
        (x.doc ? docLink(x.doc) : "") + "</div>" + (x.doc && x.doc.sum ? '<p class="msum">' + esc(x.doc.sum) + "</p>" : "") + grid + "</article>";
    }).join("") + "</div>";
  }
  /* new 진단(2026-12-13 사용자) — 분기 자료(결산단신 글·설명회·질의응답·수시 공시)에 처음 나온 「시도」 장부(data/jp/newdx.json).
   * 새 사업만이 아니라 같은 사업 안의 새 제품군·판로·고객층·지역·방식까지. 한 번 적은 시도는 지우지 않고 분기마다 단계를 갱신한다.
   * 잡음은 AI가 버리지 않는다 — 전부 보여 주고 사용자가 「볼 만함 / 잡음」으로 표시(이 브라우저 es-newdx-mark). 걸러 낼 기준은 쌓인 뒤 같이 정한다. */
  var ND_ST = ["", "언급", "시작", "숫자 등장", "본격화", "실적 기여", "축소"];
  var ND_STH = ["", "검토·준비 중이라고만 말함", "시험 판매·출시·1호점", "매출·점포 수·수주가 처음 붙음", "증설·투자·채용, 계획·가이던스에 포함", "회사가 성장 이유로 직접 지목", "언급이 줄거나 사라짐"];
  var ND_KIND = ["새 사업", "제품군", "판로", "고객층", "지역", "방식"];
  S.ndK = ""; S.ndV = ""; S.ndSort = "grp"; S.ndTab = ""; S.ndSec = ""; S.ndOpen = ""; S.ndCell = ""; S.ndN = 60; S.ndG = 0;
  function ndMarks() { return load("es-newdx-mark"); }
  function ndCur(x) { return (x.h || [])[x.h.length - 1] || {}; }
  function ndUp(x, per) {   // 이번 분기에 처음 나왔거나 단계가 올라간 시도
    var h = x.h || [], a = h[h.length - 1], b = h[h.length - 2];
    return !!a && a.p === per && (!b || (a.st !== 6 && a.st > b.st));
  }
  function ndLad(st) {
    return '<span class="nd-lad" title="' + esc(ND_ST[st] || "") + '">' + [1, 2, 3, 4, 5].map(function (k) { return '<i class="' + (st === 6 ? "x" : k <= st ? "on" : "") + '"></i>'; }).join("") +
      '<b class="nd-stl s' + st + '">' + esc(ND_ST[st] || "—") + "</b></span>";
  }
  var ND_RULE = ["매출 YoY +10% 이상", "영업이익 YoY +20% 이상", "영업이익률 YoY +1%p 이상 개선", "매출 성장률 +2%p 이상 가속(직전 분기 대비)", "영업이익 성장률 +10%p 이상 가속"];
  function ndVerdict(D, ledger, intro) {   // 2026-12-13 사용자: 처음엔 한눈에 보는 시각자료 → 누르면 목록 → 줄을 누르면 세부
    var V = D.verdict || { picks: [], inds: [], drop: [] }, all = D.items || [];
    function chips(n) { return (n && n.pass || []).map(function (x) { return '<span class="nd-pass">' + esc(x) + "</span>"; }).join(""); }
    function lvl(n) { return n && n.level ? '<span class="nd-lv">' + esc(n.level) + " 숫자</span>" : ""; }
    function card(x) {
      return '<article class="nd-pick"><div class="nd-pkh">' + vb(x) + '' + (x.f === 3 ? '<span class="nd-fr" title="' + esc(x.fresh || "") + '">신선</span>' : "") + '<a class="nd-co" data-c="' + esc(x.c) + '">' + esc(x.n) + ' <small class="mono">' + esc(x.c) + "</small></a>" +
        (x.sec ? '<span class="nd-bm">' + esc(x.sec) + "</span>" : "") + '<button type="button" class="chip nd-led" data-ndq="' + esc(x.c) + '">시도 장부 보기</button></div>' +
        '<h4>' + esc(x.title || "") + "</h4>" + (x.f >= 2 && x.fresh ? '<p class="nd-frt"><b>' + (x.f === 3 ? "신선한 점" : "새로운 점") + "</b> " + esc(x.fresh) + "</p>" : "") + "<p>" + esc(x.why || "") + "</p>" +
        '<div class="nd-numrow">' + lvl(x.num) + chips(x.num) + '<span class="nd-numt">' + esc((x.num && x.num.text) || "") + "</span></div>" +
        ((x.con || x.judge) ? '<details class="nd-deb"><summary>반박과 심사</summary>' + (x.con ? '<p><b>반박</b> ' + esc(x.con) + "</p>" : "") + (x.judge ? '<p><b>심사</b> ' + esc(x.judge) + "</p>" : "") + "</details>" : "") + "</article>";
    }
    var row = function (x, fr) { return '<details class="nd-wt"><summary>' + vb(x) + '<b class="nd-wtn">' + (x.f === 3 ? '<span class="nd-fr" title="' + esc(x.fresh || "") + '">신선</span>' : "") + esc(x.n) + ' <small class="mono">' + esc(x.c) + '</small></b><span class="nd-wtt">' + esc((fr && x.fresh) || x.title || "") + '</span><span class="nd-wtc">' + chips({ pass: ((x.num && x.num.pass) || []).slice(0, 2) }) + (((x.num && x.num.pass) || []).length > 2 ? '<span class="nd-pass">+' + (x.num.pass.length - 2) + "</span>" : "") + "</span></summary>" + card(x) + "</details>"; };
    var sec = S.ndSec || "", P = V.picks || [];
    var tier = function (x) { var l = x.num && x.num.level; return x.v !== "확장 시작" ? "D" : l === "시도" ? "A" : l === "부문" ? "B" : "C"; };
    var fq = function (x) { return x.f === 3 ? 3 : x.f === 2 ? 2 : 1; };
    var vb = function (x) { var t = tier(x); return '<span class="nd-v t' + t + '">' + { A: "시도 숫자 확인", B: "부문 숫자 확인", C: "회사 숫자만", D: "숫자는 아직" }[t] + "</span>"; };
    function icard(x) {
      var k = "p" + P.indexOf(x), on = S.ndOpen === k, g = tier(x) === "A" || tier(x) === "B", ps = (x.num && x.num.pass) || [];
      return '<button type="button" class="nd-ic' + (g ? " go" : "") + '" data-ndopen="' + k + '" aria-expanded="' + on + '"><span class="i-top">' + vb(x) + "<em>" + esc(x.sec || "") + "</em></span>" +
        "<strong>" + esc(x.fresh || x.title || "") + '</strong><span class="i-co">' + esc(x.n) + ' <small class="mono">' + esc(x.c) + '</small></span><span class="i-ch">' +
        (tier(x) !== "D" && ps.length ? ps.slice(0, 2).map(function (t) { return '<span class="nd-pass">' + esc(t) + "</span>"; }).join("") + (ps.length > 2 ? '<span class="nd-pass">+' + (ps.length - 2) + "</span>" : "") : '<i>' + (g ? "" : "숫자는 아직") + "</i>") + "</span></button>" +
        (on ? '<div class="nd-icd">' + card(x) + "</div>" : "");
    }
    function grid(arr) { return '<div class="nd-cards">' + arr.map(icard).join("") + "</div>"; }
    var coSec = {}; all.forEach(function (x) { coSec[x.c] = x.sec || ""; });
    var inSec = function (x) { return !sec || (x.sec || coSec[x.c] || "") === sec; };
    var isGo = function (x) { return x.v === "확장 시작"; };
    var fr = P.filter(function (x) { return x.f === 3; }), go = P.filter(isGo), wt = P.filter(function (x) { return !isGo(x); }), inds = V.inds || [];
    var tab = S.ndTab || "map";
    // 판정 지도(2026-12-13 사용자: 한눈에 안 들어온다, 다 통과되는 게 맞나) — 회사 숫자로는 거의 전부 기준을 넘으므로 「숫자가 누구 것인가」로 나눈다
    var TL = { A: ["시도 자체 숫자", "그 시도의 매출·점포·수주가 통과"], B: ["부문 숫자", "시도가 든 부문이 통과"], C: ["회사 숫자만", "회사 전체만 통과"], D: ["숫자는 아직", "기준 미달·말만 나온 단계"] };
    var FL = { 3: ["신선", "업계에서도 드문 새 시도"], 2: ["회사엔 새로움", "업계엔 있지만 이 회사엔 처음"], 1: ["흔한 확장", "신규 고객·증설·출점"] };
    var TS = ["A", "B", "C", "D"], FS = [3, 2, 1];
    var PS = P.filter(inSec), cell = {};
    PS.forEach(function (x) { var k = fq(x) + "|" + tier(x); (cell[k] = cell[k] || []).push(x); });
    var cnt = function (t) { return PS.filter(function (x) { return tier(x) === t; }).length; };
    var cur = S.ndCell || "3|B";
    if (!(cell[cur] || []).length) cur = ["3|A", "3|B", "2|A", "1|A", "2|B", "3|C", "1|B", "2|C", "1|C", "3|D", "2|D", "1|D"].filter(function (k) { return (cell[k] || []).length; })[0] || cur;
    var heat = function (f, t) { return t === "D" ? (f === 3 ? "fd" : "cold") : (f === 3 && t !== "C") || (f === 2 && t === "A") ? "hot" : (f === 1 && t === "A") || (f === 2 && t === "B") || (f === 3 && t === "C") ? "warm" : "cool"; };
    var nms = function (a) { var u = [], seen = {}; a.forEach(function (x) { if (!seen[x.c]) { seen[x.c] = 1; u.push(x.n); } }); return esc(u.slice(0, 3).join(" · ")) + (u.length > 3 ? " 외 " + (u.length - 3) : ""); };
    var board = '<div class="nd-board"><div class="bx"></div><div class="bg g1">확장 시작 <b>' + (cnt("A") + cnt("B")) + '</b></div><div class="bg g2">참고 <b>' + cnt("C") + '</b></div><div class="bg g3">지켜봄 <b>' + cnt("D") + "</b></div>" +
      '<div class="bx"></div>' + TS.map(function (t) { return '<div class="bh"><b>' + TL[t][0] + "</b><span>" + TL[t][1] + "</span></div>"; }).join("") +
      FS.map(function (f) {
        return '<div class="bl"><b>' + FL[f][0] + "</b><span>" + FL[f][1] + "</span></div>" + TS.map(function (t) {
          var k = f + "|" + t, a = cell[k] || [];
          return '<button type="button" class="bc ' + heat(f, t) + '" data-ndcell="' + k + '" aria-pressed="' + (cur === k) + '"' + (a.length ? "" : " disabled") + "><b>" + a.length + "</b><span>" + nms(a) + "</span></button>";
        }).join("");
      }).join("") + "</div>";
    var allSec = {}; P.forEach(function (x) { allSec[x.sec || coSec[x.c] || "기타"] = 1; });
    var secSel = '<label class="nd-ssel">업종 <select id="ndsecsel"><option value="">전체</option>' + Object.keys(allSec).sort().map(function (k) { return '<option value="' + esc(k) + '"' + (sec === k ? " selected" : "") + ">" + esc(k) + "</option>"; }).join("") + "</select></label>";
    var nav = '<div class="nd-nav"><div class="seg">' + [["map", "판정 지도"], ["ind", "산업 테마 " + inds.length], ["led", "시도 장부 " + all.length]].map(function (t) { return '<button type="button" data-ndtab="' + t[0] + '" aria-pressed="' + (tab === t[0]) + '">' + esc(t[1]) + "</button>"; }).join("") + "</div>" + secSel + "</div>";
    var rule = '<details class="nd-rule"><summary><b>숫자 기준</b> — 하나만 넘어도 통과: 매출 +10% · 영업이익 +20% · 이익률 +1%p · 매출 가속 +2%p · 영업이익 가속 +10%p <u>자세히</u></summary>' + '<ol>' + ND_RULE.map(function (r) { return "<li>" + esc(r) + "</li>"; }).join("") + "</ol>" +
      "<p>숫자는 가장 좁은 단위부터 봅니다: <b>시도 자체 숫자</b>(그 사업의 매출·점포·수주) → 없으면 <b>그 시도가 들어 있는 부문</b>(결산단신 부문 실적, 누적) → 그래도 없으면 <b>회사 전체</b>(분기 단독). 회사 숫자를 쓸 때는 그 시도가 회사에서 의미 있는 크기인지 함께 봅니다.</p>" +
      "<p>판정은 에이전트끼리 토론해 냅니다: 업종별 분석가가 <b>제안</b>(왜 확장이 시작됐나 + 숫자) → 반박 담당이 <b>공격</b>(숫자가 정말 그 시도에서 나왔나, 인수·가격 인상·환율·일회성은 아닌가) → 심사가 <b>최종 판정</b>.</p>" + intro + "</details>";
    var secNote = sec ? '<div class="nd-secf">업종 <b>' + esc(sec) + '</b>만 보는 중 <button type="button" class="chip" data-ndsec="">전체 업종</button></div>' : "";
    var lst = function (arr, f) { arr = arr.filter(inSec); return arr.length ? '<div class="nd-wts' + (f ? " nd-frl" : "") + '">' + arr.map(function (x) { return row(x, f); }).join("") + "</div>" : '<div class="empty">이 업종에는 없습니다.</div>'; };
    var note = function (t) { return '<p class="nd-tabn">' + t + "</p>"; };
    var body;
    if (tab === "map") {
      var ca = cell[cur] || [], cf = +cur.charAt(0), ct = cur.charAt(2), dr = (V.drop || []).filter(inSec);
      body = board + '<p class="nd-lead">가로는 <b>숫자가 누구 것인가</b>, 세로는 <b>얼마나 새로운가</b>입니다. 회사 전체 숫자로는 ' + Object.keys(coSec).length + "개사 대부분이 기준을 넘기 때문에 「회사 숫자만」은 확장 시작으로 치지 않습니다. <b>칸을 누르면</b> 아래에 그 회사들이 나옵니다.</p>" + rule +
        '<h3 class="nd-sh"><b class="d' + (ct === "D" ? 2 : 1) + '"></b>' + FL[cf][0] + " × " + TL[ct][0] + " <small>" + ca.length + "곳 — " + FL[cf][1] + ", " + TL[ct][1] + ". 카드를 누르면 근거가 펼쳐집니다</small></h3>" +
        (ca.length ? grid(ca.slice(0, 18)) + (ca.length > 18 ? '<h3 class="nd-sh"><b class="d2"></b>나머지 ' + (ca.length - 18) + "곳 <small>줄을 누르면 근거가 펼쳐집니다</small></h3>" + '<div class="nd-wts">' + ca.slice(18).map(function (x) { return row(x); }).join("") + "</div>" : "") : '<div class="empty">이 칸에는 없습니다.</div>') +
        (dr.length ? '<details class="nd-drop"><summary>아깝게 탈락 ' + dr.length + "건 — 숫자의 주인이 따로 있는 것(인수·시세·환율·일회성)</summary>" + dr.map(function (x) { return '<div class="nd-dr"><a class="nd-co" data-c="' + esc(x.c) + '">' + esc(x.n) + ' <small class="mono">' + esc(x.c) + "</small></a><b>" + esc(x.title || "") + "</b><p>" + esc(x.reason || "") + "</p></div>"; }).join("") + "</details>" : "");
    } else if (tab === "ind") {
      var ii = inds.filter(function (x) { return !sec || (x.cos || []).some(function (c) { return coSec[c] === sec; }); });
      var nm = function (c) { var o = all.filter(function (y) { return y.c === c; })[0]; return o ? o.n : c; };
      body = '<h3 class="nd-sh"><b class="d1"></b>여러 회사가 같이 시작한 것 <small>' + ii.length + "개 테마 — 카드를 누르면 이유와 회사가 나옵니다</small></h3>" + (ii.length ? '<div class="nd-cards">' + ii.map(function (x) {
        var k = "i" + inds.indexOf(x), on = S.ndOpen === k, g = x.v === "확장 시작", cs = x.cos || [];
        return '<button type="button" class="nd-ic' + (g ? " go" : "") + '" data-ndopen="' + k + '" aria-expanded="' + on + '"><span class="i-top"><span class="nd-v v' + (g ? 1 : 2) + '">' + esc(x.v || "") + "</span><em>" + cs.length + "곳</em></span><strong>" + esc(x.name) + '</strong><span class="i-ch">' +
          cs.slice(0, 3).map(function (c) { return '<span class="nd-cn">' + esc(nm(c)) + "</span>"; }).join("") + (cs.length > 3 ? '<span class="nd-cn">+' + (cs.length - 3) + "</span>" : "") + "</span></button>" +
          (on ? '<div class="nd-icd"><div class="nd-ind"><div class="nd-indh"><b>' + esc(x.name) + "</b></div><p>" + esc(x.why || "") + "</p>" + (x.num ? '<p class="nd-num">' + esc(x.num) + "</p>" : "") + '<div class="nd-cos">' + cs.map(function (c) { return '<a class="chip" data-c="' + esc(c) + '">' + esc(nm(c)) + " " + esc(c) + "</a>"; }).join("") + "</div>" +
          (x.judge ? '<p class="nd-jd"><b>심사</b> ' + esc(x.judge) + "</p>" : "") + "</div></div>" : "");
      }).join("") + "</div>" : '<div class="empty">이 업종에는 없습니다.</div>');
    } else body = ledger;
    return nav + '<div class="nd-body" id="ndbody">' + body + "</div>";
  }
  function newView() {
    if (!S.newdx) {
      if (!S.newdxP) S.newdxP = getJSON("data/jp/newdx.json").then(function (d) { S.newdx = d; }).catch(function () { S.newdx = { items: [] }; }).then(function () { if (S.stage === "n") render(); });
      return '<div class="loading">불러오는 중…</div>';
    }
    var D = S.newdx, per = D.period || "", all = D.items || [], M = ndMarks();
    var legend = '<div class="nd-legend">' + [1, 2, 3, 4, 5, 6].map(function (k) { return '<span>' + ndLad(k) + "<em>" + esc(ND_STH[k]) + "</em></span>"; }).join("") + "</div>";
    var intro = '<p class="stage-note">분기 자료(결산단신 글·설명회 자료·질의응답·수시 공시)에서 <b>그 회사 자료에 처음 나온 시도</b>를 모읍니다. 새 사업뿐 아니라 같은 사업 안의 새 제품군·판로·고객층·지역·방식도 적습니다. ' +
      "한 번 적은 시도는 지우지 않고 분기마다 단계를 다시 매깁니다 — 그래서 저번 분기에 시작해 이번에 본격화한 것도 「단계 올라감」으로 잡힙니다. 잡음은 걸러 내지 않습니다. 보면서 <b>볼 만함 / 잡음</b>을 눌러 두면, 쌓인 뒤 그 표시로 기준을 같이 정합니다.</p>";
    if (!all.length) {
      return intro + '<div class="nd-empty"><b>아직 모은 시도가 없습니다.</b><p>' + esc(D.note || "첫 수집은 뽑기 섹터 회사들의 최근 4개 분기 자료로 시험해 본 뒤, 3Q26 592곳 → 일본 전 종목 순으로 넓힙니다.") + "</p></div>" +
        '<h3 class="nd-h">단계 읽는 법</h3>' + legend;
    }
    // 회사 수로 묶음(같은 grp 를 여러 회사가 말한 것)
    var G = {};
    all.forEach(function (x) { var g = x.grp || x.t; (G[g] = G[g] || []).push(x); });
    var gco = function (g) { var s = {}; (G[g] || []).forEach(function (x) { s[x.c] = 1; }); return Object.keys(s).length; };
    var groups = Object.keys(G).filter(function (g) { return gco(g) >= 2; }).sort(function (a, b) { return gco(b) - gco(a) || a.localeCompare(b); });
    var nCo = {}; all.forEach(function (x) { nCo[x.c] = 1; });
    var nUp = all.filter(function (x) { return ndUp(x, per); }).length, nNew = all.filter(function (x) { return (x.h || [])[0] && x.h[0].p === per; }).length;
    var kpi = '<div class="nd-kpi">' + [[all.length, "시도"], [Object.keys(nCo).length, "회사"], [nNew, per + " 처음 나옴"], [nUp, per + " 단계 올라감"], [groups.length, "여러 회사가 같이 말한 것"]].map(function (k) {
      return '<div><b>' + k[0] + "</b><span>" + esc(k[1]) + "</span></div>"; }).join("") + "</div>";
    var gx = groups.length ? '<h3 class="nd-h">여러 회사가 같이 말한 것 <small>회사마다 지금 단계 — 앞선 곳과 막 시작한 곳이 같이 보이면 퍼지는 중</small></h3><div class="nd-grps">' + groups.slice(0, S.ndG ? groups.length : 12).map(function (g) {
      var by = {};   // 회사당 한 줄 — 가장 앞선 단계(축소는 맨 뒤), 이번 분기 올라감이 하나라도 있으면 표시
      G[g].forEach(function (x) { var st = ndCur(x).st, r = by[x.c] || (by[x.c] = { x: x, st: 0, up: false }); if ((st === 6 ? 0 : st) > (r.st === 6 ? 0 : r.st) || !r.st) { r.st = st; r.x = x; } if (ndUp(x, per)) r.up = true; });
      var rows = Object.keys(by).map(function (c) { return by[c]; }).sort(function (a, b) { return (b.up - a.up) || ((b.st === 6 ? 0 : b.st) - (a.st === 6 ? 0 : a.st)); });
      var nu = rows.filter(function (r) { return r.up; }).length;
      function row(r) { return '<div class="nd-grpr"><a data-c="' + esc(r.x.c) + '">' + esc(r.x.n) + ' <small class="mono">' + esc(r.x.c) + "</small></a>" + ndLad(r.st) + (r.up ? '<em class="nd-up">↑ ' + esc(per) + "</em>" : "") + "</div>"; }
      return '<div class="nd-grp"><div class="nd-grph"><b>' + esc(g) + "</b><span>" + rows.length + "곳" + (nu ? " · " + esc(per) + " 처음·올라감 " + nu + "곳" : "") + "</span></div>" + rows.slice(0, 8).map(row).join("") +
        (rows.length > 8 ? '<details class="nd-gmore"><summary>나머지 ' + (rows.length - 8) + "곳</summary>" + rows.slice(8).map(row).join("") + "</details>" : "") + "</div>";
    }).join("") + "</div>" + (groups.length > 12 ? '<button type="button" class="chip nd-more" data-ndg="1">' + (S.ndG ? "접기" : "묶음 " + groups.length + "개 모두 보기") + "</button>" : "") : "";
    var q = (S.q || "").trim().toLowerCase();
    var note0 = '<p class="nd-tabn">판정의 재료 — 결산단신에 처음 나온 시도 전부, 잡음 포함. 분기마다 단계를 다시 매깁니다.</p>';
    var rows = all.filter(function (x) {
      if (S.ndSec && (x.sec || "") !== S.ndSec) return false;
      if (S.ndK && x.kind !== S.ndK) return false;
      var m = M[x.id] || "";
      if (S.ndV === "up" && !ndUp(x, per)) return false;
      if (S.ndV === "none" && m) return false;
      if (S.ndV === "f3" && x.f !== 3) return false;
      if ((S.ndV === "y" || S.ndV === "n") && m !== S.ndV) return false;
      return !q || [x.n, x.c, x.t, x.grp, x.bm, x.kind, x.sec].join(" ").toLowerCase().indexOf(q) >= 0;
    });
    rows.sort(function (a, b) {
      if (S.ndSort === "grp") return gco(b.grp || b.t) - gco(a.grp || a.t) || (ndUp(b, per) - ndUp(a, per)) || ndCur(b).st - ndCur(a).st;
      if (S.ndSort === "st") return (ndUp(b, per) - ndUp(a, per)) || ndCur(b).st - ndCur(a).st;
      return String(b.h[0].p).localeCompare(String(a.h[0].p));
    });
    function seg(id, cur, opts) { return '<div class="seg" id="' + id + '">' + opts.map(function (o) { return '<button data-v="' + esc(o[0]) + '" aria-pressed="' + (cur === o[0]) + '">' + esc(o[1]) + "</button>"; }).join("") + "</div>"; }
    var ctl = '<div class="ctl nd-ctl"><div class="fld"><span>종류</span>' + seg("ndk", S.ndK, [["", "전체"]].concat(ND_KIND.map(function (k) { return [k, k]; }))) + "</div>" +
      '<div class="fld"><span>보기</span>' + seg("ndv", S.ndV, [["", "전체"], ["f3", "신선한 것"], ["up", "단계 올라감"], ["none", "표시 안 함"], ["y", "볼 만함"], ["n", "잡음"]]) + "</div>" +
      '<div class="fld"><span>정렬</span>' + seg("ndsort", S.ndSort, [["grp", "같이 말한 회사 많은 순"], ["st", "이번 분기 변화 순"], ["new", "최근 처음 나온 순"]]) + "</div>" +
      '<div class="fld q"><label for="q">검색</label><input type="search" id="q" placeholder="회사 · 코드 · 시도 · 사업" value="' + esc(S.q) + '"></div>' +
      '<div class="count">' + esc(D.updated || "") + " 기준 · <b>" + rows.length + "</b>개 시도</div></div>";
    var list = rows.length ? '<div class="nd-list">' + rows.slice(0, S.ndN).map(function (x) {
      var cur = ndCur(x), m = M[x.id] || "", n = gco(x.grp || x.t);
      return '<article class="nd-card' + (m === "n" ? " noise" : "") + '"><div class="nd-top"><a class="nd-co" data-c="' + esc(x.c) + '">' + esc(x.n) + ' <small class="mono">' + esc(x.c) + "</small></a>" + (x.f === 3 ? '<span class="nd-fr" title="' + esc(x.fresh || "") + '">신선</span>' : "") + (x.sec ? '<span class="nd-bm">' + esc(x.sec) + "</span>" : "") +
        '<span class="chip k">' + esc(x.kind || "") + "</span>" + (x.bm ? '<span class="nd-bm">' + esc(x.bm) + " 안에서</span>" : "") +
        (n >= 2 ? '<span class="chip">같이 말한 곳 ' + n + "</span>" : "") + (ndUp(x, per) ? '<em class="nd-up">↑ ' + esc(per) + (x.h.length === 1 ? " 처음" : " 올라감") + "</em>" : "") +
        '<span class="nd-mk"><button type="button" data-ndm="y" data-ndid="' + esc(x.id) + '" aria-pressed="' + (m === "y") + '">볼 만함</button><button type="button" data-ndm="n" data-ndid="' + esc(x.id) + '" aria-pressed="' + (m === "n") + '">잡음</button></span></div>' +
        '<div class="nd-t"><b>' + esc(x.t) + "</b>" + ndLad(cur.st) + "</div>" +
        '<ol class="nd-hist">' + x.h.slice().reverse().map(function (h) {
          return '<li><span class="nd-p mono">' + esc(h.p) + '</span><b class="nd-stl s' + h.st + '">' + esc(ND_ST[h.st] || "") + "</b><p>" + esc(h.q || "") +
            (h.src ? ' <span class="nd-src">— ' + (h.u ? '<a href="' + esc(h.u) + '" target="_blank" rel="noopener">' + esc(h.src) + " ↗</a>" : esc(h.src)) + "</span>" : "") + "</p></li>";
        }).join("") + "</ol></article>";
    }).join("") + "</div>" + (rows.length > S.ndN ? '<button type="button" class="chip nd-more" data-ndmore="1">' + (rows.length - S.ndN) + "개 더 보기</button>" : "") : '<div class="empty">조건과 맞는 시도가 없습니다.</div>';
    return ndVerdict(D, note0 + kpi + gx + '<h3 class="nd-h">시도 목록</h3>' + ctl + list + '<details class="nd-how"><summary>단계 읽는 법</summary>' + legend + "</details>", intro);
  }
  /* 오프라인 스터디(2026-11-16 사용자) — 팀 대시보드 3단계 종목(data/jp/study.json, 팀 대시보드에서 가져옴).
   * 맨 앞 칸 = 팀 점수·코멘트, 1·2·3·4 표시(2단계와 같은 es-grade), 내 코멘트 = 메모 칸(키 "o:<코드>", 이 브라우저에 저장) */
  function studyView() {
    if (!S.study) {
      if (!S.studyP) S.studyP = getJSON("data/jp/study.json").then(function (d) { S.study = d; }).catch(function () { S.study = { items: [] }; }).then(function () { if (S.stage === "o") render(); });
      return '<div class="loading">불러오는 중…</div>';
    }
    var q = (S.q || "").trim().toLowerCase(), key = S.stSort || "at";
    var rows = S.study.items.filter(function (x) { return !q || [x.n, x.c, (x.tg || []).join(" "), x.by].join(" ").toLowerCase().indexOf(q) >= 0; });
    rows.sort(function (a, b) {
      return grOf(a.c) - grOf(b.c) || (key === "avg" ? (b.avg || 0) - (a.avg || 0) : key === "mc" ? ((S.cos[b.c] || {}).mc || 0) - ((S.cos[a.c] || {}).mc || 0) : String(b.at || b.pub).localeCompare(String(a.at || a.pub)));
    });
    var ctl = '<div class="ctl"><div class="fld"><span>정렬</span><div class="seg" id="stsort">' + [["at", "최근 올린 순"], ["avg", "팀 점수 높은 순"], ["mc", "시총 큰 순"]].map(function (o) {
        return '<button data-v="' + o[0] + '" aria-pressed="' + (key === o[0]) + '">' + o[1] + "</button>"; }).join("") + "</div></div>" +
      '<div class="fld q"><label for="q">검색</label><input type="search" id="q" placeholder="회사 이름 · 티커 · 섹터 · 담당" value="' + esc(S.q) + '"></div>' +
      '<div class="count">팀 대시보드 ' + esc(S.study.updated || "") + " 기준 · <b>" + rows.length + "</b>개 기업 · <button type=\"button\" class=\"chip\" data-memoio=\"out\">메모 내보내기</button> <button type=\"button\" class=\"chip\" data-memoio=\"in\">메모 불러오기</button></div></div>" +
      '<p class="stage-note">팀 대시보드 3단계에 올라온 회사입니다. 맨 앞 칸이 팀 점수(평균)와 코멘트, 1·2·3·4는 내 분류(2단계와 같이 저장, 4부터 위로), 아래 칸은 내 코멘트(2단계 목록 메모와 같은 칸 — 어느 쪽에 써도 양쪽에 보임)입니다. 이름을 누르면 재무·주가가 열립니다.</p>';
    if (!rows.length) return ctl + '<div class="empty">' + (q ? "검색과 맞는 기업이 없습니다." : "가져온 종목이 없습니다.") + "</div>";
    function scoreCls(v) { return v == null ? "" : v >= 7 ? " hi" : v >= 5 ? " mid" : " lo"; }
    function cms(x) {
      var list = (x.cm || []).length ? x.cm : [{ n: x.by, s: null, t: x.why, a: x.at }];
      return list.map(function (k) {
        var t = k.t || "", long = t.length > 150;
        return '<div class="stc"><div class="stc-h"><b>' + esc(k.n || "") + "</b>" + (k.s != null ? '<span class="stsc' + scoreCls(k.s) + '">' + k.s + "점</span>" : "") +
          (k.st && k.st !== 3 ? '<span class="stgtag s' + k.st + '">' + k.st + "단계</span>" : "") + '<span class="stc-d">' + esc(k.a ? md(k.a.slice(0, 10)) : "") + "</span></div>" +
          (long ? '<details class="stc-t"><summary>' + esc(t.slice(0, 150)) + '… <i>더 보기</i></summary><p>' + esc(t) + "</p></details>" : '<p class="stc-p">' + esc(t) + "</p>") + "</div>";
      }).join("");
    }
    function picks(c) {
      var g = GRADE[c] || 0;
      return '<span class="picks grades">' + [1, 2, 3, 4].map(function (n) {
        return '<button type="button" class="gr g' + n + (g === n ? " on" : "") + '" data-pick="' + n + '" data-pc="' + esc(c) + '" aria-pressed="' + (g === n) + '" title="' + (g === n ? "다시 누르면 지웁니다" : n + "로 분류 — 4·3·2·1 순서로 위로") + '">' + n + "</button>";
      }).join("") + "</span>";
    }
    return ctl + '<div class="stlist">' + rows.map(function (x, i) {
      var o = S.cos[x.c] || {}, rs = S.res && S.res.items && S.res.items[x.c], links = [];
      ["2", "3", "4", "m"].forEach(function (k) { var r = rs && rs[k]; if (r && r.status === "완료" && r.html) links.push('<a class="chip" href="' + esc(ver(r.html, r.written)) + '" target="_blank" rel="noopener">' + (k === "m" ? "월차" : k + "단계") + " 리포트 ↗</a>"); });
      return '<article class="stcard"><div class="st-score"><div class="st-avg' + scoreCls(x.avg) + '"><b>' + (x.avg != null ? x.avg : "—") + "</b><span>팀 점수 · " + (x.cm || []).length + "명</span></div>" + cms(x) + "</div>" +
        '<div class="st-main"><div class="st-top"><span class="rk">' + (i + 1) + '</span><span class="tkc">' + esc(x.c) + "</span>" + picks(x.c) +
        '<a class="st-nm" data-c="' + esc(x.c) + '">' + esc(x.n) + "</a>" + (x.tg || []).map(function (t) { return '<span class="chip k">' + esc(t) + "</span>"; }).join("") + "</div>" +
        (x.bm ? '<p class="st-bm">' + esc(x.bm) + "</p>" : "") +
        '<div class="st-kv"><span>' + cl("발표") + esc(x.pub ? md(x.pub.slice(0, 10)) : "—") + (x.p ? " · " + esc(x.p) : "") + "</span>" +
        "<span>" + cl("시총(억엔)") + (o.mc ? mcap(o.mc) : x.kp ? esc(x.kp[0]) : "—") + "</span><span>" + cl("PER") + (o.per != null ? o.per.toFixed(1) : x.kp ? esc(x.kp[1]) : "—") + "</span>" +
        "<span>" + cl("매출 YoY") + pct(o.rev) + "</span><span>" + cl("영업이익 YoY") + pct(o.op) + "</span>" +
        "<span>" + cl("3단계 올린 사람") + esc(x.by || "—") + (x.at ? " · " + esc(md(x.at.slice(0, 10))) : "") + "</span></div>" +
        ((x.lb || []).length ? '<div class="st-lb">' + x.lb.map(function (t) { return '<span class="chip">' + esc(t) + "</span>"; }).join("") + "</div>" : "") +
        (links.length ? '<div class="st-lb">' + links.join("") + "</div>" : "") +
        (S.qy[x.c] && S.qy[x.c].length ? '<div class="st-q">' + qline(x.c) + "</div>" : "") +
        '<div class="st-my"><span class="st-myh">내 코멘트</span>' + memoBox(x.c) + "</div></div></article>";
    }).join("") + "</div>";
  }
  function body() { return S.mode === "jpsm" ? q3View() : S.mode === "jps" || S.mode === "usa" || S.mode === "krs" ? scrView() : S.stage === 1 ? stage1() : S.stage === "m" ? moView() : S.stage === "o" ? studyView() : S.stage === "n" ? newView() : stageN(S.stage); }
  /* 일본 스크리닝 탭(2026-10-29 사용자: 2단계 '보기'에서 상단 탭으로 뺌) */
  function usHead() {
    var A = S.ua || {}, ix = A.idx || {}, n = S.list.length, ns = S.list.filter(function (o) { return o.sc; }).length;
    return '<header class="jhd"><div class="hd"><div class="jbrand"><div class="eyebrow">NYSE · NASDAQ · Screening</div>' +
      '<h1><span class="kanji">美</span>미국 전체 종목</h1>' +
      '<div class="sub">' + (ix.v ? "<b>" + esc(ix.n) + "</b> " + num(ix.v, 2) + " " + pct(ix.c) + " &nbsp;|&nbsp; " : "") + '주가 <span class="mono">' + esc((S.q3 && S.q3.as_of) || A.as_of || "") + "</span> · 업데이트 <span class=\"mono\">" + esc((S.q3 && S.q3.updated) || A.updated || "") + "</span></div></div>" +
      '<div class="stats"><div class="stat"><b>' + n + '</b><span>종목</span></div><div class="stat"><b>' + ns + "</b><span>" + esc((S.q3 && S.q3.cq) || "3Q26") + " 스크리닝 통과</span></div></div></div></header>" + utabs("usa");
  }
  function krHead() {
    var n = S.list.length, ns = S.list.filter(function (o) { return o.sc; }).length;
    return '<header class="jhd"><div class="hd"><div class="jbrand"><div class="eyebrow">KOSPI · KOSDAQ · Screening</div>' +
      '<h1><span class="kanji">韓</span>한국 스크리닝 <span class="qp-badge">' + esc((S.q3 && S.q3.cq) || "3Q26") + "</span></h1>" +
      '<div class="sub">시총 상위 500 · 코스피·코스닥 거래대금 상위 각 500 &nbsp;|&nbsp; 주가 <span class="mono">' + esc((S.q3 && S.q3.as_of) || "") + "</span> · 업데이트 <span class=\"mono\">" + esc((S.q3 && S.q3.updated) || "") + "</span></div></div>" +
      '<div class="stats"><div class="stat"><b>' + n + '</b><span>종목</span></div><div class="stat"><b>' + ns + "</b><span>" + esc((S.q3 && S.q3.cq) || "3Q26") + " 스크리닝 통과</span></div></div></div></header>";
  }
  function krCrit() {   // 한국 ◎ 기준 = 일본 1단계 기준(금액만 원화) — 일본 상자 문구를 그대로 쓰고 다른 점만 덧붙임
    return jxCrit(false).replace(/1억 엔/g, "10억 원").replace(/5억 엔/g, "50억 원").replace("반도체 소재 관련과 생활용품·화장품만 남김", "화학 업종 전부(화장품은 네이버 업종이 따로라 남음)").replace("SW 업종은", "SW 업종(소프트웨어·IT서비스·게임·인터넷)은")
      .replace(/회사마다 가장 최근 결산단신\(XBRL\)의 누계를 분기 단독으로 바꿔 계산합니다\./, "네이버 증권 재무 요약의 분기 단독 실적으로 계산합니다(제외 섹터는 네이버 업종: 은행·증권·보험·카드·기타금융·창업투자 · 제약·생물공학 · 철강 · 종이와목재·포장재 · 화학). 직전 분기 YoY 는 분기가 쌓인 뒤(4Q26 부터) 판정에 들어갑니다 — 그 전까지 ③ 성장 가속·ⓐ 둔화 제외는 계산하지 않습니다.")
      .replace("매일 새 결산단신이 올라온 회사만 다시 계산합니다.", "매일 다시 계산합니다.");
  }
  function krScrLoad() {   // 한국 스크리닝 자료 — 받으면 S(한국 칸)에 넣고 화면을 다시 그림
    if (S.krL) return; S.krL = 1;
    app.innerHTML = '<div class="loading">불러오는 중…</div>';
    var j = function (f, d) { return getJSON("data/kr/sc/" + f).catch(function () { return d; }); };
    Promise.all([getJSON("data/kr/sc/q3.json"), j("index.json", { items: {} }), j("qy.json", {}), j("fs.json", {}), j("scr.json", { items: {} }), j("ret.json", { items: {} })]).then(function (r) {
      var T = S.mkt === "kr" ? S : (MKS.kr = MKS.kr || usBlank("kr"));
      var Q = r[0].items || {}, cos = {}, sec = {}, s1 = {};
      Object.keys(Q).forEach(function (c) {
        var q = Q[c];
        cos[c] = { c: c, n: q.n || c, cat: q.cat, stage: 2, d: q.d, mc: q.mc, per: q.pe, sc: q.sc, scl: r[0].label, cq: q.cq, rcp: q.rcp, res: {}, tags: [] };
        sec[c] = { s: q.cat };
        var y = (r[2][c] || []).slice(-1)[0]; if (y && y.p) s1[c] = { fy: "20" + y.p.slice(0, 2), p: y.p.slice(3) };
      });
      T.q3 = r[0]; T.px = r[1]; T.qy = r[2]; T.fs = r[3]; T.scr = r[4]; T.ret = r[5]; T.res = { items: {} }; T.xl = {}; T.cos = cos; T.sec = { items: sec }; T.s1rows = s1;
      T.list = Object.keys(cos).map(function (c) { return cos[c]; });
      S.krReady = true; S.krL = 0;
      if (S.mode === "krs") { app.innerHTML = ""; route(); }
    }).catch(function (e) { S.krL = 0; if (S.mode === "krs") app.innerHTML = '<div class="empty">한국 스크리닝 자료를 못 불러왔습니다(' + esc(e.message) + ")</div>"; });
  }
  /* ---------- 분기 고르기(2026-12-11 사용자) — 일본 실적·일본 스크리닝 첫 화면. 분기마다 리포트·스크리닝을 따로 모은다 ---------- */
  var QTRS = [
    { q: "3Q26", span: "2026년 7~9월 분기", pub: "2026년 10~11월 발표", live: true },
    { q: "4Q26", span: "2026년 10~12월 끝난 분기", pub: "2026년 12월~2027년 2월 발표", live: true }   // 2026-12-16 사용자: 4Q26 열기(전 종목 1,758곳 기준 통과)
  ];
  /* 4Q26 일본 스크리닝 판 — data/jp/px/q4.json(tools/build_q4.py). 기준 통과 회사 중 3Q 목록에 없는 곳도 누르면 기업 창이 열리게 S.cos 에 덧붙인다 */
  function q4Cos() {
    if (!S.q4 || !S.cos) return;
    var it = S.q4.items || {};
    Object.keys(it).forEach(function (c) {
      if (S.cos[c]) return;
      var o = it[c];
      S.cos[c] = { c: c, n: o.n || c, cat: o.cat, stage: 2, d: o.d, mc: o.mc, per: o.pe, rev: o.r, op: o.o, sc: o.sc, res: (S.res && S.res.items || {})[c] || {}, tags: [], q4: 1 };
    });
  }
  function loadQ4(cb) {
    if (S.q4 || S.q4l) return;
    S.q4l = 1;
    getJSON("data/jp/px/q4.json").catch(function () { return { cq: "4Q26", items: {} }; }).then(function (d) { S.q4 = d; q4Cos(); if (cb) cb(); });
  }
  function qPick(m) {
    var jps = m === "jps", n = S.ready ? (jps ? S.list.filter(inScr).length : counts()[2]) : null;
    function jn(q) { return S.ready ? S.list.filter(function (o) { var r = (o.res || {})["2"]; return r && r.status === "완료" && r.html && inJrq(o, q); }).length : null; }
    if (jps && !S.q4) loadQ4(function () { if (S.mode === "jpsq") app.innerHTML = qPick("jps"); });
    var t = jps ? "일본 스크리닝" : "일본 실적", kj = jps ? "選" : "決";
    return '<div class="wrap qp"><header class="qp-hd"><div class="eyebrow">Tokyo Stock Exchange · ' + (jps ? "Screening" : "Earnings") + '</div><h1><span class="kanji">' + kj + "</span>" + t + (jps ? "" : '<a class="calbtn" href="#jpcal">실적 발표 일정 ›</a>') + "</h1>" +
      '<p class="sub">분기를 고르세요. ' + (jps ? "그 분기 실적으로 1단계 기준을 통과한 회사와 리포트를 쓴 회사를 한 표로 봅니다." : "그 분기 실적 발표 때 쓴 2·3단계 리포트를 모아 둡니다.") + "</p></header>" +
      '<div class="qp-grid">' + QTRS.map(function (x, i) {
        var live = x.live && (jps || !x.jpsOnly);
        var href = jps ? "#jps/" + x.q : "#jp/2/" + x.q;
        var nn = jps ? (x.q === "4Q26" ? (S.q4 ? Object.keys(S.q4.items || {}).length : null) : n) : jn(x.q);
        var stat = live ? (nn == null ? "불러오는 중…" : "<b>" + nn + "</b>" + (jps ? "종목" : "개 리포트")) : "실적 발표가 시작되면 모입니다";
        var last = QTRS.reduce(function (a, y, j) { return y.live && (jps || !y.jpsOnly) ? j : a; }, 0);
        return (live ? '<a class="qp-card on" href="' + href + '">' : '<div class="qp-card off" aria-disabled="true">') +
          '<span class="qp-wm">' + x.q.slice(0, 2) + "</span>" +
          '<span class="qp-tag">' + (live ? (i === last ? "최근 실적" : "") : "다음 실적") + "</span>" +
          '<span class="qp-q">' + x.q + "</span>" +
          '<span class="qp-sp">' + x.span + " · " + x.pub + "</span>" +
          '<span class="qp-st">' + stat + "</span>" +
          (live ? '<span class="qp-go">열기 ›</span></a>' : '<span class="qp-go">준비 중</span></div>');
      }).join("") + "</div></div>";
  }
  function scrHead() {
    var q4 = S.jq === "4Q26", n = q4 ? (S.q4 ? Object.keys(S.q4.items || {}).length : "…") : S.list.filter(inScr).length;
    return '<header class="jhd"><div class="hd"><div class="jbrand"><div class="eyebrow">Tokyo Stock Exchange · Screening</div>' +
      '<a class="qp-back" href="#jps">‹ 분기 선택</a><h1><span class="kanji">選</span>일본 스크리닝 <span class="qp-badge">' + (q4 ? "4Q26" : "3Q26") + "</span></h1>" +
      (q4 ? '<div class="sub">일본 주요 전 종목 ' + esc((S.q4 && S.q4.n_universe) || 1758) + "곳의 4Q26 결산단신에 1단계 기준을 돌려 통과한 회사 &nbsp;|&nbsp; 판정 <span class=\"mono\">" + esc((S.q4 && S.q4.jx_updated) || "—") + "</span> · 판 <span class=\"mono\">" + esc((S.q4 && S.q4.updated) || "—") + "</span></div></div>" :
      '<div class="sub">2단계에 올라온 회사와 리포트를 쓴 회사를 한 표에 모읍니다 &nbsp;|&nbsp; 실적 <span class="mono">' + esc(S.upd1) + "</span> · 텔레 <span class=\"mono\">" + esc(S.upd2) + "</span></div></div>") +
      '<div class="stats"><div class="stat"><b>' + n + "</b><span>종목</span></div></div></div></header>";
  }
  function render() {
    app.innerHTML = (S.mode === "jps" ? scrHead() : S.mode === "usa" ? usHead() : S.mode === "krs" ? krHead() : head()) + '<div class="wrap" id="view">' + body() + "</div>";
    bindView();
  }
  function rerender() { document.getElementById("view").innerHTML = body(); bindView(); }
  function dots(root) { (root || app).querySelectorAll(".plast-d[data-y]").forEach(function (i) { i.style.top = i.dataset.y + "%"; }); (root || app).querySelectorAll(".ovd[data-x]").forEach(function (i) { i.style.left = i.dataset.x + "%"; i.style.top = i.dataset.y + "%"; }); }
  function bindView() {
    if (document.getElementById("jxv")) renderJpx();
    app.querySelectorAll("[data-u10m]").forEach(function (b) { b.onclick = function () { S.u10m = b.dataset.u10m; if (b.dataset.u10hs != null) S.u10s = b.dataset.u10hs; rerender(); }; });
    app.querySelectorAll("[data-u10s]").forEach(function (b) { b.onclick = function () { S.u10s = S.u10s === b.dataset.u10s ? "" : b.dataset.u10s; rerender(); var t = document.querySelector(".u10a-flt") || document.querySelector(".u10-day"); if (S.u10s && t) t.scrollIntoView({ behavior: "smooth", block: "start" }); }; });
    app.querySelectorAll("[data-u10k]").forEach(function (b) { b.onclick = function () { S.u10k = b.dataset.u10k; rerender(); }; });
    app.querySelectorAll("[data-u10d]").forEach(function (b) { b.onclick = function () { var t = document.getElementById("u10d-" + b.dataset.u10d); if (t) t.scrollIntoView({ behavior: "smooth", block: "start" }); }; });
    dots();
    var rl = app.querySelector(".rail"); if (rl) document.documentElement.style.setProperty("--railh", rl.offsetHeight + "px");
    app.querySelectorAll("td.mc i[data-w]").forEach(function (i) { i.style.width = i.dataset.w + "px"; });
    app.querySelectorAll("[data-c]").forEach(function (el) { el.onclick = function () { location.hash = (S.mode === "jps" ? "jps" : S.mode === "usa" ? "usa" : S.mode === "krs" ? "krs" : "jp") + "/c/" + el.dataset.c; }; });
    app.querySelectorAll("[data-pick]").forEach(function (b) { b.onclick = function (e) { e.stopPropagation(); togglePick(b.dataset.pc, b.dataset.pick); render(); }; });
    app.querySelectorAll("[data-memo]").forEach(function (t) {
      t.onclick = function (e) { e.stopPropagation(); };
      t.onkeydown = function (e) {
        e.stopPropagation();
        if ((e.ctrlKey || e.metaKey) && !e.altKey && (e.key === "b" || e.key === "B" || e.code === "KeyB")) { e.preventDefault(); document.execCommand("bold"); t.oninput(); }
        if (e.key === "Tab" && !e.ctrlKey && !e.metaKey && !e.altKey) {   // 옵시디언처럼 Tab = 그 줄 들여쓰기, Shift+Tab = 내어쓰기(2026-11-15 사용자)
          e.preventDefault(); memoIndent(e.shiftKey); t.oninput();
        }
      };
      t.onpaste = function (e) {   // 붙여 넣기는 글자만(다른 사이트 서식·그림이 끼지 않게)
        e.preventDefault(); var x = (e.clipboardData || window.clipboardData).getData("text"); document.execCommand("insertText", false, x);
      };
      t.oninput = function () {
        MEMO = load("es-memo");   // 저장 직전에 최신을 다시 읽고 이 회사 칸만 바꿈 — 다른 탭·오래 열린 탭이 남의 메모를 덮어쓰지 않게(2026-11-17 메모 사라짐 수정)
        var v = memoClean(t); if (v.replace(/<[^>]+>/g, "").trim()) MEMO[t.dataset.memo] = v; else { delete MEMO[t.dataset.memo]; if (!t.textContent && !t.querySelector("br,div")) t.innerHTML = ""; }   // 탭·빈칸만 있는 줄은 지우지 않는다(빈 칸에서 Tab 먼저 누를 때)
        try { localStorage.setItem("es-memo", JSON.stringify(MEMO)); } catch (e) {}
        memoHist();
      };
    });
    app.querySelectorAll("#vw button").forEach(function (b) { b.onclick = function () { S.view = b.dataset.v; S.dir = -1; rerender(); }; });
    function setDay(d) { if (!d) return; S.day = d; S.dcalM = null; try { sessionStorage.setItem("es-day", S.day); } catch (e) {} rerender(); }
    app.querySelectorAll("[data-dd]").forEach(function (b) { b.onclick = function () { setDay(b.dataset.dd); }; });
    app.querySelectorAll("[data-dgo]").forEach(function (b) { b.onclick = function () { setDay(b.dataset.dgo); }; });
    app.querySelectorAll("[data-dcm]").forEach(function (b) { b.onclick = function () { S.dcalM = b.dataset.dcm; rerender(); }; });
    app.querySelectorAll("[data-dstep]").forEach(function (b) {
      b.onclick = function () { var k = S.dkeys || []; setDay(k[Math.max(0, Math.min(k.length - 1, k.indexOf(S.day) + +b.dataset.dstep))]); };
    });
    var q = document.getElementById("q");
    // 한글 조합 중(ㄱ→가)엔 다시 그리지 않음 — 그리면 입력칸이 새로 생겨 'ㄱ교ㅅ세' 처럼 깨짐(2026-10-29 사용자)
    function qgo() { S.q = q.value; rerender(); var n = document.getElementById("q"); n.focus(); n.setSelectionRange(n.value.length, n.value.length); }
    if (q) typing(q, qgo);
    var so = document.getElementById("sort");
    if (so) so.onchange = function () { S.sort = so.value; rerender(); };
    app.querySelectorAll("#dir button").forEach(function (b) { b.onclick = function () { S.dir = +b.dataset.v; rerender(); }; });
    app.querySelectorAll("#moall button").forEach(function (b) { b.onclick = function () { S.moAll = b.dataset.v === "1"; rerender(); }; });
    app.querySelectorAll("#ndk button").forEach(function (b) { b.onclick = function () { S.ndK = b.dataset.v; S.ndN = 60; rerender(); }; });
    app.querySelectorAll("#ndv button").forEach(function (b) { b.onclick = function () { S.ndV = b.dataset.v; S.ndN = 60; rerender(); }; });
    app.querySelectorAll("#ndsort button").forEach(function (b) { b.onclick = function () { S.ndSort = b.dataset.v; S.ndN = 60; rerender(); }; });
    app.querySelectorAll("[data-ndmore]").forEach(function (b) { b.onclick = function () { var y = window.scrollY; S.ndN += 100; rerender(); window.scrollTo(0, y); }; });
    app.querySelectorAll("[data-ndq]").forEach(function (b) { b.onclick = function () { S.q = b.dataset.ndq; S.ndV = ""; S.ndK = ""; S.ndN = 60; S.ndSec = ""; S.ndTab = "led"; rerender(); var l = document.querySelector(".nd-ctl"); if (l) l.scrollIntoView(); }; });
    app.querySelectorAll("[data-ndtab]").forEach(function (b) { b.onclick = function () { var y = window.scrollY; S.ndTab = b.dataset.ndtab; S.ndN = 60; S.ndOpen = ""; rerender(); window.scrollTo(0, y); }; });
    app.querySelectorAll("[data-ndsec]").forEach(function (b) { b.onclick = function () { var y = window.scrollY, v = b.getAttribute("data-ndsec"); S.ndSec = S.ndSec === v ? "" : v; S.ndN = 60; rerender(); window.scrollTo(0, y); }; });
    app.querySelectorAll("[data-ndcell]").forEach(function (b) { b.onclick = function () { var y = window.scrollY; S.ndCell = b.dataset.ndcell; S.ndOpen = ""; rerender(); window.scrollTo(0, y); }; });
    var nss = document.getElementById("ndsecsel"); if (nss) nss.onchange = function () { var y = window.scrollY; S.ndSec = nss.value; S.ndOpen = ""; S.ndN = 60; rerender(); window.scrollTo(0, y); };
    app.querySelectorAll("[data-ndopen]").forEach(function (b) { b.onclick = function () { var y = window.scrollY, k = b.dataset.ndopen; S.ndOpen = S.ndOpen === k ? "" : k; rerender(); window.scrollTo(0, y); }; });
    app.querySelectorAll("[data-ndg]").forEach(function (b) { b.onclick = function () { S.ndG = S.ndG ? 0 : 1; rerender(); }; });
    app.querySelectorAll("[data-ndm]").forEach(function (b) {
      b.onclick = function () { var M = ndMarks(), id = b.dataset.ndid; M[id] = M[id] === b.dataset.ndm ? "" : b.dataset.ndm; if (!M[id]) delete M[id]; try { localStorage.setItem("es-newdx-mark", JSON.stringify(M)); } catch (e) {} rerender(); };
    });
    app.querySelectorAll("#stsort button").forEach(function (b) { b.onclick = function () { S.stSort = b.dataset.v; rerender(); }; });
    app.querySelectorAll("#mosort button").forEach(function (b) { b.onclick = function () { S.moSort = b.dataset.v; rerender(); }; });
    app.querySelectorAll("[data-week]").forEach(function (b) { b.onclick = function () { S.week = b.dataset.week; S.openDay = null; rerender(); }; });
    app.querySelectorAll("[data-step]").forEach(function (b) {
      b.onclick = function () {
        var keys = [].map.call(app.querySelectorAll("[data-week]"), function (x) { return x.dataset.week; });
        var st = +b.dataset.step;
        if (st === 0) { var cur = monday(ymd(new Date())); S.week = keys.indexOf(cur) >= 0 ? cur : S.week; }
        else S.week = keys[Math.max(0, Math.min(keys.length - 1, keys.indexOf(S.week) + st))];
        S.openDay = null; rerender();
      };
    });
    app.querySelectorAll("[data-day]").forEach(function (b) { b.onclick = function () { S.openDay = S.openDay === b.dataset.day ? null : b.dataset.day; rerender(); }; });
    var wk = app.querySelector("#weeks [aria-pressed=true]");
    if (wk) wk.parentNode.scrollLeft = wk.offsetLeft - wk.parentNode.clientWidth / 2 + wk.clientWidth / 2;
    app.querySelectorAll("td.mc i.mcb[data-w]").forEach(function (i) { i.style.width = i.dataset.w + "px"; });
    var ss = document.getElementById("ssort");
    if (ss) ss.onchange = function () { S.ssort = ss.value; S.sdir = 0; if (S.smart) S.smart.sort = null; rerender(); };
    app.querySelectorAll("th[data-sk]").forEach(function (th) {
      th.onclick = function () { var k = th.dataset.sk, cur = (S.smart && S.smart.sort) || S.ssort || "mc"; if (S.smart) S.smart.sort = null; if (cur === k) S.sdir = -(S.sdir || (k === "per" ? 1 : -1)); else { S.ssort = k; S.sdir = 0; } rerender(); };
    });
    if (S.board === "fav" && (S.mode === "jps" || S.mode === "usa" || S.mode === "krs")) bindFav();
    app.querySelectorAll("#q3f button").forEach(function (b) { b.onclick = function () { S.q3f = b.dataset.v; rerender(); }; });
    app.querySelectorAll("th[data-q3]").forEach(function (th) { th.onclick = function () { var k = th.dataset.q3; if (S.q3s === k) S.q3d = -S.q3d; else { S.q3s = k; S.q3d = -1; } rerender(); }; });
    app.querySelectorAll("[data-rep]").forEach(function (el) { el.onclick = function (e) { if (e.target.closest("a,button")) return; window.open(el.dataset.rep, "_blank", "noopener"); }; });
    app.querySelectorAll("[data-q3c]").forEach(function (el) { el.onclick = function (e) { if (e.target.closest("a,button")) return; location.hash = MK.hash + "/c/" + el.dataset.q3c; }; });
    app.querySelectorAll("[data-smc]").forEach(function (el) { el.onclick = function (e) { if (e.target.closest("a,button")) return; location.hash = "jpsm/c/" + el.dataset.smc; }; });   // 스몰캡 → 기업 창(2026-12-11)
    app.querySelectorAll(".q3-t tr[data-q3c], .q3-t tr[data-rep], .q3-t tr[data-smc]").forEach(function (el) { el.onkeydown = function (e) { if (e.key === "Enter") el.click(); }; });
    app.querySelectorAll("#boards button").forEach(function (b) { b.onclick = function () { S.board = b.dataset.board; try { localStorage.setItem(MK.bk, S.board); } catch (e) {} rerender(); }; });
    app.querySelectorAll("[data-px]").forEach(function (el) {
      function go() { var o = S.cos[el.dataset.px] || {}, h = MK.hash; window.PXC && PXC.open(el.dataset.px, o.n || el.dataset.px, function () { location.hash = h + "/c/" + el.dataset.px; }, MK.pxd); }
      el.onclick = go; el.onkeydown = function (e) { if (e.key === "Enter") go(); };
    });
    app.querySelectorAll("#minmc button").forEach(function (b) { b.onclick = function () { S.minmc = +b.dataset.v; rerender(); }; });
    app.querySelectorAll("#favflt button").forEach(function (b) { b.onclick = function () { S.favonly = b.dataset.v === "1"; rerender(); }; });
    app.querySelectorAll("[data-fav]").forEach(function (b) {
      b.onclick = function (e) { e.stopPropagation(); var c = b.dataset.fav; if (FAV[c]) delete FAV[c]; else FAV[c] = 1; try { localStorage.setItem(MK.favk, JSON.stringify(FAV)); } catch (er) {} rerender(); };
    });
    var sq = document.getElementById("sq");
    function goSmart() { S.sq = sq.value; S.smart = parseSmart(sq.value); rerender(); }
    if (sq) { sq.onkeydown = function (e) { if (e.key === "Enter") goSmart(); }; document.getElementById("sqgo").onclick = goSmart; }
    var sc = document.getElementById("sqclear"); if (sc) sc.onclick = function () { S.sq = ""; S.smart = null; rerender(); };
    app.querySelectorAll("th[data-k]").forEach(function (th) {
      if (/ns/.test(th.className)) return;
      th.onclick = function () { var k = th.dataset.k; if (S.sort === k) S.dir = -S.dir; else { S.sort = k; S.dir = (k === "n" || k === "c") ? 1 : -1; } rerender(); };
    });
  }
  /* ---------- 리서치룸 — 관심 기업 · 리서치 모음 · 실적 프리뷰(data/room.json, 목록은 Claude 가 tools/room.py 로 고침) ---------- */
  var ROOM_T = [{ k: "watch", lab: "관심 기업" }, { k: "res", lab: "리서치 모음" }, { k: "pre", lab: "실적 프리뷰" }, { k: "mo", lab: "월차 기업" }];
  function nextAnn(c) {
    var u = (S.upc || {})[c], o = S.cos[c];
    return u || (o && o.d && o.d >= ymd(new Date()) ? o.d : "");
  }
  function roomDocs() {
    var out = (S.room.docs || []).map(function (d) { return Object.assign({}, d); });
    Object.keys(S.res.items || {}).forEach(function (c) {
      var r = S.res.items[c]["2"];
      if (!r || r.status !== "완료" || !r.html) return;
      out.push({ c: c, n: (S.cos[c] && (S.cos[c].tn || S.cos[c].n)) || c, kind: "2단계 리포트", date: r.written || "", title: r.title || "", sum: r.verdict || "", html: r.html });
    });
    out = out.concat(moDocs());
    return out.sort(function (a, b) { return a.date < b.date ? 1 : a.date > b.date ? -1 : 0; });
  }
  // 리포트 주소에 판 표시 — 휴대폰이 예전 판(다크 화면)을 캐시에서 다시 보여 주지 않게(2026-10-26)
  function ver(u, w) { return u + "?v=" + String(w || "").replace(/\D/g, "") + "L2"; }
  function docLink(d) { return '<a class="rbtn" href="' + esc(ver(d.html, d.date)) + '" target="_blank" rel="noopener noreferrer">' + esc(d.kind) + " 열기</a>"; }
  function docRow(d, ann, full) {
    return '<article class="rdoc' + (full ? " pre" : "") + '"><div class="rd-meta"><span class="tag tg">' + esc(d.kind) + '</span><span class="mono">' + esc((d.date || "").slice(0, 10)) + "</span>" +
      (ann ? '<span class="ann">' + esc(dlab(ann)) + " 발표</span>" : "") + "</div>" +
      "<h3>" + esc(d.n) + ' <span class="mono">' + esc(d.c) + "</span></h3>" +
      (d.sum ? "<p>" + esc(d.sum) + "</p>" : "") +
      (full ? '<div class="rd-q">' + spark(d.c) + (S.qy[d.c] && S.qy[d.c].length ? qline(d.c) : "") + "</div>" : "") + '<div class="rd-act">' + docLink(d) +
      (S.cos[d.c] ? '<a class="rbtn ghost" href="#jp/c/' + esc(d.c) + '">재무·주가 보기</a>' : "") +
      (S.xl[d.c] ? '<a class="rbtn ghost" href="' + MK.xl + esc(d.c) + '.xlsx?v=' + encodeURIComponent(S.xl[d.c]) + '" download>xlsx 다운로드</a>' : "") + "</div></article>";
  }
  function roomView() {
    var t = S.roomTab, q = (S.rq || "").trim().toLowerCase(), docs = roomDocs(), body = "";
    function hit(x) { return !q || (x.n + " " + x.c + " " + (x.memo || "") + " " + (x.title || "")).toLowerCase().indexOf(q) >= 0; }
    if (t === "watch") {
      var w = (S.room.watch || []).filter(hit);
      body = w.length ? '<table class="room-t"><tbody>' + w.map(function (x) {
        var mine = docs.filter(function (d) { return d.c === x.c; }), ann = nextAnn(x.c);
        return '<tr><td class="rn"><b>' + esc(x.n) + '</b><span class="mono">' + esc(x.c) + "</span>" + (x.cat ? '<span class="cat2">' + esc(x.cat) + "</span>" : "") + "</td>" +
          '<td class="ra">' + (ann ? '<span class="ann">' + esc(dlab(ann)) + " 발표</span>" : '<span class="na">발표일 미정</span>') + "</td>" +
          '<td class="rm">' + esc(x.memo || "") + "<small>" + esc(x.added || "") + " 추가</small></td>" +
          '<td class="rl">' + mine.map(docLink).join("") + (S.xl[x.c] ? '<a class="rbtn ghost" href="' + MK.xl + esc(x.c) + '.xlsx?v=' + encodeURIComponent(S.xl[x.c]) + '" download>xlsx</a>' : "") +
          (S.cos[x.c] ? '<a class="rbtn ghost" href="#jp/c/' + esc(x.c) + '">재무·주가</a>' : "") + (mine.length ? "" : '<span class="na">자료 없음</span>') + "</td></tr>";
      }).join("") + "</tbody></table>" : '<div class="empty-stage"><b>관심 기업이 없습니다</b>Claude 에게 "OOO 리서치룸에 추가"라고 말하면 여기에 올라갑니다.</div>';
    } else if (t === "res") {
      var kinds = ["전체"].concat(docs.map(function (d) { return d.kind; }).filter(function (k, i, a) { return a.indexOf(k) === i; }));
      var f = S.rk && kinds.indexOf(S.rk) >= 0 ? S.rk : "전체";
      var list = docs.filter(function (d) { return (f === "전체" || d.kind === f) && hit(d); });
      body = '<div class="seg rk">' + kinds.map(function (k) { return '<button data-rk="' + esc(k) + '" aria-pressed="' + (k === f) + '">' + esc(k) + "</button>"; }).join("") + "</div>" +
        (list.length ? '<div class="rdocs">' + list.map(function (d) { return docRow(d, ""); }).join("") + "</div>" : '<div class="empty-stage"><b>자료가 없습니다</b></div>');
    } else if (t === "mo") {   // 월차 내는 회사 전부 — 이 회사들이 2단계로 오면 리포트 재무제표 아래 12개월 월차 표가 붙음(2026-10-30 사용자)
      var nm = {};
      ((S.s1 && S.s1.upcoming) || []).concat((S.s1 && S.s1.rows) || []).forEach(function (u) { if (u.n) nm[u.c] = u.n; });
      var mo = Object.keys(S.mo || {}).map(function (c) {
        var o = { n: (S.cos[c] && S.cos[c].tn !== c && (S.cos[c].tn || S.cos[c].n)) || nm[c] }, r = S.res.items && S.res.items[c] && S.res.items[c]["2"];
        return { c: c, n: o.tn || o.n || c, m: S.mo[c] || "", a: nextAnn(c), r: r && r.status === "완료" && r.html ? r : null };
      }).filter(hit).sort(function (a, b) { return (a.a || "9") < (b.a || "9") ? -1 : (a.a || "9") > (b.a || "9") ? 1 : a.n < b.n ? -1 : 1; });
      body = mo.length ? '<table class="room-t"><tbody>' + mo.map(function (x) {
        return '<tr><td class="rn"><b>' + esc(x.n) + '</b><span class="mono">' + esc(x.c) + "</span></td>" +
          '<td class="ra">' + (x.a ? '<span class="ann">' + esc(dlab(x.a)) + " 발표</span>" : '<span class="na">발표일 미정</span>') + "</td>" +
          '<td class="rm">최근 월차 <b class="mono">' + esc(x.m) + "</b></td>" +
          '<td class="rl">' + (x.r ? docLink({ html: x.r.html, date: x.r.written, kind: "2단계 리포트" }) : "") +
          (S.cos[x.c] ? '<a class="rbtn ghost" href="#jp/c/' + esc(x.c) + '">재무·주가·월차</a>' : "") + "</td></tr>";
      }).join("") + "</tbody></table>" : '<div class="empty-stage"><b>월차 기업이 없습니다</b></div>';
    } else {
      var pre = docs.filter(function (d) { return d.kind === "프리뷰" && hit(d); }).map(function (d) { return { d: d, a: nextAnn(d.c) || d.ann || "" }; })
        .sort(function (a, b) { return (a.a || "9") < (b.a || "9") ? -1 : (a.a || "9") > (b.a || "9") ? 1 : 0; });
      body = pre.length ? '<div class="rdocs">' + pre.map(function (x) { return docRow(x.d, x.a, true); }).join("") + "</div>" :
        '<div class="empty-stage"><b>실적 프리뷰가 없습니다</b>관심 기업의 발표 전 프리뷰를 써 두면 발표일 순으로 여기에 모입니다.</div>';
    }
    var cnt = { watch: (S.room.watch || []).length, res: docs.length, pre: docs.filter(function (d) { return d.kind === "프리뷰"; }).length, mo: Object.keys(S.mo || {}).length };
    return '<header class="jhd"><div class="hd"><div class="jbrand"><div class="eyebrow">Research Room</div><h1>리서치룸</h1>' +
      '<div class="sub">분석하고 싶은 기업, 돌린 리서치 전부, 실적 프리뷰를 모아 둡니다 &nbsp;|&nbsp; 갱신 <span class="mono">' + esc(S.room.updated || "—") + "</span></div></div>" +
      '<div class="stats">' + ROOM_T.map(function (x) { return '<div class="stat"><b>' + cnt[x.k] + "</b><span>" + x.lab + "</span></div>"; }).join("") + "</div></div></header>" +
      '<nav class="rail"><div class="rail-in">' + ROOM_T.map(function (x) {
        return '<a class="cat s2" href="#room/' + x.k + '" aria-pressed="' + (t === x.k) + '">' + esc(x.lab) + '<span class="n">' + cnt[x.k] + "</span></a>";
      }).join("") + '<input id="rq" class="rq" type="search" placeholder="이름·티커 검색" value="' + esc(S.rq || "") + '"></div></nav>' +
      '<div class="wrap" id="view">' + body + "</div>";
  }
  function renderRoom() {
    app.innerHTML = roomView();
    app.querySelectorAll("[data-rk]").forEach(function (b) { b.onclick = function () { S.rk = b.dataset.rk; renderRoom(); }; });
    var q = document.getElementById("rq");
    function rgo() { S.rq = q.value; renderRoom(); var n = document.getElementById("rq"); n.focus(); n.setSelectionRange(n.value.length, n.value.length); }
    if (q) typing(q, rgo);
  }
  /* 검색칸 — 타이핑이 멈추고(0.3초) 한글 조합도 끝났을 때만 화면을 다시 그림.
     한 글자가 끝나는 compositionend 순간엔 다음 글자 조합이 이미 시작돼 있어, 그때 그리면 입력칸이 바뀌며 글자가 지워짐(2026-10-30 사용자) */
  function typing(el, fn) {
    var t = 0, comp = false;
    function later() { clearTimeout(t); t = setTimeout(function () { if (comp) later(); else fn(); }, 300); }
    el.addEventListener("compositionstart", function () { comp = true; });
    el.addEventListener("compositionend", function () { comp = false; later(); });
    el.addEventListener("input", later);
  }
  function soon(name) { return '<div class="soon"><h2>' + name + " 준비 중</h2><p>일본 탭과 같은 1~4단계 흐름으로 만들 예정입니다.</p></div>"; }
  function renderUS() {   // 미국 탭 — 미국 상장사 리포트 목록(2026-11-04 사용자: 일본과 따로)
    app.innerHTML = '<div class="soon"><p>불러오는 중…</p></div>';
    fetch("data/us/research.json?t=" + Date.now()).then(function (r) { return r.json(); }).then(function (d) {
      if (S.mode !== "us") return;
      var e = function (s) { return String(s == null ? "" : s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); };
      var rows = (d.items || []).slice().sort(function (a, b) { return (b.date || "").localeCompare(a.date || ""); }).map(function (it) {
        return '<a class="us-card" href="' + e(it.html) + '" target="_blank" rel="noopener">' +
          '<div class="us-top"><b>' + e(it.name) + '</b><span class="us-tk">' + e(it.exchange) + ": " + e(it.ticker) + '</span><span class="us-st">' + e(it.stage) + "단계</span></div>" +
          '<div class="us-sub">' + e(it.sector) + " · 실적 " + e(it.period) + " · 발표 " + e(it.ann) + " · 작성 " + e(it.date) + "</div>" +
          '<div class="us-v">' + e(it.verdict) + "</div></a>";
      }).join("");
      app.innerHTML = '<div class="us-wrap"><h2>미국 리포트</h2><p class="us-note">미국 상장사 2·3단계 리포트 — SEC 공시(8-K 실적 발표·10-K·10-Q)·어닝콜 기준, 단위 백만 달러</p>' +
        (rows || '<p class="us-note">아직 리포트가 없습니다.</p>') + "</div>";
    }).catch(function () { if (S.mode === "us") app.innerHTML = soon("미국"); });
  }
  /* ── 미국 전체 종목(#usa) · 미국 실적 캘린더(#uscal) — 2026-11-06 사용자
     100억 「글로벌 메가캡 · 미국」 전 종목 + 「미국 실적」 기업 전부. 자료 data/us/all.json · cal.json (tools/build_us.py) */
  S.ua = null; S.ucal = null; S.uq = ""; S.usec = ""; S.usort = "mcap"; S.udir = -1; S.un = 150; S.ucq = ""; S.ucweek = null; S.ucopen = {};
  var UFAV = {}; try { UFAV = JSON.parse(localStorage.getItem("us-fav") || "{}"); } catch (e) {}
  function usJudge(o) {   // 미국 패널: 일본의 단계 칸 자리에 「실적 스크리닝」 판정
    var x = o.sc, q = S.q3 && S.q3.items && S.q3.items[o.c] || {}, L = (S.q3 && S.q3.label) || "3Q26";
    var cells = [1, 2, 3, 4].map(function (h) { var on = x && (x.hit || []).indexOf(h) >= 0; return '<div class="s' + (h + 1) + (on ? " cur" : "") + '"><b>' + esc(JXH[h]) + "</b>" + (on ? "통과" : "—") + "</div>"; }).join("");
    return '<div class="track">' + cells + '<div class="s5' + (x ? " done" : "") + '"><b>' + esc(L) + " 판정</b>" + (x ? "통과 ◎" : o.cq ? "기준 미해당" : "자료 없음") + "</div>" +
      '<div class="s6"><b>최근 분기</b>' + esc(q.p ? q.p + " · " + (q.per || "") : "—") + "</div></div>";
  }
  function usKv(o, last) {
    var q = S.q3 && S.q3.items && S.q3.items[o.c] || {}, x = (S.scr.items || {})[o.c] || {}, p = (S.px.items || {})[o.c] || {};
    var cap = MK.m === "kr" ? kcap : ucap;
    return [["종가", cur(last)], ["시가총액", cap(o.mc)], ["PER", o.per != null ? (o.per < 0 ? "적자" : (+o.per).toFixed(1) + "배") : "—"], ["1일", pct(q.t1)],
      ["매출 YoY", q.ot ? q.r == null ? "—" : pct(q.r) : pct(q.r)], ["영업이익 YoY", q.ot ? esc(q.ot) : pct(q.o)], ["OPM", q.opm == null ? "—" : q.opm.toFixed(1) + "%"],
      ["매출(TTM)", x.rev == null ? "—" : cap(x.rev)], ["ROE", x.roe == null ? "—" : x.roe.toFixed(1) + "%"], ["YTD", pct(q.ty)], ["52주 고점 대비", pct(p.off)]];
  }
  function usScrLoad() {   // 미국 스크리닝 자료 — 받으면 S(미국 칸)에 넣고 화면을 다시 그림
    if (S.usL) return; S.usL = 1;
    app.innerHTML = '<div class="loading">불러오는 중…</div>';
    var j = function (f, d) { return getJSON("data/us/sc/" + f).catch(function () { return d; }); };
    Promise.all([S.ua || getJSON("data/us/all.json"), j("q3.json", { items: {} }), j("index.json", { items: {} }), j("qy.json", {}), j("fs.json", {}), j("scr.json", { items: {} }), j("ret.json", { items: {} }),
      getJSON("data/us/research.json").catch(function () { return { items: [] }; }), getJSON("data/us/scr.json").catch(function () { return { items: {} }; }), getJSON("data/us/xlsx/index.json").catch(function () { return {}; })]).then(function (r) {
      S.ua = r[0]; S.uidx = {}; (S.ua.stocks || []).forEach(function (s) { S.uidx[s.tk] = s; });
      var T = S.mkt === "us" ? S : (MKS.us = MKS.us || usBlank());
      var res = {}; (r[7].items || []).forEach(function (x) { if (x.ticker && x.html) res[x.ticker] = { "2": { status: "완료", html: x.html, written: x.date, verdict: x.verdict, title: x.name, kind: "2단계 실적 분석" } }; });
      var Q = r[1].items || {}, cos = {}, sec = {}, s1 = {};
      (S.ua.stocks || []).forEach(function (s) {
        var q = Q[s.tk] || {}, cik = ((r[8].items || {})[s.tk] || {}).cik;
        cos[s.tk] = { c: s.tk, n: s.name || s.tk, en: s.en, cat: s.sector, bm: s.ai, about: s.about, stage: 2, d: q.d, mc: s.mcap, per: s.per, sc: q.sc, scl: r[1].label, cq: q.cq, cik: cik, res: res[s.tk] || {}, tags: [] };
        sec[s.tk] = { s: s.sector };
        var y = (r[3][s.tk] || []).slice(-1)[0]; if (y && y.p) s1[s.tk] = { fy: "20" + y.p.slice(0, 2), p: y.p.slice(3) };
      });
      T.q3 = r[1]; T.px = r[2]; T.qy = r[3]; T.fs = r[4]; T.scr = r[5]; T.ret = r[6]; T.res = { items: res }; T.xl = r[9] || {}; T.cos = cos; T.sec = { items: sec }; T.s1rows = s1;
      T.list = Object.keys(cos).map(function (c) { return cos[c]; });
      S.usReady = true; S.usL = 0;
      if (S.mode === "usa") { app.innerHTML = ""; route(); }
    }).catch(function (e) { S.usL = 0; if (S.mode === "usa") app.innerHTML = '<div class="empty">미국 자료를 못 불러왔습니다(' + esc(e.message) + ")</div>"; });
  }
  function usLoad(mode, fn) {
    if (S.ua && S.ucal) return fn();
    app.innerHTML = '<div class="loading">불러오는 중…</div>';
    Promise.all([S.ua || getJSON("data/us/all.json"), S.ucal || getJSON("data/us/cal.json").catch(function () { return { days: {} }; })])
      .then(function (r) { S.ua = r[0]; S.ucal = r[1]; S.uidx = {}; (S.ua.stocks || []).forEach(function (s) { S.uidx[s.tk] = s; }); if (S.mode === mode) fn(); })
      .catch(function (e) { if (S.mode === mode) app.innerHTML = '<div class="empty">미국 자료를 못 불러왔습니다(' + esc(e.message) + ")</div>"; });
  }
  function utabs(on) {   // 미국 전체 종목 머리 밑 하위 탭(2026-11-06 사용자: 실적 캘린더는 여기서 눌러 들어감)
    return '<nav class="utabs" aria-label="미국 보기"><a href="#usa"' + (on === "usa" ? ' aria-current="page"' : "") + '>전체 종목</a><a href="#uscal"' + (on === "uscal" ? ' aria-current="page"' : "") + ">실적 캘린더</a></nav>";
  }
  function kcap(v) { return v == null ? "—" : v >= 10000 ? num(v / 10000, 2) + "조원" : num(v) + "억원"; }
  function ucap(v) { return v == null ? "—" : v >= 10000 ? (v / 10000).toFixed(2) + "조$" : num(v) + "억$"; }
  function uheat(v) { if (v == null) return ""; var a = Math.abs(v), k = a < 2 ? 0 : a < 8 ? 1 : a < 20 ? 2 : 3; return k ? " h" + (v > 0 ? "p" : "n") + k : ""; }
  function uspark(c, w, h) {
    c = (c || []).filter(function (x) { return x != null; }); if (c.length < 2) return "";
    w = w || 90; h = h || 24; var lo = Math.min.apply(null, c), hi = Math.max.apply(null, c), sp = hi - lo || 1;
    return '<svg class="usp" viewBox="0 0 ' + w + " " + h + '" preserveAspectRatio="none"><path class="' + (c[c.length - 1] >= c[0] ? "up" : "dn") + '" d="' + c.map(function (x, i) { return (i ? "L" : "M") + (i / (c.length - 1) * w).toFixed(1) + " " + (h - 1 - (x - lo) / sp * (h - 2)).toFixed(1); }).join(" ") + '"/></svg>';
  }
  var UTM = { pre: "장 전", after: "장 후" };
  function utm(x) { return UTM[x] || "시간 미정"; }
  var UCOL = [["name", "종목", 0], ["sector", "업종", 0], ["mcap", "시가총액", 1], ["price", "가격", 1], ["chg1d", "1일", 1], ["chg5d", "5일", 1], ["chg1m", "1개월", 1], ["r3", "3개월", 1], ["r6", "6개월", 1], ["r12", "12개월", 1], ["from_hi", "52주 고점 대비", 1], ["vr", "거래량 배수", 1], ["rs", "RS", 1], ["nx", "다음 실적", 1], ["c", "6개월 추이", 2]];
  function renderUSA() {
    if (!S.ua) return usLoad("usa", renderUSA);
    var A = S.ua, q = S.uq.trim().toLowerCase(), secs = {};
    A.stocks.forEach(function (s) { secs[s.sector || "기타"] = (secs[s.sector || "기타"] || 0) + 1; });
    var rows = A.stocks.filter(function (s) {
      if (S.usec === "★") { if (!UFAV[s.tk]) return false; } else if (S.usec === "◎") { if (!s.scr) return false; } else if (S.usec && (s.sector || "기타") !== S.usec) return false;
      return !q || [s.tk, s.name, s.en, s.sector, s.ai].join(" ").toLowerCase().indexOf(q) >= 0;
    });
    var k = S.usort, dir = S.udir, today = kstYmd();
    rows.sort(function (a, b) {
      var x = a[k], y = b[k];
      if (k === "nx") { x = x && x >= addDays(today, -1) ? x : null; y = y && y >= addDays(today, -1) ? y : null; }
      if (x == null) return y == null ? (b.mcap || 0) - (a.mcap || 0) : 1; if (y == null) return -1;
      if (typeof x === "string") return dir * x.localeCompare(y) || (b.mcap || 0) - (a.mcap || 0);
      return dir * (x - y);
    });
    var nf = Object.keys(UFAV).filter(function (t) { return S.uidx[t]; }).length;
    var nscr = A.stocks.filter(function (s) { return s.scr; }).length, scrL = (A.stocks.filter(function (s) { return s.scr; })[0] || {}).scr;
    var ix = A.idx || {};
    var head = '<header class="jhd"><div class="hd"><div class="jbrand"><div class="eyebrow">NYSE · NASDAQ · All Stocks</div><h1>미국 전체 종목</h1>' +
      '<div class="sub">' + (ix.v ? "<b>" + esc(ix.n) + "</b> " + num(ix.v, 2) + " " + pct(ix.c) + " &nbsp;|&nbsp; " : "") + '기준 <span class="mono">' + esc(A.as_of) + "</span> · " + A.stocks.length + '종목 · 업데이트 <span class="mono">' + esc(A.updated) + "</span></div></div></div></header>";
    var ctl = '<div class="ctl"><div class="fld"><label for="usec">업종</label><select id="usec"><option value="">업종 전체 (' + A.stocks.length + ")</option>" +
      '<option value="★"' + (S.usec === "★" ? " selected" : "") + ">★ 즐겨찾기 (" + nf + ")</option>" +
      (nscr ? '<option value="◎"' + (S.usec === "◎" ? " selected" : "") + ">◎ " + esc((scrL && scrL.l) || "") + " 실적 스크리닝 통과 (" + nscr + ")</option>" : "") +
      Object.keys(secs).sort(function (a, b) { return secs[b] - secs[a]; }).map(function (s) { return '<option value="' + esc(s) + '"' + (S.usec === s ? " selected" : "") + ">" + esc(s) + " (" + secs[s] + ")</option>"; }).join("") + "</select></div>" +
      '<div class="fld q"><label for="uq">검색</label><input type="search" id="uq" placeholder="이름 · 티커 검색" value="' + esc(S.uq) + '"></div>' +
      '<div class="count"><span class="today">' + todayKo() + "</span> · <b>" + rows.length + "</b>종목 · 머리글을 누르면 정렬</div></div>";
    var th = "<tr><th class=\"ns\"></th>" + UCOL.map(function (c) {
      return '<th class="' + (c[2] === 0 ? "l" : "") + (c[2] === 2 ? " ns" : "") + (k === c[0] ? " on" : "") + '"' + (c[2] === 2 ? "" : ' data-uk="' + c[0] + '"') + ">" + c[1] + (k === c[0] ? '<span class="ar">' + (dir < 0 ? "▼" : "▲") + "</span>" : "") + "</th>";
    }).join("") + "</tr>";
    var body = rows.slice(0, S.un).map(function (s) {
      var nx = s.nx && s.nx >= addDays(today, -1) ? '<b class="ann">' + md(s.nx) + "</b>" + (UTM[s.nxt] ? "<small>" + UTM[s.nxt] + "</small>" : "") : '<span class="na">—</span>';
      return '<tr data-ut="' + esc(s.tk) + '"><td class="fv"><button type="button" class="star' + (UFAV[s.tk] ? " on" : "") + '" data-ufav="' + esc(s.tk) + '" title="즐겨찾기">' + (UFAV[s.tk] ? "★" : "☆") + "</button></td>" +
        '<td class="l nmc"><span class="nm">' + esc(s.name) + (s.en && s.en !== s.name ? " <small>" + esc(s.en) + "</small>" : "") + '</span><span class="tkc">' + esc(s.tk) + "</span>" +
        (s.scr ? '<i class="jx-pvb" title="「전 종목 실적 스크리닝」 1단계 기준 통과 — ' + esc((s.scr.hit || []).map(function (h) { return JXH[h]; }).join(" · ")) + " · 매출 YoY " + pctTxt(s.scr.gs) + " · 영업이익 YoY " + pctTxt(s.scr.go) + '">' + esc(s.scr.l || "") + " 스크리닝</i>" : "") + "</td>" +
        '<td class="l sec">' + esc(s.sector || "") + "</td><td>" + ucap(s.mcap) + "</td><td>$" + num(s.price, 2) + "</td>" +
        ["chg1d", "chg5d", "chg1m", "r3", "r6", "r12"].map(function (f) { return '<td class="uh' + uheat(s[f]) + '">' + pctTxt(s[f]) + "</td>"; }).join("") +
        "<td>" + pct(s.from_hi) + '</td><td class="' + (s.vr >= 2 ? "vrh" : "") + '">' + (s.vr == null ? "—" : s.vr.toFixed(1) + "배") + "</td><td>" + (s.rs == null ? "—" : s.rs) + '</td><td class="nxc">' + nx + "</td><td>" + uspark(s.c) + "</td></tr>";
    }).join("");
    app.innerHTML = '<div class="wrap" id="view">' + head + utabs("usa") + ctl +
      '<p class="stage-note">100억 사이트 「글로벌 메가캡 · 미국」 전 종목과 「미국 실적」 기업, 그리고 「전 종목 실적 스크리닝」 기준을 미국 NYSE·나스닥 전 상장사에 돌려 통과한 회사(◎ 표시)를 합친 표입니다. 등락은 야후 종가 기준(미 동부 날짜), RS = 3·6·9·12개월 가중 수익률 백분위(1~99), 거래량 배수 = 그날 ÷ 50일 평균. 종목을 누르면 요약이 열립니다.</p>' +
      (rows.length ? '<div class="tblwrap"><table class="ua-t"><thead>' + th + "</thead><tbody>" + body + "</tbody></table></div>" : '<div class="empty">맞는 종목이 없습니다.</div>') +
      (rows.length > S.un ? '<button class="btn more ua-more" id="umore">' + (rows.length - S.un) + "종목 더 보기</button>" : "") + "</div>";
    app.querySelectorAll("[data-uk]").forEach(function (h) {
      h.onclick = function () { var nk = h.dataset.uk; if (nk === S.usort) S.udir = -S.udir; else { S.usort = nk; S.udir = nk === "name" || nk === "sector" || nk === "nx" ? 1 : -1; } renderUSA(); };
    });
    document.getElementById("usec").onchange = function () { S.usec = this.value; S.un = 150; renderUSA(); };
    var mb = document.getElementById("umore"); if (mb) mb.onclick = function () { S.un += 200; renderUSA(); };
    app.querySelectorAll("[data-ufav]").forEach(function (b) {
      b.onclick = function (ev) { ev.stopPropagation(); var t = b.dataset.ufav; if (UFAV[t]) delete UFAV[t]; else UFAV[t] = 1; try { localStorage.setItem("us-fav", JSON.stringify(UFAV)); } catch (e) {} renderUSA(); };
    });
    app.querySelectorAll("tr[data-ut]").forEach(function (tr) { tr.onclick = function () { usFin(tr.dataset.ut); }; });
    var qi = document.getElementById("uq");
    typing(qi, function () { S.uq = qi.value; S.un = 150; renderUSA(); var n = document.getElementById("uq"); n.focus(); n.setSelectionRange(n.value.length, n.value.length); });
  }
  function ucalItem(o, d, today) {
    var past = d <= today, s = S.uidx[o.t] || {};
    var chips = '<span class="uc-c tm">' + utm(o.tm) + "</span>" + (o.fq ? '<span class="uc-c">' + esc(o.fq.replace(/^(\w{3})\/(\d{4})$/, "$2.$1")) + "</span>" : "") + (o.est ? '<span class="uc-c est">예상일</span>' : "");
    var rx = "";
    if (past) {
      if (o.sp != null) rx += '<span class="uc-b ' + (o.sp >= 0 ? "up" : "dn") + '">' + (o.sp >= 0 ? "서프" : "쇼크") + " <b>" + pctTxt(o.sp) + "</b><small>(EPS 컨센 대비)</small></span>";
      rx += o.rx != null ? '<span class="uc-b ' + (o.rx > 0 ? "up" : o.rx < 0 ? "dn" : "") + '">발표 후 <b>' + pctTxt(o.rx) + "</b><small>" + md(o.rxd) + " 종가</small></span>" : '<span class="uc-b na">발표 후 <b>' + (d >= addDays(today, -1) ? "대기" : "—") + "</b></span>";
    } else if (o.eps) rx = '<span class="uc-b pre">EPS 예상 <b>' + esc(o.eps) + "</b></span>";
    return '<li><button class="ce" data-uct="' + esc(o.t) + '" data-ucd="' + d + '">' +
      '<span class="ce-n"><i class="mono uc-tk">' + esc(o.t) + "</i><b>" + esc(o.n || o.t) + "</b></span>" +
      '<span class="ce-m">' + ucap(o.mc) + (o.sec ? " · " + esc(o.sec) : "") + "</span></button>" +
      '<div class="uc-row">' + chips + "</div>" + (rx ? '<div class="uc-row">' + rx + "</div>" : "") + "</li>";
  }
  function renderUSCal() {
    if (!S.ucal) return usLoad("uscal", renderUSCal);
    var days = S.ucal.days || {}, q = S.ucq.trim().toLowerCase(), today = kstYmd();
    function hit(o) { return !q || [o.t, o.n, o.en, o.sec].join(" ").toLowerCase().indexOf(q) >= 0; }
    var weeks = {};
    Object.keys(days).forEach(function (d) { var n = days[d].filter(hit).length; if (n) { var w = monday(d); weeks[w] = (weeks[w] || 0) + n; } });
    var keys = Object.keys(weeks).sort(), cur = monday(today);
    if (!keys.length) { app.innerHTML = '<div class="wrap" id="view"><div class="empty">' + (q ? "검색과 맞는 종목이 없습니다." : "캘린더 자료가 없습니다.") + "</div></div>"; return; }
    if (!S.ucweek || !weeks[S.ucweek]) S.ucweek = weeks[cur] ? cur : keys.filter(function (k) { return k >= cur; })[0] || keys[keys.length - 1];
    var mon = S.ucweek, wi = keys.indexOf(mon);
    var chips = keys.map(function (k) { return '<button data-ucw="' + k + '" aria-pressed="' + (k === mon) + '"' + (k === cur ? ' class="now"' : "") + "><b>" + weekName(k) + "</b><span>" + dot(k) + "~" + dot(addDays(k, 4)) + " · " + weeks[k] + "</span></button>"; }).join("");
    var cols = [0, 1, 2, 3, 4].map(function (i) {
      var d = addDays(mon, i), list = (days[d] || []).filter(hit), open = S.ucopen[d] || q, shown = open ? list : list.slice(0, CAL_SHOW);
      return '<section class="cal-col' + (d === today ? " today" : d < today ? " past" : "") + '"><header><b>' + dot(d) + "(" + WD[new Date(d + "T00:00:00").getDay()] + ")</b><span>" + (d === today ? "오늘 · " : "") + list.length + "곳</span></header>" +
        (list.length ? '<ul class="cal-list ce-list uc-list">' + shown.map(function (o) { return ucalItem(o, d, today); }).join("") + "</ul>" : '<p class="cal-empty">예정 없음</p>') +
        (list.length > CAL_SHOW && !q ? '<button class="more" data-ucm="' + d + '">' + (open ? "접기" : "+" + (list.length - CAL_SHOW) + "곳 더 보기") + "</button>" : "") + "</section>";
    }).join("");
    var head = '<header class="jhd"><div class="hd"><div class="jbrand"><div class="eyebrow">NYSE · NASDAQ · Earnings Calendar</div><h1>미국 전체 종목</h1>' +
      '<div class="sub">' + (S.ucal.n_universe || "—") + '종목 · 나스닥·야후 교차 발표일 <span class="mono">' + esc(S.ucal.src || "") + '</span> · 업데이트 <span class="mono">' + esc(S.ucal.updated || "") + "</span></div></div></div></header>";
    var ctl = '<div class="ctl"><div class="fld q"><label for="ucq">검색</label><input type="search" id="ucq" placeholder="티커 · 종목명 · 업종" value="' + esc(S.ucq) + '"></div>' +
      '<div class="count"><span class="today">' + todayKo() + "</span> · 이 주 <b>" + (weeks[mon] || 0) + "</b>곳</div></div>";
    app.innerHTML = '<div class="wrap" id="view">' + head + utabs("uscal") + ctl +
      '<p class="stage-note">날짜는 미 동부 기준, 하루 칸은 <b>시가총액 큰 순</b>. 장 전 = 한국 밤~새벽, 장 후 = 한국 새벽~아침. <b>발표 후</b> = 장 전 발표는 그날, 장 후·시간 미정은 다음 거래일 종가 등락. <b>예상일</b> = 회사 확정 전 야후 추정. 종목을 누르면 요약이 열립니다.</p>' +
      '<div class="cal"><div class="weeks" id="ucweeks">' + chips + "</div>" +
      '<div class="wnav"><button data-ucs="-1"' + (wi <= 0 ? " disabled" : "") + ">‹ 이전 주</button><b>" + weekName(mon) + "</b><span>" + dot(mon) + " ~ " + dot(addDays(mon, 4)) + "</span>" +
      '<button data-ucs="0"' + (mon === cur ? " disabled" : "") + '>이번 주</button><button data-ucs="1"' + (wi >= keys.length - 1 ? " disabled" : "") + ">다음 주 ›</button></div>" +
      '<div class="cal-grid">' + cols + "</div></div></div>";
    app.querySelectorAll("[data-ucw]").forEach(function (b) { b.onclick = function () { S.ucweek = b.dataset.ucw; renderUSCal(); }; });
    app.querySelectorAll("[data-ucs]").forEach(function (b) { b.onclick = function () { var st = +b.dataset.ucs; S.ucweek = st ? keys[wi + st] : (weeks[cur] ? cur : S.ucweek); renderUSCal(); }; });
    var wk = document.getElementById("ucweeks"), on = wk && wk.querySelector('[aria-pressed="true"]'); if (on) wk.scrollLeft = on.offsetLeft - wk.clientWidth / 2 + on.clientWidth / 2;
    app.querySelectorAll("[data-ucm]").forEach(function (b) { b.onclick = function () { S.ucopen[b.dataset.ucm] = !S.ucopen[b.dataset.ucm]; renderUSCal(); }; });
    app.querySelectorAll("[data-uct]").forEach(function (el) { el.onclick = function () { usFin(el.dataset.uct, el.dataset.ucd); }; });
    var cq = document.getElementById("ucq");
    typing(cq, function () { S.ucq = cq.value; renderUSCal(); var n = document.getElementById("ucq"); n.focus(); n.setSelectionRange(n.value.length, n.value.length); });
  }
  /* 미국 종목 요약 — 오른쪽 패널(실적 자료는 나중에 붙임) */
  function usFin(t, d) {
    var s = S.uidx[t] || { tk: t }, o = d ? ((S.ucal.days || {})[d] || []).filter(function (x) { return x.t === t; })[0] : null, today = kstYmd();
    var ev = [];
    Object.keys(S.ucal.days || {}).forEach(function (k) { (S.ucal.days[k] || []).forEach(function (x) { if (x.t === t) ev.push([k, x]); }); });
    ev.sort(function (a, b) { return a[0] < b[0] ? -1 : 1; });
    var kv = [["시가총액", ucap(s.mcap || (o && o.mc))], ["가격", s.price != null ? "$" + num(s.price, 2) : "—"], ["1일", pct(s.chg1d)], ["5일", pct(s.chg5d)], ["1개월", pct(s.chg1m)],
      ["3개월", pct(s.r3)], ["6개월", pct(s.r6)], ["12개월", pct(s.r12)], ["52주 고점 대비", pct(s.from_hi)], ["거래량 배수", s.vr == null ? "—" : s.vr.toFixed(1) + "배"], ["RS", s.rs == null ? "—" : s.rs],
      ["PER", s.per == null ? "—" : s.per < 0 ? "적자" : (+s.per).toFixed(1) + "배"]];
    var evh = ev.length ? '<div class="dsec">실적 발표<span class="hint">미 동부 날짜</span></div><div class="uc-ev">' + ev.map(function (e) {
      var x = e[1], p = e[0] <= today;
      return '<div class="' + (e[0] === d ? "on" : "") + '"><b>' + dlab(e[0]) + "</b><span>" + utm(x.tm) + (x.fq ? " · " + esc(x.fq) : "") + (x.est ? " · 예상일" : "") + "</span>" +
        "<span>" + (p ? (x.sp != null ? "EPS 서프 " + pct(x.sp) + " · " : "") + "발표 후 " + (x.rx != null ? pct(x.rx) : "—") : x.eps ? "EPS 예상 " + esc(x.eps) : "") + "</span></div>";
    }).join("") + "</div>" : "";
    pin.innerHTML = '<div class="ptop"><div><div class="dtk">' + esc(t) + "</div>" +
      '<h2 class="dnm" id="d-title">' + esc(s.name || (o && o.n) || t) + (s.en && s.en !== s.name ? "<small>" + esc(s.en) + "</small>" : "") + "</h2>" +
      '<div class="chips">' + (s.sector ? '<span class="chip k">' + esc(s.sector) + "</span>" : "") + (s.ai ? '<span class="chip">' + esc(s.ai) + "</span>" : "") +
      '<a class="chip" href="https://finance.yahoo.com/quote/' + encodeURIComponent(t.replace(".", "-")) + '" target="_blank" rel="noopener noreferrer">야후 ↗</a>' +
      '<a class="chip" href="https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&amp;type=8-K&amp;CIK=' + encodeURIComponent(t) + '" target="_blank" rel="noopener noreferrer">SEC 8-K ↗</a></div>' +
      (s.about ? '<p class="note">' + esc(s.about) + "</p>" : "") +
      '</div><button class="x" id="px" aria-label="닫기">✕</button></div>' +
      (s.c ? '<div class="dsec">6개월 주가<span class="hint">' + esc(S.ua.as_of) + " 종가</span></div>" + '<div class="uc-big">' + uspark(s.c, 600, 120) + "</div>" : "") +
      '<div class="dsec">요약<span class="hint">야후 일봉 · 억달러</span></div><div class="kmini">' + kv.map(function (k) { return "<div><span>" + k[0] + "</span><b>" + k[1] + "</b></div>"; }).join("") + "</div>" + evh +
      '<p class="note">실적 숫자(매출·EPS·가이던스)는 다음에 붙입니다.</p>';
    panel.classList.add("on"); scrim.classList.add("on"); document.body.style.overflow = "hidden"; panel.focus();
    document.getElementById("px").onclick = closePanel;
  }
  /* 일본 스크리닝 쪽 화면 = 선행지표 모양(어두운 바탕 기본, 2026-11-17 사용자). 다른 탭은 원래대로 */
  var LK = { jps: 1, jpa: 1, jpc: 1, jpcal: 1, jpx: 1, jpsm: 1, usa: 1, uscal: 1, trd: 1, kra: 1, idx: 1 }, THEME0 = document.documentElement.getAttribute("data-theme");
  if (document.documentElement.classList.contains("lk")) THEME0 = null;
  function lkTheme() { var t = "dark"; try { t = localStorage.getItem("ld-theme") || "dark"; } catch (e) {} return t === "light" ? "light" : "dark"; }
  function lkApply(m) {
    var de = document.documentElement, on = !!LK[m];
    de.classList.toggle("lk", on);
    if (on) de.setAttribute("data-theme", lkTheme()); else if (THEME0 == null) de.removeAttribute("data-theme"); else de.setAttribute("data-theme", THEME0);
  }
  var tbtn = document.getElementById("themeBtn");
  if (tbtn) tbtn.onclick = function () { var t = lkTheme() === "dark" ? "light" : "dark"; try { localStorage.setItem("ld-theme", t); } catch (e) {} document.documentElement.setAttribute("data-theme", t); };
  function route() {
    var h = (location.hash || "#jp").slice(1).split("/"), m = h[0] || "jp";
    lkApply(m);
    document.querySelectorAll(".market a").forEach(function (a) { a.classList.toggle("on", a.dataset.m === (m === "uscal" ? "usa" : m)); });
    if (m === "us" || m === "kr" || m === "room") S.mode = m;   // 늦게 온 전 종목·소비재·캘린더 자료가 이 화면을 덮어쓰지 않게
    if (m === "us") { closePanel(); renderUS(); return; }
    if (m === "usa") {   // 미국 전체 종목 = 일본 스크리닝과 같은 틀(2026-12-09)
      useMkt("us"); var swu = S.mode !== "usa"; S.mode = "usa";
      if (!S.usReady) { closePanel(); usScrLoad(); return; }
      if (h[1] === "c" && h[2]) { if (swu || !app.querySelector("#view")) render(); openCo(decodeURIComponent(h[2])); return; }
      closePanel(); if (swu || !app.querySelector("#view")) render(); return;
    }
    if (m === "krs") {   // 한국 스크리닝 = 같은 틀(2026-12-13)
      useMkt("kr"); var swk = S.mode !== "krs"; S.mode = "krs";
      if (!S.krReady) { closePanel(); krScrLoad(); return; }
      if (h[1] === "c" && h[2]) { if (swk || !app.querySelector("#view")) render(); openCo(decodeURIComponent(h[2])); return; }
      closePanel(); if (swk || !app.querySelector("#view")) render(); return;
    }
    useMkt("jp");
    // 트레이딩(2026-12-11 사용자) — 한국 테마·밸류체인·수급·뉴스. docs/trd.js, 데이터 data/kr/trade/(tools/build_trade.py)
    if (m === "trd") { closePanel(); S.mode = "trd"; if (window.TRD) window.TRD.route(h, app); return; }
    // 한국 전 종목(2026-12-12 사용자) — docs/kra.js, 데이터 data/kr/all/(tools/build_kr_all.py)
    if (m !== "trd") { try { if (history.scrollRestoration === "manual") history.scrollRestoration = "auto"; } catch (e) {} }   // 트레이딩만 위치를 직접 복원(ta.js), 나머지는 브라우저에 맡김
    if (m === "idx") { location.replace("#trd/idx" + (h[1] ? "/" + h[1] : "")); return; }   // 예전 주소 → 트레이딩 안의 지수 탭
    if (m === "kra") { closePanel(); S.mode = "kra"; if (window.KRA) window.KRA.route(h, app); return; }
    if (m === "uscal") { closePanel(); S.mode = m; renderUSCal(); return; }
    // 2026-12-11 사용자: 한국·리서치룸·트래킹·일본 주요 전 종목·전 종목 실적 스크리닝 탭을 지움 — 옛 주소는 새 자리로
    if (m === "kr" || m === "room" || m === "jpa" || m === "track") { location.replace("#jp"); return; }
    if (m === "jpx") { location.replace("#jps/3Q26"); return; }
    if (!S.ready) return;
    if (m === "room") { closePanel(); S.roomTab = ["watch", "res", "pre", "mo"].indexOf(h[1]) >= 0 ? h[1] : "watch"; renderRoom(); return; }
    if (m === "jpc") { closePanel(); S.mode = "jpc"; renderCon(); return; }
    if (m === "jpsm") {
      var swm = S.mode !== "jpsm"; S.mode = "jpsm";
      if (swm || !app.querySelector("#view")) renderSmall();
      if (h[1] === "c" && h[2]) { openSmall(decodeURIComponent(h[2])); return; }
      closePanel(); return;
    }
    if (m === "jpcal") { closePanel(); S.mode = "jpcal"; renderCal(); return; }
    if (m === "jpm") { closePanel(); S.mode = "jpm"; renderMo(); return; }
    // 분기 고르기(2026-12-11 사용자: 들어가면 바로 리포트가 아니라 3Q26·4Q26 을 고르게)
    if ((m === "jp" || m === "jps") && !h[1]) { closePanel(); S.mode = m + "q"; app.innerHTML = qPick(m); return; }
    var md0 = m === "jps" ? "jps" : "jp", sw = S.mode !== md0;
    if (m === "jps" && /^[1-4]Q\d\d$/.test(h[1] || "")) {   // 분기 판(3Q26 · 4Q26, 2026-12-16)
      var jq = h[1] === "4Q26" ? "4Q26" : "3Q26";
      if (jq !== S.jq) { S.jq = jq; sw = true; if (S.board !== "q3" && jq === "4Q26") S.board = "q3"; }
      if (jq === "4Q26" && !S.q4) loadQ4(function () { if (S.mode === "jps" && S.jq === "4Q26") render(); });
    }
    S.mode = md0;
    if (h[1] === "c") {
      if (sw || !app.querySelector("#view")) { if (md0 === "jp") S.stage = 2; render(); }
      openCo(h[2]); return;
    }
    closePanel();
    if (md0 === "jps") { if (sw || !app.querySelector("#view")) render(); return; }
    var jrc = false; if (m === "jp" && /^[1-4]Q\d\d$/.test(h[2] || "") && S.jrq !== h[2]) { S.jrq = h[2]; jrc = true; }
    var st = h[1] === "m" ? "m" : h[1] === "o" ? "o" : h[1] === "n" ? "n" : Math.min(4, Math.max(2, +h[1] || 2));   // 1단계 퀵은 일단 뺌(2026-10-27 사용자) — #jp/1 은 2단계로
    if (sw || jrc || st !== S.stage || !app.querySelector("#view")) { S.stage = st; if (st > 1 && S.sort === "up") S.sort = "mc"; render(); }
  }

  window.addEventListener("hashchange", route);
  route();
  Promise.all([
    getJSON("data/jp/stage1.json"),
    getJSON("data/jp/pipeline.json").catch(function () { return { companies: {} }; }),
    getJSON("data/jp/research/index.json").catch(function () { return { items: {} }; }),
    getJSON("data/jp/qyoy.json").catch(function () { return {}; }),
    getJSON("data/jp/fs.json").catch(function () { return {}; }),
    getJSON("data/jp/bm.json").catch(function () { return {}; }),
    getJSON("data/jp/monthly/index.json").catch(function () { return {}; }),
    getJSON("data/jp/xlsx/index.json").catch(function () { return {}; }),
    getJSON("data/room.json").catch(function () { return { watch: [], docs: [] }; }),
    getJSON("data/jp/ret.json").catch(function () { return { items: {} }; }),
    getJSON("data/jp/ircall.json").catch(function () { return { items: {} }; }),
    getJSON("data/jp/scr.json").catch(function () { return { items: {} }; }),
    getJSON("data/jp/px/index.json").catch(function () { return { items: {} }; }),
    getJSON("data/jp/pdf.json").catch(function () { return { items: {} }; }),
    getJSON("data/jp/study.json").catch(function () { return { items: [] }; }),
    getJSON("data/jp/sectors.json").catch(function () { return null; })
  ]).then(function (r) {
    useMkt("jp");
    S.study = r[14]; if (r[15] && !S.sec) S.sec = r[15];
    S.scr = r[11]; S.px = r[12]; S.pdf = r[13]; S.s1rows = {}; (r[0].rows || []).forEach(function (x) { S.s1rows[x.c] = x; });
    S.upd1 = r[0].updated || ""; S.upd2 = r[1].updated || "—"; S.qy = r[3]; S.fs = r[4]; S.bm = r[5]; S.mo = r[6]; S.res = r[2]; S.xl = r[7]; S.room = r[8]; S.ret = r[9]; S.irc = r[10]; S.upc = {}; (r[0].upcoming || []).forEach(function (u) { if (!u.est && !S.upc[u.c]) S.upc[u.c] = u.d; });
    S.cos = build(r[0], r[1], r[2]); q4Cos();
    S.list = Object.keys(S.cos).filter(function (c) { return !S.cos[c].q4; }).map(function (c) { return S.cos[c]; });
    S.ready = true; S.stage = 0; S.s1 = r[0]; S.pipe = r[1];
    route();
    /* 열어 둔 화면도 새 리포트·단계가 보이게 — 2분마다, 탭으로 돌아올 때 다시 받음(2026-10-26 사용자: 텔레 안 브라우저에서 '진행 중'이 남음) */
    function refresh() {
      if (document.hidden) return;
      Promise.all([getJSON("data/jp/pipeline.json"), getJSON("data/jp/research/index.json"), getJSON("data/jp/ircall.json").catch(function () { return S.irc; })]).then(function (x) {
        if (x[0].updated === S.pipe.updated && x[1].updated === S.res.updated && (x[2] || {}).updated === (S.irc || {}).updated) return;
        var mk0 = S.mkt; useMkt("jp");
        S.pipe = x[0]; S.res = x[1]; S.irc = x[2]; S.upd2 = x[0].updated || "—";
        S.cos = build(S.s1, S.pipe, S.res); q4Cos();
        S.list = Object.keys(S.cos).filter(function (c) { return !S.cos[c].q4; }).map(function (c) { return S.cos[c]; });
        useMkt(mk0);
        if (!panel.classList.contains("on")) { var y = window.scrollY; route(); window.scrollTo(0, y); }
      }).catch(function () {});
    }
    setInterval(refresh, 120000);
    document.addEventListener("visibilitychange", refresh);
  }).catch(function (e) { app.innerHTML = '<div class="empty">데이터를 못 불러왔습니다. (' + esc(e.message) + ")</div>"; });
})();
