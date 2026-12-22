/* live.js — 트레이딩 탭 장중 시세(2026-12-22 사용자: 20분 지연이라도 붙여, 위에 「20분 지연」 표시).
   자료: TradingView 스캐너(scanner.tradingview.com/korea/scan) — 한국 주식은 20분 지연, 코스피·코스닥 지수는 실시간.
   - 평일 09:00~15:52(KST)에만 받는다(1분마다, 화면이 보일 때만). 그 밖에는 사이트 자료(KRX 종가) 그대로.
   - 등락률은 사이트 자료의 KRX 종가로 다시 계산한다. TradingView 기준가는 넥스트레이드 시간외까지 넣어 HTS 와 다르다.
   - 휴장일 = 관심종목 자료의 마지막 봉이 오늘 전인데 코스피가 그 봉 종가와 같음 → 덮어쓰지 않음.
   쓰는 곳: trd.js(테마·시장, 테마 화면), wl.js(관심종목), early.js(초기 상승). */
(function () {
  "use strict";
  var URL = "https://scanner.tradingview.com/korea/scan", IDX = ["KOSPI", "KOSDAQ"];
  var Q = {}, day = 0, at = 0, hol = false, G = null, gP = null, fn = null, timer = null, busy = null;
  function pad(n) { return (n < 10 ? "0" : "") + n; }
  function kst(t) { var d = new Date((t || Date.now()) + 9 * 3600e3); return { ymd: d.getUTCFullYear() * 1e4 + (d.getUTCMonth() + 1) * 100 + d.getUTCDate(), m: d.getUTCHours() * 60 + d.getUTCMinutes(), wd: d.getUTCDay(), hm: pad(d.getUTCHours()) + ":" + pad(d.getUTCMinutes()) }; }
  function open() { var k = kst(); return k.wd >= 1 && k.wd <= 5 && k.m >= 540 && k.m < 952; }
  function guard() {   // 휴장 판단용: 관심종목 자료의 마지막 봉 날짜·코스피 값(한 번만)
    if (!gP) gP = fetch("data/kr/watch/index.json?t=" + Date.now(), { cache: "no-cache" }).then(function (r) { return r.ok ? r.json() : null; })
      .then(function (d) { G = d ? { bar: +d.bar, kospi: d.market && d.market.KOSPI && d.market.KOSPI.c } : null; }).catch(function () { G = null; });
    return gP;
  }
  function pull(codes) {
    var tk = IDX.map(function (x) { return "KRX:" + x; }), seen = {};
    codes.forEach(function (c) { c = String(c); if (/^[0-9A-Z]{6}$/.test(c) && !seen[c]) { seen[c] = 1; tk.push("KRX:" + c); } });
    return fetch(URL, { method: "POST", headers: { "Content-Type": "text/plain" }, body: JSON.stringify({ symbols: { tickers: tk }, columns: ["close", "change", "high", "low", "Value.Traded"] }) })
      .then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
      .then(function (j) {
        var k = kst(); if (day !== k.ymd) { Q = {}; day = k.ymd; }
        (j.data || []).forEach(function (x) { var d = x.d || []; if (d[0] == null) return; Q[x.s.replace("KRX:", "")] = { p: d[0], ch: d[1], h: d[2], l: d[3], amt: d[4] != null ? d[4] / 1e8 : null }; });
        at = Date.now();
        var kp = Q.KOSPI; hol = !!(G && G.bar && G.bar < k.ymd && kp && G.kospi && Math.abs(kp.p - G.kospi) < 0.005);
        return !hol;
      });
  }
  /* codes 의 시세를 받는다(장 시간 밖이면 받지 않고 false). 같은 종목은 55초 안에 다시 받지 않음 */
  function load(codes) {
    if (!open()) return Promise.resolve(false);
    var need = (codes || []).filter(function (c) { return !Q[c]; });
    if (busy) return busy;
    if (!need.length && Date.now() - at < 55e3) return Promise.resolve(!hol);
    busy = guard().then(function () { return pull(Date.now() - at < 55e3 ? need : codes); }).catch(function () { return false; }).then(function (ok) { busy = null; return ok; });
    return busy;
  }
  /* 사이트 자료 기준(base = {c: 그 봉 종가, pct: 그 봉 등락률, d: 그 봉 날짜 YYYYMMDD})으로 지금 값.
     nd = 지금 값이 새 날(오늘) 봉인지. 받은 값이 없거나 휴장이면 null */
  function q(code, b) {
    var x = Q[code], k = kst(); if (!x || hol || day !== k.ymd || !b || !b.c) return null;
    var nd = +b.d < k.ymd, ref = nd ? b.c : (b.pct != null ? b.c / (1 + b.pct / 100) : null);
    if (!ref) return null;
    return { c: x.p, chg: x.p - ref, pct: (x.p / ref - 1) * 100, h: x.h, l: x.l, amt: x.amt, nd: nd };
  }
  function idx(name) { var x = Q[name], k = kst(); return x && !hol && day === k.ymd ? { c: x.p, pct: x.ch } : null; }
  function on() { return !hol && day === kst().ymd && at > 0; }
  /* 화면 맨 위 표시 */
  function badge() {
    if (hol) return '<span class="lv-b"><i></i>오늘 휴장 · 마지막 거래일 KRX 종가</span>';
    if (on() && open()) return '<span class="lv-b on"><i></i>20분 지연 시세 · ' + kst(at).hm + " 받음 · 1분마다 <small>코스피·코스닥은 실시간</small></span>";
    if (on()) return '<span class="lv-b"><i></i>20분 지연 시세 · ' + kst(at).hm + " 받음(장 마감 무렵)</span>";
    return '<span class="lv-b"><i></i>장 시간 밖 · KRX 종가 <small>평일 9:00~15:50엔 20분 지연 시세</small></span>';
  }
  /* 지금 화면의 갱신 함수 하나만 1분마다(장 시간·화면이 보일 때). 화면이 바뀌면 끊김 */
  function every(f) { fn = f; if (!timer) timer = setInterval(function () { if (fn && open() && !document.hidden) fn(); }, 60e3); }
  window.addEventListener("hashchange", function () { fn = null; });
  document.addEventListener("visibilitychange", function () { if (!document.hidden && fn && open() && Date.now() - at > 55e3) fn(); });
  window.KRLIVE = { load: load, q: q, idx: idx, on: on, open: open, badge: badge, every: every };
})();
