/* 그래프·표 확대 창과 이미지 복사(2026-12-22 사용자) — 전 화면 공용.
   ZOOM.open(목록, i)      목록 = [{ t 제목, sub 덧붙임, html(칸을 채울 HTML을 돌려주는 함수), after(칸), rng 기간 [[이름, 행 수], …] }]. rng 가 있으면 위에 기간 단추가 생기고 html(행 수)로 다시 그린다. ‹ › 와 ← → 로 넘긴다
   ZOOM.copy(요소, 단추)    보이는 모양 그대로(글씨 비율 그대로) 가로 2000px 안팎 PNG 로 클립보드에
   그림은 화면 요소를 캔버스에 다시 그려 만든다 — 외부 글꼴이 그대로 나오고 CSP(img-src)에도 걸리지 않는다. */
(function () {
  "use strict";
  var box = null, L = [], at = 0, back = null, span = "";   // span = 고른 기간(다음 그래프로 넘겨도 유지)
  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (m) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[m]; }); }

  /* ---------- 화면 요소 → 캔버스 ---------- */
  function clear(c) { return !c || c === "none" || c === "transparent" || /^rgba\(.*, 0\)$/.test(c); }
  function rr(g, x, y, w, h, r) { r = Math.min(r || 0, w / 2, h / 2); g.beginPath(); if (r > 0 && g.roundRect) g.roundRect(x, y, w, h, r); else g.rect(x, y, w, h); }
  function font(s) { return (s.fontStyle === "italic" ? "italic " : "") + s.fontWeight + " " + s.fontSize + " " + s.fontFamily; }
  function svg(g, el, ox, oy) {
    [].forEach.call(el.querySelectorAll("rect,line,polyline,polygon,path,circle,text"), function (n) {
      if (n.closest("defs,clipPath,mask") || n.matches(".kd-hit,.wl-hit")) return;
      var s = getComputedStyle(n), m = n.getScreenCTM(); if (!m || s.display === "none" || s.visibility === "hidden") return;
      var op = 1; for (var p = n; p && p !== el.parentNode; p = p.parentNode) op *= +getComputedStyle(p).opacity; if (!op) return;
      g.save(); g.transform(m.a, m.b, m.c, m.d, m.e - ox, m.f - oy); g.globalAlpha = op;
      var sw = parseFloat(s.strokeWidth) || 0, f = !clear(s.fill), k = !clear(s.stroke) && sw > 0, a = function (q) { return n[q].baseVal.value; }, t = n.tagName.toLowerCase(), P = null;
      if (/^url/.test(s.fill)) { var st = document.querySelector(s.fill.replace(/^url\(["']?(.*#)?/, "#").replace(/["']?\).*/, "") + " stop"); f = !!st; g.fillStyle = st ? getComputedStyle(st).stopColor : "#888"; } else if (f) g.fillStyle = s.fill;
      if (k) { g.strokeStyle = s.stroke; g.lineWidth = sw; g.lineJoin = s.strokeLinejoin || "miter"; g.lineCap = s.strokeLinecap || "butt"; var d = (s.strokeDasharray || "none"); g.setLineDash(d === "none" ? [] : d.split(/[ ,]+/).map(parseFloat)); }
      var fo = +s.fillOpacity, so = +s.strokeOpacity;
      if (t === "text") {
        g.font = font(s); g.textAlign = s.textAnchor === "middle" ? "center" : s.textAnchor === "end" ? "right" : "left"; g.textBaseline = "alphabetic";
        var b = n.x.baseVal.length ? n.x.baseVal.getItem(0).value : 0, y = n.y.baseVal.length ? n.y.baseVal.getItem(0).value : 0;
        if (/middle|central/.test(s.dominantBaseline)) g.textBaseline = "middle";
        if (k) { g.lineJoin = "round"; g.strokeText(n.textContent, b, y); } if (f) { g.globalAlpha = op * fo; g.fillText(n.textContent, b, y); }
        g.restore(); return;
      }
      if (t === "rect") { rr(g, a("x"), a("y"), a("width"), a("height"), a("rx")); }
      else if (t === "circle") { g.beginPath(); g.arc(a("cx"), a("cy"), a("r"), 0, 7); }
      else if (t === "line") { g.beginPath(); g.moveTo(a("x1"), a("y1")); g.lineTo(a("x2"), a("y2")); f = false; }
      else if (t === "path") P = new Path2D(n.getAttribute("d") || "");
      else { g.beginPath(); for (var i = 0; i < n.points.numberOfItems; i++) { var q = n.points.getItem(i); g[i ? "lineTo" : "moveTo"](q.x, q.y); } if (t === "polygon") g.closePath(); }
      if (f) { g.globalAlpha = op * fo; P ? g.fill(P) : g.fill(); }
      if (k) { g.globalAlpha = op * so; if (P && s.vectorEffect === "non-scaling-stroke") { var M = new DOMMatrix([m.a, m.b, m.c, m.d, m.e - ox, m.f - oy]), Q = new Path2D(); Q.addPath(P, M); M = M.inverse(); g.transform(M.a, M.b, M.c, M.d, M.e, M.f); g.stroke(Q); } else P ? g.stroke(P) : g.stroke(); }
      g.restore();
    });
  }
  function text(g, n, s, ox, oy) {   // 줄이 바뀐 글은 줄마다 나눠 그린다
    var v = n.nodeValue; if (!/\S/.test(v)) return;
    var r = document.createRange(), run = "", x0 = 0, y0 = null, mid = 0;
    g.font = font(s); g.fillStyle = s.color; g.textAlign = "left"; g.textBaseline = "middle"; if ("letterSpacing" in g) g.letterSpacing = s.letterSpacing === "normal" ? "0px" : s.letterSpacing;
    function out() { if (/\S/.test(run)) g.fillText(run, x0 - ox, mid - oy); run = ""; }
    for (var i = 0; i < v.length; i++) {
      r.setStart(n, i); r.setEnd(n, i + 1); var b = r.getClientRects()[0]; if (!b || !b.width) continue;
      if (y0 == null || Math.abs(b.top - y0) > 3) { out(); y0 = b.top; x0 = b.left; mid = b.top + b.height / 2; }
      run += /\s/.test(v[i]) ? " " : v[i];
    }
    out();
  }
  function dom(g, el, ox, oy, op) {
    var s = getComputedStyle(el); if (s.display === "none" || s.visibility === "hidden" || el.matches("[data-noimg],.kd-tip")) return;
    op *= +s.opacity; g.globalAlpha = op;
    if (el.tagName.toLowerCase() === "svg") { svg(g, el, ox, oy); g.globalAlpha = op; return; }
    if (el.tagName === "CANVAS") { var c = el.getBoundingClientRect(); try { g.drawImage(el, c.left - ox, c.top - oy, c.width, c.height); } catch (e) {} return; }
    var b = el.getBoundingClientRect(), x = b.left - ox, y = b.top - oy;
    if (!clear(s.backgroundColor)) { g.fillStyle = s.backgroundColor; rr(g, x, y, b.width, b.height, parseFloat(s.borderTopLeftRadius)); g.fill(); }
    [["Top", x, y, b.width, 0], ["Bottom", x, y + b.height, b.width, 0], ["Left", x, y, 0, b.height], ["Right", x + b.width, y, 0, b.height]].forEach(function (q) {
      var w = parseFloat(s["border" + q[0] + "Width"]); if (!w || s["border" + q[0] + "Style"] === "none" || clear(s["border" + q[0] + "Color"])) return;
      var i = w / 2 * (/Top|Left/.test(q[0]) ? 1 : -1), h = q[3] > 0;
      g.strokeStyle = s["border" + q[0] + "Color"]; g.lineWidth = w; g.setLineDash([]); g.beginPath(); g.moveTo(q[1] + (h ? 0 : i), q[2] + (h ? i : 0)); g.lineTo(q[1] + q[3] + (h ? 0 : i), q[2] + q[4] + (h ? i : 0)); g.stroke();
    });
    [].forEach.call(el.childNodes, function (n) { if (n.nodeType === 3) { g.globalAlpha = op; text(g, n, s, ox, oy); } else if (n.nodeType === 1) dom(g, n, ox, oy, op); });
  }
  function bg(el) { for (var p = el; p; p = p.parentElement) { var c = getComputedStyle(p).backgroundColor; if (!clear(c)) return c; } return "#0A0E14"; }
  function shot(el) {
    var ready = document.fonts && document.fonts.ready || Promise.resolve();
    return ready.then(function () {
      var b = el.getBoundingClientRect(), pad = 18, w = b.width + pad * 2, h = b.height + pad * 2, k = Math.min(4, Math.max(2, 2000 / w), Math.sqrt(3e7 / (w * h)));
      var c = document.createElement("canvas"); c.width = Math.round(w * k); c.height = Math.round(h * k);
      var g = c.getContext("2d"); g.fillStyle = bg(el); g.fillRect(0, 0, c.width, c.height); g.scale(k, k);
      dom(g, el, b.left - pad, b.top - pad, 1);
      return new Promise(function (y, n) { c.toBlob(function (o) { o ? y(o) : n(new Error("png")); }, "image/png"); });
    });
  }
  function save(blob, name) { var u = URL.createObjectURL(blob), a = document.createElement("a"); a.href = u; a.download = (name || "그래프").replace(/[\\/:*?"<>|]/g, " ") + ".png"; document.body.appendChild(a); a.click(); a.remove(); setTimeout(function () { URL.revokeObjectURL(u); }, 5000); }
  function put(p, btn, name) {   // p = PNG Blob 약속. 클립보드가 막힌 곳에서는 파일로 저장
    var lab = btn && (btn.dataset.l || (btn.dataset.l = btn.textContent)), say = function (t, ok) { if (!btn) return; btn.textContent = t; btn.classList.toggle("done", !!ok); clearTimeout(btn._t); btn._t = setTimeout(function () { btn.textContent = lab; btn.classList.remove("done"); }, 1800); };
    var w; try { w = navigator.clipboard.write([new ClipboardItem({ "image/png": p })]); } catch (e) { w = Promise.reject(e); }
    return w.then(function () { say("복사됨", 1); }, function () { return p.then(function (b) { save(b, name); say("파일로 저장됨", 1); }); }).catch(function () { say("복사 실패"); });
  }
  function copy(el, btn, name) { return put(shot(el), btn, name); }

  /* ---------- 확대 창 ---------- */
  function show(i) {
    at = (i + L.length) % L.length; var o = L[at], f = box.querySelector(".zm-f");
    f.className = "zm-f" + (o.cls ? " " + o.cls : "");
    var R = o.rng || [], on = R.filter(function (r) { return r[0] === span; })[0] || R[R.length - 1], rb = box.querySelector(".zm-r");
    rb.hidden = R.length < 2; rb.innerHTML = R.map(function (r) { return '<button type="button" data-zr="' + esc(r[0]) + '" aria-pressed="' + (r === on) + '">' + esc(r[0]) + "</button>"; }).join("");
    f.innerHTML = '<div class="zm-h"><b>' + esc(o.t) + "</b>" + (o.sub ? "<span>" + esc(o.sub) + "</span>" : "") + "</div>" + o.html(on && on[1]);
    box.querySelector(".zm-n").textContent = L.length > 1 ? (at + 1) + " / " + L.length : "";
    box.querySelectorAll("[data-zs]").forEach(function (b) { b.hidden = L.length < 2; });
    var w = box.querySelector(".zm-w"); w.scrollTop = 0; w.scrollLeft = f.scrollWidth > w.clientWidth ? w.scrollWidth : 0;
    if (o.after) o.after(f);
  }
  function close() { if (!box || box.hidden) return; box.hidden = true; box.querySelector(".zm-f").innerHTML = ""; document.documentElement.classList.remove("zm-on"); if (back && back.isConnected) back.focus({ preventScroll: true }); }
  function open(list, i) {
    if (!list.length) return;
    if (!box) {
      box = document.createElement("div"); box.className = "zm"; box.hidden = true; box.setAttribute("role", "dialog"); box.setAttribute("aria-modal", "true"); box.setAttribute("aria-label", "그래프 확대");
      box.innerHTML = '<div class="zm-b"><div class="zm-t"><button type="button" data-zs="-1" aria-label="이전 그래프">‹</button><span class="zm-n"></span><button type="button" data-zs="1" aria-label="다음 그래프">›</button><span class="zm-r" role="group" aria-label="기간"></span><i></i><button type="button" class="zm-c">이미지 복사</button><button type="button" class="zm-x" aria-label="닫기">✕</button></div><div class="zm-w"><div class="zm-f"></div></div></div>';
      document.body.appendChild(box);
      box.addEventListener("click", function (e) {
        var s = e.target.closest("[data-zs]"); if (s) return show(at + +s.dataset.zs);
        var zr = e.target.closest("[data-zr]"); if (zr) { span = zr.dataset.zr; show(at); return; }
        if (e.target.closest(".zm-c")) { var zw = box.querySelector(".zm-w"), x0 = zw.scrollLeft, nn = L[at].t, y0 = zw.scrollTop; zw.scrollLeft = 0; zw.scrollTop = 0; return copy(box.querySelector(".zm-f"), box.querySelector(".zm-c"), nn).then(function () { zw.scrollLeft = x0; zw.scrollTop = y0; }); }
        if (e.target === box || e.target.closest(".zm-x")) close();
      });
    }
    back = document.activeElement; L = list; box.hidden = false; document.documentElement.classList.add("zm-on"); show(i || 0); box.querySelector(".zm-c").focus();
  }
  window.addEventListener("keydown", function (e) {   // 다른 화면 코드보다 먼저 붙인다 — 열려 있는 동안 ← → Esc 는 이 창이 먼저 받는다
    if (!box || box.hidden) return;
    if (e.key === "Escape") close(); else if (e.key === "ArrowLeft") show(at - 1); else if (e.key === "ArrowRight") show(at + 1);
    else if (e.key === "Tab") { var b = [].filter.call(box.querySelectorAll("button"), function (x) { return !x.hidden; }), k = b.indexOf(document.activeElement); e.preventDefault(); b[(k + (e.shiftKey ? -1 : 1) + b.length) % b.length].focus(); return; }
    else return;
    e.preventDefault(); e.stopImmediatePropagation();
  }, true);
  window.ZOOM = { open: open, close: close, copy: copy, put: put, shot: shot };
})();
