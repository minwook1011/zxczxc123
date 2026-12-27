/* 「테마 스캔」 화면(2026-12-27 새로 만듦). 자료 세 가지를 읽어 바로 그린다.
     theme-scan/index.json         날짜 목록
     theme-scan/data/<날짜>.json   그날 오른 종목과 이유(형식은 tools/theme_scan/README.md)
     theme-scan/px/<날짜>.json     종목마다 3년 주간 종가(없으면 그래프 칸만 비운다)
   주소: #2026-12-04/us/sector/semi = 날짜/나라/보기/업종. 뒤쪽은 생략할 수 있어 예전 #2026-12-04 도 열린다. */
(function () {
  "use strict";
  var $ = function (id) { return document.getElementById(id); };
  var MK = [["US", "미국"], ["KR", "한국"], ["JP", "일본"]];
  /* 큰 업종 — 이름은 tools/theme_scan/sectors.json 과 똑같이, 색은 theme-scan.css 의 .s-<열쇠> */
  var SEC = [["반도체", "semi"], ["AI·소프트웨어", "soft"], ["사이버보안", "cyber"], ["IT 하드웨어", "hw"], ["통신·미디어", "tel"], ["로봇", "robot"], ["전력 인프라", "power"], ["에너지·소재", "mat"], ["방산·우주", "def"], ["산업재·건설", "ind"], ["자동차·배터리", "auto"], ["바이오·헬스케어", "bio"], ["소비재·유통", "cons"], ["금융", "fin"], ["가상자산", "coin"], ["기타", "etc"]];
  var KEY = {}, NAME = {};
  SEC.forEach(function (s) { KEY[s[0]] = s[1]; NAME[s[1]] = s[0]; });

  var days = [], IX = {}, ver = "", cache = {}, S = { d: "", m: "", v: "rank", s: "" }, V = null, tick = 0;
  var small = window.matchMedia("(max-width: 760px)");

  /* ---------- 글 다듬기 ---------- */
  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (m) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[m]; }); }
  /* 화면에 일본어를 남기지 않는다 — 자주 나오는 말은 우리말로, 나머지는 뺀다 */
  var J = "[\\u3040-\\u30ff\\u3400-\\u9fff\\uff66-\\uff9f]", JPR = new RegExp(J);
  var JW = [["株探", "카부탄"], ["みんかぶ", "민카부"], ["日本経済新聞", "닛케이"], ["日経", "닛케이"], ["Yahoo!ファイナンス", "야후 재팬"], ["フィスコ", "피스코"], ["決算短信", "결산단신"], ["業績予想修正", "실적 예상 수정"], ["公開買付け", "공개매수"], ["ストップ高", "상한가"], ["ニュース", "뉴스"], ["延会", "연회"]];
  var HJ = { "美": "미", "中": "중", "日": "일", "韓": "한", "證": "증권", "發": "발" };
  function ko(s) {
    s = String(s == null ? "" : s); if (!JPR.test(s)) return s;
    JW.forEach(function (w) { s = s.split(w[0]).join(w[1]); });
    s = s.replace(/[美中日韓證發]/g, function (c, i, a) { return JPR.test(a[i - 1] || "") || JPR.test(a[i + 1] || "") ? c : HJ[c]; });
    if (!JPR.test(s)) return s;
    return s.replace(new RegExp("\\([^()]*" + J + "[^()]*\\)", "g"), "").replace(new RegExp("「[^」]*" + J + "[^」]*」|'[^']*" + J + "[^']*'", "g"), "(일본어 이름)")
      .replace(new RegExp(J.slice(0, -1) + "々〜～]+", "g"), " ").replace(/\s{2,}/g, " ").trim();
  }
  function T(s) { return esc(ko(s)); }
  function web(u) { return /^https?:\/\//i.test(u || ""); }
  function host(u) { try { return new URL(u).hostname.replace(/^www\./, ""); } catch (e) { return "출처"; } }
  function sents(s) { return ko(s).replace(/([가-힣)]\.)\s+/g, "$1\u0001").split("\u0001").filter(Boolean); }
  function pct(n, d) { return n == null || !isFinite(n) ? "" : (n > 0 ? "+" : n < 0 ? "−" : "") + Math.abs(n).toFixed(d == null ? 1 : d) + "%"; }
  function ud(n) { return n > 0 ? "up" : n < 0 ? "dn" : ""; }
  function money(v, m) {
    var u = { US: "달러", KR: "원", JP: "엔" }[m], e = v / 1e8;
    return (e >= 1e4 ? (e / 1e4).toFixed(1) + "조" : (e >= 100 ? Math.round(e).toLocaleString("en-US") : e.toFixed(1)) + "억") + u;
  }
  function pf(v, m) {   // 주가. 미국은 소수 둘째 자리, 한국·일본은 천 이상이면 정수
    var n = +v; if (!isFinite(n)) return "";
    return n.toLocaleString("en-US", { minimumFractionDigits: m === "US" ? 2 : 0, maximumFractionDigits: m === "US" ? 2 : n < 1000 ? 1 : 0 });
  }
  function when(a, m) {
    var x = /(\d{4})\D(\d\d?)\D(\d\d?)(?:\D+(\d\d?):(\d\d))?/.exec(a || ""); if (!x) return "";
    return +x[2] + "월 " + +x[3] + "일" + (x[4] ? " " + x[4] + ":" + x[5] : "") + (m === "US" ? " 미국 동부" : "") + " 기준";
  }
  function md(d) { return +d.slice(5, 7) + "월 " + +d.slice(8) + "일"; }
  function dow(d) { return "일월화수목금토"[new Date(d + "T00:00:00Z").getUTCDay()]; }
  function corp(n) { return ko(n).replace(/,?\s+(Incorp\w*|Inc\.?|Corp\w*\.?|Company|Limited|Ltd\.?|PLC|N\.V\.|S\.A\.|AG|SE)$/i, "").replace(/,?\s+(Holdings?|Holdlings|Co\.?)$/i, "").trim() || esc(n); }

  /* ---------- 자료 → 화면 재료 ---------- */
  function build(data, px, m) {
    var sc = (data.screens || {})[m]; if (!sc) return null;
    var res = data["res_" + m] || {}, nm = res.names || {}, rows = sc.rows || [], by = {}, done = {}, L = [], cnt = {};
    var P = (px || {})[m] || {}, C = P.c || {}, D = P.d || [];
    rows.forEach(function (r) { by[r.code] = r; });
    function add(c, parent, theme, single) {
      var r = by[c], sec = KEY[parent] ? parent : "기타", t = theme || single || {}; if (!r || done[c]) return; done[c] = 1;
      L.push({ r: r, code: c, name: nm[c] ? ko(nm[c]) : corp(r.name), sec: sec, k: KEY[sec], theme: theme, single: single, note: theme && (theme.notes || {})[c] || "", tag: (theme ? t.name : t.sector) || "", px: C[c] || [], d: D });
    }
    (res.themes || []).forEach(function (t) { (t.stocks || []).forEach(function (c) { add(c, t.parent, t, null); }); });
    (res.singles || []).forEach(function (s) { add(s.code, s.parent, null, s); });
    rows.forEach(function (r) { add(r.code, "", null, null); });
    L.sort(function (a, b) { return b.r.pct - a.r.pct; });
    L.forEach(function (x) { cnt[x.k] = (cnt[x.k] || 0) + 1; });
    return { m: m, sc: sc, res: res, L: L, cnt: cnt, kw: words(L, m) };
  }
  /* 이어지는 글 안에서도 기업·섹터 이름은 업종 색으로 보이게 — 그날 나온 이름만 찾는다 */
  function words(L, m) {
    var W = {};
    L.forEach(function (x) { if (x.theme) { var w = ko(x.theme.name.split(/\s+—\s+/)[0]); if (w.length > 1) W[w] = x.k; } });
    L.forEach(function (x) { if (x.name.length > 1) W[x.name] = x.k; if (m === "US" && x.code.length > 1) W[x.code] = x.k; });
    var K = Object.keys(W).sort(function (a, b) { return b.length - a.length; }).map(function (k) { return k.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"); });
    return { W: W, re: new RegExp((K.length ? "(" + K.join("|") + ")|" : "($^)|") + "([+−-]\\d[\\d,.]*%)", "g") };
  }
  function mark(s, kw) {
    s = ko(s); var out = "", at = 0, x; kw.re.lastIndex = 0;
    while ((x = kw.re.exec(s))) {
      var w = x[0], p = s[x.index - 1] || "", n = s[x.index + w.length] || "";
      if (x[2] ? /[\d~]/.test(p) : /[가-힣A-Za-z0-9]/.test(p) || /[A-Za-z0-9]$/.test(w) && /[A-Za-z0-9]/.test(n)) continue;
      out += esc(s.slice(at, x.index)) + '<b class="' + (x[2] ? (w[0] === "+" ? "up" : "dn") : "kw s-" + kw.W[w]) + '">' + esc(w) + "</b>";
      at = x.index + w.length;
    }
    return out + esc(s.slice(at));
  }

  /* ---------- 3년 주가 그래프 ---------- */
  function pts(x) { var o = []; x.px.forEach(function (v, i) { if (v != null && x.d[i]) o.push([x.d[i], v]); }); return o; }   // 값이 있는 점만 [날짜, 값]
  function line(v, X, Y) { return v.map(function (q, i) { return (i ? "L" : "M") + X(i) + " " + Y(q); }).join(""); }
  function spark(x) {
    var p = pts(x); if (p.length < 3) return '<span class="ts-nopx">' + (p.length ? "갓 상장해 그래프가 없음" : "3년 주가 자료 없음") + "</span>";
    var w = small.matches ? 132 : 172, h = small.matches ? 48 : 62, g = 6, v = p.map(function (a) { return a[1]; }), n = v.length, hi = Math.max.apply(0, v), lo = Math.min.apply(0, v), r = hi - lo || 1, ih = v.lastIndexOf(hi);
    var X = function (i) { return +(g + i * (w - 2 * g) / (n - 1)).toFixed(1); }, Y = function (q) { return +(h - g - (q - lo) / r * (h - 2 * g)).toFixed(1); }, ln = line(v, X, Y);
    var late = x.px.slice(0, 5).every(function (q) { return q == null; });   // 3년 전에는 상장 전
    return '<button type="button" class="ts-px" data-zoom="' + esc(x.code) + '" aria-label="' + esc(x.name) + ' 3년 주가 그래프 확대"><svg width="' + w + '" height="' + h + '" viewBox="0 0 ' + w + " " + h + '" aria-hidden="true"><path class="ar" d="' + ln + "L" + X(n - 1) + " " + h + "L" + X(0) + " " + h + 'Z"/><path class="ln" d="' + ln + '"/>' +
      '<circle class="st" cx="' + X(0) + '" cy="' + Y(v[0]) + '" r="2.5"/>' + (ih < n - 1 ? '<circle class="hi" cx="' + X(ih) + '" cy="' + Y(hi) + '" r="3"/>' : "") + '<circle class="nw" cx="' + X(n - 1) + '" cy="' + Y(v[n - 1]) + '" r="4"/></svg>' +
      '<span class="ts-pn"><span class="now">지금 <b>' + pf(v[n - 1], S.m) + "</b></span><span>최고 <b>" + pf(hi, S.m) + "</b></span><span>" + (late ? "상장 " : "시작 ") + "<b>" + pf(v[0], S.m) + "</b></span></span><i>확대</i></button>";
  }
  function ym(d) { return d.slice(2, 4) + "." + +d.slice(5, 7); }
  function step(r) { var e = Math.pow(10, Math.floor(Math.log(r) / Math.LN10)), m = r / e; return (m <= 1 ? 1 : m <= 2 ? 2 : m <= 2.5 ? 2.5 : m <= 5 ? 5 : 10) * e; }
  function big(x, weeks) {   // 확대 창 그림
    var from = x.d[Math.max(0, x.d.length - weeks)] || "", p = pts(x).filter(function (a) { return a[0] >= from; });
    if (p.length < 2) return '<p class="ts-nopx">이 기간의 주가 자료가 없습니다.</p>';
    var sm = small.matches, W = Math.round(sm ? window.innerWidth - 24 : Math.min(1560, window.innerWidth - 40) - 48), H = sm ? 300 : Math.max(260, Math.min(520, window.innerHeight - 350)), f = sm ? 12 : 14;
    var v = p.map(function (a) { return a[1]; }), n = v.length, hi = Math.max.apply(0, v), lo = Math.min.apply(0, v), ih = v.lastIndexOf(hi), st = step((hi - lo || hi) / (sm ? 4 : 5)), y0 = Math.max(0, Math.floor(lo / st) * st), y1 = Math.ceil(hi / st) * st;
    if (y1 <= y0) y1 = y0 + st;
    var ax = function (q) { return q.toLocaleString("en-US", { maximumFractionDigits: st < 1 ? 2 : st % 1 ? 1 : 0 }); };
    var lw = Math.max(ax(y1).length, ax(y0 + st).length) * f * .6 + 14, rw = pf(v[n - 1], S.m).length * (f + 2) * .62 + 18, t = 30, b = 28;
    var X = function (i) { return +(lw + i * (W - lw - rw) / (n - 1)).toFixed(1); }, Y = function (q) { return +(t + (y1 - q) / (y1 - y0) * (H - t - b)).toFixed(1); };
    var s = '<svg class="ts-big s-' + x.k + '" viewBox="0 0 ' + W + " " + H + '" width="' + W + '" height="' + H + '" role="img" aria-label="' + esc(x.name) + ' 주가">', ln = line(v, X, Y), last = -99, pm = "", q;
    for (q = y0; q <= y1 + st / 1e3; q += st) s += '<line class="gr" x1="' + lw + '" x2="' + (W - rw) + '" y1="' + Y(q) + '" y2="' + Y(q) + '"/><text class="ax" font-size="' + f + '" x="' + (lw - 8) + '" y="' + (Y(q) + f * .35) + '" text-anchor="end">' + ax(q) + "</text>";
    p.forEach(function (a, i) {   // 달 글씨: 3년은 반년, 1년은 석 달마다
      var mo = a[0].slice(0, 7), gap = n > 60 ? 6 : n > 20 ? 3 : 1; if (mo === pm) return; pm = mo;
      if ((+a[0].slice(5, 7) - 1) % gap || X(i) - last < f * 4 || X(i) > W - rw - 4) return;
      last = X(i); s += '<text class="ax" font-size="' + f + '" x="' + X(i) + '" y="' + (H - 8) + '" text-anchor="middle">' + ym(a[0]) + "</text>";
    });
    s += '<path class="ar" d="' + ln + "L" + X(n - 1) + " " + (H - b) + "L" + X(0) + " " + (H - b) + 'Z"/><path class="ln" d="' + ln + '"/><circle class="st" cx="' + X(0) + '" cy="' + Y(v[0]) + '" r="4"/>';
    if (ih < n - 1) {
      var ht = "최고 " + pf(hi, S.m) + " (" + ym(p[ih][0]) + ")", hw = ht.length * f * .66 / 2;
      s += '<circle class="hi" cx="' + X(ih) + '" cy="' + Y(hi) + '" r="4.5"/><text class="lb" font-size="' + f + '" x="' + Math.max(lw + hw, Math.min(W - rw - hw, X(ih))) + '" y="' + (Y(hi) - 11) + '" text-anchor="middle">' + ht + "</text>";
    }
    s += '<circle class="nw" cx="' + X(n - 1) + '" cy="' + Y(v[n - 1]) + '" r="6"/><text class="nwt" font-size="' + (f + 2) + '" x="' + (X(n - 1) + 11) + '" y="' + (Y(v[n - 1]) + f * .4) + '">' + pf(v[n - 1], S.m) + '</text><g class="cur" visibility="hidden"><line y1="' + t + '" y2="' + (H - b) + '"/><circle r="5"/></g></svg>';
    x.z = { p: p, X: X, Y: Y, W: W };
    var ch = (v[n - 1] / v[0] - 1) * 100;
    return '<p class="ts-rd"></p>' + s + '<p class="ts-zw">' + ym(p[0][0]) + '부터 <b class="' + ud(ch) + '">' + pct(ch) + "</b> · 최저 " + pf(lo, S.m) + ' · 한 주의 마지막 종가를 이은 선</p><div class="ts-wy s-' + x.k + '">' + why(x, true, true) + "</div>";
  }
  function hover(x, f) {
    var z = x.z, s = f.querySelector(".ts-big"), rd = f.querySelector(".ts-rd"); if (!s) return;
    var c = s.querySelector(".cur"), l = c.firstChild, o = c.lastChild, n = z.p.length;
    function say(i) { rd.innerHTML = esc(z.p[i][0].replace(/-/g, ".")) + " <b>" + pf(z.p[i][1], S.m) + "</b>"; }
    say(n - 1);
    s.addEventListener("pointermove", function (e) {
      var b = s.getBoundingClientRect(), a = z.X(0), w = (z.X(n - 1) - a) / (n - 1), i = Math.max(0, Math.min(n - 1, Math.round(((e.clientX - b.left) * z.W / b.width - a) / w)));
      l.setAttribute("x1", z.X(i)); l.setAttribute("x2", z.X(i)); o.setAttribute("cx", z.X(i)); o.setAttribute("cy", z.Y(z.p[i][1])); c.setAttribute("visibility", "visible"); say(i);
    });
    s.addEventListener("pointerleave", function () { c.setAttribute("visibility", "hidden"); say(n - 1); });
  }
  function zoom(code) {   // 지금 보이는 순서대로 ‹ › 로 넘긴다
    var L = shown().filter(function (x) { return pts(x).length > 2; });
    if (!(history.state || {}).zoom) history.pushState({ zoom: 1 }, "");   // 휴대폰 뒤로 가기는 창만 닫는다
    window.ZOOM.open(L.map(function (x) {
      return { t: x.name, sub: x.code + " · " + x.sec + " · 이날 " + pct(x.r.pct), cls: "ts", rng: [["1년", 53], ["3년", 999]], html: function (n) { return big(x, n || 999); }, after: function (f) { hover(x, f); } };
    }), Math.max(0, L.map(function (x) { return x.code; }).indexOf(code)));
  }

  /* ---------- 기업 한 덩어리 ---------- */
  var UV = '<em class="ts-uv">아직 확인 안 됨</em>';
  /* 왜 올랐나 — 세부 섹터 · 한 줄 결론 · 그 종목만의 이유. head = 위에 테마 제목이 따로 없을 때, first = 그 테마가 처음 나온 줄(테마 설명 첫 문장까지) */
  function why(x, first, head) {
    var t = x.theme, s = x.single, cm = t && V.L.filter(function (y) { return y.theme === t; }).length > 1 ? '<em class="ts-cm">테마 공통</em>' : "", uv = (t || s || {}).unverified ? UV : "", o = head && x.tag ? '<span class="ts-th">' + T(x.tag) + "</span>" : "";
    if (t) {
      if (head) o += '<b class="ts-hl">' + cm + T(t.headline) + uv + "</b>";   // 이름표가 없으면 다른 회사 이야기가 이 회사 이유로 읽힌다
      if (x.note) o += '<p class="ts-nt">' + T(x.note) + "</p>";
      else if (!head) o += '<p class="ts-nt">' + cm + "위에 적은 이유로 올랐습니다</p>";
      else if (first) o += '<p class="ts-nt">' + esc(sents(t.why)[0] || "") + "</p>";
    } else if (s) o += '<b class="ts-hl">' + T(s.headline) + uv + '</b><p class="ts-nt">' + esc(sents(s.why).slice(0, 2).join(" ")) + "</p>";
    else o += '<b class="ts-hl">오른 이유를 아직 찾지 못했습니다</b>';
    return o;
  }
  function card(x, first, head) {
    var r = x.r, id = "d-" + x.code.replace(/[^\w-]/g, "_"), j = r.rank_jump;
    var mt = [r.value ? "거래대금 " + money(r.value, S.m) : "", r.rank ? r.rank + "위" + (j >= 30 ? "<i>(▲" + (+j) + ")</i>" : "") : ""].filter(Boolean).map(function (q) { return "<span>" + q + "</span>"; }).join("");
    var wm = [["1주", r.w1], ["1달", r.m1]].filter(function (a) { return a[1] != null; }).map(function (a) { return "<span>" + a[0] + ' <i class="' + ud(a[1]) + '">' + pct(a[1], Math.abs(a[1]) >= 100 ? 0 : 1) + "</i></span>"; }).join("");
    return '<article class="ts-co s-' + x.k + '"><div class="ts-id"><h3>' + esc(x.name) + '</h3><div class="ts-sb"><p class="ts-ln"><span class="ts-tag">' + (head ? esc(x.sec) : T(x.tag.split(/\s+—\s+/).pop())) + "</span><code>" + esc(x.code) + "</code>" + (r.hi52 ? '<em class="ts-h52">52주 최고가</em>' : "") + '</p><p class="ts-mt">' + mt + "</p></div></div>" +
      '<div class="ts-ch"><b class="' + ud(r.pct) + (r.pct >= 20 ? " x" : "") + '">' + pct(r.pct) + "</b>" + wm + "</div>" +
      '<div class="ts-gx">' + spark(x) + '</div><div class="ts-wy">' + why(x, first, head) + '</div><button type="button" class="ts-more" data-more="' + esc(x.code) + '" aria-expanded="false" aria-controls="' + id + '">자세히</button><div class="ts-dt" id="' + id + '" hidden></div></article>';
  }
  function links(ls) {
    var o = (ls || []).filter(function (l) { return l && web(l.url); }).map(function (l) { var n = ko(l.name).replace(/^[\s—·:,-]+|[\s—·:,-]+$/g, ""); return '<a href="' + esc(l.url) + '" target="_blank" rel="noopener noreferrer">' + esc(n.length > 1 ? n : host(l.url)) + "</a>"; });
    return o.length ? '<h4>출처</h4><p class="ts-lk">' + o.join("") + "</p>" : "";
  }
  var SRC = { x: "X", substack: "섭스택", blog: "블로그", telegram: "텔레그램", news: "뉴스" };
  function voices(vs) {
    var o = (vs || []).filter(function (v) { return v && v.text; }).map(function (v) {
      var w = T(v.who) || "이름 없음"; if (web(v.url)) w = '<a href="' + esc(v.url) + '" target="_blank" rel="noopener noreferrer">' + w + "</a>";
      return "<li><b>" + esc(SRC[v.src] || v.src || "") + "</b> " + w + (v.date ? " <span>" + esc(String(v.date).slice(5).replace("-", "/")) + "</span>" : "") + "<p>" + T(v.text) + "</p></li>";
    });
    return o.length ? '<h4>시장 반응</h4><ul class="ts-vc">' + o.join("") + "</ul>" : "";
  }
  function detail(x) {
    var t = x.theme || x.single || {}, o = "", mates;
    if (t.why) o += "<h4>" + (x.theme ? "<b>" + T(t.name) + "</b> 전체 이야기" : "오른 이유") + "</h4><p>" + mark(t.why, V.kw) + "</p>";
    if (t.unverified) o += "<p>" + UV + " 뉴스나 공시로는 확인하지 못한 내용입니다.</p>";
    mates = x.theme ? V.L.filter(function (y) { return y.theme === t && y !== x; }) : [];
    if (mates.length) o += "<h4>같이 오른 종목</h4><p>" + mates.map(function (y) { return "<b>" + esc(y.name) + '</b> <span class="' + ud(y.r.pct) + '">' + pct(y.r.pct) + "</span>"; }).join(" · ") + "</p>";
    return o + voices(t.voices) + links(t.links) || "<p>더 적힌 내용이 없습니다.</p>";
  }

  /* ---------- 목록 ---------- */
  function picked() { return S.s ? V.L.filter(function (x) { return x.k === S.s; }) : V.L; }
  function groups(L) {   // 업종(종목 많은 순) → 테마(가장 많이 오른 순) → 종목(오른 순)
    var G = {};
    L.forEach(function (x) { (G[x.k] = G[x.k] || []).push(x); });
    return Object.keys(G).map(function (k) {
      var sub = [], one = { t: null, L: [] };
      G[k].forEach(function (x) { if (!x.theme) return one.L.push(x); var u = sub.filter(function (s) { return s.t === x.theme; })[0]; if (!u) sub.push(u = { t: x.theme, L: [] }); u.L.push(x); });
      if (one.L.length) sub.push(one);
      return { k: k, L: G[k], sub: sub };
    }).sort(function (a, b) { return (a.k === "etc") - (b.k === "etc") || b.L.length - a.L.length || b.L[0].r.pct - a.L[0].r.pct; });
  }
  function shown() { return S.v === "sector" ? groups(picked()).reduce(function (a, g) { return g.sub.reduce(function (c, u) { return c.concat(u.L); }, a); }, []) : picked(); }
  function empty(h) { $("ts-list").innerHTML = '<p class="ts-empty">' + h + "</p>"; }
  function list() {
    var L = picked(), seen = [];
    if (!V.L.length) return empty("이날은 조건에 맞게 오른 " + mname() + " 종목이 없습니다.");
    if (!L.length) return empty("이날 " + mname() + "에는 " + esc(NAME[S.s]) + ' 종목이 없습니다. <button type="button" data-sec="">전체 보기</button>');
    $("ts-list").innerHTML = S.v === "sector" ? groups(L).map(function (g) {
      var av = g.L.reduce(function (a, x) { return a + x.r.pct; }, 0) / g.L.length;
      return '<section class="ts-sec s-' + g.k + '"><h2><span class="ts-tag">' + esc(NAME[g.k]) + "</span><span>" + g.L.length + '종목</span><span>평균 <b class="' + ud(av) + '">' + pct(av) + "</b></span></h2>" + g.sub.map(function (u) {
        return (u.t ? '<div class="ts-tm"><h3>' + T(u.t.name) + "</h3><p>" + T(u.t.headline) + (u.t.unverified ? UV : "") + '</p><p class="w">' + esc(sents(u.t.why)[0] || "") + "</p></div>" : g.sub.length > 1 ? '<div class="ts-tm"><h3>따로 오른 종목</h3></div>' : "") + u.L.map(function (x) { return card(x, false, !u.t); }).join("");
      }).join("") + "</section>";
    }).join("") : L.map(function (x) { var f = x.theme && seen.indexOf(x.theme) < 0; if (f) seen.push(x.theme); return card(x, f, true); }).join("");
  }
  function mname(m) { return MK.filter(function (a) { return a[0] === (m || S.m); })[0][1]; }

  /* ---------- 머리(날짜·나라·보기·업종·큰 흐름) ---------- */
  function bar() {
    var sc = ((cache[S.d] || {}).data || {}).screens || {}, i = days.indexOf(S.d);
    $("ts-date").value = S.d; $("ts-old").disabled = i >= days.length - 1; $("ts-new").disabled = i <= 0;
    $("ts-mk").innerHTML = MK.map(function (a) { var c = sc[a[0]]; return '<button type="button" data-mk="' + a[0] + '" aria-pressed="' + (a[0] === S.m) + '">' + a[1] + " <span>" + (c ? c.rows.length : "없음") + "</span></button>"; }).join("");
    [].forEach.call($("ts-view").children, function (b) { b.setAttribute("aria-pressed", String(b.dataset.view === S.v)); });
    $("ts-pick").innerHTML = S.s ? '<button type="button" class="ts-tag s-' + S.s + '" data-sec="" aria-label="' + esc(NAME[S.s]) + ' 고르기 풀기">' + esc(NAME[S.s]) + "만 보는 중 ✕</button>" : "";
  }
  function clear() { ["ts-asof", "ts-sum", "ts-chips", "ts-ex", "ts-rule"].forEach(function (i) { $(i).innerHTML = ""; }); }
  function chips() {
    var K = SEC.filter(function (s) { return V.cnt[s[1]]; }).sort(function (a, b) { return (a[1] === "etc") - (b[1] === "etc") || V.cnt[b[1]] - V.cnt[a[1]]; });
    $("ts-chips").innerHTML = K.length < 2 && !S.s ? "" : '<button type="button" class="ts-tag all" data-sec="" aria-pressed="' + !S.s + '">전체 <span>' + V.L.length + "</span></button>" + K.map(function (s) { return '<button type="button" class="ts-tag s-' + s[1] + '" data-sec="' + s[1] + '" aria-pressed="' + (S.s === s[1]) + '">' + esc(s[0]) + " <span>" + V.cnt[s[1]] + "</span></button>"; }).join("");
  }
  function flow() {
    var U = (V.res.summary || []).filter(Boolean).map(sents), X = (V.res.extra_issues || []).filter(function (x) { return x && x.title; });
    $("ts-sum").innerHTML = !U.length ? "" : '<div class="ts-sum"><h2>' + mname() + " 큰 흐름" + (U.length > 2 || U.some(function (p) { return p.length > 1; }) ? '<button type="button" id="ts-all" aria-expanded="false">전체 글 보기</button>' : "") + "</h2><ul>" + U.map(function (p) {
      var i = p.length > 1 && p[0].length < 45 && /기준이다\.$/.test(p[0]) ? 1 : 0;   // 「…기준이다.」 다음 문장부터가 내용
      var end = i, room = 62, len = p[i].length;   // 첫 문장이 너무 짧거나 자리가 남으면 다음 문장까지
      while (p[end + 1] && (len < 26 || len + p[end + 1].length < room)) len += p[++end].length;
      return "<li>" + p.map(function (q, j) { return j >= i && j <= end ? (j === i ? "<strong>" + mark(q, V.kw) + "</strong>" : mark(q, V.kw)) : '<span class="m">' + mark(q, V.kw) + "</span>"; }).join(" ") + "</li>";
    }).join("") + "</ul></div>";
    $("ts-ex").innerHTML = !X.length ? "" : "<h2>그 밖에 볼 이슈</h2>" + X.map(function (x) { return "<details><summary>" + mark(x.title, V.kw) + (x.unverified ? UV : "") + "</summary><p>" + mark(x.text, V.kw) + "</p>" + links(x.links) + "</details>"; }).join("");
  }
  function draw() {
    var D = cache[S.d]; V = build(D.data, D.px, S.m); bar();
    if (!V) {
      var near = days.filter(function (d) { return (IX[d].counts || {})[S.m]; }).sort(function (a, b) { return Math.abs(Date.parse(a) - Date.parse(S.d)) - Math.abs(Date.parse(b) - Date.parse(S.d)); })[0];
      clear(); return empty("이날은 " + mname() + " 자료가 없습니다. 휴장일이거나 자료를 받지 못한 날입니다." + (near ? ' <button type="button" data-day="' + near + '">' + md(near) + " " + mname() + " 보기</button>" : ""));
    }
    var rule = ko(V.sc.rule || "거래대금 상위 200위 안 +5% 이상");   // 긴 기준은 위에 첫 토막만, 전체는 맨 아래
    $("ts-asof").textContent = [when(V.sc.asof, S.m), rule.indexOf(", ") < 0 ? rule : rule.split(", ")[0].replace(/ 전부$/, "") + " 등"].filter(Boolean).join(" · ");
    $("ts-rule").textContent = mname() + " 종목을 고른 기준: " + rule + ".";
    flow(); chips(); list();
  }

  /* ---------- 주소·움직임 ---------- */
  function first(d) { var s = d.screens || {}; return (MK.filter(function (a) { return s[a[0]] && s[a[0]].rows.length; })[0] || MK[0])[0]; }
  function read() {
    var h = location.hash.slice(1).split("/"), m = (h[1] || "").toUpperCase(), v = h[2];
    if (v !== "sector" && v !== "rank") { try { v = localStorage.getItem("ts-view"); } catch (e) {} }
    return { d: IX[h[0]] ? h[0] : days[0], m: MK.some(function (a) { return a[0] === m; }) ? m : "", v: v === "sector" ? v : "rank", s: NAME[h[3]] ? h[3] : "" };
  }
  function put(push) {
    var h = "#" + S.d + "/" + S.m.toLowerCase() + "/" + S.v + (S.s ? "/" + S.s : "");
    if (h !== location.hash) history[push ? "pushState" : "replaceState"](null, "", h);
  }
  function get(u) { return fetch(u + "?v=" + ver).then(function (r) { return r.ok ? r.json() : Promise.reject(r.status); }); }
  function go(n, push) {
    var my = ++tick;
    function on() { S = { d: n.d, m: n.m || first(cache[n.d].data), v: n.v, s: n.s }; put(push); draw(); }
    if (cache[n.d]) return on();
    $("ts-list").setAttribute("aria-busy", "true");
    Promise.all([get("theme-scan/data/" + n.d + ".json"), get("theme-scan/px/" + n.d + ".json").catch(function () { return null; })]).then(function (a) {
      cache[n.d] = { data: a[0], px: a[1] }; if (my === tick) { $("ts-list").removeAttribute("aria-busy"); on(); }
    }, function () { if (my !== tick) return; $("ts-list").removeAttribute("aria-busy"); S = { d: n.d, m: n.m || S.m || "US", v: n.v, s: n.s }; V = null; bar(); clear(); empty(esc(n.d) + " 자료를 불러오지 못했습니다. 잠시 뒤 다시 열어 주세요."); });
  }
  function set(o, push) { go({ d: o.d || S.d, m: o.m || S.m, v: o.v || S.v, s: o.s == null ? S.s : o.s }, push); }
  function top() {   // 아래까지 내려가 있었으면 목록 맨 위로
    var b = $("ts-bar"), y = $("ts-list").getBoundingClientRect().top + window.scrollY - b.offsetHeight - (parseFloat(getComputedStyle(b).top) || 0) - 12;
    if (window.scrollY > y) window.scrollTo(0, y);
  }
  $("themescan").addEventListener("click", function (e) {
    var b = e.target.closest("button"), q = b && b.dataset; if (!b) return;
    if (q.zoom) zoom(q.zoom);
    else if (q.more) {
      var d = $(b.getAttribute("aria-controls")), on = d.hidden;
      if (on && !d.innerHTML) d.innerHTML = detail(V.L.filter(function (y) { return y.code === q.more; })[0]);
      d.hidden = !on; b.parentNode.classList.toggle("open", on); b.setAttribute("aria-expanded", String(on)); b.textContent = on ? "접기" : "자세히";
    } else if (q.mk) { set({ m: q.mk }, true); top(); }
    else if (q.view) { try { localStorage.setItem("ts-view", q.view); } catch (err) {} set({ v: q.view }); top(); }
    else if (q.sec != null) { set({ s: q.sec === S.s ? "" : q.sec }); top(); }
    else if (q.day) set({ d: q.day }, true);
    else if (b.id === "ts-old" || b.id === "ts-new") set({ d: days[days.indexOf(S.d) + (b.id === "ts-old" ? 1 : -1)] }, true);
    else if (b.id === "ts-all") { var o = $("ts-sum").firstChild.classList.toggle("open"); b.setAttribute("aria-expanded", String(o)); b.textContent = o ? "짧게 보기" : "전체 글 보기"; }
  });
  $("ts-date").addEventListener("change", function () { set({ d: this.value }, true); });
  new MutationObserver(function () { if (!document.documentElement.classList.contains("zm-on") && (history.state || {}).zoom) history.back(); }).observe(document.documentElement, { attributes: true, attributeFilter: ["class"] });
  window.addEventListener("popstate", function () { if (document.documentElement.classList.contains("zm-on")) window.ZOOM.close(); if (!days.length) return; var n = read(); if (n.d !== S.d || n.m !== S.m || n.v !== S.v || n.s !== S.s) go(n); });
  small.addEventListener("change", function () { if (V) list(); });

  fetch("theme-scan/index.json?v=" + Date.now()).then(function (r) { return r.ok ? r.json() : Promise.reject(r.status); }).then(function (ix) {
    (ix.days || []).forEach(function (x) { IX[x.date] = x; });
    days = Object.keys(IX).sort().reverse(); ver = Math.floor(Date.now() / 6e5);   // 같은 날짜를 다시 올려도 10분 안에 새 자료
    if (!days.length) return empty("아직 올라온 스캔이 없습니다.");
    $("ts-date").innerHTML = days.map(function (d) { return '<option value="' + esc(d) + '">' + esc(d) + " (" + dow(d) + ")</option>"; }).join("");
    go(read());
  }).catch(function () { empty("스캔 목록을 불러오지 못했습니다."); });
})();
