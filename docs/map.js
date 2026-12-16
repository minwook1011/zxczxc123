/* 점포 지도 — map.html#212A
   바탕: data/jp/geo/japan_pref.json(지구지도 일본), 점포: data/jp/geo/<code>_shops.json,
   회사 지역 구분: data/jp/geo/<code>_areas.json, 인구: data/jp/kd/<code>.json tables.geo */
(function () {
  "use strict";
  var NS = "http://www.w3.org/2000/svg";
  function $(id) { return document.getElementById(id); }
  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }
  function el(t, a, txt) { var e = document.createElementNS(NS, t); for (var k in a) e.setAttribute(k, a[k]); if (txt != null) e.textContent = txt; return e; }
  function fmt(n) { return Number(n).toLocaleString("ko-KR"); }
  function get(u) { return fetch(u, { cache: "no-cache" }).then(function (r) { if (!r.ok) throw new Error(u); return r.json(); }); }

  /* 회사 지역 구분 라벨 자리(지도 좌표) — 바다 쪽에 둔다 */
  var LBL = {
    "北海道エリア": [1150, 150, "start"], "東北エリア": [1060, 360, "start"], "関東エリア": [1010, 700, "start"],
    "甲信越エリア": [770, 380, "middle"], "北陸エリア": [600, 445, "middle"], "東海エリア": [790, 830, "middle"],
    "関西エリア": [560, 880, "middle"], "中国エリア": [430, 560, "middle"], "四国エリア": [430, 800, "end"],
    "九州・沖縄エリア": [300, 700, "end"]
  };
  var VIEW = { "전국": [20, 0, 1320, 950], "도카이": [600, 520, 300, 216], "간토": [745, 500, 260, 187], "간사이": [580, 600, 200, 144] };

  function load(code, ui) {
    return Promise.all([get("data/jp/geo/japan_pref.json"), get("data/jp/geo/" + code + "_shops.json"), get("data/jp/geo/" + code + "_areas.json"), get("data/jp/kd/" + code + ".json").catch(function () { return {}; })])
      .then(function (r) { draw(code, ui, r[0], r[1], r[2], r[3]); });
  }
  /* 종목 창(kd.js)에 넣는 지도: 지도·버튼·범례만 */
  window.JPMAP = {
    embed: function (box, code) {
      box.innerHTML = '<nav class="mz"></nav><div class="mapbox"><svg role="img" aria-label="점포 지도"></svg><div class="tip" hidden></div><div class="mleg"></div></div>';
      return load(code, { svg: box.querySelector("svg"), tip: box.querySelector(".tip"), nav: box.querySelector(".mz"), leg: box.querySelector(".mleg") })
        .catch(function () { box.textContent = "지도 데이터를 못 읽음"; });
    }
  };
  if (document.getElementById("map")) {
    var code0 = (location.hash.replace("#", "") || "212A").toUpperCase();
    load(code0, { svg: $("map"), tip: $("tip"), nav: $("mz"), leg: $("mleg"), full: true })
      .catch(function (e) { $("ms").textContent = "지도 데이터를 못 읽음: " + e.message; });
  }

  function draw(code, ui, base, sh, ar, kd) {
    var svg = ui.svg, tip = ui.tip;
    var pj = base.proj, shops = sh.shops.filter(function (s) { return s.ll; });
    var pop = {}, ko = {};
    ((kd.tables || {}).geo || []).forEach(function (r) { pop[r.p] = r.pop; ko[r.p] = r.ko; });
    var cnt = {}; sh.shops.forEach(function (s) { cnt[s.pref] = (cnt[s.pref] || 0) + 1; });
    var area = {}, core = {}; ar.areas.forEach(function (a) { a.prefs.forEach(function (p) { area[p] = a; }); });
    ar.core.forEach(function (c) { core[c] = 1; });
    function P(la, lo, pref) {
      if (pref === "沖縄県") { lo += pj.oki[0]; la += pj.oki[1]; }
      return [(lo - pj.lon0) * pj.C * pj.K, (pj.lat0 - la) * pj.K];
    }
    if (ui.full) {
    document.title = (ar.name || code) + " 점포 지도";
    $("mt").textContent = (ar.name || code) + "(" + code + ") 점포 지도";
    $("ms").textContent = "점 하나 = 점포 하나 · 회사 지역 구분과 점포 수는 회사 자료 그대로(" + ar.asof.replace(/-/g, ".") + " 기준) · 점 위치는 점포 사이트 주소(" + sh.asof + ")";
    }

    /* 도도부현 */
    var gP = el("g", {}), gL = el("g", {}), gD = el("g", {}), gN = el("g", {});
    var pfEls = [];
    base.prefs.forEach(function (p) {
      var e = el("path", { d: p.d, "class": "pf" });
      e.dataset.p = p.p; pfEls.push(e); gP.appendChild(e);
    });
    function dens(p) { return pop[p] ? (cnt[p] || 0) / pop[p] * 1000 : 0; }
    function paint(mode) {
      pfEls.forEach(function (e) {
        var p = e.dataset.p, c = "pf", a = area[p];
        if (mode === "dens") { var v = dens(p); c += v >= 10 ? " d5" : v >= 5 ? " d4" : v >= 2 ? " d3" : v >= 0.5 ? " d2" : v > 0 ? " d1" : ""; }
        else { if (a && core[a.jp]) c += " d4 core"; else if (cnt[p]) c += " d2"; }
        e.setAttribute("class", c);
      });
      legend(mode);
    }
    /* 오키나와 인셋 틀 */
    var ok = base.prefs.filter(function (p) { return p.p === "沖縄県"; })[0];
    if (ok) {
      var xs = [], ys = []; ok.d.replace(/(-?[\d.]+) (-?[\d.]+)/g, function (m, a, b) { xs.push(+a); ys.push(+b); });
      var x0 = Math.min.apply(0, xs) - 14, y0 = Math.min.apply(0, ys) - 30, x1 = Math.max.apply(0, xs) + 14, y1 = Math.max.apply(0, ys) + 12;
      gP.appendChild(el("rect", { x: x0, y: y0, width: x1 - x0, height: y1 - y0, rx: 6, "class": "ib" }));
      gP.appendChild(el("text", { x: x0 + 8, y: y0 + 18, "font-size": 13, "class": "ibt" }, "오키나와(위치 옮김)"));
    }

    /* 점포 점 */
    var dots = [];
    shops.forEach(function (s) {
      var q = P(s.ll[0], s.ll[1], s.pref);
      var c = el("circle", { cx: q[0].toFixed(1), cy: q[1].toFixed(1), r: 3.2, "class": "dot" });
      c.dataset.t = "<b>" + esc(s.n) + "</b><br>" + esc(s.addr) + (s.soon ? "<br>오픈 예정" : "");
      dots.push(c); gD.appendChild(c);
    });

    /* 회사 지역 구분 라벨 */
    ar.areas.forEach(function (a) {
      var pts = shops.filter(function (s) { return a.prefs.indexOf(s.pref) >= 0 && s.pref !== "沖縄県"; }).map(function (s) { return P(s.ll[0], s.ll[1], s.pref); });
      var L = LBL[a.jp]; if (!L) return;
      var big = !!core[a.jp], fs = big ? 26 : 17;
      if (pts.length) {
        var cx = 0, cy = 0; pts.forEach(function (q) { cx += q[0]; cy += q[1]; }); cx /= pts.length; cy /= pts.length;
        var ty = L[1] - (big ? 30 : 20);
        gL.appendChild(el("path", { d: "M" + cx.toFixed(1) + " " + cy.toFixed(1) + "L" + L[0] + " " + (ty + fs * 0.4), "class": "ld" }));
        gL.appendChild(el("circle", { cx: cx.toFixed(1), cy: cy.toFixed(1), r: 2.5, fill: "#c9d3e2" }));
      }
      var t1 = el("text", { x: L[0], y: L[1] - (big ? 30 : 20) + fs, "font-size": fs, "text-anchor": L[2], "class": "lb" + (big ? " lbc" : "") }, a.ko + " " + a.n + "점포");
      var t2 = el("text", { x: L[0], y: L[1] - (big ? 30 : 20) + fs + (big ? 22 : 17), "font-size": big ? 15 : 12.5, "text-anchor": L[2], "class": "lb2" }, a.jp + " · " + Math.round(a.n / totalN() * 100) + "%");
      gN.appendChild(t1); gN.appendChild(t2);
    });
    function totalN() { return ar.areas.reduce(function (s, a) { return s + a.n; }, 0); }

    /* 확대했을 때 보이는 도도부현 점포 수 */
    var gC = el("g", { "class": "pcnt" });
    base.prefs.forEach(function (p) {
      if (!cnt[p.p]) return;
      var ps = shops.filter(function (s) { return s.pref === p.p; }).map(function (s) { return P(s.ll[0], s.ll[1], s.pref); });
      var cx = 0, cy = 0; ps.forEach(function (q) { cx += q[0]; cy += q[1]; }); cx /= ps.length; cy /= ps.length;
      var t = el("text", { x: cx.toFixed(1), y: (cy - 6).toFixed(1), "text-anchor": "middle", "class": "pn" }, (ko[p.p] || p.p) + " " + cnt[p.p]);
      gC.appendChild(t);
    });

    svg.appendChild(gP); svg.appendChild(gL); svg.appendChild(gD); svg.appendChild(gC); svg.appendChild(gN);

    /* 보기 전환·확대 */
    var vb = VIEW["전국"].slice(), mode = "area";
    function setVB(v) {
      vb = v; svg.setAttribute("viewBox", v.join(" "));
      var z = v[2] / 1320;
      dots.forEach(function (d) { d.setAttribute("r", (3.2 * Math.max(z, 0.28)).toFixed(2)); d.style.strokeWidth = 0.5 * z; });
      pfEls.forEach(function (e) { e.style.strokeWidth = 0.7 * z; });
      gC.style.display = z < 0.5 ? "" : "none";
      gN.style.display = gL.style.display = z < 0.5 ? "none" : "";
      [].forEach.call(gC.childNodes, function (t) { t.setAttribute("font-size", (14 * z).toFixed(2)); t.style.strokeWidth = 3 * z; });
    }
    function anim(to) {
      var fr = vb.slice(), t0 = performance.now();
      (function step(t) {
        var k = Math.min(1, (t - t0) / 450); k = k < 0.5 ? 2 * k * k : 1 - Math.pow(-2 * k + 2, 2) / 2;
        setVB(fr.map(function (v, i) { return v + (to[i] - v) * k; }));
        if (k < 1) requestAnimationFrame(step);
      })(t0);
    }
    var nav = ui.nav;
    function btn(lbl, on, fn, grp) { var b = document.createElement("button"); b.textContent = lbl; b.dataset.g = grp; if (on) b.className = "on"; b.onclick = function () { [].forEach.call(nav.querySelectorAll('[data-g="' + grp + '"]'), function (x) { x.className = ""; }); b.className = "on"; fn(); }; nav.appendChild(b); }
    Object.keys(VIEW).forEach(function (k, i) { btn(k, i === 0, function () { anim(VIEW[k]); }, "v"); });
    var sp = document.createElement("span"); sp.className = "sep"; nav.appendChild(sp);
    btn("색: 회사 핵심 지역", true, function () { paint("area"); }, "m");
    btn("색: 인구 대비 점포", false, function () { paint("dens"); }, "m");
    setVB(vb); paint(mode);

    function legend(m) {
      var h = '<span><i class="o"></i>점포(' + shops.length + "곳, 점포 사이트)</span>";
      if (m === "dens") h += "<span>인구 100만 명당 점포 <i class=\"c1\"></i>~0.5 <i class=\"c2\"></i>2 <i class=\"c3\"></i>5 <i class=\"c4\"></i>10 <i class=\"c5\"></i>10+</span>";
      else h += '<span><i class="c4"></i>회사가 꼽은 핵심 지역(' + ar.core.map(function (c) { return (ar.areas.filter(function (a) { return a.jp === c; })[0] || {}).ko; }).join("·") + ')</span><span><i class="c2"></i>점포 있는 곳 <i class="c0"></i>아직 없는 곳</span>';
      ui.leg.innerHTML = h;
    }

    /* 툴팁 */
    function showTip(ev, h) {
      tip.innerHTML = h; tip.hidden = false;
      var b = svg.parentNode.getBoundingClientRect(), x = ev.clientX - b.left + 14, y = ev.clientY - b.top + 14;
      if (x + 290 > b.width) x -= 300;
      tip.style.left = x + "px"; tip.style.top = y + "px";
    }
    svg.addEventListener("mousemove", function (ev) {
      var t = ev.target;
      if (t.classList.contains("dot")) return showTip(ev, t.dataset.t);
      if (t.classList.contains("pf")) {
        var p = t.dataset.p, a = area[p], n = cnt[p] || 0;
        return showTip(ev, "<b>" + esc(ko[p] || p) + "</b> " + esc(p) + "<br>점포 " + n + "곳" + (pop[p] ? " · 인구 " + fmt(Math.round(pop[p] / 10)) + "만 명<br>100만 명당 " + dens(p).toFixed(1) + "곳" : "") + (a ? "<br>회사 구분: " + esc(a.ko) + "(" + esc(a.jp) + ")" : ""));
      }
      tip.hidden = true;
    });
    svg.addEventListener("mouseleave", function () { tip.hidden = true; });
    svg.addEventListener("click", function (ev) {
      var t = ev.target; if (!t.classList.contains("pf")) return;
      var bb = t.getBBox(), w = Math.max(bb.width, bb.height * 1.39) * 1.5;
      anim([bb.x + bb.width / 2 - w / 2, bb.y + bb.height / 2 - w / 1.39 / 2, w, w / 1.39]);
      [].forEach.call(nav.querySelectorAll('[data-g="v"]'), function (x) { x.className = ""; });
    });

    /* 아래 정보 */
    if (!ui.full) return;
    var tot = totalN(), coreN = ar.areas.filter(function (a) { return core[a.jp]; }).reduce(function (s, a) { return s + a.n; }, 0);
    var nPref = Object.keys(cnt).length;
    var K = [
      ["전국 점포(회사)", fmt(tot) + "곳", ar.total ? ar.total.jp : ""],
      [ar.core.map(function (c) { return (ar.areas.filter(function (a) { return a.jp === c; })[0] || {}).ko; }).join("+"), fmt(coreN) + "곳", Math.round(coreN / tot * 100) + "% · " + ar.core.join("·")],
      ["점포 있는 도도부현", nPref + "곳", "점포 사이트 기준(오픈 예정 포함)"],
      ["점포 사이트 점포", fmt(sh.shops.length) + "곳", sh.asof + " · 오픈 예정 포함"]
    ];
    $("kpis").innerHTML = K.map(function (k) { return '<div class="kpi"><s>' + esc(k[0]) + "</s><b>" + esc(k[1]) + "</b><em>" + esc(k[2]) + "</em></div>"; }).join("");
    $("qs").innerHTML = (ar.quotes || []).map(function (q) { return '<li><div class="k">' + esc(q.ko) + '</div><div class="j">' + esc(q.jp) + '</div><div class="p">설명회 자료 p.' + q.pg + "</div></li>"; }).join("");
    $("asrc").textContent = ar.asof.replace(/-/g, ".") + " 말 · 회사 공표";
    $("at").innerHTML = "<tr><th>회사 구분</th><th>회사 공표</th><th>비중</th><th>점포 사이트</th><th>도도부현(점포 사이트)</th></tr>" +
      ar.areas.slice().sort(function (a, b) { return b.n - a.n; }).map(function (a) {
        var sc = a.prefs.reduce(function (s, p) { return s + (cnt[p] || 0); }, 0);
        var ps = a.prefs.filter(function (p) { return cnt[p]; }).sort(function (x, y) { return cnt[y] - cnt[x]; }).map(function (p) { return (ko[p] || p) + " " + cnt[p]; }).join(" · ");
        return "<tr" + (core[a.jp] ? ' class="core"' : "") + "><td>" + esc(a.ko) + " <small>" + esc(a.jp) + "</small></td><td>" + a.n + "</td><td>" + (a.n / tot * 100).toFixed(1) + "%</td><td>" + sc + '</td><td class="l">' + esc(ps) + "</td></tr>";
      }).join("");
    var rows = ((kd.tables || {}).geo || []).slice().sort(function (a, b) { return b.s - a.s || b.pop - a.pop; });
    $("pt").innerHTML = "<tr><th>도도부현</th><th>회사 구분</th><th>점포</th><th>인구(만)</th><th>100만 명당</th><th>1곳당 인구(만)</th><th>많은 시정촌</th></tr>" +
      rows.map(function (r) {
        var a = area[r.p], n = cnt[r.p] || 0;
        return "<tr" + (a && core[a.jp] ? ' class="core"' : "") + "><td>" + esc(r.ko) + "</td><td>" + esc(a ? a.ko : "") + "</td><td>" + n + "</td><td>" + fmt(Math.round(r.pop / 10)) + "</td><td>" + (n ? (n / r.pop * 1000).toFixed(1) : "—") + "</td><td>" + (n ? (r.pop / 10 / n).toFixed(1) : "—") + '</td><td class="l">' + esc(r.top) + "</td></tr>";
      }).join("");
    $("src").innerHTML = "출처 · 회사 지역 구분·점포 수·문구: " + esc(ar.src) + "<br>점 위치: " + esc(sh.src) + " " + esc(sh.asof) + " 기준, 주소 → 좌표는 국토지리원 주소 검색 · 오픈 예정 점포가 섞여 회사 공표 점포 수보다 조금 많다<br>인구: 총무성 人口推計 2024년 10월 1일(e-Stat) · 지도 바탕: " + esc(base.src) + " · 오키나와는 자리를 옮겨 그림";
  }
})();
