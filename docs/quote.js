/* quote.js — 일본·미국 기업 현재가 연결(2026-12-23 사용자: 「일본기업도 api 연결해줘」 「미국기업도」).
   자료: TradingView 스캐너(scanner.tradingview.com/japan|america/scan) — 일본 20분·미국 15분 지연. 키 없이 브라우저에서 바로 받는다.
   - 화면을 열 때 한 번, 그 나라 장이 열려 있으면 1분마다. 장이 끝난 뒤에는 그날 종가가 한 번에 들어온다.
   - 현재가와 하루 등락만 받아 쓰고, 시총·PER·YTD·1년 등은 사이트 값에 「현재가 ÷ 사이트 주가」를 곱해 맞춘다(시총·PER 계산 기준은 그대로).
   - 3일·1주 수익률은 새 거래일이 되면 세는 기준일이 밀려서 건드리지 않는다(전 거래일 종가까지의 값).
   - 휴장일은 받은 봉 날짜로 저절로 가려진다. 못 받으면 사이트 자료 그대로.
   쓰는 곳: app.js(일본 스크리닝·스몰캡·소비재, 미국 전체 종목, 기업 창), cofin.js(주가 차트 마지막 봉), pxchart.js(큰 차트) */
(function () {
  "use strict";
  var MK = {
    jp: { u: "japan", ex: ["TSE", "NAG", "SAPSE", "FSE"], dl: "20분 지연", n: "일본" },
    us: { u: "america", ex: ["NASDAQ", "NYSE", "AMEX", "CBOE", "OTC"], dl: "15분 지연", n: "미국" }
  };
  var COL = ["name", "close", "change", "open", "high", "low", "volume", "time", "exchange"];
  var ST = { jp: { q: {}, at: 0, ask: {} }, us: { q: {}, at: 0, ask: {} } };
  function pad(n) { return (n < 10 ? "0" : "") + n; }
  function hm(t) { var d = new Date(t + 9 * 3600e3); return pad(d.getUTCHours()) + ":" + pad(d.getUTCMinutes()); }
  function usDst(d) {   // 미국 서머타임: 3월 둘째 일요일 ~ 11월 첫째 일요일
    var y = d.getUTCFullYear(), a = new Date(Date.UTC(y, 2, 1)), b = new Date(Date.UTC(y, 10, 1));
    return d >= Date.UTC(y, 2, 8 + (7 - a.getUTCDay()) % 7, 7) && d < Date.UTC(y, 10, 1 + (7 - b.getUTCDay()) % 7, 6);
  }
  function open(m) {   // 지연 시세가 바뀌는 시간(장 시간 + 지연분)
    var now = new Date(), t = new Date(now.getTime() + (m === "jp" ? 9 : usDst(now) ? -4 : -5) * 3600e3), k = t.getUTCHours() * 60 + t.getUTCMinutes(), w = t.getUTCDay();
    return w >= 1 && w <= 5 && (m === "jp" ? k >= 540 && k < 955 : k >= 570 && k < 980);
  }
  var ALT = { ASM: "ASMIY" };   // 미국 거래소의 같은 티커가 다른 회사(아비노 실버)인 곳 — ASM인터내셔널은 장외 예탁증권으로(tools/us_alias.py 와 같은 표)
  function key(c) { return ALT[c] || String(c).replace("-", "."); }
  /* codes 의 시세 → 받은 뒤 true. 장중 55초, 장 밖 10분 안에는 다시 받지 않는다 */
  function load(m, codes) {
    var M = MK[m], s = ST[m]; if (!M) return Promise.resolve(false);
    var fresh = Date.now() - s.at < (open(m) ? 55e3 : 600e3), need = (codes || []).map(key).filter(function (c) { return !fresh || !s.ask[c]; });
    if (!need.length) return Promise.resolve(s.at > 0);
    if (!fresh) Object.keys(s.ask).forEach(function (c) { if (need.indexOf(c) < 0) need.push(c); });
    if (s.busy) return s.busy.then(function () { return load(m, codes); });
    s.busy = fetch("https://scanner.tradingview.com/" + M.u + "/scan", { method: "POST", headers: { "Content-Type": "text/plain" },
      body: JSON.stringify({ filter: [{ left: "name", operation: "in_range", right: need }, { left: "exchange", operation: "in_range", right: M.ex }], columns: COL, range: [0, 5000] }) })
      .then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
      .then(function (j) {
        (j.data || []).forEach(function (x) {
          var d = x.d || [], o = s.q[d[0]]; if (!(d[1] > 0) || !d[7]) return;
          if (d[8] === "OTC" && d[0] !== "ASMIY") return;
          if (o && o.ex === M.ex[0] && d[8] !== M.ex[0]) return;   // 같은 코드가 두 거래소에 있으면 도쿄 것
          s.q[d[0]] = { p: d[1], ch: d[2], o: d[3], h: d[4], l: d[5], v: d[6], d: new Date(d[7] * 1000).toISOString().slice(0, 10), ex: d[8] };
        });
        need.forEach(function (c) { s.ask[c] = 1; }); if (!fresh) s.at = Date.now(); s.bad = 0; return true;
      }).catch(function () { s.bad = 1; if (!fresh) s.at = Date.now() - (open(m) ? 25e3 : 570e3); return s.at > 0 && Object.keys(s.q).length > 0; })
      .then(function (ok) { s.busy = null; return ok; });
    return s.busy;
  }
  function q(m, c) { return ST[m] ? ST[m].q[key(c)] || null : null; }
  /* 자료 하나(o)를 현재가에 맞춘다. px/pd = 사이트 주가와 그 날짜 칸, mul = 주가에 비례하는 칸, ret = 기준일이 고정된 수익률(%) 칸, day = 하루 등락 칸.
     처음 값은 o._b 에 남겨 몇 번을 불러도 결과가 같다. 바뀌었으면 true */
  function adj(m, c, o, f) {
    var x = q(m, c); if (!o || !x) return false;
    var b = o._b || (o._b = Object.assign({}, o)), p0 = b[f.px], d0 = f.date || b[f.pd];
    if (!(p0 > 0) || (d0 && x.d < String(d0).slice(0, 10))) return false;
    var k = x.p / p0; if (k > 1.9 || k < 0.55 || o._p === x.p) return false;   // 분할·병합으로 자릿수가 바뀐 것은 손대지 않음
    o._p = x.p; o[f.px] = x.p;
    (f.mul || []).forEach(function (n) { if (b[n] != null) o[n] = b[n] * k; });
    (f.ret || []).forEach(function (n) { if (b[n] != null) o[n] = Math.round(((1 + b[n] / 100) * k - 1) * 1000) / 10; });
    if (f.day && b[f.day] != null && x.ch != null) o[f.day] = Math.round(x.ch * 100) / 100;
    if (f.off && b[f.off] != null) o[f.off] = Math.min(0, Math.round(((1 + b[f.off] / 100) * k - 1) * 1000) / 10);
    return true;
  }
  /* 일봉 배열([날짜, 시, 고, 저, 종, 거래량])에 오늘 봉을 얹는다 */
  function bar(m, c, rows) {
    var x = q(m, c), n = rows && rows.length, L = n && rows[n - 1]; if (!x || !n || x.d < L[0] || x.p / L[4] > 1.9 || x.p / L[4] < 0.55) return rows;
    var r = [x.d, x.o || x.p, Math.max(x.h || x.p, x.p), Math.min(x.l || x.p, x.p), x.p, x.v == null ? L[5] : x.v];
    return (x.d === L[0] ? rows.slice(0, -1) : rows.slice()).concat([r]);
  }
  function badge(m) {
    var M = MK[m], s = ST[m]; if (!s || !s.at || !Object.keys(s.q).length) return "";
    if (open(m)) return '<span class="lv-b on"><i></i>' + M.n + " " + M.dl + " 시세 · " + hm(s.at) + " 받음 · 1분마다 <small>3일·1주는 전날 종가 기준</small></span>";
    var d = Object.keys(s.q).reduce(function (a, c) { return s.q[c].d > a ? s.q[c].d : a; }, "");
    return '<span class="lv-b"><i></i>' + M.n + " " + +d.slice(5, 7) + "/" + +d.slice(8) + " 종가 <small>장중에는 " + M.dl + " 시세로 1분마다</small></span>";
  }
  function tag(m) { return open(m) ? MK[m].dl + " " + hm(ST[m].at) : ""; }
  window.QUOTE = { load: load, q: q, adj: adj, bar: bar, badge: badge, tag: tag, open: open };
})();
