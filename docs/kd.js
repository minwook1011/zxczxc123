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
  function blab(v) {   // 막대 데이터 라벨 — 짧게(1.2만 이상 k, 100 미만 소수 1자리)
    var a = Math.abs(v);
    if (a >= 10000) return (v / 1000).toFixed(1).replace(/\.0$/, "") + "k";
    if (a >= 100 || v % 1 === 0) return Math.round(v).toLocaleString("ko-KR");
    return v.toFixed(1);
  }
  function yoyTxt(v) { return (v > 0 ? "+" : v < 0 ? "−" : "") + (Math.abs(v) >= 1000 ? (Math.round(Math.abs(v) / 100) / 10) + "k" : Math.round(Math.abs(v))) + "%"; }
  function nice(max) {
    if (max <= 0) return 1;
    var p = Math.pow(10, Math.floor(Math.log10(max))), m = max / p;
    return (m <= 1 ? 1 : m <= 2 ? 2 : m <= 2.5 ? 2.5 : m <= 5 ? 5 : 10) * p;
  }
  function axisTxt(v, u) { var a = Math.abs(v); return (a >= 10000 ? Math.round(v / 1000) + "k" : a >= 1000 ? (v / 1000).toFixed(a >= 10000 ? 0 : 1).replace(/\.0$/, "") + "k" : fmt(v, a < 10 ? u : "")) + (u === "%" ? "%" : ""); }

  function mtable(ch, rows) {   // 표 차트(table:1, 2026-11-16 사용자 — 월차 24개월 표) — 행 = 달(최신 위), 열 = cols[{k,l,u}]
    var cols = ch.cols || [];
    rows = rows.filter(function (r) { return cols.some(function (c) { return n(r[c.k]) != null; }); }).slice(-(ch.last || 24));
    if (!rows.length) return "";
    function cell(c, v) {
      var cl = c.yoy100 && v != null ? (v > 100 ? " up" : v < 100 ? " dn" : "") : c.yoy && v != null ? (v > 0 ? " up" : v < 0 ? " dn" : "") : "";
      return '<td class="n' + cl + '">' + (v == null ? "—" : esc(c.yoy100 || c.u === "%" ? v.toFixed(1) : fmt(v, c.u))) + "</td>";
    }
    if (/^\d{2}\.\d{2}$/.test(rows[0].x)) {   // 월차: 달을 가로(열, 최신 오른쪽), 항목을 세로(행)로 (2026-11-16 사용자)
      var hc = cols.filter(function (c) { return rows.some(function (r) { return n(r[c.k]) != null; }); });
      return '<figure class="kd-fig kd-tbl kd-tblh"><figcaption><b>' + esc(ch.t) + "</b><span>" + esc(ch.cap || "최신 달 오른쪽 · " + rows.length + "개월 · " + hc.length + "개 항목") + "</span></figcaption>" +
        (ch.def ? '<p class="kd-def">' + esc(ch.def) + "</p>" : "") +
        '<div class="kd-tw"><table><thead><tr><th>항목</th>' + rows.map(function (r) { return "<th>" + esc(r.x) + "</th>"; }).join("") + "</tr></thead><tbody>" +
        hc.map(function (c) {
          return '<tr><th class="kd-rh">' + esc(c.l) + (c.u ? "<small>" + esc(c.u) + "</small>" : "") + "</th>" + rows.map(function (r) { return cell(c, n(r[c.k])); }).join("") + "</tr>";
        }).join("") + "</tbody></table></div>" +
        '<p class="kd-src">출처: ' + esc(ch.src || "") + "</p></figure>";
    }
    rows = rows.reverse();
    return '<figure class="kd-fig kd-tbl"><figcaption><b>' + esc(ch.t) + "</b><span>" + esc(ch.cap || (/^\d{2}\.\d{2}$/.test(rows[0].x) ? "최신 달 위 · " + rows.length + "개월" : rows.length + "개 항목")) + "</span></figcaption>" +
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
  function chart(ch, rows) {
    if (ch.map) return jpmap(ch, rows);
    if (ch.table) return mtable(ch, rows);
    var xk = ch.x || "x", bars = ch.bars || [], lines = ch.lines || [];
    if (ch.noplan) rows = rows.filter(function (r) { return !r.plan; });
    if (lines.length && rows.some(function (r) { return r.plan; }))   // 회사 계획 행에는 꺾은선을 잇지 않는다(실적만 선, 계획은 옅은 막대 — 2026-11-16 사용자)
      rows = rows.map(function (r) { if (!r.plan) return r; var o = {}; for (var k in r) o[k] = r[k]; lines.forEach(function (l) { if (!l.plan) o[l.k] = null; }); return o; });
    rows = rows.filter(function (r) { return bars.concat(lines).some(function (s) { return n(r[s.k]) != null; }); });
    var W = 440, H = 200, L = 34, R = lines.some(function (s) { return s.r; }) ? 36 : 10, T = 22, B = 24, nn = rows.length;
    if (!nn) return "";
    var left = lines.filter(function (s) { return !s.r; }), right = lines.filter(function (s) { return s.r; });
    var lv = [];
    rows.forEach(function (r) {
      if (ch.stack) lv.push(bars.reduce(function (s, b) { return s + (n(r[b.k]) || 0); }, 0));
      else bars.forEach(function (b) { var v = n(r[b.k]); if (v != null) lv.push(v); });
      left.forEach(function (s) { var v = n(r[s.k]); if (v != null) lv.push(v); });
    });
    var split = bars.length && right.length && !ch.max;   // 막대 + 오른쪽 꺾은선: 막대는 아래, 선은 위
    var lmin = Math.min(0, Math.min.apply(null, lv)), lmax = ch.max || nice(Math.max.apply(null, lv) * (split ? 1.55 : 1.12));
    if (lmin < 0) lmin = -nice(-lmin);
    /* 2026-12-11 사용자: 0~200 축이라 일자로 보이는 차트를 다 고침 — 꺾은선만 있는 차트는 값 범위에 맞추고(100 기준 전년비 포함),
       막대도 값이 위쪽에 몰려(최소 ÷ 최대 > 0.6) 차이가 안 보이면 축 아래를 올린다. 축 눈금에 시작값을 적어 둔다 */
    var lo0 = Math.min.apply(null, lv), hi0 = Math.max.apply(null, lv), auto = false;
    if (ch.min == null && !ch.max && lv.length && !split) {
      if (!bars.length) { var pd = (hi0 - lo0) * 0.18 || Math.abs(hi0) * 0.05 || 1; lmin = lo0 - pd; lmax = hi0 + pd; auto = true; }
      else if (!ch.stack && lo0 > 0 && lo0 / hi0 > 0.6) { lmin = Math.max(0, lo0 - (hi0 - lo0) * 0.8); lmax = hi0 + (hi0 - lo0) * 0.25; auto = true; }
    }
    if (ch.min != null) lmin = ch.min;   // 0에서 시작하면 납작해지는 선(환율 등) — 축 아래 끝을 직접 지정
    if (lmax <= lmin) lmax = lmin + 1;
    var rv = []; rows.forEach(function (r) { right.forEach(function (s) { var v = n(r[s.k]); if (v != null) rv.push(Math.min(v, 300)); }); });
    var rmin = Math.min(0, Math.min.apply(null, rv.concat([0]))), rmax = Math.max.apply(null, rv.concat([10])); var pad = (rmax - rmin) * 0.15; rmax += pad; if (rmin < 0) rmin -= pad;
    if (rv.length) {   // 오른쪽 축도 값 범위에 맞춤(2026-12-11 — 전년비 100 안팎이 0~200 축에서 납작하던 것)
      var rlo = Math.min.apply(null, rv), rhi = Math.max.apply(null, rv), rp = (rhi - rlo) * 0.18 || Math.abs(rhi) * 0.05 || 2;
      rmin = rlo - rp; rmax = rhi + rp;
    }
    if (split) rmin -= (rmax - rmin) * 0.9;   // 선을 위쪽 절반에
    var bw = (W - L - R) / nn, x = function (i) { return L + bw * i + bw / 2; };
    var yl = function (v) { return T + (H - T - B) * (1 - (v - lmin) / (lmax - lmin)); };
    var yr = function (v) { return T + (H - T - B) * (1 - (Math.min(v, 300) - rmin) / (rmax - rmin)); };
    var unitL = (bars[0] || left[0] || {}).u || "";
    var g = "";
    (auto ? [0, 0.5, 1] : [0.5, 1]).forEach(function (f) { var v = lmin + (lmax - lmin) * f, y = yl(v); g += '<line class="kd-gl" x1="' + L + '" x2="' + (W - R) + '" y1="' + y.toFixed(1) + '" y2="' + y.toFixed(1) + '"/>' + (lv.length ? '<text class="kd-ax" x="' + (L - 4) + '" y="' + (y + 3).toFixed(1) + '" text-anchor="end">' + esc(axisTxt(v, unitL)) + "</text>" : ""); });   // 왼쪽 계열이 없으면 왼쪽 눈금 글자 없음
    // 선을 위로 올린 차트는 오른쪽 축 맨 위 값만
    if (right.length) (split ? [1] : [0, 0.5, 1]).forEach(function (f) { var v = rmin + (rmax - rmin) * f; g += '<text class="kd-ax" x="' + (W - R + 4) + '" y="' + (yr(v) + 3).toFixed(1) + '">' + Math.round(v) + "%</text>"; });
    var z = yl(Math.max(0, lmin));
    if (lmin <= 0 && lv.length) g += '<line class="kd-z" x1="' + L + '" x2="' + (W - R) + '" y1="' + z.toFixed(1) + '" y2="' + z.toFixed(1) + '"/>';
    var step = Math.max(1, Math.ceil((nn * 34) / (W - L - R)));
    var gw = bw * (ch.stack ? 0.62 : 0.74), sub = ch.stack ? gw : gw / Math.max(1, bars.length);
    rows.forEach(function (r, i) {
      var acc = 0, mut = ch.muted && r[ch.muted] ? " m" : "";
      bars.forEach(function (b, j) {
        var v = n(r[b.k]); if (v == null) return;
        var y0, y1, xx;
        if (ch.stack) { y0 = yl(acc); y1 = yl(acc + v); acc += v; xx = x(i) - gw / 2; }
        else { y0 = yl(Math.max(0, lmin)); y1 = yl(v); xx = x(i) - gw / 2 + sub * j; }   // 축 아래를 올린 차트는 축 바닥에서
        g += '<rect class="kd-b c' + b.c + (b.f ? " m" : mut) + '" x="' + (xx + (ch.stack ? 0 : 0.6)).toFixed(1) + '" y="' + Math.min(y0, y1).toFixed(1) + '" width="' + Math.max(1, sub - (ch.stack ? 0 : 1.2)).toFixed(1) + '" height="' + Math.max(0.8, Math.abs(y1 - y0)).toFixed(1) + '" rx="1.5"/>';
      });
      var lab = String(r[xk]) + (ch.xs || "");
      if ((nn - 1 - i) % step === 0) g += '<text class="kd-xl" x="' + x(i).toFixed(1) + '" y="' + (H - 8) + '">' + esc(lab.length > 7 && ch.x ? lab.slice(0, 7) : lab) + "</text>";
    });
    if (bars.length && !ch.stack) {   // 막대 데이터 라벨 — 칸이 좁으면 첫 계열(민트)만, 옅은 막대는 빼고
      var wide = sub >= 19;
      rows.forEach(function (r, i) {
        bars.forEach(function (b, j) {
          var v = n(r[b.k]); if (v == null || b.f || (!wide && j > 0)) return;
          var cx = wide ? x(i) - gw / 2 + sub * j + sub / 2 : x(i) - gw / 2 + sub / 2;
          var bt = blab(v), lw = String(bt).length * 4.9 + 2, ty = yl(Math.max(0, v));
          if ((wide ? sub : gw) >= lw) g += '<text class="kd-bl' + (wide || bars.length === 1 ? "" : " sm") + '" x="' + cx.toFixed(1) + '" y="' + (ty - 3.5).toFixed(1) + '">' + esc(bt) + "</text>";
          else {   // 칸이 글자보다 좁으면 세로로(2026-12-16 사용자: 숫자 겹침 — 숫자는 지우지 말고) — 막대 안에 들어가면 안에, 아니면 위에
            var bh = yl(Math.max(0, lmin)) - ty, inb = v > 0 && bh >= lw + 4, yy = inb ? ty + 3 : ty - 3;
            g += '<text class="kd-bl v' + (inb ? " in" : "") + '" x="' + (cx + 3).toFixed(1) + '" y="' + yy.toFixed(1) + '" transform="rotate(-90 ' + (cx + 3).toFixed(1) + " " + yy.toFixed(1) + ')">' + esc(bt) + "</text>";
          }
        });
      });
    }
    var lastLab = [];   // 꺾은선은 최신 값만 글자로(2026-11-16 사용자) - 나머지는 마우스를 올리면 값 상자로
    lines.forEach(function (s) {
      var y = s.r ? yr : yl, pts = [];
      rows.forEach(function (r, i) { var v = n(r[s.k]); if (v != null) pts.push([x(i), v, i]); });
      if (pts.length > 1) g += '<polyline class="kd-l c' + s.c + '" points="' + pts.map(function (p) { return p[0].toFixed(1) + "," + y(p[1]).toFixed(1); }).join(" ") + '"/>';
      pts.forEach(function (p, k) {
        g += '<circle class="kd-d c' + s.c + '" cx="' + p[0].toFixed(1) + '" cy="' + y(p[1]).toFixed(1) + '" r="3.2"/>';
        if (k === pts.length - 1) lastLab.push({ c: s.c, x: p[0], y: y(p[1]) - 7, t: s.yoy ? yoyTxt(p[1]) : fmt(p[1], s.u) + (s.u === "%" ? "%" : "") });
      });
    });
    lastLab.sort(function (a, b) { return a.y - b.y; });   // 끝 글자끼리 겹치지 않게 11px 씩 벌린다
    for (var li = 1; li < lastLab.length; li++) if (lastLab[li].y - lastLab[li - 1].y < 11) lastLab[li].y = lastLab[li - 1].y + 11;
    lastLab.forEach(function (o) { g += '<text class="kd-lt c' + o.c + '" x="' + o.x.toFixed(1) + '" y="' + Math.max(9, o.y).toFixed(1) + '">' + esc(o.t) + "</text>"; });
    rows.forEach(function (r, i) {   // 칸마다 마우스 올리면 값 상자(kd-tip) - 계열마다 한 줄씩 색 표시와 함께
      var t = "<b>" + esc(String(r[xk]) + (ch.xs || "")) + "</b>" + bars.map(function (s) { return [s, 0]; }).concat(lines.map(function (s) { return [s, 1]; })).map(function (z) {
        var s = z[0], v = n(r[s.k]); if (v == null) return "";
        return '<span><i class="kd-sw ' + (z[1] ? "ln " : "") + "c" + s.c + '"></i>' + esc(s.l) + " <em>" + esc(s.yoy ? yoyTxt(v) : fmt(v, s.u) + (s.u ? " " + s.u : "")) + "</em></span>";
      }).join("");
      g += '<rect class="kd-hit" x="' + (L + bw * i).toFixed(1) + '" y="' + T + '" width="' + bw.toFixed(1) + '" height="' + (H - T - B) + '" data-tip="' + esc(t) + '"/>';
    });
    var leg = bars.map(function (b) { return '<i class="kd-sw c' + b.c + (b.f ? " m" : "") + '"></i>' + esc(b.l) + (b.u ? "(" + esc(b.u) + ")" : ""); })
      .concat(lines.map(function (s) { return '<i class="kd-sw ln c' + s.c + '"></i>' + esc(s.l) + (s.u && !s.yoy ? "(" + esc(s.u) + ")" : s.yoy ? "(%)" : ""); }));
    if (ch.muted) leg.push('<i class="kd-sw c0 m"></i>회사 계획');
    return '<figure class="kd-fig"><figcaption><b>' + esc(ch.t) + "</b><span>" + leg.join(" ") + "</span></figcaption>" +
      (ch.def ? '<p class="kd-def">' + esc(ch.def) + "</p>" : "") +
      '<svg viewBox="0 0 ' + W + " " + H + '" role="img" aria-label="' + esc(ch.t) + '">' + g + "</svg>" +
      '<p class="kd-src">출처: ' + esc(ch.src || "") + "</p></figure>";
  }

  function quarterTable(doc) {   // 최근 12분기 재무제표(2026-11-16 사용자) — 2단계 리포트 맨 위 표(build_deep.py _fs_table)와 같은 모양
    var q = ((doc.tables || {}).q || []).filter(function (r) { return !r.plan && n(r.sales) != null; }).slice(-12);
    if (!q.length) return "";
    var by = {}; ((doc.tables || {}).q || []).forEach(function (r) { by[r.x] = r; });
    function prev(x) { var m = /^(\d+)\.(\d)Q$/.exec(x || ""); return m ? by[(+m[1] - 1) + "." + m[2] + "Q"] : null; }
    function yo(r, k) { if (n(r[k + "_yoy"]) != null) return n(r[k + "_yoy"]); var b = prev(r.x), a = n(r[k]), c = b ? n(b[k]) : null; return a != null && c != null && c > 0 ? (a / c - 1) * 100 : null; }
    function mg(r, k) { var a = n(r[k]), s = n(r.sales); return a != null && s ? a / s * 100 : null; }
    var rows = [["매출액", function (r) { return n(r.sales); }, "num", "mj"], ["YoY", function (r) { return yo(r, "sales"); }, "yoy", "g"],
      ["매출총이익", function (r) { return n(r.gp); }, "num", "sep"], ["GPM", function (r) { return mg(r, "gp"); }, "pct", "g"],
      ["영업이익", function (r) { return n(r.op); }, "num", "mj sep"], ["OPM", function (r) { return mg(r, "op"); }, "pct", "g"], ["YoY", function (r) { return yo(r, "op"); }, "yoy", "g"],
      ["순이익", function (r) { return n(r.net); }, "num", "mj sep"], ["YoY", function (r) { return yo(r, "net"); }, "yoy", "g"]];
    var last = q.length - 1, cur = function (i) { return i === last ? " cur" : ""; };
    var pc = function (v, sg) { return v == null ? "—" : (sg && v > 0 ? "+" : v < 0 ? "−" : "") + Math.abs(v).toFixed(1) + "%"; };
    var head = '<tr class="curl"><th></th>' + q.map(function (r, i) { return i === last ? '<th class="curt">이번 실적' + (r.pub ? "(" + esc(r.pub) + ")" : "") + "</th>" : "<th></th>"; }).join("") + "</tr>" +
      "<tr><th>억엔</th>" + q.map(function (r, i) { return '<th class="' + cur(i).trim() + '">' + esc(r.x) + (r.span ? '<small class="qs">' + esc(r.span) + "</small>" : "") + (r.pub ? '<small class="qp">발표 ' + esc(r.pub) + "</small>" : "") + "</th>"; }).join("") + "</tr>";
    var major = "", body = "";
    rows.forEach(function (sp) {
      if (sp[2] === "num") major = sp[0];
      var vals = q.map(sp[1]); if (vals.every(function (v) { return v == null; })) return;
      body += '<tr class="' + sp[3] + '"><td>' + esc(sp[0]) + "</td>" + vals.map(function (v, i) {
        var t = sp[2] === "num" ? fmt(v, "억엔") : pc(v, sp[2] === "yoy"), ring = i === last && sp[2] === "yoy" && (major === "매출액" || major === "영업이익") && v != null;
        var tone = sp[2] === "yoy" && v != null ? (v > 0 ? " up" : v < 0 ? " dn" : "") : "";   // YoY 는 글자색(2026-12-11 사용자: 표가 안 읽힘)
        return '<td class="n' + (ring ? " hl" : "") + tone + cur(i) + '">' + esc(t) + "</td>";
      }).join("") + "</tr>";
    });
    return '<div class="dsec"><span>분기 재무제표 · 최근 ' + q.length + '분기</span><span class="hint">억엔 · 오른쪽이 최근</span></div><div class="tw kdq-w"><table class="fst kdq"><thead>' + head + "</thead><tbody>" + body + "</tbody></table></div>";
  }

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
    return '<div class="dsec"><span>연간 재무제표</span><span class="hint">억엔 · 옅은 열 = 회사 계획</span></div>' + window.FTABLE(cols, { unit: "억엔", det: doc.annual_detail }) +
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
    var T = doc.tables || {}, charts = (doc.charts || []).filter(function (c) { return !(opt && opt.nomo && c.table && /월차|24개월/.test(c.t || "")); });   // 월차 탭 창: 위에 이미 24개월 표가 있어 KD 월차 표는 뺌(2026-12-11 사용자: 왜 두 개)
    var rows = function (ch) { return T[ch.d] || []; };
    var fsc = document.getElementById("fsc"); if (fsc && keyEl && charts.some(function (c) { return c.sec === "key"; })) fsc.remove();   // 데이터 차트에 매출·영업이익이 있으면 위쪽 같은 차트는 지운다(중복, 2026-11-16 사용자)
    if (keyEl) keyEl.innerHTML = charts.filter(function (c) { return c.sec === "key"; }).map(function (c) { return chart(c, rows(c)); }).join("");
    if (!mainEl) return;
    var secs = [];
    charts.forEach(function (c) { if (c.sec !== "key" && secs.indexOf(c.sec) < 0) secs.push(c.sec); });
    mainEl.innerHTML = quarterTable(doc) + annualTable(doc) +
      '<div class="dsec"><span>데이터</span><span class="hint">' + esc(doc.latest || "") + " 자료 · " + esc(doc.unit || "") + "</span></div>" +
      secs.map(function (s) {
        return '<div class="kd-sec">' + esc(s) + '</div><div class="kd-grid">' + charts.filter(function (c) { return c.sec === s; }).map(function (c) { return chart(c, rows(c)); }).join("") + "</div>";
      }).join("") +
      '<details class="kd-rule"><summary>차트 원칙</summary><p>절댓값은 막대, 비율·성장률·비교는 꺾은선. 막대 색은 민트 → 보라 → 하늘 → 살구 → 분홍 → 버터 → 회청 순서로, 최신 값이 큰 계열부터. 꺾은선은 노랑 → 초록 → 파랑 → 빨강 → 보라 → 청록 → 회색. YoY 는 노란 선과 오른쪽 축.</p></details>';
    [keyEl, mainEl].forEach(bindTip);
    if (window.JPMAP) mainEl.querySelectorAll(".kd-rmap").forEach(function (b) { window.JPMAP.embed(b, b.getAttribute("data-code")); });   // 실제 일본 지도(2026-12-16 사용자: 고퀄로, 가로 다 쓰고 정보는 밑에)
    [keyEl, mainEl].forEach(function (el) { if (el) el.querySelectorAll(".kd-tblh .kd-tw").forEach(function (w) { w.scrollLeft = w.scrollWidth; }); });   // 월차 표는 최신 달(오른쪽)부터 보이게
    mainEl.querySelectorAll(".ftw,.kdq-w").forEach(function (tw) { tw.scrollLeft = tw.scrollWidth; });
  }

  window.KD = {
    mount: function (c, keyEl, mainEl, opt) {
      if (!keyEl && !mainEl) return;
      var idx = CACHE._idx || (CACHE._idx = fetch("data/jp/kd/index.json", { cache: "no-cache" }).then(function (r) { return r.ok ? r.json() : {}; }).catch(function () { return {}; }));
      var p = CACHE[c] || (CACHE[c] = idx.then(function (ix) {   // 자료 있는 회사만 부름(없는 회사는 404 없이 조용히 빠짐)
        if (!ix[c]) throw new Error("none");
        return fetch("data/jp/kd/" + encodeURIComponent(c) + ".json?v=" + encodeURIComponent(ix[c]), { cache: "no-cache" }).then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); });
      }));
      p.then(function (doc) { draw(doc, keyEl, mainEl, opt); }).catch(function () { if (keyEl) keyEl.remove(); if (mainEl) mainEl.remove(); });
    },
  };
})();
