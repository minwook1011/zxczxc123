/* 트래킹 보드 — 기업 카드·메모·트래킹 지표를 사이트에서 직접 고치고 GitHub 에 커밋한다.
 * 정본: docs/data/track/companies.json (저장 = GitHub contents API 로 커밋)
 * 주가: docs/data/track/px.json (tools/build_track_px.py 가 매일 갱신)
 * 저장 전 변경은 이 브라우저에 임시 보관(trk-draft) — 새로고침해도 안 사라짐 */
(function () {
  "use strict";
  var REPO = "minwook1011/zxczxc123", BRANCH = "main", PATH = "docs/data/track/companies.json";
  var API = "https://api.github.com/repos/" + REPO + "/contents/" + PATH;
  var STATUS = ["트래킹", "분석 완료", "보류"];
  var D = { updated: "", board: "", companies: [] }, PX = {}, PXU = "", MON = {};
  var dirty = {}, deleted = {}, boardDirty = false;
  var F = { q: "", st: "전체", sec: "", sort: "sector" };
  var openId = null;

  var $ = function (id) { return document.getElementById(id); };
  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }
  function ls(k, v) { try { if (v === undefined) return localStorage.getItem(k); if (v === null) localStorage.removeItem(k); else localStorage.setItem(k, v); } catch (e) { return null; } }
  function now() { var d = new Date(), p = function (n) { return (n < 10 ? "0" : "") + n; }; return d.getFullYear() + "-" + p(d.getMonth() + 1) + "-" + p(d.getDate()) + " " + p(d.getHours()) + ":" + p(d.getMinutes()); }
  function toast(t, ms) { var el = $("toast"); el.textContent = t; el.hidden = false; clearTimeout(toast._t); toast._t = setTimeout(function () { el.hidden = true; }, ms || 2600); }
  function byId(id) { for (var i = 0; i < D.companies.length; i++) if (D.companies[i].id === id) return D.companies[i]; return null; }

  /* ---------- 불러오기 ---------- */
  function getJSON(u) { return fetch(u + (u.indexOf("?") < 0 ? "?" : "&") + "nc=" + Date.now(), { cache: "no-store" }).then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); }); }
  function b64enc(s) { var b = new TextEncoder().encode(s), out = "", i; for (i = 0; i < b.length; i += 0x8000) out += String.fromCharCode.apply(null, b.subarray(i, i + 0x8000)); return btoa(out); }
  function b64dec(s) { var bin = atob(s.replace(/\s/g, "")), u = new Uint8Array(bin.length); for (var i = 0; i < bin.length; i++) u[i] = bin.charCodeAt(i); return new TextDecoder().decode(u); }
  function token() { return ls("trk-token") || ""; }
  function apiGet() {
    return fetch(API + "?ref=" + BRANCH + "&nc=" + Date.now(), { headers: { Authorization: "Bearer " + token(), Accept: "application/vnd.github+json" }, cache: "no-store" })
      .then(function (r) { if (!r.ok) throw new Error("GitHub 읽기 실패 (" + r.status + ")"); return r.json(); })
      .then(function (j) { return { sha: j.sha, data: JSON.parse(b64dec(j.content)) }; });
  }

  function load() {
    var src = token() ? apiGet().then(function (x) { return x.data; }).catch(function () { return getJSON("data/track/companies.json"); }) : getJSON("data/track/companies.json");
    Promise.all([src, getJSON("data/track/px.json").catch(function () { return { px: {} }; }),
      getJSON("/vantage-0910/data/jp/monthly/index.json").catch(function () { return { items: [] }; })]).then(function (r) {
      D = r[0]; D.companies = D.companies || []; PX = r[1].px || {}; PXU = r[1].updated || "";
      (r[2].items || []).forEach(function (it) { MON[it.c] = it; });
      restoreDraft();
      initFilters(); render(); saveState();
      var m = location.hash.match(/c=([^&]+)/); if (m) openDrawer(decodeURIComponent(m[1]));
    }).catch(function (e) { $("grid").innerHTML = '<div class="empty">목록을 못 불러왔어요 (' + esc(e.message) + ")</div>"; });
  }

  /* ---------- 임시 보관(저장 전 변경) ---------- */
  function draft() {
    var ids = Object.keys(dirty), del = Object.keys(deleted);
    if (!ids.length && !del.length && !boardDirty) { ls("trk-draft", null); return; }
    ls("trk-draft", JSON.stringify({ at: now(), board: boardDirty ? D.board : null, del: del,
      cos: ids.map(byId).filter(Boolean) }));
  }
  function restoreDraft() {
    var s = ls("trk-draft"); if (!s) return;
    try {
      var x = JSON.parse(s);
      (x.cos || []).forEach(function (c) { var i = D.companies.findIndex(function (o) { return o.id === c.id; }); if (i >= 0) D.companies[i] = c; else D.companies.push(c); dirty[c.id] = 1; });
      (x.del || []).forEach(function (id) { D.companies = D.companies.filter(function (o) { return o.id !== id; }); deleted[id] = 1; });
      if (x.board != null) { D.board = x.board; boardDirty = true; }
      toast("저장 안 한 변경을 이어서 불러왔어요 (" + x.at + ")", 3500);
    } catch (e) { ls("trk-draft", null); }
  }
  function touch(c) { c.updated = now(); dirty[c.id] = 1; draft(); saveState(); }
  function nDirty() { return Object.keys(dirty).length + Object.keys(deleted).length + (boardDirty ? 1 : 0); }
  function saveState() {
    var n = nDirty(), el = $("saveState");
    el.textContent = n ? "저장 안 한 변경 " + n + "개" : (D.updated ? "마지막 저장 " + D.updated : "");
    el.classList.toggle("dirty", !!n); $("btnSave").disabled = !n;
  }

  /* ---------- 저장(GitHub 커밋) ---------- */
  function merge(remote) {
    var out = remote; out.companies = out.companies || [];
    Object.keys(deleted).forEach(function (id) { out.companies = out.companies.filter(function (c) { return c.id !== id; }); });
    Object.keys(dirty).forEach(function (id) {
      var c = byId(id); if (!c) return;
      var i = out.companies.findIndex(function (o) { return o.id === id; });
      if (i >= 0) out.companies[i] = c; else out.companies.push(c);
    });
    if (boardDirty) out.board = D.board;
    out.updated = now();
    return out;
  }
  function save(retry) {
    if (!token()) { openSettings("저장하려면 먼저 GitHub 토큰을 넣어 주세요."); return; }
    $("btnSave").disabled = true; $("saveState").textContent = "저장 중…";
    apiGet().then(function (x) {
      var data = merge(x.data);
      var n = nDirty();
      return fetch(API, { method: "PUT", headers: { Authorization: "Bearer " + token(), Accept: "application/vnd.github+json", "Content-Type": "application/json" },
        body: JSON.stringify({ message: "track: 트래킹 보드 수정 " + n + "건 " + data.updated, content: b64enc(JSON.stringify(data, null, 1) + "\n"), sha: x.sha, branch: BRANCH }) })
        .then(function (r) {
          if ((r.status === 409 || r.status === 422) && !retry) return save(true);
          if (!r.ok) return r.json().catch(function () { return {}; }).then(function (j) { throw new Error((j.message || "") + " (" + r.status + ")"); });
          D = data; dirty = {}; deleted = {}; boardDirty = false; ls("trk-draft", null);
          render(); saveState(); toast("저장했어요 — 사이트에는 1~2분 뒤 반영돼요");
        });
    }).catch(function (e) { saveState(); toast("저장 실패: " + e.message + " — 변경은 이 브라우저에 남아 있어요", 5000); });
  }

  /* ---------- 주가 ---------- */
  function series(id) { return PX[id] || null; }
  function ret(s, weeks) { if (!s || s.length < 2) return null; var a = s[Math.max(0, s.length - 1 - weeks)][1], b = s[s.length - 1][1]; return a ? (b / a - 1) * 100 : null; }
  function pct(v) { return v == null ? "—" : (v > 0 ? "+" : "") + v.toFixed(0) + "%"; }
  function cls(v) { return v == null ? "" : v >= 0 ? "pos" : "neg"; }
  function spark(s, w, h, pad) {
    if (!s || s.length < 2) return '<svg class="spark" viewBox="0 0 100 30" preserveAspectRatio="none"><text x="50" y="18" text-anchor="middle" font-size="7" fill="currentColor" opacity=".45">주가 갱신 대기</text></svg>';
    var v = s.map(function (p) { return p[1]; }), mn = Math.min.apply(null, v), mx = Math.max.apply(null, v), r = mx - mn || 1;
    pad = pad || 2;
    var pts = v.map(function (y, i) { return (i / (v.length - 1) * w).toFixed(1) + "," + (pad + (1 - (y - mn) / r) * (h - pad * 2)).toFixed(1); }).join(" ");
    var up = v[v.length - 1] >= v[0], col = up ? "var(--up)" : "var(--down)";
    return '<svg class="spark" viewBox="0 0 ' + w + " " + h + '" preserveAspectRatio="none" aria-hidden="true">' +
      '<polygon points="0,' + h + " " + pts + " " + w + "," + h + '" fill="' + col + '" opacity=".08"/>' +
      '<polyline points="' + pts + '" fill="none" stroke="' + col + '" stroke-width="1.6" vector-effect="non-scaling-stroke"/></svg>';
  }

  /* ---------- 월차(100억 월차 원장) ---------- */
  function mon12(id) { var it = MON[id]; return it && it.h12 && it.h12.length ? it.h12.slice(-12) : null; }
  function heat(v) { if (v == null) return ""; var a = (0.15 + Math.min(Math.abs(v) / 18, 1) * 0.6).toFixed(2); return "background:" + (v >= 0 ? "rgba(226,90,105," + a + ")" : "rgba(80,125,220," + a + ")"); }
  function mstrip(c) {
    var h = mon12(c.id); if (!h) return "";
    var last = h[h.length - 1], lv = last[1] == null ? null : last[1] - 100;
    return '<div class="mstrip" title="월차 12개월 전년비">' + h.map(function (p) { var v = p[1] == null ? null : p[1] - 100; return '<i style="' + heat(v) + '" title="' + p[0] + " " + (v == null ? "—" : (v > 0 ? "+" : "") + v.toFixed(1) + "%") + '"></i>'; }).join("") +
      '</div><div class="mstrip-cap"><span>월차 ' + esc(last[0].slice(2).replace("-", ".")) + '</span><b class="' + cls(lv) + '">' + (lv == null ? "—" : (lv > 0 ? "+" : "") + lv.toFixed(1) + "%") + "</b></div>";
  }
  function monSection(c) {
    var h = mon12(c.id), it = MON[c.id]; if (!h) return "";
    var hk = String(it.hk || "").replace(/ ?전년比$/, "").split("既存店").join("기존점 ").split("全店").join("전점 ").split("売上高").join("매출").split("客数").join("객수").split("客単価").join("객단가");
    return '<div class="d-sec"><h4>월차 <span class="muted">' + esc(hk) + " · 전년 대비 % · " + esc(it.pub || "") + ' 공시</span></h4><table class="mrow"><tr>' +
      h.map(function (p) { return "<th>" + esc(p[0].slice(2).replace("-", ".")) + "</th>"; }).join("") + "</tr><tr>" +
      h.map(function (p) { var v = p[1] == null ? null : p[1] - 100; return '<td class="hc" style="text-align:center"><span style="display:block;padding:3px 0;border-radius:4px;font-weight:600;' + heat(v) + '">' + (v == null ? "·" : (v > 0 ? "+" : "") + Math.round(v)) + "</span></td>"; }).join("") +
      '</tr></table><p class="muted" style="margin:6px 0 0"><a href="monthly-screen.html">월차 스크리닝에서 조건 보기 →</a>' + (it.src ? ' · <a href="' + esc(it.src) + '" target="_blank" rel="noopener noreferrer">최근 원문</a>' : "") + "</p></div>";
  }

  /* ---------- 필터·목록 ---------- */
  function sectors() { var m = {}; D.companies.forEach(function (c) { var s = (c.sector || "").trim() || "섹터 미정"; m[s] = (m[s] || 0) + 1; }); return m; }
  function initFilters() {
    $("segStatus").innerHTML = ["전체"].concat(STATUS).map(function (s) { return '<button type="button" data-s="' + esc(s) + '">' + esc(s) + "</button>"; }).join("");
    fillSectors();
    $("board").value = D.board || "";
  }
  function fillSectors() {
    var m = sectors(), ks = Object.keys(m).sort(function (a, b) { return m[b] - m[a]; });
    $("selSector").innerHTML = '<option value="">전체 섹터</option>' + ks.map(function (k) { return '<option value="' + esc(k) + '">' + esc(k) + " (" + m[k] + ")</option>"; }).join("");
    $("selSector").value = F.sec;
    $("secList").innerHTML = ks.filter(function (k) { return k !== "섹터 미정"; }).map(function (k) { return '<option value="' + esc(k) + '">'; }).join("");
  }
  function match(c) {
    if (F.st !== "전체" && (c.status || "트래킹") !== F.st) return false;
    if (F.sec && ((c.sector || "").trim() || "섹터 미정") !== F.sec) return false;
    if (!F.q) return true;
    var hay = [c.n, c.ticker, c.id, c.sector, c.bm, c.memo, (c.tags || []).join(" "), (c.watch || []).map(function (w) { return w.k + " " + w.note; }).join(" ")].join(" ").toLowerCase();
    return F.q.split(/\s+/).every(function (t) { return hay.indexOf(t) >= 0; });
  }
  function card(c) {
    var s = series(c.id), y1 = ret(s, 52), y3 = s ? ret(s, s.length - 1) : null, st = c.status || "트래킹";
    var badge = st === "분석 완료" ? '<span class="chip ok">분석 완료</span>' : st === "보류" ? '<span class="chip dim">보류</span>' : "";
    var srcs = (c.src || []).map(function (x) { return x === "오프라인 스터디" ? "스터디" : x; });
    var nw = (c.watch || []).filter(function (w) { return w.k; }).length;
    return '<article class="card' + (st === "분석 완료" ? " done" : st === "보류" ? " hold" : "") + '" data-id="' + esc(c.id) + '" tabindex="0">' +
      '<div class="c-top"><span class="c-name">' + esc(c.n) + '</span><span class="c-tk">' + esc(c.market === "JP" || !c.market ? c.ticker : c.market + " · " + c.ticker) + "</span>" +
      '<span class="c-badges">' + badge + srcs.map(function (x) { return '<span class="chip' + (x === "4단계" ? " warn" : "") + '">' + esc(x) + "</span>"; }).join("") + "</span></div>" +
      '<div class="c-sec">' + esc(c.sector || "섹터 미정") + "</div>" +
      '<div class="c-bm">' + esc(c.bm || "핵심 BM을 적어 주세요") + "</div>" +
      spark(s, 240, 46) + mstrip(c) +
      '<div class="c-ret"><span>1년 <b class="' + cls(y1) + '">' + pct(y1) + '</b></span><span>3년 <b class="' + cls(y3) + '">' + pct(y3) + "</b></span>" +
      (s ? "<span>" + esc(s[s.length - 1][1].toLocaleString()) + "</span>" : "") + "</div>" +
      (nw ? '<div class="c-watch">● 트래킹 지표 ' + nw + "개</div>" : "") +
      (c.memo ? '<div class="c-memo">' + esc(c.memo) + "</div>" : "") + "</article>";
  }
  function render() {
    var rows = D.companies.filter(match), g = $("grid");
    $("sub").textContent = "기업 " + D.companies.length + "개 · 분석 완료 " + D.companies.filter(function (c) { return c.status === "분석 완료"; }).length + "개" + (PXU ? " · 주가 " + PXU : "");
    document.querySelectorAll("#segStatus button").forEach(function (b) { b.classList.toggle("on", b.dataset.s === F.st); });
    if (!rows.length) { g.innerHTML = '<div class="empty">맞는 기업이 없어요</div>'; return; }
    var y1 = function (c) { var v = ret(series(c.id), 52); return v == null ? -1e9 : v; };
    if (F.sort === "sector") {
      var done = rows.filter(function (c) { return c.status === "분석 완료"; }), rest = rows.filter(function (c) { return c.status !== "분석 완료"; });
      var grp = {}; rest.forEach(function (c) { var s = (c.sector || "").trim() || "섹터 미정"; (grp[s] = grp[s] || []).push(c); });
      var ks = Object.keys(grp).sort(function (a, b) { return (a === "섹터 미정") - (b === "섹터 미정") || grp[b].length - grp[a].length || a.localeCompare(b, "ko"); });
      var html = done.length ? section("분석 완료 — 지표 보며 매매", done) : "";
      ks.forEach(function (k) { html += section(k, grp[k].sort(function (a, b) { return a.n.localeCompare(b.n, "ko"); })); });
      g.innerHTML = html;
    } else {
      rows = rows.slice().sort(F.sort === "updated" ? function (a, b) { return (b.updated || "").localeCompare(a.updated || ""); }
        : F.sort === "y1" ? function (a, b) { return y1(b) - y1(a); } : function (a, b) { return a.n.localeCompare(b.n, "ko"); });
      g.innerHTML = '<div class="cards">' + rows.map(card).join("") + "</div>";
    }
  }
  function section(t, list) { return '<div class="group"><h2>' + esc(t) + "</h2><span>" + list.length + '개</span></div><div class="cards">' + list.map(card).join("") + "</div>"; }

  /* ---------- 상세·편집 ---------- */
  function bigChart(s) {
    if (!s || s.length < 2) return '<p class="muted">주가 데이터가 아직 없어요. 다음 주가 갱신(매일 저녁) 때 생겨요.</p>';
    var w = 680, h = 170, v = s.map(function (p) { return p[1]; }), mn = Math.min.apply(null, v), mx = Math.max.apply(null, v), r = mx - mn || 1;
    var X = function (i) { return i / (v.length - 1) * w; }, Y = function (y) { return 8 + (1 - (y - mn) / r) * (h - 16); };
    var pts = v.map(function (y, i) { return X(i).toFixed(1) + "," + Y(y).toFixed(1); }).join(" ");
    var up = v[v.length - 1] >= v[0], col = up ? "var(--up)" : "var(--down)", ticks = "";
    var lastY = "";
    s.forEach(function (p, i) { var yr = p[0].slice(0, 4); if (yr !== lastY && i > 0) ticks += '<line x1="' + X(i).toFixed(1) + '" x2="' + X(i).toFixed(1) + '" y1="0" y2="' + h + '" stroke="var(--line)" stroke-dasharray="2 3"/><text x="' + (X(i) + 3).toFixed(1) + '" y="' + (h - 3) + '" font-size="10" fill="var(--ink-mute)">' + yr + "</text>"; lastY = yr; });
    return '<svg class="bigchart" id="bigc" viewBox="0 0 ' + w + " " + h + '" preserveAspectRatio="none">' + ticks +
      '<polygon points="0,' + h + " " + pts + " " + w + "," + h + '" fill="' + col + '" opacity=".08"/>' +
      '<polyline points="' + pts + '" fill="none" stroke="' + col + '" stroke-width="1.8" vector-effect="non-scaling-stroke"/>' +
      '<line id="bigc-x" y1="0" y2="' + h + '" stroke="var(--ink-mute)" stroke-width="1" vector-effect="non-scaling-stroke" opacity="0"/></svg>' +
      '<div class="chart-cap"><span id="bigc-t">' + esc(s[0][0]) + " → " + esc(s[s.length - 1][0]) + '</span><span>최저 ' + mn.toLocaleString() + " · 최고 " + mx.toLocaleString() + " · 현재 " + v[v.length - 1].toLocaleString() + "</span></div>";
  }
  function rowsTable(key, cols, list) {
    return '<table class="rows" data-key="' + key + '"><thead><tr>' + cols.map(function (c) { return "<th>" + esc(c[1]) + "</th>"; }).join("") + "<th></th></tr></thead><tbody>" +
      list.map(function (r, i) { return "<tr>" + cols.map(function (c) { return '<td><input data-i="' + i + '" data-f="' + c[0] + '" value="' + esc(r[c[0]] || "") + '" placeholder="' + esc(c[2] || "") + '"></td>'; }).join("") +
        '<td class="x"><button type="button" class="btn ghost" data-del="' + i + '" title="지우기">✕</button></td></tr>'; }).join("") + "</tbody></table>" +
      '<button type="button" class="btn add-row" data-add="' + key + '">＋ 줄 추가</button>';
  }
  var WCOLS = [["k", "트래킹 데이터·선행지표", "예: 월차 기존점 매출"], ["src", "어디서 보나", "예: 회사 IR 월차, 텔레"], ["rule", "알림 기준", "예: 전년비 +10% 넘으면"], ["note", "메모", ""]];
  var LCOLS = [["t", "이름", "예: IR 자료실"], ["u", "주소", "https://"]];
  function openDrawer(id) {
    var c = byId(id); if (!c) return;
    openId = id; c.watch = c.watch || []; c.links = c.links || [];
    var s = series(id), st = c.status || "트래킹";
    var team = c.team && c.team.comments && c.team.comments.length ? '<div class="d-sec"><h4>팀 코멘트 <span class="muted">오프라인 스터디' + (c.team.avg != null ? " · 평균 " + c.team.avg + "점" : "") + "</span></h4><div class=\"team\">" +
      c.team.comments.map(function (m) { return "<div><b>" + esc(m.n) + (m.s != null ? " · " + esc(m.s) + "점" : "") + "</b>\n" + esc(m.t) + "</div>"; }).join("") + "</div></div>" : "";
    var reps = (c.reports || []).map(function (u) { var k = /stage3/.test(u) ? "3단계 리포트" : /stagem/.test(u) ? "월차 리포트" : "2단계 리포트"; return '<a href="' + esc(u) + '" target="_blank" rel="noopener">' + k + "</a>"; }).join("");
    if (c.market === "JP" || !c.market) reps += '<a href="https://kabutan.jp/stock/?code=' + encodeURIComponent(c.ticker) + '" target="_blank" rel="noopener noreferrer">카부탄</a>';
    $("drawer").innerHTML =
      '<div class="d-head"><div class="grow"><input class="in-title" data-f="n" value="' + esc(c.n) + '" aria-label="회사명">' +
      '<div class="d-meta"><select data-f="market" aria-label="시장">' + ["JP", "US", "KR"].map(function (m) { return "<option" + ((c.market || "JP") === m ? " selected" : "") + ">" + m + "</option>"; }).join("") + "</select>" +
      '<input class="w-tk" data-f="ticker" value="' + esc(c.ticker) + '" aria-label="티커">' +
      '<input class="w-sec" data-f="sector" list="secList" value="' + esc(c.sector || "") + '" placeholder="섹터" aria-label="섹터">' +
      (c.src || []).map(function (x) { return '<span class="chip' + (x === "4단계" ? " warn" : "") + '">' + esc(x) + "</span>"; }).join("") + "</div></div>" +
      '<button type="button" class="btn icon" id="dClose" aria-label="닫기">✕</button></div>' +
      '<div class="d-sec"><h4>상태</h4><div class="seg status-seg" id="dStatus">' + STATUS.map(function (x) { return '<button type="button" data-s="' + x + '"' + (x === st ? ' class="on"' : "") + ">" + x + "</button>"; }).join("") + "</div></div>" +
      '<div class="d-sec"><h4>주가 3년 <span class="muted">주봉</span></h4>' + bigChart(s) + "</div>" + monSection(c) +
      '<div class="d-sec"><h4>핵심 BM</h4><textarea data-f="bm" rows="2" placeholder="어떤 섹터에서 무엇으로 돈을 버는지 한두 줄">' + esc(c.bm || "") + "</textarea></div>" +
      '<div class="d-sec"><h4>트래킹 데이터·선행지표 <span class="muted">분석 끝난 기업은 여기만 보고 매매 · 알림 기준은 나중에 자동 알림에 써요</span></h4>' + rowsTable("watch", WCOLS, c.watch) + "</div>" +
      '<div class="d-sec"><h4>자유 메모 <span class="muted">생각·근거·체크포인트 아무거나</span></h4><textarea class="memo" data-f="memo" placeholder="자유롭게 적어 두세요">' + esc(c.memo || "") + "</textarea></div>" +
      '<div class="d-sec"><h4>태그 <span class="muted">쉼표로 구분</span></h4><input class="full" data-f="tags" value="' + esc((c.tags || []).join(", ")) + '"></div>' +
      '<div class="d-sec"><h4>링크</h4>' + rowsTable("links", LCOLS, c.links) + "</div>" +
      (reps ? '<div class="d-sec"><h4>리포트·자료</h4><div class="reps">' + reps + "</div></div>" : "") + team +
      '<div class="d-foot"><span>추가 ' + esc(c.added || "—") + " · 수정 " + esc(c.updated || "—") + '</span><button type="button" class="btn danger" id="dDel">이 기업 지우기</button></div>';
    $("drawer").hidden = false; $("scrim").hidden = false; document.body.style.overflow = "hidden";
    history.replaceState(null, "", "#c=" + encodeURIComponent(id));
    bindDrawer(c);
  }
  function bindDrawer(c) {
    var dr = $("drawer");
    dr.querySelectorAll("[data-f]").forEach(function (el) {
      if (el.closest("table")) return;
      el.addEventListener("input", function () {
        var f = el.dataset.f;
        c[f] = f === "tags" ? el.value.split(",").map(function (t) { return t.trim(); }).filter(Boolean) : el.value;
        if (f === "ticker") c.ticker = c.ticker.trim().toUpperCase();
        touch(c);
      });
    });
    dr.querySelectorAll("textarea").forEach(autoGrow);
    $("dStatus").addEventListener("click", function (e) { var b = e.target.closest("button"); if (!b) return; c.status = b.dataset.s; this.querySelectorAll("button").forEach(function (x) { x.classList.toggle("on", x === b); }); touch(c); });
    dr.querySelectorAll("table.rows").forEach(function (t) {
      var key = t.dataset.key;
      t.addEventListener("input", function (e) { var el = e.target; if (!el.dataset.f) return; c[key][+el.dataset.i][el.dataset.f] = el.value; touch(c); });
      t.addEventListener("click", function (e) { var b = e.target.closest("[data-del]"); if (!b) return; c[key].splice(+b.dataset.del, 1); touch(c); openDrawer(c.id); });
    });
    dr.querySelectorAll("[data-add]").forEach(function (b) { b.addEventListener("click", function () { var key = b.dataset.add; c[key].push({}); touch(c); openDrawer(c.id); var ins = $("drawer").querySelectorAll('table[data-key="' + key + '"] tr:last-child input'); if (ins[0]) ins[0].focus(); }); });
    $("dClose").onclick = closeDrawer;
    $("dDel").onclick = function () {
      if (!confirm(c.n + "을(를) 목록에서 지울까요? 저장을 눌러야 GitHub에도 반영돼요.")) return;
      D.companies = D.companies.filter(function (o) { return o.id !== c.id; }); delete dirty[c.id]; deleted[c.id] = 1; draft(); saveState(); closeDrawer(); fillSectors();
    };
    var svg = $("bigc"), s = series(c.id);
    if (svg && s) svg.addEventListener("mousemove", function (e) {
      var r = svg.getBoundingClientRect(), i = Math.round((e.clientX - r.left) / r.width * (s.length - 1)); i = Math.max(0, Math.min(s.length - 1, i));
      var x = i / (s.length - 1) * 680, ln = $("bigc-x"); ln.setAttribute("x1", x); ln.setAttribute("x2", x); ln.setAttribute("opacity", ".6");
      $("bigc-t").textContent = s[i][0] + " · " + s[i][1].toLocaleString();
    });
  }
  function autoGrow(t) {
    var min = t.classList.contains("memo") ? 220 : t.id === "board" ? 70 : 40;
    var f = function () { t.style.height = "0px"; t.style.height = Math.max(t.scrollHeight + 2, min) + "px"; };
    t.addEventListener("input", f); setTimeout(f, 0);
  }
  function closeDrawer() { $("drawer").hidden = true; $("scrim").hidden = true; document.body.style.overflow = ""; openId = null; history.replaceState(null, "", location.pathname); fillSectors(); render(); }

  /* ---------- 추가·설정 ---------- */
  function openSettings(msg) { $("tok").value = ""; $("tokState").textContent = msg || (token() ? "토큰이 저장돼 있어요. 바꾸려면 새 토큰을 넣으세요." : "아직 토큰이 없어요."); $("dlgSet").showModal(); }
  function addCompany() {
    var mk = $("addMk").value, tk = $("addTk").value.trim().toUpperCase(), nm = $("addNm").value.trim();
    if (!tk && !nm) { toast("티커나 회사명을 넣어 주세요"); return; }
    var id = mk === "JP" ? (tk || nm) : mk + ":" + (tk || nm);
    if (byId(id)) { toast("이미 있는 기업이에요"); openDrawer(id); return; }
    var c = { id: id, market: mk, ticker: tk, n: nm || tk, sector: $("addSc").value.trim(), bm: $("addBm").value.trim(), src: ["직접 추가"], status: "트래킹", tags: [], memo: "", watch: [], links: [], added: now(), updated: now() };
    D.companies.push(c); delete deleted[id]; touch(c); fillSectors(); render(); openDrawer(id);
    ["addTk", "addNm", "addSc", "addBm"].forEach(function (k) { $(k).value = ""; });
  }

  /* ---------- 이벤트 ---------- */
  $("q").addEventListener("input", function () { F.q = this.value.trim().toLowerCase(); render(); });
  $("segStatus").addEventListener("click", function (e) { var b = e.target.closest("button"); if (!b) return; F.st = b.dataset.s; render(); });
  $("selSector").addEventListener("change", function () { F.sec = this.value; render(); });
  $("selSort").addEventListener("change", function () { F.sort = this.value; render(); });
  $("grid").addEventListener("click", function (e) { var c = e.target.closest(".card"); if (c) openDrawer(c.dataset.id); });
  $("grid").addEventListener("keydown", function (e) { if (e.key === "Enter") { var c = e.target.closest(".card"); if (c) openDrawer(c.dataset.id); } });
  $("scrim").addEventListener("click", closeDrawer);
  document.addEventListener("keydown", function (e) { if (e.key === "Escape" && openId) closeDrawer(); if ((e.ctrlKey || e.metaKey) && e.key === "s") { e.preventDefault(); if (nDirty()) save(); } });
  $("board").addEventListener("input", function () { D.board = this.value; boardDirty = true; draft(); saveState(); });
  autoGrow($("board"));
  $("btnSave").addEventListener("click", function () { save(false); });
  $("btnSet").addEventListener("click", function () { openSettings(); });
  $("tokSave").addEventListener("click", function () { var v = $("tok").value.trim(); if (v) { ls("trk-token", v); toast("토큰을 이 브라우저에 저장했어요"); } });
  $("tokClear").addEventListener("click", function () { ls("trk-token", null); $("tokState").textContent = "토큰을 지웠어요."; });
  $("btnExport").addEventListener("click", function () { var a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([JSON.stringify(D, null, 1)], { type: "application/json" })); a.download = "track-companies.json"; a.click(); });
  $("btnAdd").addEventListener("click", function () { $("dlgAdd").showModal(); $("addTk").focus(); });
  $("addOk").addEventListener("click", function () { addCompany(); });
  $("btnTheme").addEventListener("click", function () { var t = document.documentElement.getAttribute("data-theme") === "dark" ? "light" : "dark"; document.documentElement.setAttribute("data-theme", t); ls("ld-theme", t); });
  window.addEventListener("beforeunload", function (e) { if (nDirty()) { e.preventDefault(); e.returnValue = ""; } });
  load();
})();
