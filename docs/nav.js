/* 상단 메뉴 두 줄(2026-12-22 사용자) — 윗줄 = 일본·한국·미국·시장, 아랫줄 = 그 안의 화면. 전 페이지 공용.
   나라를 누르면 그 나라에서 마지막에 본 화면으로 간다(이 브라우저에 저장, es-nav). */
(function () {
  "use strict";
  var mk = document.querySelector("#topnav .market"), gp = document.querySelector("#topnav .mgrp"); if (!mk || !gp) return;
  var ALIAS = { uscal: "usa", jpcal: "jp", idx: "trd", jpx: "jps" }, index = !!mk.querySelector('a[href="#jp"]');
  function last() { try { return JSON.parse(localStorage.getItem("es-nav") || "{}") || {}; } catch (e) { return {}; } }
  function find(m) { return [].filter.call(mk.children, function (a) { return a.dataset.m === m; })[0]; }
  function go() {
    var a;
    if (index) { var m = (location.hash || "#jp").slice(1).split("/")[0]; a = find(ALIAS[m] || m) || find("jp"); }
    else a = mk.querySelector("a[aria-current]");
    if (!a) return;
    var g = a.dataset.g, L = last();
    mk.dataset.g = g;
    [].forEach.call(mk.children, function (x) { x.classList.toggle("on", x === a); if (x === a) x.setAttribute("aria-current", "page"); else x.removeAttribute("aria-current"); });
    if (L[g] !== a.dataset.m) { L[g] = a.dataset.m; try { localStorage.setItem("es-nav", JSON.stringify(L)); } catch (e) {} }
    [].forEach.call(gp.children, function (x) {
      x.classList.toggle("on", x.dataset.g === g);
      var t = L[x.dataset.g] && find(L[x.dataset.g]); if (t && t.dataset.g === x.dataset.g) x.setAttribute("href", t.getAttribute("href"));
    });
    if (mk.scrollWidth > mk.clientWidth) mk.scrollLeft = a.offsetLeft - mk.offsetLeft - (mk.clientWidth - a.offsetWidth) / 2;   // 좁은 화면에서 지금 화면이 가운데로
  }
  go();
  window.addEventListener("hashchange", go);
  window.addEventListener("resize", go);
})();
