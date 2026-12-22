/* 기업 창 맨 위 줄 + 메모(2026-12-22 사용자) — 전 탭 공용. app.js(기업 창)·lead.js(선행지표 기업 화면)·usre-screener.js(미국 부동산)가 부른다.
   [회사 이름] [스크리닝 · 스몰캡 · 선행지표 · 월차 · 리포트] [‹ 이전 | 다음 ›] [✕]
   어느 화면에 그 회사가 있나 = data/jp/xlink.json(tools/build_xlink.py). 이전·다음 순서 = 뒤에 보이는 목록 그대로. ← → 글쇠도 된다. */
(function () {
  "use strict";
  var X = null, XP = null, cur = null;
  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }
  function xl() { return XP || (XP = fetch("data/jp/xlink.json", { cache: "no-cache" }).then(function (r) { return r.ok ? r.json() : { c: {} }; }).catch(function () { return { c: {} }; }).then(function (d) { return (X = d); })); }

  /* ---------- 다른 화면으로 가는 링크 ---------- */
  var SCR = [["s", "jps", "스크리닝", "index.html#jps/c/"], ["m", "jpsm", "스몰캡", "index.html#jpsm/c/"], ["l", "lead", "선행지표", "lead.html#c/"], ["o", "jpm", "월차", "index.html#jpm/c/"]];
  function links(o) {
    if (!X) return "";
    var v = X.c[o.c], f = v ? v[0] : "", rep = v && v[1] != null ? v[1] : null, h = "", e = encodeURIComponent(o.c);
    if (o.m === "jp") SCR.forEach(function (s) {
      if (s[1] === o.k) h += '<b aria-current="page">' + s[2] + "</b>";
      else if (f.indexOf(s[0]) >= 0) h += '<a href="' + s[3] + e + '">' + s[2] + "</a>";
      else if (s[0] === "l" || s[0] === "o") h += '<span title="이 회사는 ' + s[2] + ' 자료가 없습니다">' + s[2] + "</span>";
    });
    if (rep != null) h += '<a href="research/' + (o.m === "us" ? "us/" : "") + e + "/stage2" + (rep ? "_" + rep : "") + '.html" target="_blank" rel="noopener">리포트 ↗</a>';
    else if (o.m === "jp") h += '<span title="아직 쓴 리포트가 없습니다">리포트</span>';
    return h;
  }

  /* ---------- 이전 · 다음 ---------- */
  var LISTS = [["tr[data-q3c]", "q3c"], ["[data-q3c]", "q3c"], ["tr[data-smc]", "smc"], ["tr[data-kc]", "kc"], ["tr.td-row[data-code]", "code"], ["tr.ea-r[data-c]", "c"], [".wl-r[data-c]", "c"], ["tr.main[data-c]", "c"], ["tr[data-c]", "c"],
    [".pcard[data-px]", "px"], [".st-nm[data-c]", "c"], ["[data-uct]", "uct"], ["[data-cc]", "cc"], [".hc[data-c],.mo-row[data-c],.eu-co[data-c]", "c"], ["[data-c]", "c"], [".td-ld[data-code],.nt-stk[data-code]", "code"]];
  function scan(root, c) {   // 뒤 목록에서 이 회사가 든 줄 묶음을 찾아 보이는 순서대로
    for (var i = 0; i < LISTS.length; i++) {
      var els = [].filter.call(root.querySelectorAll(LISTS[i][0]), function (x) { return x.dataset[LISTS[i][1]] && !x.closest(".cobar,#panel"); });
      if (!els.some(function (x) { return x.dataset[LISTS[i][1]] === c; })) continue;
      var seen = {}, out = [];
      els.forEach(function (x) { var k = x.dataset[LISTS[i][1]]; if (seen[k] || !x.getClientRects().length) return; seen[k] = 1; out.push({ c: k, el: x }); });
      if (out.length > 1 && seen[c]) return out;
    }
    return [];
  }
  function at(L, c) { for (var i = 0; i < L.length; i++) if (L[i].c === c) return i; return -1; }
  function seq(more) {
    if (!cur) return { L: [], i: -1 };
    var S = cur.seq && cur.seq() || [], k = at(S, cur.c); if (k >= 0) return { L: S, i: k, full: 1 };   // 목록이 전체 순서를 알면 그대로, 모르면 화면에 보이는 줄
    var L = scan(cur.root, cur.c), i = at(L, cur.c);
    if (more && i >= 0 && i === L.length - 1) {   // 화면에 나온 마지막 회사 → 「더 보기」를 대신 눌러 이어 감
      var b = cur.root.querySelector(".ls-more,#kmore,#jxmore,#umore,#tbmore,.x-btn[data-more]");
      if (b && b.getClientRects().length) { b.click(); L = scan(cur.root, cur.c); i = at(L, cur.c); }
    }
    return { L: L, i: i };
  }
  function step(d) {
    var q = seq(d > 0), t = q.i >= 0 && q.L[q.i + d]; if (!t) return;
    MOVED = true; cur.go(t.c, t.el);
  }
  var MOVED = false;
  function paint() {
    var b = cur && cur.bar; if (!b) return;
    var q = seq(false), n = q.L.length, nav = b.querySelector(".cb-nav");
    var more = q.i === n - 1 && !q.full && cur.root.querySelector(".ls-more,#kmore,#jxmore,#umore,#tbmore,.x-btn[data-more]");
    nav.hidden = q.i < 0 || n < 2; if (nav.hidden) return;
    nav.querySelector("span").textContent = (q.i + 1) + " / " + n + (q.full || !cur.root.querySelector(".ls-more,#kmore,#jxmore,#umore,#tbmore,.x-btn[data-more]") ? "" : "+");
    nav.querySelector('[data-d="-1"]').disabled = q.i === 0; nav.querySelector('[data-d="1"]').disabled = q.i === n - 1 && !more;
  }

  /* o = { host 넣을 곳, before 이 앞에(없으면 맨 앞), memoAfter 메모를 이 뒤에, x 닫기 단추(줄로 옮김), m 나라, k 지금 화면, c 코드, n 이름, root 목록이 있는 곳, seq 순서를 주는 함수(선택), go 이동 함수, on 열려 있나, scroll 맨 위로 올릴 곳 } */
  function mount(o) {
    var bar = document.createElement("div"); bar.className = "cobar"; o.bar = bar; cur = o;
    bar.innerHTML = '<div class="cb-n"><b>' + esc(o.n || o.c) + "</b><small>" + esc(o.c) + '</small></div><nav class="cb-l" aria-label="이 회사의 다른 화면">' + links(o) + '</nav><div class="cb-nav" hidden><button type="button" data-d="-1" title="이전 회사 (← 글쇠)">‹ 이전</button><span></span><button type="button" data-d="1" title="다음 회사 (→ 글쇠)">다음 ›</button></div>';
    o.host.insertBefore(bar, o.before || o.host.firstChild);
    if (o.x) bar.appendChild(o.x);
    bar.querySelector(".cb-nav").onclick = function (e) { var b = e.target.closest("button"); if (b && cur === o) step(+b.dataset.d); };
    if (!X) xl().then(function () { if (cur === o) bar.querySelector(".cb-l").innerHTML = links(o); });
    if (window.MEMOX) {
      var m = document.createElement("section"); m.className = "cb-memo"; m.innerHTML = "<h3>메모</h3>" + MEMOX.box(o.c);
      if (o.memoAfter) o.memoAfter.insertAdjacentElement("afterend", m); else bar.insertAdjacentElement("afterend", m);
      MEMOX.bind(m);
    }
    if (MOVED) { MOVED = false; if (o.scroll) o.scroll.scrollTop = 0; }
    paint(); if (bar.querySelector(".cb-nav").hidden) [400, 1500, 4000, 9000].forEach(function (ms) { setTimeout(function () { if (cur === o && bar.isConnected && bar.querySelector(".cb-nav").hidden) paint(); }, ms); });   // 주소로 바로 열면 목록이 창보다 늦게 그려진다
  }
  document.addEventListener("keydown", function (e) {
    if ((e.key !== "ArrowLeft" && e.key !== "ArrowRight") || e.defaultPrevented || e.ctrlKey || e.metaKey || e.altKey || e.shiftKey || !cur || !cur.bar.isConnected || (cur.on && !cur.on())) return;
    var t = e.target;
    if (t.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(t.tagName || "") || (t.closest && t.closest('[role="tablist"],[role="slider"]'))) return;
    for (var p = t; p && p.nodeType === 1 && p !== document.body && p !== cur.host; p = p.parentNode) if (p.scrollWidth > p.clientWidth + 4 && /auto|scroll/.test(getComputedStyle(p).overflowX)) return;   // 옆으로 미는 표 안에서는 표를 민다
    e.preventDefault(); step(e.key === "ArrowRight" ? 1 : -1);
  });
  window.COBAR = { mount: mount, paint: paint };
})();
