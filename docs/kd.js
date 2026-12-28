/* 기업 데이터 차트(2026-11-13 사용자) — 상세 패널 아래에 실적 자료의 핵심 숫자를 차트로.
 * 데이터: data/jp/kd/<코드>.json (실적 발표 때마다 Claude 가 결산단신·설명회 자료에서 갱신)
 *   tables: { q: 분기 행, a: 연간 행, ... }  각 행의 x = 가로축 이름
 *   charts: [{ sec, t(제목), def(정의), d(표 이름), x(가로축 열, 기본 x), bars:[{k,l,u,c,f(옅게 40%)}], lines:[{k,l,u,c,yoy,r}], stack, min, max, muted, noplan, src }]
 * 그리는 모양은 모두 gs.js(그래프 표준, 2026-12-23) — 여기서는 자료를 고르고 표준에 맞게 넘기기만 한다. 색 번호 c 는 더 쓰지 않는다(계열 순서대로 칠한다). */
(function () {
  var CACHE = {};
  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (m) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[m]; }); }
  function n(v) { return v == null || v === "" || isNaN(+v) ? null : +v; }
  function fx(v, d) { var s = v.toFixed(d); return +s === 0 ? s.replace("-", "") : s; }
  function fmt(v, u) {
    if (v == null) return "—";
    var a = Math.abs(v), d = u === "%" ? (a < 10 && Math.round(a * 100) % 10 ? 2 : 1) : u === "개월" || (a < 100 && v % 1) ? (a < 10 ? 2 : 1) : 0;
    if (/^억/.test(u) && a < 100) d = 2;
    if (+v.toFixed(d) === 0) v = 0;      // 「-0.0」 대신 「0.0」
    return v.toLocaleString("ko-KR", { minimumFractionDigits: d, maximumFractionDigits: d });
  }
  function mtable(ch, rows, big) {   // 표 차트(table:1, 2026-11-16 사용자 — 월차 24개월 표) — 행 = 달(최신 위), 열 = cols[{k,l,u}]
    var cols = ch.cols || [];
    rows = rows.filter(function (r) { return cols.some(function (c) { return n(r[c.k]) != null; }); }).slice(-(ch.last || 24));
    if (!rows.length) return "";
    function cell(c, v) {
      var cl = c.yoy100 && v != null ? (v > 100 ? " up" : v < 100 ? " dn" : "") : c.yoy && v != null ? (v > 0 ? " up" : v < 0 ? " dn" : "") : "";
      return '<td class="n' + cl + '">' + (v == null ? "—" : esc(c.yoy100 || c.u === "%" ? fx(v, !c.yoy100 && Math.abs(v) < 10 && Math.round(Math.abs(v) * 100) % 10 ? 2 : 1) : fmt(v, c.u))) + "</td>";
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
          return '<td class="n' + cl + '">' + (v == null ? "—" : esc(c.yoy100 || c.u === "%" ? fx(v, !c.yoy100 && Math.abs(v) < 10 && Math.round(Math.abs(v) * 100) % 10 ? 2 : 1) : fmt(v, c.u))) + "</td>";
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
  var FIN = /^(sales|op|gp|sga|net|ord|opm|gpm|npm|sgar|(sales|op|gp|sga|net|ord)_yoy)$/;   // 10년 분기 자료로 채워지는 열
  function trim(ch, rows) {   // 앞쪽을 10년으로 늘린 표에서, 이 그래프의 주인공 값이 시작되는 곳부터
    var bars = ch.bars || [], all = bars.concat(ch.lines || []), own = bars.length ? bars : all.filter(function (s) { return !FIN.test(s.k); });
    if (!own.length) own = all;
    for (var i = 0; i < rows.length; i++) if (own.some(function (s) { return n(rows[i][s.k]) != null; })) return rows.slice(i);
    return [];
  }
  /* 분기별 매출 비중은 늘 꺾은선(2026-12-22 사용자) — 분기 매출을 부문별로 쌓은 막대는 비중(%)으로 바꿔 선으로, 비중(%) 막대도 선으로. 금액은 마우스 올리면 나온다.
     수주·이익·차입·인원처럼 매출이 아닌 것, 음수가 있는 것은 그대로.
     더해서 전체가 되지 않는 묶음(목표와 실제, 전체와 그중 일부, 새 기준과 옛 기준 …)도 비중이 아니므로 금액 그대로(2026-12-28) */
  function apart(ch, b, rows) {
    var L = b.map(function (s) { return s.l || ""; });
    if (/목표|(^|[^송배])전망|예상|가이던스|증감|구입비|남은 계약|남은 이행|잡지 않은|앞으로 받을/.test(ch.t || "")) return true;
    if (L.some(function (l) { return /목표|(^|[^송배])전망|예상|가이던스|실제|하단|상단|아래쪽|위쪽|상한|하한|전체|전 세계|그중|총매출|새 주문|연료비|^(새|옛) 기준$|\(20\d\d/.test(l) || /포함\)/.test(l) && !/기타/.test(l); })) return true;
    // 한 줄이 나머지의 합이면 합계 줄이 섞인 것
    var full = rows.filter(function (r) { return b.every(function (s) { return n(r[s.k]) != null; }); });
    return b.length > 2 && full.length > 3 && b.some(function (s) {
      return full.every(function (r) { var o = 0; b.forEach(function (z) { if (z !== s) o += n(r[z.k]); }); return o > 0 && Math.abs(n(r[s.k]) - o) <= o * 0.02; });
    });
  }
  function mix(ch, rows) {
    var b = ch.bars || [], xk = ch.x || "x", q = rows.filter(function (r) { return /^\d\d\.\dQ/.test(String(r[xk])); }).length;   // gap = 값이 없는 분기(빈칸으로 자리만)
    if (!b.length || q < 3 || q < rows.length / 2) return null;
    if (b.every(function (s) { return s.u === "%"; })) return /비중|구성비/.test(ch.t || "") && !(ch.lines || []).length ? [Object.assign({}, ch, { bars: null, stack: 0, mix: 1, lines: b }), rows] : null;
    var w = (ch.t || "") + (ch.stack ? "" : " " + (ch.def || ""));
    if (b.length < 2 || (ch.lines || []).length || !/엔|원|달러/.test(b[0].u || "") || b.some(function (s) { return s.u !== b[0].u; })) return null;
    if (/수주|차입|부채|이익|비용|원가|현금|자산|선급|EBITDA/.test(w) || !(ch.stack || /매출/.test(w)) || rows.some(function (r) { return b.some(function (s) { return n(r[s.k]) < 0; }); }) || apart(ch, b, rows)) return null;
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
    rows = trim(ch, rows.filter(function (r) { return r.gap || bars.concat(lines).some(function (s) { return n(r[s.k]) != null; }); }));
    if (!rows.length) return "";
    if (bars.length && lines.length && bars.every(function (b) { return b.f; })) { bars = []; lines = lines.map(function (l) { return Object.assign({}, l, { r: 0 }); }); }   // 이익률 그래프 — 뒤에 옅게 깔던 매출 막대는 뺀다(매출 그래프가 따로 있다)
    var left = lines.filter(function (l) { return !l.r; }), top = lines.filter(function (l) { return l.r; });
    if (!bars.length && !left.length) { left = top.filter(function (l) { return l.u === top[0].u; }); top = top.filter(function (l) { return left.indexOf(l) < 0; }); }
    var u0 = (bars[0] || left[0]).u, off = left.filter(function (l) { return l.u !== u0; }); left = left.filter(function (l) { return l.u === u0; }); top = off.concat(top);   // 단위가 다른 선은 위 칸으로
    var ser = function (s, ln) { return { n: s.l, u: s.u || "", yoy: s.yoy, au: s.amt, v: rows.map(function (r) { return ln && r.plan && !s.plan ? null : n(r[s.k]); }), amt: s.amt ? rows.map(function (r) { return n(r[s.k + "$"]); }) : null }; };   // 계획 칸에는 선을 잇지 않는다
    return GS.fig({ key: ch.key, hi: ch.hi, tall: ch.tall, t: ch.t, def: ch.def, src: ch.src, big: big, stack: ch.stack, min: ch.min, max: ch.max, base: u0 === "전년=100" ? 100 : null,
      cats: rows.map(function (r) { var x = String(r[xk]) + (ch.xs || ""); return { x: x, e: r.e, gap: r.gap, est: r.plan ? (/목표|예상|예측|추정/.exec(x) || [ch.mutedL || "계획"])[0] : ch.muted && r[ch.muted] ? ch.mutedL || "중간" : null }; }),
      bars: bars.map(function (s) { return ser(s); }), lines: left.map(function (s) { return ser(s, 1); }), top: top.map(function (s) { return ser(s, 1); }) });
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
    a.forEach(function (r) { var p = by[+String(r.x).slice(0, 4) - 1] || {}; if (r.sales_yoy == null) r.sales_yoy = rate(r.sales, p.sales); if (r.op_yoy == null) r.op_yoy = rate(r.op, p.op); if (r.net_yoy == null && r.net != null) r.net_yoy = rate(r.net, p.net); if (r.opm == null && r.op != null && r.sales > 0) r.opm = r1(r.op / r.sales * 100); });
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
  /* 설명회 자료를 기다리는 회사 — 언제 나오는지(tools/kd_due.py 가 날마다 만듦) */
  var DUE;
  function wait(el, c) {
    DUE = DUE || fetch("data/jp/kd_due.json", { cache: "no-cache" }).then(function (r) { return r.ok ? r.json() : {}; }).catch(function () { return {}; });
    DUE.then(function (d) {
      var x = (d.items || {})[c], h = el.querySelector(".dsec .hint"); if (!x || x.st !== "대기" || !x.due || !h) return;
      h.textContent += " · " + x.q + " 설명회 자료 " + +x.due.slice(5, 7) + "/" + +x.due.slice(8) + " 예정(나오면 " + x.last + "에서 이어서 갱신)";
    });
  }
  /* 영업이익 그래프에는 늘 영업이익률을 같이(2026-12-24 사용자) — 부문 이익은 이름이 짝이 되는 부문 매출이 자료에 있을 때만. 새 회사도 자동 */
  function margins(doc) {
    var PF = /(영업이익|사업이익|부문 ?이익|세그먼트 ?이익|이익)$/, cut = function (t) { return String(t || "").replace(/\([^)]*\)$/, "").trim(); };
    var base = function (t) { return t.replace(/\s|분기|연간|사업|부문|세그먼트/g, ""); }, S = {}, T = doc.tables || {};
    (doc.charts || []).forEach(function (c) { var b = c.bars || [], t = cut(c.t); if (b.length === 1 && /매출액?$/.test(t)) S[c.d + "|" + base(t.replace(/매출액?$/, ""))] = b[0]; });
    (doc.charts || []).forEach(function (c) {
      var b = c.bars || [], t = cut(c.t), L = c.lines || [], P, s;
      if (c.table || c.map || L.some(function (l) { return /률/.test(l.l || ""); }) || /총이익|순이익|경상|투자이익|공헌|1인당|1명당|세전|증감|률/.test(t)) return;
      if (b.length === 1 && PF.test(t)) { P = b[0]; var B = base(t.replace(PF, "")); s = /^(코어|조정|Non-GAAP)?$/.test(B) && T[c.d] ? { k: "sales", u: P.u } : S[c.d + "|" + B]; }
      else if (b.length === 2 && !L.length && /매출/.test(b[0].l || "") && /이익/.test(b[1].l || "") && !/매출/.test(b[1].l)) { s = b[0]; P = b[1]; }
      if (!P || !s || s.u !== P.u || s.k === P.k) return;
      var m = "_m_" + P.k, N = 0; (T[c.d] || []).forEach(function (r) { if (r[m] == null && r[s.k] > 0 && n(r[P.k]) != null) r[m] = Math.round(r[P.k] / r[s.k] * 1000) / 10; if (r[m] != null) N++; });
      if (N > 1) c.lines = L.filter(function (l) { return !/_yoy$|YoY|전년/.test(l.k + l.l); }).concat([{ k: m, l: /영업|사업/.test(t) ? "영업이익률" : "이익률", u: "%", yoy: 0, r: 1 }]);
    });
  }
  function isPerf(c) { return (c.d === "q" || c.d === "a") && PT.test(c.t || "") && !c.table && !c.map; }
  /* 매출액·영업이익 그래프(분기·연간) — 분기 재무제표(cofin.js)가 그려질 때마다 같이. 자료 파일이 없는 회사·한국·미국도 똑같이 나온다 */
  function perf(el, c, rows, opt) {
    if (el) { var old = PERF[c] || {}; PERF[c] = { el: el, rows: rows, opt: opt || {}, a: old.a, as: old.as }; }
    var P = PERF[c]; if (!P || !P.el.isConnected) return;
    if (P.opt.m === "jp" && !Y10) y10().then(function () { perf(null, c); });
    var o = P.opt, u = o.unit || "억엔", op = "영업이익", src = o.src || "분기 재무제표와 같음", d = DOC[c], act = P.rows.filter(function (r) { return !r.plan; });
    var q = act.map(function (r) { return { x: r.p, e: r.e, sales: r.s, op: r.o, sales_yoy: r.ys, op_yoy: r.yo, net: r.n, net_yoy: r.yn, opm: r.s > 0 && r.o != null ? Math.round(r.o / r.s * 1000) / 10 : null }; }), a = P.a || (d && (d.tables.a || []).length ? d.tables.a : o.m === "jp" && Y10 ? front(years(act), Y10[c]) : years(act)), cut = a.some(function (r) { return r.plan; });
    var mk = function (t, k, yk, yl, tb, yoy) { var y = tb === a; return { t: t, tall: !o.ob, key: (o.m || "jp") + ":" + c, d: y ? "a" : "q", bars: [{ k: k, l: k === "op" ? op : k === "net" ? "순이익" : "매출액", u: u }], lines: [{ k: yk, l: yl, u: "%", yoy: yoy, r: 1 }], muted: y && cut ? "plan" : null, src: y && P.as ? P.as : src + (y && !d ? " · 분기 넷을 더한 값" : ""), _r: tb }; };
    var L = [mk("분기 매출액", "sales", "sales_yoy", "전년 대비", q, 1), mk("분기 " + op, "op", "opm", op + "률", q, 0)];   // 영업이익 그래프에는 늘 영업이익률(2026-12-24 사용자) — 전년 대비는 머리글에 자동으로
    if (a.length > 1) L.push(mk("연간 매출액", "sales", "sales_yoy", "전년 대비", a, 1), mk("연간 " + op, "op", "opm", op + "률", a, 0));
    if (o.ob) L = L.map(function (c2) { return c2.bars[0].k !== "op" ? c2 : c2.d === "a" ? mk("연간 순이익", "net", "net_yoy", "전년 대비", a, 1) : mk("분기 순이익", "net", "net_yoy", "전년 대비", q, 1); });   // 영업이익을 공시하지 않는 미국 회사 — 세전이익 대신 순이익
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
  function own(S, name) {   // KD.fig — 행 표 없이 바로 그리는 그래프(월차 등)에 확대 단추
    var h = GS.fig(S); if (!h || !window.ZOOM) return h; var id = REG.push({ S: S, name: name || "" }) - 1;
    return h.replace(/^<figure class="/, '<figure data-z="' + id + '" class="').replace("</figure>", '<button type="button" class="kd-zoom" title="크게 보고 이미지로 복사">확대</button></figure>');
  }
  function live(ch, rows) {   // 그래프에 실제로 그려지는 행(확대 창 기간 단추가 세는 것)
    var s = (ch.bars || []).concat(ch.lines || [], ch.cols || []);
    rows = rows.filter(function (r) { return r.gap || !(ch.noplan && r.plan) && s.some(function (x) { return n(r[x.k]) != null; }); });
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
    ZOOM.open(figs.map(function (f) { var o = REG[+f.dataset.z], w = who || o.name; if (o.S) return { t: (w ? w + " · " : "") + o.S.t, html: function () { return GS.fig(Object.assign({}, o.S, { big: 1 })); } }; return { t: (w ? w + " · " : "") + o.ch.t, cls: o.ch.table ? "tbl" : "", rng: spans(o.ch, live(o.ch, o.rows)), html: function (k) { return k ? chart(o.ch.table ? Object.assign({}, o.ch, { last: k }) : o.ch, live(o.ch, o.rows).slice(-k), 1) : chart(o.ch, o.rows, 1); }, after: bindTip }; }), figs.indexOf(me));
  });

  function annualTable(doc) {   // 분기 표와 같은 항목·틀(app.js FTABLE)
    var a = (doc.tables || {}).a || [];
    if (!a.length || !window.FTABLE) return "";
    var lastAct = -1; a.forEach(function (r, i) { if (!r.plan) lastAct = i; });
    // 빈 판관비 = 매출총이익 − 영업이익. 미국 회사는 연구개발비를 따로 내므로, 연구개발비가 있으면 섞이지 않게 채우지 않는다
    var rd = doc.m === "us" && ((doc.tables || {}).y || []).some(function (r) { return n(r.rnd) > 0; });
    var cols = a.map(function (r, i) {
      var p = a[i - 1], op = n(r.op), pop = p ? n(p.op) : null, gp = n(r.gp);
      return { p: r.x, plan: !!r.plan, now: i === lastAct, d: r, s: n(r.sales), g: gp, op: op, ni: n(r.net),
        sg: n(r.sga) != null ? n(r.sga) : !rd && gp != null && op != null ? gp - op : null,
        sy: n(r.sales_yoy), oy: n(r.op_yoy) != null ? n(r.op_yoy) : op != null && pop > 0 ? (op / pop - 1) * 100 : null };
    });
    return '<div class="dsec"><span>연간 재무제표</span><span class="hint">' + (doc.m === "us" ? (doc.unit || "금액 억달러").replace("금액 ", "") + " · 회계연도" : "억엔 · 옅은 열 = 회사 계획") + '</span>' + (window.COFIN ? COFIN.btn() : "") + "</div>" + window.FTABLE(cols, { unit: doc.m === "us" ? (doc.unit || "금액 억달러").replace("금액 ", "") : "억엔", det: doc.annual_detail }) +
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
  function draw(doc, keyEl, mainEl, opt) {
    var T = doc.tables || {}, charts = (doc.charts || []).filter(function (c) { return !(opt && opt.nomo && c.table && /월차|24개월/.test(c.t || "")); }).map(function (c) { return Object.assign({ key: (opt.m || "jp") + ":" + opt.c }, c); });   // 월차 탭 창: 위에 이미 24개월 표가 있어 KD 월차 표는 뺌(2026-12-11 사용자: 왜 두 개)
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
      '<details class="kd-rule"><summary>차트 원칙</summary><p>금액·개수는 파란 막대, 가장 최근 칸만 노랑. 계획·추정은 점선 막대. 비율·비중·성장률은 꺾은선이고 비중은 선 끝에 이름과 값을 적는다. 전년 대비·이익률은 확대하면 위 칸 흰 선으로 나온다. 가장 최근 칸 아래 괄호는 발표일. 「이슈체크」를 켜면 주가가 10% 넘게 뛴 이유 가운데 기사로 확인한 것이 표시된다.</p></details>';
    [keyEl, mainEl].forEach(bindTip);
    if (window.JPMAP) mainEl.querySelectorAll(".kd-rmap").forEach(function (b) { window.JPMAP.embed(b, b.getAttribute("data-code")); });   // 실제 일본 지도(2026-12-16 사용자: 고퀄로, 가로 다 쓰고 정보는 밑에)
    [keyEl, mainEl].forEach(function (el) { if (el) el.querySelectorAll(".kd-tblh .kd-tw").forEach(function (w) { w.scrollLeft = w.scrollWidth; }); });   // 월차 표는 최신 달(오른쪽)부터 보이게
    mainEl.querySelectorAll(".ftw,.kdq-w").forEach(function (tw) { tw.scrollLeft = tw.scrollWidth; });
  }

  window.KD = {
    perf: perf, annual: annual, chart: chart, extend: extend, fig: own,
    mount: function (c, keyEl, mainEl, opt) {
      if (!keyEl && !mainEl) return;
      var m = (opt && opt.m) || "jp", dir = "data/" + m + "/kd/";   // 미국(2026-12-23) = data/us/kd — tools/us_kd.py, 10년치가 파일에 다 들어 있음
      var idx = CACHE["_" + m] || (CACHE["_" + m] = fetch(dir + "index.json", { cache: "no-cache" }).then(function (r) { return r.ok ? r.json() : {}; }).catch(function () { return {}; }));
      var p = CACHE[c] || (CACHE[c] = idx.then(function (ix) {   // 자료 있는 회사만 부름(없는 회사는 404 없이 조용히 빠짐)
        if (!ix[c]) throw new Error("none");
        return fetch(dir + encodeURIComponent(c) + ".json?v=" + encodeURIComponent(ix[c]), { cache: "no-cache" }).then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); });
      }));
      p.then(function (doc) {
        if (m !== "jp") return Object.assign({ m: m }, doc);
        // 10년 분기 파일이 있으면 앞을 늘린다 — 새로 넣는 회사도 자동
        return (window.COFIN && COFIN.q10 ? COFIN.q10("jp", c) : Promise.resolve(null)).then(function (d) { return y10().then(function (y) { return k10(c).then(function (x) { return (d && d.q && d.q.length) || x ? extend(doc, (d && d.q) || [], y[c], x) : doc; }); }); });
      }).then(function (doc) { DOC[c] = doc; margins(doc); perf(null, c); draw(doc, keyEl, mainEl, Object.assign({ c: c }, opt)); if (m === "jp" && mainEl) wait(mainEl, c);
        if (opt && opt.nomo && keyEl && (doc.tables.q || []).length) {   // 월차 창에는 분기 재무제표가 없어 여기서 그린다
          var g = document.createElement("div"); g.className = "cf-g"; keyEl.parentNode.insertBefore(g, keyEl);
          perf(g, c, doc.tables.q.filter(function (r) { return !r.plan; }).map(function (r) { return { p: r.x, s: r.sales, o: r.op, ys: r.sales_yoy, yo: r.op_yoy }; }), { name: doc.n, src: "결산단신" });
        } }).catch(function () { if (keyEl) keyEl.remove(); if (mainEl) mainEl.remove(); });
    },
  };
})();
