/* 월차 스크리닝 — 100억 일본 월차 원장(/vantage-0910/data/jp/monthly)을 읽어
 * 12개월 전년비 표 + 사용자 조건(OR)으로 거르기 + 트래킹 보드로 담기.
 * 조건 기준값은 이 브라우저에 저장(ms-cond). 트래킹 담기 = 트래킹 보드의 저장 전 변경(trk-draft)에 추가 */
(function () {
  "use strict";
  var MON = "/vantage-0910/data/jp/monthly/";
  var $ = function (id) { return document.getElementById(id); };
  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }
  function ls(k, v) { try { if (v === undefined) return localStorage.getItem(k); localStorage.setItem(k, v); } catch (e) { return null; } }
  function getJSON(u) { return fetch(u + "?nc=" + Date.now(), { cache: "no-store" }).then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); }); }
  function toast(t) { var el = $("toast"); el.textContent = t; el.hidden = false; clearTimeout(toast._t); toast._t = setTimeout(function () { el.hidden = true; }, 2800); }
  function now() { var d = new Date(), p = function (n) { return (n < 10 ? "0" : "") + n; }; return d.getFullYear() + "-" + p(d.getMonth() + 1) + "-" + p(d.getDate()) + " " + p(d.getHours()) + ":" + p(d.getMinutes()); }

  /* 조건 — 하나라도 맞으면 통과(OR). 켜고 끄기·기준값은 화면에서 바꿈 */
  var COND = [
    { id: "acc", on: true, label: "기존점 매출 2개월 연속 가속 (단, +일 때)" },
    { id: "avg", on: true, label: "최근 3개월 평균 > 이전 6개월 평균" },
    { id: "ssg", on: true, label: "기존점 매출 전년비 ≥", v: 8, unit: "%" },
    { id: "all", on: true, label: "전점 매출 전년비 ≥", v: 10, unit: "%" },
    { id: "st", on: true, label: "점포 수 전월 대비 증가", v: 3, unit: "개월 연속" }
  ];
  try { var saved = JSON.parse(ls("ms-cond") || "null"); if (saved) COND.forEach(function (c) { if (saved[c.id]) { c.on = saved[c.id].on; if (c.v != null && saved[c.id].v != null) c.v = saved[c.id].v; } }); } catch (e) {}
  function saveCond() { var o = {}; COND.forEach(function (c) { o[c.id] = { on: c.on, v: c.v }; }); ls("ms-cond", JSON.stringify(o)); }
  var MARK = ["①", "②", "③", "④", "⑤"];

  var ITEMS = [], DET = {}, PX = {}, TRACK = {}, S = { q: "", cat: "", sort: "pub", only: false };

  var JA = [["既存店", "기존점 "], ["全店", "전점 "], ["売上高", "매출"], ["売上", "매출"], ["客数", "객수"], ["客単価", "객단가"], ["店舗数", "점포 수"], ["ベース", " 기준 "], ["前年比", ""], ["전년比", ""], ["事業", " 사업 "], ["国内", "국내 "]];
  function ko(s) { s = String(s || ""); JA.forEach(function (p) { s = s.split(p[0]).join(p[1]); }); return s.replace(/\s+/g, " ").trim(); }
  function g(v) { return v == null || isNaN(v) ? null : v - 100; }   // 전년比(=100) → 증감%
  function avg(a) { a = a.filter(function (x) { return x != null; }); return a.length ? a.reduce(function (s, x) { return s + x; }, 0) / a.length : null; }
  function keyLike(d, re) { return (d && d.cols || []).filter(function (k) { return re.test(k); })[0]; }
  function hits(it) {
    var h = (it.h12 || []).map(function (p) { return g(p[1]); }), n = h.length, out = [];
    var d = DET[it.c], months = d && d.data ? Object.keys(d.data).sort() : [];
    COND.forEach(function (c, i) {
      if (!c.on) return;
      var ok = false;
      if (c.id === "acc") ok = n >= 3 && h[n - 1] != null && h[n - 2] != null && h[n - 3] != null && h[n - 1] > h[n - 2] && h[n - 2] > h[n - 3] && h[n - 1] > 0;
      else if (c.id === "avg") { var a3 = avg(h.slice(-3)), a6 = avg(h.slice(-9, -3)); ok = a3 != null && a6 != null && a3 > a6; }
      else if (c.id === "ssg") ok = h[n - 1] != null && h[n - 1] >= c.v;
      else if (c.id === "all") { var k = keyLike(d, /^全店.*売上高.*전년/); var last = k && months.length ? g(d.data[months[months.length - 1]][k]) : null; ok = last != null && last >= c.v; }
      else if (c.id === "st") {
        var ks = keyLike(d, /^全店.*店舗数/) || keyLike(d, /店舗数/);
        if (ks && months.length > c.v) {
          ok = true;
          for (var j = months.length - c.v; j < months.length; j++) { var a = d.data[months[j - 1]][ks], b = d.data[months[j]][ks]; if (a == null || b == null || !(b > a)) { ok = false; break; } }
        }
      }
      if (ok) out.push(i);
    });
    return out;
  }

  function cell(v) {
    if (v == null) return '<td class="hc na">·</td>';
    var x = Math.round(v), a = (0.12 + Math.min(Math.abs(v) / 18, 1) * 0.6).toFixed(2);
    var bg = v >= 0 ? "rgba(226,90,105," + a + ")" : "rgba(80,125,220," + a + ")";
    return '<td class="hc"><span style="background:' + bg + '">' + (x > 0 ? "+" : "") + x + "</span></td>";
  }
  function spark(c) {
    var s = PX[c]; if (!s || s.length < 3) return '<span class="muted">—</span>';
    s = s.slice(-27); var v = s.map(function (p) { return p[1]; }), mn = Math.min.apply(null, v), mx = Math.max.apply(null, v), r = mx - mn || 1;
    var pts = v.map(function (y, i) { return (i / (v.length - 1) * 90).toFixed(1) + "," + (2 + (1 - (y - mn) / r) * 22).toFixed(1); }).join(" ");
    var ch = (v[v.length - 1] / v[0] - 1) * 100, col = ch >= 0 ? "var(--up)" : "var(--down)";
    return '<span class="sp"><svg viewBox="0 0 90 26" preserveAspectRatio="none"><polyline points="' + pts + '" fill="none" stroke="' + col + '" stroke-width="1.5" vector-effect="non-scaling-stroke"/></svg><b style="color:' + col + '">' + (ch > 0 ? "+" : "") + ch.toFixed(0) + "%</b></span>";
  }

  function render() {
    var rows = ITEMS.map(function (it) { return { it: it, h: hits(it) }; }).filter(function (r) {
      var it = r.it;
      if (S.cat && it.cat !== S.cat) return false;
      if (S.only && !r.h.length) return false;
      if (S.q) { var hay = (it.c + " " + (it.ko || "") + " " + (it.n || "") + " " + (it.en || "")).toLowerCase(); if (hay.indexOf(S.q) < 0) return false; }
      return true;
    });
    var last = function (it) { var h = it.h12 || []; return h.length ? (h[h.length - 1][1] || 0) : -1e9; };
    rows.sort(S.sort === "last" ? function (a, b) { return last(b.it) - last(a.it); } : S.sort === "mc" ? function (a, b) { return (b.it.mc || 0) - (a.it.mc || 0); }
      : S.sort === "hit" ? function (a, b) { return b.h.length - a.h.length || (b.it.pub || "").localeCompare(a.it.pub || ""); } : function (a, b) { return (b.it.pub || "").localeCompare(a.it.pub || ""); });
    $("cnt").textContent = rows.length + "곳";
    var months = (ITEMS[0] && ITEMS[0].h12 || []).map(function (p) { return p[0]; });
    var head = "<thead><tr><th>회사</th><th>업종</th><th>최신 달</th><th>공시일</th><th class=\"hcol\" colspan=\"12\">최근 12개월 전년 대비 (왼쪽 → 오른쪽 최신)</th><th>조건</th><th>주가 6개월</th><th></th></tr></thead>";
    $("tbl").innerHTML = head + "<tbody>" + rows.map(function (r) {
      var it = r.it, h = it.h12 || [], cells = "";
      for (var i = 0; i < 12; i++) { var p = h[h.length - 12 + i]; cells += cell(p ? g(p[1]) : null); }
      var span = h.length ? h[Math.max(0, h.length - 12)][0].slice(2).replace("-", ".") + "–" + h[h.length - 1][0].slice(2).replace("-", ".") : "";
      var hk = ko(it.hk);
      var inT = TRACK[it.c];
      return "<tr><td class=\"co\"><b>" + esc(it.ko || it.n) + "</b><small>" + esc(it.c) + " · " + esc(it.en || it.n || "") + "</small></td>" +
        "<td class=\"cat\">" + esc(it.cat || "") + "</td><td class=\"num\">" + esc((it.m || "").slice(2).replace("-", ".")) + (it.pre ? ' <span class="chip warn">속보</span>' : "") + "</td>" +
        "<td class=\"num\">" + esc((it.pub || "").slice(5).replace("-", ".")) + "</td>" + cells.replace(/^/, "") +
        "<td class=\"hitc\">" + (r.h.length ? r.h.map(function (i) { return '<span class="mk" title="' + esc(COND[i].label) + '">' + MARK[i] + "</span>"; }).join("") : '<span class="muted">—</span>') + "</td>" +
        "<td>" + spark(it.c) + "</td>" +
        "<td><button type=\"button\" class=\"btn sm" + (inT ? " in" : "") + "\" data-add=\"" + esc(it.c) + "\">" + (inT ? "트래킹 중" : "＋ 트래킹") + "</button></td></tr>" +
        '<tr class="sub"><td colspan="4"></td><td colspan="12"><small>' + esc(hk) + (span ? " · " + esc(span) : "") + "</small></td><td colspan=\"3\"></td></tr>";
    }).join("") + "</tbody>";
    void months;
  }

  function drawConds() {
    $("conds").innerHTML = '<div class="conds-h"><b>월차 조건</b><span class="muted">켠 조건 중 하나라도 맞으면 통과 · 기준값은 바로 고칠 수 있어요</span></div><div class="conds-g">' +
      COND.map(function (c, i) {
        return '<label class="cond' + (c.on ? " on" : "") + '"><input type="checkbox" data-c="' + i + '"' + (c.on ? " checked" : "") + "><span class=\"mk\">" + MARK[i] + "</span><span>" + esc(c.label) +
          (c.v != null ? ' <input type="number" class="cv" data-v="' + i + '" value="' + c.v + '" step="1"> ' + esc(c.unit) : "") + "</span></label>";
      }).join("") + "</div>";
  }

  /* 트래킹 보드로 담기 — 트래킹 보드의 '저장 전 변경'에 추가해 두면 보드에서 저장할 때 GitHub에 커밋됨 */
  function addTrack(code) {
    var it = ITEMS.filter(function (x) { return x.c === code; })[0]; if (!it) return;
    if (TRACK[code]) { location.href = "track.html#c=" + encodeURIComponent(code); return; }
    var d = {}; try { d = JSON.parse(ls("trk-draft") || "{}"); } catch (e) {}
    d.cos = d.cos || []; d.del = (d.del || []).filter(function (x) { return x !== code; }); d.at = now();
    if (!d.cos.some(function (c) { return c.id === code; })) {
      var hk = ko(it.hk);
      d.cos.push({ id: code, market: "JP", ticker: code, n: it.ko || it.n, sector: it.cat || "", bm: "", src: ["월차 스크리닝"], status: "트래킹", tags: [],
        memo: "", watch: [{ k: "월차 " + hk, src: "회사 월차(100억 월차 원장)", rule: "켠 월차 조건 충족", note: "" }], links: it.src ? [{ t: "최근 월차 원문", u: it.src }] : [],
        added: now(), updated: now() });
    }
    ls("trk-draft", JSON.stringify(d)); TRACK[code] = 1; render();
    toast((it.ko || it.n) + " — 트래킹 보드에 담았어요. 보드에서 저장을 누르면 확정돼요");
  }

  function init() {
    Promise.all([getJSON(MON + "index.json"), getJSON("data/track/px.json").catch(function () { return { px: {} }; }), getJSON("data/track/companies.json").catch(function () { return { companies: [] }; })]).then(function (r) {
      ITEMS = r[0].items || []; PX = r[1].px || {};
      (r[2].companies || []).forEach(function (c) { TRACK[c.id] = 1; });
      try { (JSON.parse(ls("trk-draft") || "{}").cos || []).forEach(function (c) { TRACK[c.id] = 1; }); } catch (e) {}
      $("sub").textContent = "일본 소비재 " + ITEMS.length + "곳 · 월차 갱신 " + (r[0].updated || "") + " · 주가 " + (r[1].updated || "");
      var cats = {}; ITEMS.forEach(function (it) { if (it.cat) cats[it.cat] = (cats[it.cat] || 0) + 1; });
      $("selCat").innerHTML = '<option value="">전체 업종</option>' + Object.keys(cats).sort(function (a, b) { return cats[b] - cats[a]; }).map(function (k) { return '<option value="' + esc(k) + '">' + esc(k) + " (" + cats[k] + ")</option>"; }).join("");
      drawConds(); render();
      // 전점 매출·점포 수는 회사별 파일에 있어서 이어서 받음
      return Promise.all(ITEMS.map(function (it) { return getJSON(MON + it.c + ".json").then(function (d) { DET[it.c] = d; }).catch(function () {}); }));
    }).then(render).catch(function (e) { $("sub").textContent = "월차 데이터를 못 불러왔어요 (" + e.message + ")"; });
  }

  $("conds").addEventListener("change", function (e) {
    var t = e.target;
    if (t.dataset.c != null) { COND[+t.dataset.c].on = t.checked; t.closest(".cond").classList.toggle("on", t.checked); }
    if (t.dataset.v != null) { var v = parseFloat(t.value); if (!isNaN(v)) COND[+t.dataset.v].v = v; }
    saveCond(); render();
  });
  $("conds").addEventListener("input", function (e) { var t = e.target; if (t.dataset.v != null) { var v = parseFloat(t.value); if (!isNaN(v)) { COND[+t.dataset.v].v = v; saveCond(); render(); } } });
  $("q").addEventListener("input", function () { S.q = this.value.trim().toLowerCase(); render(); });
  $("selCat").addEventListener("change", function () { S.cat = this.value; render(); });
  $("onlyHit").addEventListener("change", function () { S.only = this.checked; render(); });
  $("segSort").addEventListener("click", function (e) { var b = e.target.closest("button"); if (!b) return; S.sort = b.dataset.s; this.querySelectorAll("button").forEach(function (x) { x.classList.toggle("on", x === b); }); render(); });
  $("tbl").addEventListener("click", function (e) { var b = e.target.closest("[data-add]"); if (b) addTrack(b.dataset.add); });
  $("btnTheme").addEventListener("click", function () { var t = document.documentElement.getAttribute("data-theme") === "dark" ? "light" : "dark"; document.documentElement.setAttribute("data-theme", t); ls("ld-theme", t); });
  init();
})();
