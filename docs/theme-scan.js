/* 「테마 스캔」 화면. 평일 09:40 예약 작업(tools/theme_scan/README.md)이
   docs/theme-scan/YYYY-MM-DD.html 과 index.json 을 올린다. 날짜를 고르면 그날 페이지를 아래 칸에 띄운다. */
(function () {
  "use strict";
  var frame = document.getElementById("ts-frame");
  var sel = document.getElementById("ts-date");
  var info = document.getElementById("ts-info");
  var open = document.getElementById("ts-open");
  var cur = null;

  function theme() { return document.documentElement.getAttribute("data-theme") === "light" ? "light" : "dark"; }
  function load(d) {
    cur = d;
    frame.src = "theme-scan/" + d + ".html?embed=1&theme=" + theme();
    open.href = "theme-scan/" + d + ".html?theme=" + theme();
    if (location.hash.slice(1) !== d) history.replaceState(null, "", "#" + d);
  }

  document.getElementById("themeBtn").addEventListener("click", function () {
    var t = theme() === "light" ? "dark" : "light";
    document.documentElement.setAttribute("data-theme", t);
    try { localStorage.setItem("ld-theme", t); } catch (e) {}
    if (cur) load(cur);
  });
  sel.addEventListener("change", function () { load(sel.value); });

  fetch("theme-scan/index.json?v=" + Date.now()).then(function (r) { return r.ok ? r.json() : Promise.reject(r.status); }).then(function (ix) {
    var list = (ix.days || []).slice().sort(function (a, b) { return a.date < b.date ? 1 : -1; });
    if (!list.length) { info.textContent = "아직 올라온 스캔이 없습니다."; return; }
    sel.innerHTML = list.map(function (x) {
      var c = x.counts || {};
      return '<option value="' + x.date + '">' + x.date + "  ·  미국 " + (c.US || 0) + " · 한국 " + (c.KR || 0) + " · 일본 " + (c.JP || 0) + "</option>";
    }).join("");
    info.textContent = "최근 갱신 " + (ix.updated || list[0].date);
    var want = location.hash.slice(1);
    var pick = list.some(function (x) { return x.date === want; }) ? want : list[0].date;
    sel.value = pick;
    load(pick);
  }).catch(function () { info.textContent = "스캔 목록을 불러오지 못했습니다."; });
})();
