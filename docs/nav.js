/* 상단 메뉴 — 좁은 화면에서 지금 탭이 가려지지 않게 가운데로 옮긴다(전 페이지 공용) */
(function () {
  "use strict";
  function go() {
    var m = document.querySelector("#topnav .market"), a = m && m.querySelector("a.on, a[aria-current]");
    if (a && m.scrollWidth > m.clientWidth) m.scrollLeft = a.offsetLeft - m.offsetLeft - (m.clientWidth - a.offsetWidth) / 2;
  }
  window.addEventListener("hashchange", function () { setTimeout(go, 60); });
  window.addEventListener("load", function () { go(); setTimeout(go, 400); });
  window.addEventListener("resize", go);
})();
