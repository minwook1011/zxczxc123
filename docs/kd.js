/* 기업 데이터 차트(2026-11-13 사용자) — 상세 패널 아래에 실적 자료의 핵심 숫자를 차트로.
 * 데이터: data/jp/kd/<코드>.json (실적 발표 때마다 Claude 가 결산단신·설명회 자료에서 갱신)
 *   tables: { q: 분기 행, a: 연간 행, ... }  각 행의 x = 가로축 이름
 *   charts: [{ sec, t(제목), def(정의), d(표 이름), x(가로축 열, 기본 x), bars:[{k,l,u,c,f(옅게 40%)}], lines:[{k,l,u,c,yoy,r}], stack, min, max, muted, noplan, src }]
 * 차트 원칙: 절댓값 = 막대, 비율·성장률·비교 = 꺾은선.
 *   막대 색 순서 민트 → 보라 → 하늘 → 살구 → 분홍 → 버터 → 회청(계열은 최신 값이 큰 것부터 c=0,1,…)
 *   꺾은선 색 순서 노랑 → 초록 → 파랑 → 빨강 → 보라 → 청록 → 회색. YoY 는 노란 꺾은선 + 오른쪽 축 + 점마다 값. */
(function () {
  var CACHE = {};
  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (m) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[m]; }); }
  function n(v) { return v == null || v === "" || isNaN(+v) ? null : +v; }
  function fmt(v, u) {
    if (v == null) return "—";
    var a = Math.abs(v), d = u === "%" || u === "개월" || (a < 100 && v % 1) ? (a < 10 && u !== "%" ? 2 : 1) : 0;
    if (u === "억엔" && a < 100) d = 2;
    return v.toLocaleString("ko-KR", { minimumFractionDigits: d, maximumFractionDigits: d });
  }
  function big4(v, u) {   // 1만이 넘는 값 — 억엔·억원·억달러는 「1.06조」, 그 밖은 「9.7만」(표와 섞여 헷갈리던 k 표기를 없앰)
    var a = Math.abs(v), m = /^억/.test(u || "") ? "조" : /^만/.test(u || "") ? "억" : "만", w = a / 10000;
    if (/^백만|^천/.test(u || "")) return Math.round(v).toLocaleString("ko-KR").replace("-", "−");
    if (w >= 10000 && m === "만") { w /= 10000; m = "억"; }
    return (v < 0 ? "−" : "") + (w >= 100 ? Math.round(w).toLocaleString("ko-KR") : w >= 10 ? w.toFixed(1) : m === "조" ? w.toFixed(2) : w.toFixed(1)).replace(/(\.\d*?)0+$/, "$1").replace(/\.$/, "") + m;
  }
  function blab(v, u) {   // 막대 데이터 라벨 — 짧게(100 미만 소수 1자리)
    var a = Math.abs(v);
    if (a >= 10000) return big4(v, u);
    if (a >= 100 || v % 1 === 0) return Math.round(v).toLocaleString("ko-KR").replace("-", "−");
    return v.toFixed(1).replace("-", "−");
  }
  function yoyTxt(v) { return (v > 0 ? "+" : v < 0 ? "−" : "") + Math.round(Math.abs(v)).toLocaleString("ko-KR") + "%"; }
  function nice(max) {
    if (max <= 0) return 1;
    var p = Math.pow(10, Math.floor(Math.log10(max))), m = max / p;
    return (m <= 1 ? 1 : m <= 2 ? 2 : m <= 2.5 ? 2.5 : m <= 5 ? 5 : 10) * p;
  }
  function axisTxt(v, u) { var a = Math.abs(v); return a >= 10000 ? big4(v, u) : (a >= 1000 || (a >= 10 && Math.abs(v - Math.round(v)) < 1e-6) ? Math.round(v).toLocaleString("ko-KR") : fmt(v, a < 10 ? u : "").replace(/(\.\d*?)0+$/, "$1").replace(/\.$/, "")).replace("-", "−") + (u === "%" ? "%" : ""); }

  function mtable(ch, rows, big) {   // 표 차트(table:1, 2026-11-16 사용자 — 월차 24개월 표) — 행 = 달(최신 위), 열 = cols[{k,l,u}]
    var cols = ch.cols || [];
    rows = rows.filter(function (r) { return cols.some(function (c) { return n(r[c.k]) != null; }); }).slice(-(ch.last || 24));
    if (!rows.length) return "";
    function cell(c, v) {
      var cl = c.yoy100 && v != null ? (v > 100 ? " up" : v < 100 ? " dn" : "") : c.yoy && v != null ? (v > 0 ? " up" : v < 0 ? " dn" : "") : "";
      return '<td class="n' + cl + '">' + (v == null ? "—" : esc(c.yoy100 || c.u === "%" ? v.toFixed(1) : fmt(v, c.u))) + "</td>";
    }
    if (/^\d{2}\.\d{2}$/.test(rows[0].x)) {   // 월차: 달을 가로(열, 최신 오른쪽), 항목을 세로(행)로 (2026-11-16 사용자)
      var hc = cols.filter(function (c) { return rows.some(function (r) { return n(r[c.k]) != null; }); });
      return '<figure class="kd-fig kd-tbl kd-tblh"><figcaption>' + (big ? "" : "<b>" + esc(ch.t) + "</b>") + "<span>" + esc(ch.cap || "최신 달 오른쪽 · " + rows.length + "개월 · " + hc.length + "개 항목") + "</span></figcaption>" +
        (ch.def ? '<p class="kd-def">' + esc(ch.def) + "</p>" : "") +
        '<div class="kd-tw"><table><thead><tr><th>항목</th>' + rows.map(function (r) { return "<th>" + esc(r.x) + "</th>"; }).join("") + "</tr></thead><tbody>" +
        hc.map(function (c) {
          return '<tr><th class="kd-rh">' + esc(c.l) + (c.u ? "<small>" + esc(c.u) + "</small>" : "") + "</th>" + rows.map(function (r) { return cell(c, n(r[c.k])); }).join("") + "</tr>";
        }).join("") + "</tbody></table></div>" +
        '<p class="kd-src">출처: ' + esc(ch.src || "") + "</p></figure>";
    }
    rows = rows.reverse();
    return '<figure class="kd-fig kd-tbl"><figcaption>' + (big ? "" : "<b>" + esc(ch.t) + "</b>") + "<span>" + esc(ch.cap || (/^\d{2}\.\d{2}$/.test(rows[0].x) ? "최신 달 위 · " + rows.length + "개월" : rows.length + "개 항목")) + "</span></figcaption>" +
      (ch.def ? '<p class="kd-def">' + esc(ch.def) + "</p>" : "") +
      '<div class="kd-tw"><table><thead><tr><th>' + esc(ch.xl || (/^\d{2}\.\d{2}$/.test(rows[0].x) ? "달" : "")) + '</th>' + cols.map(function (c) { return "<th>" + esc(c.l) + (c.u ? "<small>" + esc(c.u) + "</small>" : "") + "</th>"; }).join("") + "</tr></thead><tbody>" +
      rows.map(function (r) {
        return "<tr><td>" + esc(r.x) + "</td>" + cols.map(function (c) {
          var v = n(r[c.k]), cl = c.yoy100 && v != null ? (v > 100 ? " up" : v < 100 ? " dn" : "") : c.yoy && v != null ? (v > 0 ? " up" : v < 0 ? " dn" : "") : "";
          return '<td class="n' + cl + '">' + (v == null ? "—" : esc(c.yoy100 || c.u === "%" ? v.toFixed(1) : fmt(v, c.u))) + "</td>";
        }).join("") + "</tr>";
      }).join("") + "</tbody></table></div>" +
      '<p class="kd-src">출처: ' + esc(ch.src || "") + "</p></figure>";
  }


  // 일본 도도부현 타일 지도(2026-12-16 사용자: 점포가 어디에 얼마나 — 인구도 같이). rows = [{p,ko,s,pop}] (pop 천 명)
  var JPT = { "北海道": [13, 0], "青森県": [12, 2], "秋田県": [11, 3], "岩手県": [12, 3], "山形県": [11, 4], "宮城県": [12, 4], "福島県": [11, 5], "新潟県": [10, 5], "富山県": [9, 5], "石川県": [8, 5], "福井県": [8, 6], "長野県": [9, 6], "群馬県": [10, 6], "栃木県": [11, 6], "茨城県": [12, 6], "岐阜県": [8, 7], "山梨県": [9, 7], "埼玉県": [10, 7], "千葉県": [11, 7], "滋賀県": [7, 7], "京都府": [6, 7], "鳥取県": [4, 7], "島根県": [3, 7], "東京都": [10, 8], "静岡県": [9, 8], "愛知県": [8, 8], "三重県": [7, 8], "大阪府": [6, 8], "兵庫県": [5, 8], "岡山県": [4, 8], "広島県": [3, 8], "山口県": [2, 8], "神奈川県": [10, 9], "奈良県": [7, 9], "和歌山県": [6, 9], "福岡県": [1, 9], "佐賀県": [0, 9], "愛媛県": [3, 10], "香川県": [4, 10], "徳島県": [5, 10], "高知県": [4, 11], "長崎県": [0, 10], "熊本県": [1, 10], "大分県": [2, 10], "鹿児島県": [1, 11], "宮崎県": [2, 11], "沖縄県": [0, 13] };
  function jpmap(ch, rows) {
    var S = 30, G = 2, L = 6, T = 6, W = L * 2 + 14 * S, H = T * 2 + 14 * S, g = "";
    var dens = function (r) { return r.pop ? r.s / (r.pop / 1000) : 0; };   // 인구 100만 명당 점포
    var steps = ch.steps || [0.5, 2, 5, 10];
    var lv = function (d) { var k = 0; steps.forEach(function (t) { if (d >= t) k++; }); return d > 0 ? k + 1 : 0; };
    var by = {}; rows.forEach(function (r) { by[r.p] = r; });
    Object.keys(JPT).forEach(function (p) {
      var r = by[p] || { p: p, ko: p, s: 0, pop: null }, xy = JPT[p], x = L + xy[0] * S, y = T + xy[1] * S, d = dens(r);
      g += '<rect class="kd-mt l' + lv(d) + '" x="' + (x + G / 2) + '" y="' + (y + G / 2) + '" width="' + (S - G) + '" height="' + (S - G) + '" rx="3"/>';
      var tc = lv(d) >= 4 ? " dk" : lv(d) ? " lt" : "";
      g += '<text class="kd-mn' + tc + '" x="' + (x + S / 2) + '" y="' + (y + 11) + '">' + esc(r.ko || p) + "</text>";
      if (r.s) g += '<text class="kd-mv' + tc + '" x="' + (x + S / 2) + '" y="' + (y + 24) + '">' + r.s + "</text>";
      var t = "<b>" + esc((r.ko || p) + " · " + p) + "</b><span>점포 <em>" + (r.s || 0) + "곳</em></span>" + (r.pop ? "<span>인구 <em>" + fmt(r.pop / 10, "") + "만 명</em></span><span>100만 명당 <em>" + d.toFixed(1) + "곳</em></span>" + (r.s ? "<span>1곳당 인구 <em>" + fmt(r.pop / 10 / r.s, "") + "만 명</em></span>" : "") : "") + (r.top ? "<span>많은 곳 <em>" + esc(r.top) + "</em></span>" : "");
      g += '<rect class="kd-hit" x="' + x + '" y="' + y + '" width="' + S + '" height="' + S + '" data-tip="' + esc(t) + '"/>';
    });
    var leg = ['<i class="kd-sw kd-mt l0"></i>없음'].concat(steps.map(function (t, i) { return '<i class="kd-sw kd-mt l' + (i + 1) + '"></i>' + (i ? steps[i - 1] + "~" : "~") + t; })).concat(['<i class="kd-sw kd-mt l' + (steps.length + 1) + '"></i>' + steps[steps.length - 1] + "+"]);
    var tot = rows.reduce(function (a, r) { return a + (r.s || 0); }, 0);
    var tb = rows.filter(function (r) { return r.s; }).sort(function (a, b) { return b.s - a.s || dens(b) - dens(a); });
    var tbl = '<div class="kd-tw kd-mtw"><table><thead><tr><th>도도부현</th><th>점포<small>곳</small></th><th>비중<small>%</small></th><th>인구<small>만 명</small></th><th>100만 명당<small>곳</small></th><th>1곳당 인구<small>만 명</small></th><th>많은 시정촌</th></tr></thead><tbody>' +
      tb.map(function (r) { return "<tr><td>" + esc(r.ko) + " <small>" + esc(r.p) + "</small></td><td>" + r.s + "</td><td>" + (r.s / tot * 100).toFixed(1) + "</td><td>" + fmt(r.pop / 10, "") + "</td><td>" + dens(r).toFixed(1) + "</td><td>" + fmt(r.pop / 10 / r.s, "") + "</td><td>" + esc(r.top || "") + "</td></tr>"; }).join("") + "</tbody></table></div>";
    return '<figure class="kd-fig kd-wide"><figcaption><b>' + esc(ch.t) + "</b><span>" + (ch.big && window.JPMAP ? "점 하나 = 점포 하나 · 도도부현을 누르면 확대 · 표 색 = 인구 100만 명당 점포 " : "칸 숫자 = 점포 수 · 색 = 인구 100만 명당 점포 ") + leg.join(" ") + "</span>" + (ch.big ? '<a class="kd-big" href="' + esc(ch.big) + '" target="_blank" rel="noopener">큰 지도 새 탭 ↗</a>' : "") + "</figcaption>" +
      (ch.def ? '<p class="kd-def">' + esc(ch.def) + "</p>" : "") +
      (ch.big && window.JPMAP ? '<div class="kd-rmap jm" data-code="' + esc(ch.big.split("#")[1] || "") + '"></div>' + tbl :
      '<div class="kd-mwrap"><svg viewBox="0 0 ' + W + " " + H + '" role="img" aria-label="' + esc(ch.t) + '">' + g + "</svg>" + tbl + "</div>") +
      '<p class="kd-src">출처: ' + esc(ch.src || "") + "</p></figure>";
  }
  /* ---------- 그래프 ----------
   * 작은 그림(big 없음) = 흐름만: 막대 숫자는 모두 겹치지 않고 들어갈 때만, 꺾은선은 끝 값만. 세로 글씨·막대 안 글씨는 쓰지 않는다(2026-12-22 사용자)
   * 확대(big) = 숫자까지: 새 것부터 자리를 잡고, 이미 놓인 글씨·점과 겹치면 건너뛴다 → 어떤 회사도 겹치지 않는다
   * 막대 + 오른쪽 축 꺾은선(YoY·이익률)은 그림을 위아래로 나눠 선은 위 칸, 막대는 아래 칸 — 서로 지나가지 않는다 */
  function tw(t, f) { var w = 0; String(t).split("").forEach(function (c) { w += c === "%" ? 0.92 : /[.,]/.test(c) ? 0.3 : /[−+k0-9]/.test(c) ? 0.57 : /[ㄱ-힣]/.test(c) ? 0.96 : 0.62; }); return w * f + 2; }
  var FIN = /^(sales|op|gp|sga|net|ord|opm|gpm|npm|sgar|(sales|op|gp|sga|net|ord)_yoy)$/;   // 10년 분기 자료로 채워지는 열
  function trim(ch, rows) {   // 앞쪽을 10년으로 늘린 표에서, 이 그래프의 주인공 값이 시작되는 곳부터
    var bars = ch.bars || [], all = bars.concat(ch.lines || []), own = bars.length ? bars : all.filter(function (s) { return !FIN.test(s.k); });
    if (!own.length) own = all;
    for (var i = 0; i < rows.length; i++) if (own.some(function (s) { return n(rows[i][s.k]) != null; })) return rows.slice(i);
    return [];
  }
  /* 분기별 매출 비중은 늘 꺾은선(2026-12-22 사용자) — 분기 매출을 부문별로 쌓은 막대는 비중(%)으로 바꿔 선으로, 비중(%) 막대도 선으로. 금액은 마우스 올리면 나온다.
     수주·이익·차입·인원처럼 매출이 아닌 것, 음수가 있는 것은 그대로 */
  function mix(ch, rows) {
    var b = ch.bars || [], xk = ch.x || "x", q = rows.filter(function (r) { return /^\d\d\.\dQ/.test(String(r[xk])); }).length;
    if (!b.length || q < 3 || q < rows.length / 2) return null;
    if (b.every(function (s) { return s.u === "%"; })) return /비중|구성비/.test(ch.t || "") && !(ch.lines || []).length ? [Object.assign({}, ch, { bars: null, stack: 0, mix: 1, lines: b }), rows] : null;
    var w = (ch.t || "") + (ch.stack ? "" : " " + (ch.def || ""));
    if (b.length < 2 || (ch.lines || []).length || !/엔|원|달러/.test(b[0].u || "") || b.some(function (s) { return s.u !== b[0].u; })) return null;
    if (/수주|차입|부채|이익|비용|원가|현금|자산|선급|EBITDA/.test(w) || !(ch.stack || /매출/.test(w)) || rows.some(function (r) { return b.some(function (s) { return n(r[s.k]) < 0; }); })) return null;
    var seen = {}, out = rows.map(function (r) {
      var o = Object.assign({}, r), hole = false, sum = 0;
      b.forEach(function (s) { var v = n(r[s.k]); if (v == null) hole = hole || seen[s.k]; else { seen[s.k] = 1; sum += v; } });   // 앞 분기엔 있던 부문이 비면 합이 틀리므로 그 분기는 비운다
      b.forEach(function (s) { var v = n(r[s.k]); o[s.k + "$"] = v; o[s.k] = v == null || hole || !(sum > 0) ? null : +(v / sum * 100).toFixed(1); });
      return o;
    }), t = ch.t || "";
    return [Object.assign({}, ch, { t: /매출/.test(t) ? t.replace("매출", "매출 비중") : "매출 비중 — " + t, bars: null, stack: 0, mix: 1, muted: null,
      lines: b.map(function (s) { return { k: s.k, l: s.l, u: "%", c: s.c, amt: s.u }; }) }), out];
  }
  function chart(ch, rows, big) {
    if (ch.map) return jpmap(ch, rows);
    var mx = mix(ch, rows); if (mx) { ch = mx[0]; rows = mx[1]; }
    if (ch.table) return mtable(ch, rows, big);
    var xk = ch.x || "x", bars = ch.bars || [], lines = ch.lines || [];
    if (ch.noplan) rows = rows.filter(function (r) { return !r.plan; });
    if (lines.length && rows.some(function (r) { return r.plan; }))   // 회사 계획 행에는 꺾은선을 잇지 않는다(실적만 선, 계획은 옅은 막대 — 2026-11-16 사용자)
      rows = rows.map(function (r) { if (!r.plan) return r; var o = {}; for (var k in r) o[k] = r[k]; lines.forEach(function (l) { if (!l.plan) o[l.k] = null; }); return o; });
    rows = trim(ch, rows.filter(function (r) { return bars.concat(lines).some(function (s) { return n(r[s.k]) != null; }); }));
    var nn = rows.length; if (!nn) return "";
    var left = lines.filter(function (s) { return !s.r; }), right = lines.filter(function (s) { return s.r; }), split = bars.length > 0 && right.length > 0;
    var slot = ch.stack || bars.length < 2 ? 42 : bars.length * 34 + 10;
    var ph = big && window.innerWidth <= 760, W = ph ? Math.max(window.innerWidth - 24, Math.min(1900, nn * (slot + 4) + 110)) : big ? Math.max(1080, Math.min(1760, nn * slot + 130)) : ch.w || 460, H = ph ? Math.round(Math.max(340, Math.min(560, window.innerHeight * 0.6))) : big ? Math.round(W * (split ? 0.46 : 0.42)) : split ? 236 : 210;
    var FM = ph ? 13 : big ? Math.max(13, W / 98) : 12;
    if (big && bars.length && !ch.stack) {   // 분기 40개도 숫자가 다 들어가게 글씨를 칸에 맞춘다(너무 작아지기 전까지만)
      var em = 0; rows.forEach(function (r) { bars.forEach(function (b) { var v = n(r[b.k]); if (v != null) em = Math.max(em, tw(blab(v, b.u), 100) / 100); }); });
      FM = Math.max(ph ? 11.5 : W / 135, Math.min(FM, (W * 0.915 / nn * (bars.length > 1 ? 0.8 / bars.length : 1) - 2) / (em || 1)));
    }
    var F = FM, FL = big ? F : 11.5, L = F * (big ? 4.6 : 3.7), R = right.length ? F * 3.9 : F * 1.2, T = F * 2, B = F * 2.3, PB = H - B;
    var bt0 = split ? T + (PB - T) * 0.36 + F * 2 : T, lb1 = split ? T + (PB - T) * 0.36 : PB;   // bt0 = 막대 칸 위 끝, lb1 = 선 칸 아래 끝
    var lv = [], neg = false;
    rows.forEach(function (r) {
      if (ch.stack) { var up = 0, dn = 0; bars.forEach(function (b) { var v = n(r[b.k]) || 0; if (v > 0) up += v; else dn += v; }); lv.push(up); if (dn < 0) lv.push(dn); }
      else bars.forEach(function (b) { var v = n(r[b.k]); if (v != null) lv.push(v); });
      left.forEach(function (s) { var v = n(r[s.k]); if (v != null) lv.push(v); });
    });
    var lo0 = lv.length ? Math.min.apply(null, lv) : 0, hi0 = lv.length ? Math.max.apply(null, lv) : 1, auto = false, lmin, lmax;
    neg = lo0 < 0;
    if (split) { lmin = neg ? lo0 - (Math.max(0, hi0) - lo0) * 0.12 : 0; lmax = ch.max || Math.max(hi0, 0) || 1; }
    else { lmin = Math.min(0, lo0); lmax = ch.max || nice(hi0 * 1.12); if (lmin < 0) lmin = -nice(-lmin * 1.12); }
    /* 2026-12-11 사용자: 0~200 축이라 일자로 보이는 차트를 다 고침 — 꺾은선만 있는 차트는 값 범위에 맞추고(100 기준 전년비 포함),
       막대도 값이 위쪽에 몰려(최소 ÷ 최대 > 0.6) 차이가 안 보이면 축 아래를 올린다. 축 눈금에 시작값을 적어 둔다 */
    if ((ch.min == null || !bars.length) && !ch.max && lv.length && !split) {
      if (!bars.length) { var pd = (hi0 - lo0) * 0.18 || Math.abs(hi0) * 0.05 || 1; lmin = lo0 - pd; lmax = hi0 + pd; if (ch.mix) lmin = Math.max(0, lmin); auto = true; }
      else if (!ch.stack && lo0 > 0 && lo0 / hi0 > 0.6) { lmin = Math.max(0, lo0 - (hi0 - lo0) * 0.8); lmax = hi0 + (hi0 - lo0) * 0.25; auto = true; }
    }
    if (ch.min != null && !auto) lmin = ch.min;   // 0에서 시작하면 납작해지는 선(환율 등) — 축 아래 끝을 직접 지정
    if (lmax <= lmin) lmax = lmin + 1;
    L = Math.max(L, tw(axisTxt(lmax, (bars[0] || left[0] || {}).u || ""), F) + 12, tw(axisTxt(lmin, (bars[0] || left[0] || {}).u || ""), F) + 12);   // 왼쪽 눈금 글자가 길면 자리를 더
    var RP = !right.length || right.some(function (s) { return s.yoy || (s.u || "%") === "%"; }), CAP = RP ? 300 : Infinity, RT = function (v) { return RP ? String(Math.round(v)).replace("-", "−") + "%" : axisTxt(v, right[0].u); }, clip = function (v) { return Math.max(-CAP, Math.min(CAP, v)); }, rv = [];
    rows.forEach(function (r) { right.forEach(function (s) { var v = n(r[s.k]); if (v != null) rv.push(clip(v)); }); });
    var rmin = 0, rmax = 10;
    var over = rows.some(function (r) { return right.some(function (s) { return Math.abs(n(r[s.k]) || 0) > CAP; }); });
    if (rv.length) { var rlo = Math.min.apply(null, rv), rhi = Math.max.apply(null, rv), rp = (rhi - rlo) * (split ? big ? 0.12 : 0.06 : 0.18) || Math.abs(rhi) * 0.05 || 2; rmin = rlo - rp; rmax = rhi + rp; }
    var bw = (W - L - R) / nn, x = function (i) { return L + bw * i + bw / 2; };
    var yl = function (v) { return bt0 + (PB - bt0) * (1 - (v - lmin) / (lmax - lmin)); };
    var yr = function (v) { return T + (lb1 - T) * (1 - (clip(v) - rmin) / (rmax - rmin)); };
    var unitL = (bars[0] || left[0] || {}).u || "", g = "", f1 = function (v) { return v.toFixed(1); };
    var occ = [], hit = function (b) { return occ.some(function (o) { return b[0] < o[2] && b[2] > o[0] && b[1] < o[3] && b[3] > o[1]; }); };
    var text = function (cls, tx, ty, t, a) { if (/kd-(ax|xl)/.test(cls)) { var bw0 = tw(t, F), l0 = a === "end" ? tx - bw0 : a === "start" ? tx : tx - bw0 / 2; occ.push([l0, ty - F * 0.86, l0 + bw0, ty + F * 0.2]); } return '<text class="' + cls + '" font-size="' + f1(/kd-(ax|xl)/.test(cls) ? F : FL) + '" x="' + f1(tx) + '" y="' + f1(ty) + '" text-anchor="' + (a || "middle") + '">' + esc(t) + "</text>"; };
    var TK = []; (function () {
      var sp = lmax - lmin, p10 = Math.pow(10, Math.floor(Math.log10(sp / 2))), st = [5, 2.5, 2, 1, 0.5, 0.25, 0.2, 0.1].map(function (m) { return m * p10; }).filter(function (q) { return Math.floor(lmax / q + 1e-9) - Math.ceil(lmin / q - 1e-9) + (lmin <= 0 && lmax >= 0 ? 0 : 1) >= 2; })[0] || sp / 2;
      for (var q = Math.ceil(lmin / st - 1e-9); q <= Math.floor(lmax / st + 1e-9); q++) if (q || lmin < 0) TK.push(+(q * st).toPrecision(8));
    })();
    TK.forEach(function (v) { var y = yl(v); g += '<line class="kd-gl" x1="' + f1(L) + '" x2="' + f1(W - R) + '" y1="' + f1(y) + '" y2="' + f1(y) + '"/>' + (lv.length ? text("kd-ax", L - 5, y + F * 0.35, axisTxt(v, unitL), "end") : ""); });   // 왼쪽 계열이 없으면 왼쪽 눈금 글자 없음
    if (split) g += '<line class="kd-z" x1="' + f1(L) + '" x2="' + f1(W - R) + '" y1="' + f1(lb1 + F * 0.55) + '" y2="' + f1(lb1 + F * 0.55) + '" stroke-dasharray="1 5"/>';
    if (right.length) {
      (rv.length < 2 ? [] : split || yr(rmin) - yr(rmax) < F * 3.4 ? [rmin, rmax] : [rmin, (rmin + rmax) / 2, rmax]).forEach(function (v) { g += text("kd-ax", W - R + 5, yr(v) + F * 0.35, over && v === rmax && rmax > CAP ? "300%↑" : RT(v), "start"); });
      if (rmin < 0 && rmax > 0 && rv.length > 1) g += '<line class="kd-gl" x1="' + f1(L) + '" x2="' + f1(W - R) + '" y1="' + f1(yr(0)) + '" y2="' + f1(yr(0)) + '"/>' + (split && Math.min(yr(rmin) - yr(0), yr(0) - yr(rmax)) > F * 1.3 ? text("kd-ax", W - R + 5, yr(0) + F * 0.35, RP ? "0%" : "0", "start") : "");
    }
    if (over && big) g += text("kd-xl", W - R, T - F * 0.6, "▲ = 300% 넘음(실제 값은 숫자)", "end");
    var z = yl(Math.max(0, lmin));
    if (lmin <= 0 && lv.length) g += '<line class="kd-z" x1="' + f1(L) + '" x2="' + f1(W - R) + '" y1="' + f1(z) + '" y2="' + f1(z) + '"/>';
    var labs = rows.map(function (r) { var t = String(r[xk]) + (ch.xs || ""); while (t.length > 2 && tw(t, F) > Math.max(bw * 1.6, F * 6.5)) t = t.slice(0, -1); return t; }), step = Math.max(1, Math.ceil((Math.max.apply(null, labs.map(function (t) { return tw(t, F); })) + F * 0.6) / bw));
    var gw = bw * (ch.stack ? 0.66 : bars.length > 1 ? 0.8 : 0.68), sub = ch.stack ? gw : gw / Math.max(1, bars.length), BL = [];
    rows.forEach(function (r, i) {
      var up = 0, dn = 0, mut = ch.muted && r[ch.muted] ? " m" : "";
      bars.forEach(function (b, j) {
        var v = n(r[b.k]); if (v == null) return;
        var y0, y1, xx;
        if (ch.stack) { if (v >= 0) { y0 = yl(up); up += v; y1 = yl(up); } else { y0 = yl(dn); dn += v; y1 = yl(dn); } xx = x(i) - gw / 2; }
        else { y0 = yl(Math.max(0, lmin)); y1 = yl(v); xx = x(i) - gw / 2 + sub * j; }   // 축 아래를 올린 차트는 축 바닥에서
        g += '<rect class="kd-b c' + b.c + (b.f ? " m" : mut) + '" x="' + f1(xx + (ch.stack ? 0 : sub * 0.04)) + '" y="' + f1(Math.min(y0, y1)) + '" width="' + f1(Math.max(1, sub * (ch.stack ? 1 : 0.92))) + '" height="' + f1(Math.max(0.8, Math.abs(y1 - y0))) + '" rx="' + (big ? 3 : 1.5) + '"/>';
        if (!ch.stack && !b.f) BL.push({ i: i, j: j, t: blab(v, b.u), x: xx + sub / 2, y: v < 0 ? y1 + FL * 1.05 : y1 - FL * 0.35, w: 0 });
      });
      if (ch.stack && bars.length && (up || dn)) BL.push({ i: i, j: 0, t: blab(up + dn, bars[0].u), x: x(i), y: yl(up) - FL * 0.35 });
      if ((nn - 1 - i) % step === 0) g += text("kd-xl", Math.max(tw(labs[i], F) / 2, Math.min(W - tw(labs[i], F) / 2, x(i))), PB + F * 1.55, labs[i]);
    });
    var pts = lines.map(function (s) { var y = s.r ? yr : yl, o = []; rows.forEach(function (r, i) { var v = n(r[s.k]); if (v != null) o.push([x(i), y(v), v, s.r && Math.abs(v) > CAP ? (v > 0 ? 1 : -1) : 0]); }); return o; });
    var rad = big ? F * 0.3 : nn > 24 ? 2 : 3;
    lines.forEach(function (s, k) {
      if (pts[k].length > 1) g += '<polyline class="kd-l c' + s.c + '" points="' + pts[k].map(function (p) { return f1(p[0]) + "," + f1(p[1]); }).join(" ") + '"/>';
      pts[k].forEach(function (p, i) { if (big || nn <= 28 || i === pts[k].length - 1) g += p[3] ? '<polygon class="kd-d c' + s.c + '" points="' + [[0, -1.7], [1.5, 1], [-1.5, 1]].map(function (q) { return f1(p[0] + q[0] * rad) + "," + f1(p[1] + q[1] * rad * p[3]); }).join(" ") + '"/>' : '<circle class="kd-d c' + s.c + '" cx="' + f1(p[0]) + '" cy="' + f1(p[1]) + '" r="' + f1(rad) + '"/>'; });
    });
    var ltxt = function (s, v) { return s.yoy ? yoyTxt(v) : fmt(v, s.u) + (s.u === "%" ? "%" : ""); };
    var boxOf = function (cx, y, w) { return [cx - w / 2, y - FL * 0.86, cx + w / 2, y + FL * 0.2]; }, keep = function (cx, w) { return Math.max(L + w / 2 - 3, Math.min(W - R - w / 2 + (right.length ? 0 : F), cx)); };
    if (!big) {   // 작은 그림 — 선의 끝 값만, 11px 씩 벌린다
      var last = lines.map(function (s, k) { var p = pts[k][pts[k].length - 1]; return p && { c: s.c, x: p[0], y: p[1] - FL * 0.7, t: ltxt(s, p[2]) }; }).filter(Boolean).sort(function (a, b) { return a.y - b.y; });
      var roof = split ? lb1 + F * 0.5 : PB - 2; last.forEach(function (o, i) { if (i && o.y - last[i - 1].y < FL * 1.1) o.y = last[i - 1].y + FL * 1.1; o.y = Math.max(FL, o.y); });
      for (var li = last.length - 1; li >= 0; li--) last[li].y = Math.min(last[li].y, li === last.length - 1 ? roof : last[li + 1].y - FL * 1.1);
      last = last.filter(function (o) { return o.y > FL * 0.8; });   // 계열이 너무 많아 넘치면 위에서부터 뺀다(확대하면 다 나옴)
      last.forEach(function (o) { var w = tw(o.t, FL); o.x = keep(o.x, w); occ.push(boxOf(o.x, o.y, w)); });
      var fit = BL.length && !(left.length && bars.length) && BL.every(function (b) { return tw(b.t, FL) <= (bars.length > 1 && !ch.stack ? sub : bw); });
      if (fit) BL.forEach(function (b) { var q = boxOf(b.x, b.y, tw(b.t, FL)); if (!hit(q)) { occ.push(q); g += text("kd-bl", b.x, b.y, b.t); } });
      last.forEach(function (o) { g += text("kd-lt c" + o.c, o.x, o.y, o.t); });
    } else {
      lines.forEach(function (s, k) { if (!s.r || !split) pts[k].forEach(function (p) { occ.push([p[0] - rad, p[1] - rad, p[0] + rad, p[1] + rad]); }); });
      var cross = function (b) {   // 꺾은선이 글씨 칸을 지나가는가
        return pts.some(function (P) { for (var i = 1; i < P.length; i++) { var a = P[i - 1], c = P[i]; if (c[0] < b[0] || a[0] > b[2]) continue; var x1 = Math.max(a[0], b[0]), x2 = Math.min(c[0], b[2]), m = (c[1] - a[1]) / ((c[0] - a[0]) || 1), y1 = a[1] + m * (x1 - a[0]), y2 = a[1] + m * (x2 - a[0]); if (Math.max(y1, y2) > b[1] + 1 && Math.min(y1, y2) < b[3] - 1) return true; } return false; });
      };
      var LL = [];
      lines.forEach(function (s, k) { pts[k].forEach(function (p, i) { var a = pts[k][i - 1], c = pts[k][i + 1], top = !((a && a[1] < p[1]) && (!c || c[1] < p[1])) && !(!a && c && c[1] < p[1]); LL.push({ c: s.c, p: p, t: ltxt(s, p[2]), top: top, z: i === pts[k].length - 1 ? 1e6 : i, r: s.r }); }); });
      LL.sort(function (a, b) { return b.z - a.z; });
      var lim = [T - F * 1.6, split ? lb1 + F * 0.5 : PB];
      LL.forEach(function (o) {
        var w = tw(o.t, FL) + FL * 0.35, cx = keep(o.p[0], w), ys = [o.p[1] - rad - FL * 0.4, o.p[1] + rad + FL * 1.05]; if (!o.top) ys.reverse();
        var sd = w * 0.42, C = [[cx, ys[0]], [cx, ys[1]], [cx - sd, ys[0]], [cx + sd, ys[0]], [cx - sd, ys[1]], [cx + sd, ys[1]]], best = null;
        for (var q = 0; q < C.length; q++) {   // 글씨·점과 안 겹치는 자리 중, 선이 지나가지 않는 곳을 먼저
          var qx = keep(C[q][0], w), bx = boxOf(qx, C[q][1], w); if (bx[1] < lim[0] || bx[3] > lim[1] || hit(bx)) continue;
          var cs = cross(bx); if (!cs) { best = [qx, C[q][1], bx]; break; } if (!best && q < 2) best = [qx, C[q][1], bx];
        }
        if (best) { occ.push(best[2]); g += text("kd-lt c" + o.c, best[0], best[1], o.t); }
      });
      BL.sort(function (a, b) { return b.i - a.i || a.j - b.j; }).forEach(function (b) { var q = boxOf(b.x, b.y, tw(b.t, FL)); if (!hit(q)) { occ.push(q); g += text("kd-bl", b.x, b.y, b.t); } });
    }
    rows.forEach(function (r, i) {   // 칸마다 마우스 올리면 값 상자(kd-tip) - 계열마다 한 줄씩 색 표시와 함께
      var t = "<b>" + esc(String(r[xk]) + (ch.xs || "")) + "</b>" + bars.map(function (s) { return [s, 0]; }).concat(lines.map(function (s) { return [s, 1]; })).map(function (z) {
        var s = z[0], v = n(r[s.k]); if (v == null) return "";
        return '<span><i class="kd-sw ' + (z[1] ? "ln " : "") + "c" + s.c + '"></i>' + esc(s.l) + " <em>" + esc(s.yoy ? yoyTxt(v) : fmt(v, s.u) + (s.u ? " " + s.u : "") + (s.amt && n(r[s.k + "$"]) != null ? " · " + fmt(n(r[s.k + "$"]), s.amt) + " " + s.amt : "")) + "</em></span>";
      }).join("");
      g += '<rect class="kd-hit" x="' + f1(L + bw * i) + '" y="' + f1(T) + '" width="' + f1(bw) + '" height="' + f1(PB - T) + '" data-tip="' + esc(t) + '"/>';
    });
    var leg = bars.map(function (b) { return '<i class="kd-sw c' + b.c + (b.f ? " m" : "") + '"></i>' + esc(b.l) + (b.u ? "(" + esc(b.u) + ")" : ""); })
      .concat(lines.map(function (s) { return '<i class="kd-sw ln c' + s.c + '"></i>' + esc(s.l) + (s.u && !s.yoy ? "(" + esc(s.u) + ")" : s.yoy ? "(%)" : ""); }));
    if (ch.muted && rows.some(function (r) { return r[ch.muted]; })) leg.push('<i class="kd-sw c0 m"></i>' + esc(ch.mutedL || "회사 계획"));
    return '<figure class="kd-fig' + (big ? " big" : "") + '"><figcaption>' + (big ? "" : "<b>" + esc(ch.t) + "</b>") + "<span>" + leg.map(function (l) { return '<span class="kd-lg">' + l + "</span>"; }).join("") + "</span></figcaption>" +
      (ch.def ? '<p class="kd-def">' + esc(ch.def) + "</p>" : "") +
      '<svg' + (ph ? ' class="one" width="' + W + '" height="' + H + '"' : "") + ' viewBox="0 0 ' + W + " " + H + '" role="img" aria-label="' + esc(ch.t) + '">' + g + "</svg>" +
      '<p class="kd-src">출처: ' + esc(ch.src || "") + "</p></figure>";
  }

  /* ---------- 10년 분기 자료로 앞을 늘리기 ---------- */
  function r1(v) { return v == null || !isFinite(v) ? null : +v.toFixed(1); }
  function rate(a, b) { return a != null && b > 0 ? r1((a / b - 1) * 100) : null; }
  function fromQ10(q) {   // q10 행 → 그래프 표 행(전년 같은 분기는 결산월로 찾는다)
    var by = {}, key = function (e) { var m = /^(\d{4})-(\d\d)/.exec(e || ""); return m ? +m[1] * 12 + +m[2] : null; };
    q.forEach(function (r) { var k = key(r.e); if (k) by[k] = r; });
    return q.map(function (r) {
      var k = key(r.e), p = k ? by[k - 12] || by[k - 13] || by[k - 11] || {} : {}, pc = function (a) { return a != null && r.s > 0 ? r1(a / r.s * 100) : null; };
      return { x: r.p, e: r.e, sales: r.s, gp: r.g, sga: r.sg, op: r.o, net: r.n, opm: pc(r.o), gpm: pc(r.g), sales_yoy: rate(r.s, p.s), op_yoy: rate(r.o, p.o), gp_yoy: rate(r.g, p.g), sga_yoy: rate(r.sg, p.sg), net_yoy: rate(r.n, p.n) };
    });
  }
  function years(q) {   // 분기 넷이 다 있는 해만 더한다
    var by = {}, out = []; q.forEach(function (r) { var m = /^(\d\d)\.([1-4])Q$/.exec(r.p); if (m) (by[m[1]] = by[m[1]] || {})[m[2]] = r; });
    var sum = function (o, k) { var t = 0; for (var i = 1; i < 5; i++) { if (o[i][k] == null) return null; t += o[i][k]; } return +t.toFixed(2); };
    Object.keys(by).sort().forEach(function (y) { var o = by[y]; if (o[1] && o[2] && o[3] && o[4]) { var s = sum(o, "s"), p = sum(o, "o"); if (s != null) out.push({ x: "20" + y, sales: s, op: p, gp: sum(o, "g"), sga: sum(o, "sg"), net: sum(o, "n") }); } });
    return yoyA(out);
  }
  function front(a, old) {   // 분기 40개 앞의 온전한 해(data/jp/y10.json)
    if (!old || !a.length) return a;
    var f = +a[0].x, add = old.filter(function (r) { return r[0] < f; }).map(function (r) { return { x: String(r[0]), sales: r[1], op: r[2] }; });
    return add.length && +add[add.length - 1].x === f - 1 ? yoyA(add.concat(a).map(function (r) { var o = Object.assign({}, r); if (o.x === String(f)) o.sales_yoy = o.op_yoy = null; return o; })) : a;
  }
  var Y10 = null, YP = null, KP = null;
  function k10(c) {   // 앞쪽 분기 파일이 있는 회사만 부른다
    var j = function (u) { return fetch(u).then(function (r) { return r.ok ? r.json() : null; }).catch(function () { return null; }); };
    return (KP || (KP = fetch("data/jp/kd10/index.json", { cache: "no-cache" }).then(function (r) { return r.ok ? r.json() : {}; }).catch(function () { return {}; }))).then(function (ix) { return ix[c] ? j("data/jp/kd10/" + encodeURIComponent(c) + ".json?v=" + ix[c]) : null; });
  }
  function y10() { return YP || (YP = fetch("data/jp/y10.json", { cache: "no-cache" }).then(function (r) { return r.ok ? r.json() : {}; }).catch(function () { return {}; }).then(function (d) { return (Y10 = d.c || {}); })); }
  function yoyA(a) {
    var by = {}; a.forEach(function (r) { by[String(r.x).slice(0, 4)] = r; });
    a.forEach(function (r) { var p = by[+String(r.x).slice(0, 4) - 1] || {}; if (r.sales_yoy == null) r.sales_yoy = rate(r.sales, p.sales); if (r.op_yoy == null) r.op_yoy = rate(r.op, p.op); if (r.opm == null && r.op != null && r.sales > 0) r.opm = r1(r.op / r.sales * 100); });
    return a;
  }
  function older(rows, ext) {   // 가진 행은 그대로(빈 칸만 채움), 그보다 앞선 행만 붙인다
    if (!rows.length) return ext.slice();
    var by = {}; ext.forEach(function (r) { by[r.x] = r; });
    var out = rows.map(function (r) { var e = by[String(r.x)], o = Object.assign({}, r); if (e) Object.keys(e).forEach(function (k) { if (o[k] == null) o[k] = e[k]; }); return o; });
    var q0 = qx(rows[0].x); if (q0) return ext.filter(function (r) { return qx(r.x) && qx(r.x) < q0; }).concat(out);   // 분기는 날짜로 견준다 — 사이에 빈 분기가 있어도 붙인다
    var first = ext.map(function (r) { return r.x; }).indexOf(String(rows[0].x));
    return first > 0 ? ext.slice(0, first).concat(out) : out;
  }
  function qx(x) { var m = /^(\d\d)\.([1-4])Q/.exec(String(x)); return m ? +m[1] * 4 + +m[2] : null; }
  function join(a, b) {   // 같은 분기는 한 행으로, 분기 순서대로
    var by = {}; a.concat(b).forEach(function (r) { by[r.x] = Object.assign(by[r.x] || {}, r); });
    return Object.keys(by).filter(qx).sort(function (x, y) { return qx(x) - qx(y); }).map(function (x) { return by[x]; });
  }
  function extend(doc, q, old, ext) {   // ext = data/jp/kd10 — 옛 결산단신·설명회 자료에서 찾은 앞쪽 분기(tools/kd_fill10.py)
    var T = Object.assign({}, doc.tables), Q = fromQ10(q), A = front(years(q), old), a = T.a || [], X = (ext && ext.t) || {};
    Q.forEach(function (r) { if (r.sales != null && r.gp != null) r.cogs = +(r.sales - r.gp).toFixed(2); if (r.sales > 0 && r.sga != null) r.sga_ratio = r1(r.sga / r.sales * 100); });
    if ((T.q || []).length) T.q = older(T.q, X.q ? join(Q, X.q) : Q);
    Object.keys(X).forEach(function (n) {
      if (!Array.isArray(T[n]) || !T[n].length) return;
      if (n !== "q") T[n] = older(T[n], join(X[n], []));
      var ks = {}, by = {}; X[n].forEach(function (r) { Object.keys(r).forEach(function (k) { if (k !== "x") ks[k] = 1; }); });
      T[n].forEach(function (r) { by[qx(r.x)] = r; });
      T[n] = T[n].map(function (r) { var p = by[qx(r.x) - 4], o = Object.assign({}, r); if (p && qx(r.x)) Object.keys(ks).forEach(function (k) { if (o[k + "_yoy"] == null) o[k + "_yoy"] = rate(o[k], p[k]); }); return o; });
    });
    var bad = a.some(function (r) { var y = A.filter(function (z) { return z.x === String(r.x); })[0]; return !r.plan && y && r.sales > 0 && Math.abs(y.sales / r.sales - 1) > 0.01; });   // 연간 발표 값과 분기 합이 다르면(결산기 변경·소급) 옛 해를 붙이지 않는다
    if (a.length && !bad) { var ov = a.filter(function (r) { return A.some(function (z) { return z.x === String(r.x); }); }).length; if (ov) T.a = yoyA(older(a, A)); }
    return Object.assign({}, doc, { tables: T });
  }
  function annual(c, rows, src) { if (PERF[c] && rows.length > 1) { PERF[c].a = yoyA(rows); PERF[c].as = src; perf(null, c); } }   // 연간 자료가 따로 있는 회사(한국 DART 10년)
  var PERF = {}, DOC = {};
  var PT = /^(연간 |분기 )?(매출액|매출수익|매출|영업이익)$/;
  function isPerf(c) { return (c.d === "q" || c.d === "a") && PT.test(c.t || "") && !c.table && !c.map; }
  /* 매출액·영업이익 그래프(분기·연간) — 분기 재무제표(cofin.js)가 그려질 때마다 같이. 자료 파일이 없는 회사·한국·미국도 똑같이 나온다 */
  function perf(el, c, rows, opt) {
    if (el) { var old = PERF[c] || {}; PERF[c] = { el: el, rows: rows, opt: opt || {}, a: old.a, as: old.as }; }
    var P = PERF[c]; if (!P || !P.el.isConnected) return;
    if (P.opt.m === "jp" && !Y10) y10().then(function () { perf(null, c); });
    var o = P.opt, u = o.unit || "억엔", op = o.ob ? "세전이익" : "영업이익", src = o.src || "분기 재무제표와 같음", d = DOC[c], cw = P.el.clientWidth || 900, wide = Math.round(Math.max(300, Math.min(760, (cw >= 974 ? (cw - 14) / 2 : cw) - 34))), act = P.rows.filter(function (r) { return !r.plan; });
    var q = act.map(function (r) { return { x: r.p, sales: r.s, op: r.o, sales_yoy: r.ys, op_yoy: r.yo }; }), a = P.a || (d && (d.tables.a || []).length ? d.tables.a : o.m === "jp" && Y10 ? front(years(act), Y10[c]) : years(act)), cut = a.some(function (r) { return r.plan; });
    var mk = function (t, k, yk, yl, tb, yoy) { var y = tb === a; return { t: t, w: wide, d: y ? "a" : "q", bars: [{ k: k, l: k === "op" ? op : "매출액", u: u, c: k === "op" ? "op" : 0 }], lines: [{ k: yk, l: yl, u: "%", c: 0, yoy: yoy, r: 1 }], muted: y && cut ? "plan" : null, src: y && P.as ? P.as : src + (y && !d ? " · 분기 넷을 더한 값" : ""), _r: tb }; };
    var L = [mk("분기 매출액", "sales", "sales_yoy", "전년 대비", q, 1), mk("분기 " + op, "op", "op_yoy", "전년 대비", q, 1)];
    if (a.length > 1) L.push(mk("연간 매출액", "sales", "sales_yoy", "전년 대비", a, 1), mk("연간 " + op, "op", "opm", op + "률", a, 0));
    P.el.innerHTML = '<div class="kd-grid two">' + L.map(function (c2) { return card(c2, c2._r, o.name); }).join("") + "</div>";
    bindTip(P.el);
  }

  /* ---------- 확대 단추 ---------- */
  var REG = [];   // 그려진 그래프 — 확대할 때 같은 자료로 크게 다시 그린다
  function card(ch, rows, name) {
    var h = chart(ch, ch.show ? live(ch, rows).slice(-ch.show) : rows); if (!h || !window.ZOOM || (ch.map && ch.big)) return h;
    var id = REG.push({ ch: ch, rows: rows, name: name || "" }) - 1;
    return h.replace(/^<figure class="/, '<figure data-z="' + id + '" class="').replace("</figure>", '<button type="button" class="kd-zoom" title="크게 보고 이미지로 복사">확대</button></figure>');
  }
  function live(ch, rows) {   // 그래프에 실제로 그려지는 행(확대 창 기간 단추가 세는 것)
    var s = (ch.bars || []).concat(ch.lines || [], ch.cols || []);
    rows = rows.filter(function (r) { return !(ch.noplan && r.plan) && s.some(function (x) { return n(r[x.k]) != null; }); });
    return ch.table ? rows : trim(ch, rows);
  }
  function spans(ch, rows) {   // 1·3·5·10년 가운데 자료보다 짧은 것 + 끝에 전체(10년이면 「10년」)
    if (ch.map || !rows.length) return null;
    var x = String(rows[rows.length - 1][ch.x || "x"]), per = /^\d\d\.[1-4]Q|^\d\d\.\d+~/.test(x) ? 4 : /^\d\d\.\d\d/.test(x) ? 12 : /^20\d\d/.test(x) ? 1 : 0, N = rows.length;
    if (!per) return null;
    var y = N / per, out = [1, 3, 5, 10].filter(function (k) { return k * per >= 3 && k * per < N && k < y - 0.4; }).map(function (k) { return [k + "년", k * per]; });
    return out.concat([[y >= 9 && y < 11.5 && !out.some(function (o) { return o[0] === "10년"; }) ? "10년" : "전체 " + (y < 1 ? N + "개월" : Math.round(y * 10) / 10 + "년"), N]]);
  }
  document.addEventListener("click", function (e) {
    var b = e.target.closest && e.target.closest(".kd-zoom"); if (!b) return;
    e.preventDefault(); e.stopPropagation();
    var me = b.closest("[data-z]"), root = me.closest("#pin,#main,body"), figs = [].filter.call(root.querySelectorAll("[data-z]"), function (f) { return f.getClientRects().length; });
    var hd = document.querySelector(".cobar .cb-n b"), who = hd && hd.textContent;   // 창 맨 위에 보이는 회사 이름과 같게
    ZOOM.open(figs.map(function (f) { var o = REG[+f.dataset.z], w = who || o.name; return { t: (w ? w + " · " : "") + o.ch.t, cls: o.ch.table ? "tbl" : "", rng: spans(o.ch, live(o.ch, o.rows)), html: function (k) { return k ? chart(o.ch.table ? Object.assign({}, o.ch, { last: k }) : o.ch, live(o.ch, o.rows).slice(-k), 1) : chart(o.ch, o.rows, 1); }, after: bindTip }; }), figs.indexOf(me));
  });

  function annualTable(doc) {   // 분기 표와 같은 항목·틀(app.js FTABLE)
    var a = (doc.tables || {}).a || [];
    if (!a.length || !window.FTABLE) return "";
    var lastAct = -1; a.forEach(function (r, i) { if (!r.plan) lastAct = i; });
    var cols = a.map(function (r, i) {
      var p = a[i - 1], op = n(r.op), pop = p ? n(p.op) : null, gp = n(r.gp);
      return { p: r.x, plan: !!r.plan, now: i === lastAct, d: r, s: n(r.sales), g: gp, op: op, ni: n(r.net),
        sg: n(r.sga) != null ? n(r.sga) : gp != null && op != null ? gp - op : null,
        sy: n(r.sales_yoy), oy: n(r.op_yoy) != null ? n(r.op_yoy) : op != null && pop > 0 ? (op / pop - 1) * 100 : null };
    });
    return '<div class="dsec"><span>연간 재무제표</span><span class="hint">억엔 · 옅은 열 = 회사 계획</span>' + (window.COFIN ? COFIN.btn() : "") + "</div>" + window.FTABLE(cols, { unit: "억엔", det: doc.annual_detail }) +
      '<p class="kd-src">출처: ' + esc(doc.annual_src || "") + "</p>";
  }

  function bindTip(root) {   // 마우스를 올린 칸의 값 - 차트 위에 뜨는 작은 상자(글자가 겹치지 않게)
    if (!root) return;
    root.querySelectorAll(".kd-fig").forEach(function (fig) {
      var tip = document.createElement("div"); tip.className = "kd-tip"; fig.appendChild(tip);
      fig.querySelectorAll(".kd-hit").forEach(function (h) {
        h.addEventListener("mouseenter", function () { tip.innerHTML = h.getAttribute("data-tip"); tip.style.display = "block"; });
        h.addEventListener("mousemove", function (e) {
          var r = fig.getBoundingClientRect(), x = e.clientX - r.left, w = tip.offsetWidth;
          tip.style.left = Math.max(4, Math.min(r.width - w - 4, x + 14 + w > r.width ? x - w - 14 : x + 14)) + "px";
          tip.style.top = Math.max(4, e.clientY - r.top - tip.offsetHeight - 10) + "px";
        });
        h.addEventListener("mouseleave", function () { tip.style.display = "none"; });
      });
    });
  }
  function colW(el, min) {   // 그래프 한 칸의 그림 폭 — 글씨가 어느 칸에서나 같은 크기로 보이게
    var cw = el && el.clientWidth || 0, k = Math.max(1, Math.floor((cw + 14) / (min + 14))); return cw ? Math.round(Math.max(300, Math.min(760, (cw - 14 * (k - 1)) / k - 34))) : 0;
  }
  function draw(doc, keyEl, mainEl, opt) {
    var card0 = card, kw = keyEl && keyEl.clientWidth >= 900 ? Math.round((keyEl.clientWidth - 14) / 2 - 34) : colW(keyEl, 400), mw = colW(mainEl, 400);
    card = function (c, r, nm) { var w = c.sec === "key" ? kw : mw; return card0(w ? Object.assign({ w: w }, c) : c, r, nm); };
    try { draw1(doc, keyEl, mainEl, opt); } finally { card = card0; }
  }
  function draw1(doc, keyEl, mainEl, opt) {
    var T = doc.tables || {}, charts = (doc.charts || []).filter(function (c) { return !(opt && opt.nomo && c.table && /월차|24개월/.test(c.t || "")); });   // 월차 탭 창: 위에 이미 24개월 표가 있어 KD 월차 표는 뺌(2026-12-11 사용자: 왜 두 개)
    var rows = function (ch) { return T[ch.d] || []; };
    if (keyEl) keyEl.innerHTML = charts.filter(function (c) { return c.sec === "key" && !isPerf(c); }).map(function (c) { return card(c, rows(c), doc.n); }).join("");
    if (!mainEl) return;
    var secs = [];
    charts = charts.filter(function (c) { return c.sec !== "key" && !isPerf(c); });   // 매출액·영업이익은 분기 재무제표 아래 10년 그래프로
    charts.forEach(function (c) { if (secs.indexOf(c.sec) < 0) secs.push(c.sec); });
    mainEl.innerHTML = annualTable(doc) +
      '<div class="dsec"><span>데이터</span><span class="hint">' + esc(doc.latest || "") + " 자료 · " + esc(doc.unit || "") + "</span></div>" +
      secs.map(function (s) {
        return '<div class="kd-sec">' + esc(s) + '</div><div class="kd-grid">' + charts.filter(function (c) { return c.sec === s; }).map(function (c) { return card(c, rows(c), doc.n); }).join("") + "</div>";
      }).join("") +
      '<details class="kd-rule"><summary>차트 원칙</summary><p>절댓값은 막대, 비율·성장률·비교는 꺾은선. 막대 색은 파랑 → 귤금 → 모래 → 분홍 → 연두 → 초록 → 회청 순서로, 최신 값이 큰 계열부터. 꺾은선은 흰색 → 분홍 → 연두 → 모래 순서. YoY 는 흰 선과 오른쪽 축.</p></details>';
    [keyEl, mainEl].forEach(bindTip);
    if (window.JPMAP) mainEl.querySelectorAll(".kd-rmap").forEach(function (b) { window.JPMAP.embed(b, b.getAttribute("data-code")); });   // 실제 일본 지도(2026-12-16 사용자: 고퀄로, 가로 다 쓰고 정보는 밑에)
    [keyEl, mainEl].forEach(function (el) { if (el) el.querySelectorAll(".kd-tblh .kd-tw").forEach(function (w) { w.scrollLeft = w.scrollWidth; }); });   // 월차 표는 최신 달(오른쪽)부터 보이게
    mainEl.querySelectorAll(".ftw,.kdq-w").forEach(function (tw) { tw.scrollLeft = tw.scrollWidth; });
  }

  window.KD = {
    perf: perf, annual: annual, chart: chart, extend: extend,
    mount: function (c, keyEl, mainEl, opt) {
      if (!keyEl && !mainEl) return;
      var idx = CACHE._idx || (CACHE._idx = fetch("data/jp/kd/index.json", { cache: "no-cache" }).then(function (r) { return r.ok ? r.json() : {}; }).catch(function () { return {}; }));
      var p = CACHE[c] || (CACHE[c] = idx.then(function (ix) {   // 자료 있는 회사만 부름(없는 회사는 404 없이 조용히 빠짐)
        if (!ix[c]) throw new Error("none");
        return fetch("data/jp/kd/" + encodeURIComponent(c) + ".json?v=" + encodeURIComponent(ix[c]), { cache: "no-cache" }).then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); });
      }));
      p.then(function (doc) {   // 10년 분기 파일이 있으면 앞을 늘린다 — 새로 넣는 회사도 자동
        return (window.COFIN && COFIN.q10 ? COFIN.q10("jp", c) : Promise.resolve(null)).then(function (d) { return y10().then(function (y) { return k10(c).then(function (x) { return (d && d.q && d.q.length) || x ? extend(doc, (d && d.q) || [], y[c], x) : doc; }); }); });
      }).then(function (doc) { DOC[c] = doc; perf(null, c); draw(doc, keyEl, mainEl, opt);
        if (opt && opt.nomo && keyEl && (doc.tables.q || []).length) {   // 월차 창에는 분기 재무제표가 없어 여기서 그린다
          var g = document.createElement("div"); g.className = "cf-g"; keyEl.parentNode.insertBefore(g, keyEl);
          perf(g, c, doc.tables.q.filter(function (r) { return !r.plan; }).map(function (r) { return { p: r.x, s: r.sales, o: r.op, ys: r.sales_yoy, yo: r.op_yoy }; }), { name: doc.n, src: "결산단신" });
        } }).catch(function () { if (keyEl) keyEl.remove(); if (mainEl) mainEl.remove(); });
    },
  };
})();
