/* jpm.js — 200억 월차 탭(#jpm). 100억 「일본 소비재 월차」(jp-monthly.js)를 그대로 옮김(2026-12-11 사용자: 100억 사이트랑 똑같이).
   데이터: data/jp/monthly/vx/ = 100억 원장 복사본(tools/build_monthly.py vx_sync). 바뀐 점: 12개월 칸·표에 바탕색을 쓰지 않고 글자색(진한 빨강·파랑)만.
   원래 머리말: jp-monthly.js — 데이터 허브 '일본 소비재 월차' (datahub.html#jpm)
   2026-10-12 사용자: 일본 기업 스크리너에 모은 월차(月次)의 원본을 데이터 허브에도 모아 둔다.
   데이터: data/jp/monthly/index.json(회사 목록·최근 새로 나온 월차) + data/jp/monthly/<코드>.json(달별 원본 표, 열 이름 원문)
   만드는 쪽: build_jp_monthly_hub.py(예약 작업 vantage-jp-monthly 가 월차를 받을 때마다). 새 월차는 텔레그램으로도 나간다.
   전년比 값은 '전년 같은 달 = 100' 지수 그대로 싣고, 옆에 ±%로 풀어 준다. */
(function () {
  "use strict";
  var host = null;
  var BASE = "data/jp/monthly/vx/";
  // 열 이름 풀이 — 긴 말부터 바꾼다. 못 바꾼 말(브랜드·점포 이름 등)은 원문 그대로 둔다
  var DICT = [["購入お客様単価伸長率", "구매 객단가 신장률"], ["調理済み商品お届け数", "조리 완제품 배달 수"], ["アミューズメント施設", "어뮤즈먼트 시설"], ["国内飲料事業販売本数", "국내 음료 판매 개수"], ["購入お客様数伸長率", "구매 객수 신장률"], ["鉄道輸送人員定期外", "철도 수송 인원(정기권 외)"], ["カードキャッシング", "카드 현금서비스"], ["オンラインショップ", "온라인숍"], ["プレミアムサービス", "프리미엄 서비스"], ["マックスバリュ東海", "맥스밸류도카이"], ["インターナショナル", "인터내셔널"], ["鉄道輸送人員定期", "철도 수송 인원(정기권)"], ["アミューズメント", "어뮤즈먼트"], ["リボ分割払い残高", "리볼빙·할부 잔액"], ["ビジネスユニット", "사업부"], ["デベロップメント", "개발"], ["タイムズカー車両", "타임즈카 차량"], ["データベース活用", "데이터베이스 활용"], ["セブン‐イレブン", "세븐일레븐"], ["ファミリーマート", "패밀리마트"], ["横浜ファーマシー", "요코하마파머시"], ["取得業態を除く", "인수 업태 제외"], ["営業貸付金残高", "영업 대출금 잔액"], ["ドラッグストア", "드럭스토어"], ["ディスカウント", "디스카운트"], ["ビジネスウェア", "비즈니스웨어"], ["ソリューション", "솔루션"], ["クロスメディア", "크로스미디어"], ["伊勢丹新宿本店", "이세탄 신주쿠 본점"], ["リンガーハット", "링거헛"], ["ロイヤルホスト", "로열호스트"], ["イトーヨーカ堂", "이토요카도"], ["イオンリテール", "이온리테일"], ["ピーチ・ジョン", "피치존"], ["成約車両単価", "성약 차량 단가"], ["アウトレット", "아울렛"], ["ファッション", "패션"], ["フィンテック", "핀테크"], ["コーヒー飲料", "커피 음료"], ["イオン北海道", "이온홋카이도"], ["にぎり長次郎", "니기리초지로"], ["月次興行収入", "월간 흥행 수입"], ["鉄道輸送人員", "철도 수송 인원"], ["曜日調整前", " 요일 조정 전"], ["曜日調整後", " 요일 조정 후"], ["稼働日増減", "영업일 증감"], ["処方箋単価", "처방전 단가"], ["処方箋枚数", "처방전 매수"], ["関連商品他", "관련 상품 등"], ["個人買取額", "개인 매입액"], ["日当り平均", "하루 평균"], ["ドルベース", "달러 기준"], ["納品ベース", "납품 기준"], ["ネット通販", "인터넷 통판"], ["セグメント", " 부문"], ["ヤクルト類", "야쿠르트류"], ["ソフール類", "소풀류"], ["シネマズ等", "시네마즈 등"], ["モビリティ", "모빌리티"], ["パーキング", "주차"], ["活性化店舗", "활성화 점포"], ["洋服の青山", "요후쿠노아오야마"], ["三越伊勢丹", "미쓰코시이세탄"], ["大丸松坂屋", "다이마루마쓰자카야"], ["イオン九州", "이온규슈"], ["トライアル", "트라이얼"], ["カワチ薬品", "가와치약품"], ["ブックオフ", "북오프"], ["オフハウス", "오프하우스"], ["スポッチャ", "스포차"], ["サブウェイ", "서브웨이"], ["1日当たり", "하루당 "], ["旅行取扱高", "여행 취급액"], ["店頭販売額", "점포 판매액"], ["店頭売上高", "점포 매출"], ["売上総利益", "매출총이익"], ["新規出店数", "신규 출점 수"], ["月末店舗数", "월말 점포 수"], ["Eコマース", "온라인"], ["お客様単価", "객단가"], ["ヨーロッパ", "유럽"], ["曜日要因", "요일 요인"], ["既存業態", "기존 업태"], ["一品単価", "품목 단가"], ["買上点数", "구매 점수"], ["成約台数", "성약 대수"], ["開催回数", "개최 횟수"], ["商品受注", "상품 수주"], ["月末面積", "월말 면적"], ["売場面積", "매장 면적"], ["営業所数", "영업소 수"], ["経常利益", "경상이익"], ["営業債権", "영업 채권"], ["テナント", "입점"], ["販売本数", "판매 개수"], ["ビール類", "맥주류"], ["エアコン", "에어컨"], ["映画興行", "영화 흥행"], ["映画営業", "영화 영업"], ["洋画作品", "외화"], ["邦画作品", "방화"], ["訪日旅行", "방일 여행"], ["カラオケ", "노래방"], ["タイムズ", "타임즈"], ["閉店店舗", "폐점 점포"], ["九州沖縄", "규슈·오키나와"], ["アセアン", "아세안"], ["住居余暇", "주거·여가"], ["銀座本店", "긴자 본점"], ["日本橋店", "니혼바시점"], ["スシロー", "스시로"], ["丸亀製麺", "마루가메제면"], ["とんかつ", "돈가스"], ["和食さと", "와쇼쿠사토"], ["スギ薬局", "스기약국"], ["アルペン", "알펜"], ["ワコール", "와코루"], ["黒ラベル", "구로라벨"], ["アインズ", "아인즈"], ["リテール", "리테일"], ["株式会社", ""], ["営業利益", "영업이익"], ["運賃収入", "운임 수입"], ["出品台数", "출품 대수"], ["調剤薬局", "조제 약국"], ["全店舗数", "전체 점포 수"], ["グループ", "그룹"], ["ブランド", "브랜드"], ["販売数量", "판매 수량"], ["業界平均", "업계 평균"], ["スポーツ", "스포츠"], ["成約率", "성약률"], ["会員数", "회원 수"], ["併設数", "병설 수"], ["連結総", "연결 총"], ["成長率", "성장률"], ["伸長率", "신장률"], ["デンキ", "가전"], ["小売店", "소매점"], ["自販機", "자판기"], ["ビール", "맥주"], ["テレビ", "TV"], ["ゴルフ", "골프"], ["ホテル", "호텔"], ["フーズ", "푸즈"], ["子会社", "자회사"], ["大阪店", "오사카점"], ["新宿店", "신주쿠점"], ["銀座店", "긴자점"], ["浅草店", "아사쿠사점"], ["てんや", "텐야"], ["かつや", "가쓰야"], ["ガスト", "가스토"], ["鳥貴族", "도리키조쿠"], ["木曽路", "기소지"], ["髙島屋", "다카시마야"], ["パルコ", "파르코"], ["カスミ", "카스미"], ["バロー", "바로"], ["ツルハ", "쓰루하"], ["ゼビオ", "제비오"], ["ヱビス", "에비스"], ["コメ兵", "고메효"], ["トルペ", "토르페"], ["グルメ", "고메"], ["全業態", "전 업태"], ["店舗数", "점포 수"], ["客単価", "객단가"], ["売上高", "매출"], ["既存店", "기존점"], ["全店舗", "전 점포"], ["直営店", "직영점"], ["加盟店", "가맹점"], ["FC店", "가맹점"], ["百貨店", "백화점"], ["取扱高", "취급액"], ["取扱額", "취급액"], ["その他", "기타"], ["전년比", "전년비"], ["シェア", "점유율"], ["通販", "통판"], ["環境", "환경"], ["金融", "금융"], ["住建", "주택·건설"], ["外販", "외판"], ["免税", "면세"], ["小売", "소매"], ["外食", "외식"], ["流通", "유통"], ["飲料", "음료"], ["宅食", "택배 식사"], ["旅行", "여행"], ["企業", "기업"], ["法人", "법인"], ["全国", "전국"], ["全体", "전체"], ["単体", "단독"], ["単月", "단월"], ["月末", "월말"], ["月期", "월기"], ["対前", "전년 대비"], ["比率", "비율"], ["新設", "신설"], ["閉鎖", "폐쇄"], ["閉店", "폐점"], ["出店", "출점"], ["受注", "수주"], ["商品", "상품"], ["店舗", "점포"], ["中国", "중국"], ["北陸", "호쿠리쿠"], ["米国", "미국"], ["日本", "일본"], ["衣料", "의류"], ["既存", "기존"], ["業態", "업태"], ["対象", "대상"], ["除く", " 제외"], ["うち", "그중 "], ["総額", "총액"], ["本店", "본점"], ["松屋", "마쓰야"], ["西友", "세이유"], ["店数", "점포 수"], ["客数", "객수"], ["売上", "매출"], ["全店", "전점"], ["直営", "직영"], ["新店", "신규점"], ["全社", "전사"], ["合計", "합계"], ["国内", "국내 "], ["海外", "해외 "], ["事業", " 사업"], ["前期", "전기"], ["含む", " 포함"], ["映画", "영화"], ["新規", "신규 "], ["連結", "연결"], ["稼働", "가동"], ["株", ""], ["・", " · "], ["計", " 계"], ["退", "퇴점"]];

  // 2026-11-26 사용자: 일본어가 많이 남음 — 못 바꾸던 말 보충(지역·점포 이름 등). 붙인 뒤 긴 말부터 다시 줄 세운다
  DICT = DICT.concat([["東南アジア・オセアニア", "동남아·오세아니아"], ["東アジア", "동아시아"], ["欧米", "유럽·미주"], ["中国大陸", "중국 대륙"], ["全世界", "전 세계"],
    ["月末小売店舗数", "월말 소매 점포 수"], ["月末店舗数", "월말 점포 수"], ["閉店店舗数", "폐점 점포 수"], ["直営店舗", "직영 점포"], ["店舗数", "점포 수"], ["開店数", "개점 수"],
    ["新店舗含む", "신규 점포 포함"], ["出店数", "출점 수"], ["閉店数", "폐점 수"], ["総店舗数", "총 점포 수"], ["新店舗数", "신규 점포 수"], ["新店舗", "신규 점포"], ["活性化店舗数", "활성화 점포 수"], ["TSC他", "TSC 등"], ["1店1日当り平均", "1점 하루 평균 "], ["1店1", "1점 1"], ["新店を含む", "신규점 포함"], ["前期", "전기 "], ["月期", "월기"], ["年", "년 "],
    ["・ジャパンチェーン", "·재팬 체인"], ["・ジャパン", "·재팬"], ["ジャパン", "재팬"], ["エフ・ディ・シィ・プロダクツ", "에프디시 프로덕츠"], ["総取扱高", "총 취급액"],
    ["TCC店", "TCC점"], ["京都勝牛", "교토카츠규"], ["牛かつもと村", "규카츠 모토무라"], ["、他", ", 기타"], ["そ他", "기타"], ["その他", "기타"],
    ["阪急阪神", "한큐한신"], ["阪神梅田", "한신 우메다"], ["阪急", "한큐"], ["支店", "지점"], ["上本町店", "우에혼마치점"], ["東大阪店", "히가시오사카점"],
    ["橿原店", "가시하라점"], ["和歌山店", "와카야마점"], ["奈良店", "나라점"], ["ジョア", "조아"], ["リフォーム", "리폼"], ["/人", "/인"], ["いとはん", "이토한"],
    ["グリーン", "그린"], ["ベジテリア", "베지테리아"], ["米国内", "미국 내 "], ["店頭", "매장 "], ["スタンダード", "스탠더드"], ["パートナーサービス", "파트너 서비스"],
    ["衣服・雑貨", "의류·잡화"], ["生活雑貨", "생활잡화"], ["衣服", "의류"], ["雑貨", "잡화"], ["食品", "식품"], ["冷蔵庫", "냉장고"], ["携帯電話", "휴대전화"],
    ["アージュ", "아주"], ["羅針", "라신"], ["鈴のれん", "스즈노렌"], ["濵かつ", "하마카츠"], ["タイムスポット", "타임·스폿"], ["スポット", "스폿"], ["タイム", "타임"], ["寮", "기숙사"]])
    .sort(function (a, b) { return b[0].length - a[0].length; });
  function ko(col) { var s = col; DICT.forEach(function (d) { s = s.split(d[0]).join(d[1]); }); return s.replace(/\s+/g, " ").trim(); }
  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }
  function getJSON(p) { return fetch(p + "?t=" + Date.now(), { cache: "no-cache" }).then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); }); }
  function isYoy(col) { return col.indexOf("전년比") >= 0; }
  function yoyTxt(v) { if (v == null) return "—"; var p = v - 100; return '<span class="' + (p > 0 ? "up" : p < 0 ? "dn" : "") + '">' + (p > 0 ? "+" : "") + p.toFixed(1) + "%</span>"; }
  function num(v) { if (v == null) return "—"; return typeof v === "number" ? (Math.abs(v) >= 1000 ? Math.round(v).toLocaleString() : String(v)) : esc(v); }
  function mLabel(m) { return m ? m.slice(2, 4) + "." + m.slice(5, 7) : "—"; }

  /* 목록(2026-12-22 사용자: 가독성) — 달을 열로 고정하고 최신 달·전달보다를 앞에 크게. 모양은 list.css */
  function sg(v, d) { var t = Math.abs(v).toFixed(d == null ? 0 : d); return (+t === 0 ? "" : v > 0 ? "+" : "−") + t; }
  function col(v, d, cls, u) { if (v == null) return '<span class="z">·</span>'; var z0 = +Math.abs(v).toFixed(d == null ? 0 : d) === 0; return '<span class="' + (z0 ? "" : v > 0 ? "up" : "dn") + (cls ? " " + cls : "") + '">' + sg(v, d) + (u || "") + "</span>"; }
  function cell(v) { if (v == null) return '<span class="z">–</span>'; var r = Math.round(v), n = COFIN.lv(r, "mon"); return '<span class="' + (r > 0 ? "up" : r < 0 ? "dn" : "z") + (n ? " w" + n : "") + '">' + sg(r) + "</span>"; }   // 지난 달 칸 — 3 · 7 · 15% 넘을 때마다 진하게
  function addM(m, k) { var y = +m.slice(0, 4), n = +m.slice(5) - 1 + k; y += Math.floor(n / 12); n = (n % 12 + 12) % 12; return y + "-" + ("0" + (n + 1)).slice(-2); }
  function basis(k) { return /既存/.test(k) ? "기존점" : /全店|全社/.test(k) ? "전점·전사" : "기타"; }
  function px6(px) {
    if (!px || px.length < 2) return '<span class="z">—</span>';
    var n = px.length, lo = Math.min.apply(null, px), hi = Math.max.apply(null, px), sp = (hi - lo) || 1, r = (px[n - 1] / px[0] - 1) * 100;
    return '<span class="jpm-px"><svg class="sp" viewBox="0 0 100 30" preserveAspectRatio="none" aria-hidden="true"><path d="' + px.map(function (v, i) { return (i ? "L" : "M") + (i / (n - 1) * 100).toFixed(1) + " " + (28 - (v - lo) / sp * 26).toFixed(1); }).join("") + '"/></svg>' + col(r, 0, "", "%") + "</span>";
  }
  function median(a) { a = a.filter(function (v) { return v != null; }).sort(function (x, y) { return x - y; }); var n = a.length; return n ? (n % 2 ? a[(n - 1) / 2] : (a[n / 2 - 1] + a[n / 2]) / 2) : null; }
  var IX = null, LAST = "", MS = [], NEW = {}, st = { q: "", cat: "", f: "all", k: "pub", d: -1, open: null }, CACHE = {};
  try { var sv = JSON.parse(localStorage.getItem("jpm-view2") || "null"); if (sv) { st.cat = sv.cat || ""; st.k = sv.k || "pub"; st.d = sv.d || -1; st.f = sv.f || "all"; } } catch (e) {}
  /* 즐겨찾기(2026-12-17 사용자) — 이 브라우저에 저장(jpm-fav) */
  var FAV = []; try { FAV = JSON.parse(localStorage.getItem("jpm-fav") || "[]") || []; } catch (e) {}
  function isFav(c) { return FAV.indexOf(c) >= 0; }
  function togFav(c) { try { FAV = JSON.parse(localStorage.getItem("jpm-fav") || "[]") || []; } catch (e) {} var i = FAV.indexOf(c); if (i >= 0) FAV.splice(i, 1); else FAV.push(c); try { localStorage.setItem("jpm-fav", JSON.stringify(FAV)); } catch (e) {} }

  function load() {
    if (IX) return;
    host.innerHTML = '<div class="ls"><p class="ls-e">월차 자료를 불러오는 중…</p></div>';
    getJSON(BASE + "index.json").then(function (d) { IX = d; prep(); draw(); }).catch(function () { host.innerHTML = '<div class="ls"><p class="ls-e">월차 자료를 불러오지 못했습니다.</p></div>'; });
  }
  function prep() {
    var n = {}; IX.items.forEach(function (x) { if (x.m) n[x.m] = (n[x.m] || 0) + 1; });
    // 최신 달 = 다섯 곳 이상 낸 달 가운데 가장 뒤. 한두 곳만 먼저 낸 달에 표 전체가 끌려가지 않게
    var ks = Object.keys(n).sort(); LAST = ks.filter(function (m) { return n[m] >= 5; }).pop() || ks[ks.length - 1];
    MS = []; for (var i = 11; i >= 1; i--) MS.push(addM(LAST, -i));
    IX.items.forEach(function (x) {
      var h = {}; (x.h12 || []).forEach(function (p) { h[p[0]] = p[1] == null ? null : p[1] - 100; });
      if (h[x.m] == null && x.hv != null && x.m) h[x.m] = x.hv - 100;
      function at(m) { return h[m] == null ? null : h[m]; }
      x.h = h; x.v = at(LAST); var p = at(addM(LAST, -1)), q = at(addM(LAST, -2));
      x.dv = x.v != null && p != null ? x.v - p : null; x.a3 = x.v != null && p != null && q != null ? (x.v + p + q) / 3 : null;
      x.nm = x.ko || x.en || x.n; x.hkk = ko(x.hk || "").replace(/ ?전년비$/, ""); x.bs = x.hk ? basis(x.hk) : "";
    });
    var wk = new Date(Date.now() + 9 * 3600e3 - 7 * 864e5).toISOString().slice(0, 10);
    NEW = {}; (IX.events || []).forEach(function (e) { if ((e.found || "") >= wk) NEW[e.c] = 1; });
  }
  var FL = [["all", "전체", function () { return true; }], ["new", "최근 7일 발표", function (x) { return NEW[x.c]; }], ["up", "전달보다 빨라짐", function (x) { return x.dv > 0; }], ["dn", "전달보다 느려짐", function (x) { return x.dv < 0; }], ["fav", "★", function (x) { return isFav(x.c); }]];
  var KEY = { nm: function (x) { return x.nm; }, v: function (x) { return x.v; }, dv: function (x) { return x.dv; }, a3: function (x) { return x.a3; }, mc: function (x) { return x.mc; }, pub: function (x) { return x.pub; }, bs: function (x) { return x.bs; } };
  function pick(f) {
    var q = st.q.trim().toLowerCase(), fn = FL.filter(function (z) { return z[0] === (f || st.f); })[0][2];
    return IX.items.filter(function (x) { return fn(x) && (!st.cat || x.cat === st.cat) && (!q || [x.c, x.n, x.en, x.ko].some(function (s) { return String(s || "").toLowerCase().indexOf(q) >= 0; })); });
  }
  function mm(m) { return +m.slice(5) + "월"; }
  function draw() {
    var cats = {}; IX.items.forEach(function (x) { if (x.cat) (cats[x.cat] = cats[x.cat] || []).push(x); });
    var cl = Object.keys(cats).sort(function (a, b) { return cats[b].length - cats[a].length; }), done = IX.items.filter(function (x) { return x.v != null; });
    host.innerHTML = '<div class="ls"><header class="ls-h"><div><h1>일본 월차</h1><p>회사가 매달 내는 매출의 전년 같은 달 대비 증감률. 갱신 ' + esc((IX.updated || "").replace(" KST", "")) + '</p></div><div class="ls-k"><div><b>' + done.length + "<small> / " + IX.items.length + "</small></b><span>" + mm(LAST) + "분 발표</span></div><div><b>" + Object.keys(NEW).length + "</b><span>최근 7일 발표</span></div><div><b>" + col(median(done.map(function (x) { return x.v; })), 1, "", "%") + "</b><span>" + mm(LAST) + " 중앙값</span></div></div></header>" +
      '<div class="jpm-cat" role="group" aria-label="업종별 중앙값"><button type="button" data-cat="">전체<b>' + col(median(done.map(function (x) { return x.v; })), 1, "", "%") + "</b><small>" + done.length + "곳</small></button>" +
      cl.map(function (c) { var vs = cats[c].map(function (x) { return x.v; }).filter(function (v) { return v != null; }); return '<button type="button" data-cat="' + esc(c) + '">' + esc(c) + "<b>" + col(median(vs), 1, "", "%") + "</b><small>" + vs.length + "곳</small></button>"; }).join("") + "</div>" +
      '<div class="ls-f"><div class="ls-seg">' + FL.map(function (f) { return '<button type="button" data-f="' + f[0] + '">' + f[1] + "<i></i></button>"; }).join("") + '</div><input type="search" id="jpm-q" placeholder="회사 이름 · 코드" aria-label="검색" value="' + esc(st.q) + '"><span class="ls-n"></span></div><div class="ls-x"></div>' +
      ((IX.blocked || []).length ? '<details class="jpm-blk"><summary>자동으로 못 모으는 회사 ' + IX.blocked.length + "곳</summary><ul>" + IX.blocked.map(function (b) { return "<li><b>" + esc(b.ko || b.n) + "</b> " + esc(b.c) + " · " + esc(b.why || "") + (b.url ? ' · <a href="' + esc(b.url) + '" target="_blank" rel="noopener">회사 IR ›</a>' : "") + "</li>"; }).join("") + "</ul></details>" : "") +
      '<p class="ls-note">「전달보다」는 이번 달 증감률에서 지난달 증감률을 뺀 값(%p)입니다. 점(·)은 회사가 그 달 값을 내지 않았거나 아직 발표 전입니다. 속보는 나중에 확정치로 바뀔 수 있습니다. 회사마다 매출 기준이 다르니 「기준」 열을 함께 보세요. 원천: TDnet 공시, 회사 IR 사이트.</p></div>';
    host.querySelector("#jpm-q").oninput = function () { st.q = this.value; table(); };   // 표만 다시 그려 한글 입력이 끊기지 않게
    table();
  }
  function table() {
    try { localStorage.setItem("jpm-view2", JSON.stringify({ cat: st.cat, k: st.k, d: st.d, f: st.f })); } catch (e) {}
    var g = KEY[st.k] || KEY.pub, L = pick().sort(function (a, b) { var u = g(a), v = g(b); if (u == null || v == null) return (u == null) - (v == null); return (typeof u === "string" ? u.localeCompare(v) : u - v) * st.d || (b.mc || 0) - (a.mc || 0); });
    host.querySelector(".ls-n").innerHTML = "<b>" + L.length + "</b>곳";
    host.querySelectorAll("[data-f]").forEach(function (b) { b.setAttribute("aria-pressed", b.dataset.f === st.f); b.querySelector("i").textContent = pick(b.dataset.f).length; });
    host.querySelectorAll("[data-cat]").forEach(function (b) { b.setAttribute("aria-pressed", b.dataset.cat === st.cat); });
    var h = function (k, t, c) { return '<th class="' + (c || "") + '"' + (st.k === k ? ' aria-sort="' + (st.d < 0 ? "descending" : "ascending") + '"' : "") + '><button type="button" data-k="' + k + '">' + t + "</button></th>"; };
    var head = "<tr>" + h("pub", "발표일", "pb") + '<th class="st"></th>' + h("nm", "회사", "l") + h("bs", "기준", "l") + h("v", mm(LAST) + "<br>%", "v ge") + h("dv", "전달보다<br>%p", "ge") + h("a3", "3개월 평균<br>%", "ge") + MS.map(function (m, i) { return '<th class="mo ge' + (i ? "" : " v") + '">' + (i === 0 || m.slice(5) === "01" ? m.slice(2, 4) + "년<br>" : "") + mm(m) + "</th>"; }).join("") + '<th class="v gp">주가 6개월</th>' + h("mc", "시총<br>억엔") + "</tr>";
    var body = L.map(function (x) {
      var on = isFav(x.c), op = st.open === x.c;
      return '<tr data-c="' + esc(x.c) + '"' + (op ? ' class="on"' : "") + '><td class="pb">' + (x.pub ? +x.pub.slice(5, 7) + "/" + +x.pub.slice(8) : "—") + '</td><td class="st"><button type="button" class="ls-star' + (on ? " on" : "") + '" data-s="' + esc(x.c) + '" aria-pressed="' + on + '" aria-label="즐겨찾기">' + (on ? "★" : "☆") + "</button></td>" +
        '<td class="l nm"><b><button type="button" class="ls-a" data-o="' + esc(x.c) + '" aria-expanded="' + op + '">' + esc(x.nm) + "</button></b><small>" + esc(x.c) + " · " + esc(x.cat || "") + '</small></td><td class="l bs" title="' + esc(x.hkk) + '">' + (x.bs || "—") + "<small>" + esc(x.hkk.replace(/^기존점\s*/, "")) + "</small></td>" +
        '<td class="v last big">' + (x.v == null ? '<span class="z">·</span>' + (x.m && x.m < LAST ? "<small>" + mm(x.m) + "까지</small>" : "") : col(x.v, 1) + (x.pre && x.m === LAST ? "<small>속보</small>" : "")) + "</td><td>" + col(x.dv, 1) + "</td><td>" + col(x.a3, 1) + "</td>" +
        MS.map(function (m, i) { return '<td class="mo' + (i ? "" : " v") + '">' + cell(x.h[m]) + "</td>"; }).join("") + '<td class="v">' + px6(x.px) + "</td><td>" + (x.mc == null ? "—" : Math.round(x.mc).toLocaleString("ko-KR")) + "</td></tr>" +
        (op ? '<tr class="jpm-dr"><td colspan="' + (MS.length + 9) + '"><div class="jpm-det" id="jpm-det">불러오는 중…</div></td></tr>' : "");
    }).join("");
    host.querySelector(".ls-x").innerHTML = L.length ? '<table class="ls-t jpm-l"><thead>' + head + "</thead><tbody>" + body + "</tbody></table>" : '<p class="ls-e">' + (st.f === "fav" ? "즐겨찾기한 회사가 없습니다. 회사 이름 왼쪽 ☆을 누르면 여기 모입니다." : "조건에 맞는 회사가 없습니다.") + "</p>";
    top(); if (st.open) detail(st.open);
  }
  function top() { var f = host && host.querySelector(".ls-f"); if (f) host.querySelector(".ls-x").style.setProperty("--ls-top", (document.getElementById("topnav") || {}).offsetHeight + f.offsetHeight + "px"); }
  window.addEventListener("resize", top);
  function click(e) {
    var b = e.target.closest("button,a"), t = e.target;
    if (b) {
      var d = b.dataset;
      if (d.f) { st.f = d.f; table(); } else if (d.cat != null) { st.cat = st.cat === d.cat ? "" : d.cat; table(); }
      else if (d.k) { if (st.k === d.k) st.d = -st.d; else { st.k = d.k; st.d = d.k === "nm" || d.k === "bs" ? 1 : -1; } table(); }
      else if (d.s) { togFav(d.s); var on = isFav(d.s); b.classList.toggle("on", on); b.textContent = on ? "★" : "☆"; b.setAttribute("aria-pressed", on); host.querySelector('[data-f="fav"] i').textContent = pick("fav").length; }
      else if (d.o) { st.open = st.open === d.o ? null : d.o; table(); var r = host.querySelector('[data-o="' + d.o + '"]'); if (r) r.focus({ preventScroll: true }); }
      return;
    }
    var tr = t.closest("tr[data-c]"); if (tr) { st.open = st.open === tr.dataset.c ? null : tr.dataset.c; table(); }
  }
  /* 지역별 묶음(2026-11-26 사용자) — 열 이름이 해외 지역으로 시작하면 그 지역(첫 낱말)끼리 묶어 접어 둔다. 나머지(국내·전사)는 늘 펼침 */
  var REGION = /^(東南アジア|東アジア|アジア|中国|台湾|韓国|香港|欧米|欧州|北米|米国|海外|全世界|グローバル|Global|North America|Asia|Europe)/;
  var OPEN = {};
  function groups(cols) {
    var main = { key: "", cols: [] }, out = [main], by = {};
    cols.forEach(function (k) {
      var m = REGION.test(k) && /^\S+\s/.exec(k);
      if (!m) { main.cols.push(k); return; }
      var key = m[0];
      if (!by[key]) { by[key] = { key: key, cols: [] }; out.push(by[key]); }
      by[key].cols.push(k);
    });
    return out;
  }
  function mLabel2(m) { return m ? "20" + m.slice(2, 4) + "년 " + (+m.slice(5, 7)) + "월" : "—"; }
  function detail(c) {
    var box = host.querySelector("#jpm-det"); if (!box) return;
    (CACHE[c] ? Promise.resolve(CACHE[c]) : getJSON(BASE + c + ".json").then(function (d) { CACHE[c] = d; return d; })).then(function (d) {
      var months = Object.keys(d.data || {}).sort().reverse(), cols = d.cols || [], lt = d.latest || {};
      var src = lt.pdf ? '<a href="' + esc(lt.pdf) + '" target="_blank" rel="noopener">원문(TDnet 공시) ›</a>' : lt.url ? '<a href="' + esc(lt.url) + '" target="_blank" rel="noopener">원문(회사 IR) ›</a>' : "";
      var it0 = (IX.items || []).filter(function (x) { return x.c === c; })[0] || {};
      var t = '<div class="jpm-dh"><b>' + esc(it0.nm || d.name_en || d.name || "") + " 월차 원본</b><span>" + (d.name_en ? esc(d.name_en) : "") + (d.fy_end_month ? " · " + d.fy_end_month + "월 결산" : "") + "</span>" + src +
        '<span class="cf-b"><button type="button" class="cf-btn line" data-jpmgo="' + esc(c) + '">그래프 · 재무제표</button><button type="button" class="cf-btn" data-jpmcp>표 복사</button></span></div>' +
        // 달은 가로(왼쪽 → 오른쪽 최신), 지표는 세로(2026-10-30 사용자)
        '<div class="jpm-scroll"><table class="jpm-t tr"><thead><tr><th></th>' + months.slice().reverse().map(function (m) { return '<th class="mh">' + mLabel(m) + "</th>"; }).join("") + "</tr></thead><tbody>" +
        groups(cols).map(function (g) {
          var rows = g.cols.map(function (k) {
            return '<tr' + (g.key ? ' class="jpm-gr" data-gk="' + esc(g.key) + '"' + (OPEN[c + "|" + g.key] ? "" : " hidden") : "") + '><td class="m" title="' + esc(k) + '">' + esc(ko(g.key ? k.slice(g.key.length) : k)) + "</td>" +
              months.slice().reverse().map(function (m) { var v = (d.data[m] || {})[k]; return '<td title="' + (v == null ? "" : esc(v)) + '">' + (isYoy(k) ? yoyTxt(v) : num(v)) + "</td>"; }).join("") + "</tr>";
          }).join("");
          if (!g.key) return rows;
          var on = !!OPEN[c + "|" + g.key];
          return '<tr class="jpm-gh" data-g="' + esc(g.key) + '"><td class="m"><button type="button" aria-expanded="' + on + '">' + (on ? "▾ " : "▸ ") + esc(ko(g.key)) + " <small>" + g.cols.length + "개</small></button></td><td colspan=\"" + months.length + '"></td></tr>' +
            '<tr class="jpm-gm" data-gk="' + esc(g.key) + '"' + (on ? "" : " hidden") + '><td class="m"></td>' + months.slice().reverse().map(function (m) { return '<td class="mh">' + mLabel2(m) + "</td>"; }).join("") + "</tr>" + rows;
        }).join("") + "</tbody></table></div>";
      box.innerHTML = t;
      box.querySelector("[data-jpmgo]").onclick = function (e) { e.stopPropagation(); location.hash = "jpm/c/" + c; };
      box.querySelector("[data-jpmcp]").onclick = function (e) { e.stopPropagation(); var cb = this; window.COFIN.copyTable(box.querySelector("table")).then(function () { cb.textContent = "복사됨"; cb.classList.add("done"); }, function () { cb.textContent = "복사 실패"; }).then(function () { setTimeout(function () { cb.textContent = "표 복사"; cb.classList.remove("done"); }, 1600); }); };
      box.querySelectorAll(".jpm-gh button").forEach(function (b) {
        b.onclick = function (e) {
          e.stopPropagation();
          var g = b.closest(".jpm-gh").dataset.g, on = !OPEN[c + "|" + g]; OPEN[c + "|" + g] = on;
          b.setAttribute("aria-expanded", on); b.firstChild.nodeValue = (on ? "▾ " : "▸ ") + ko(g) + " ";
          box.querySelectorAll('[data-gk="' + g.replace(/"/g, '\\"') + '"]').forEach(function (r) { r.hidden = !on; });
        };
      });
      var sc = box.querySelector(".jpm-scroll"); if (sc) sc.scrollLeft = sc.scrollWidth;   // 최신 달이 보이게
    }).catch(function () { box.innerHTML = "표를 불러오지 못했습니다."; });
  }
  // 200억: app.js renderMo 가 #jpm-workspace 를 만든 뒤 부른다. 다시 들어오면 받은 자료로 바로 그림
  window.JPM = { mount: function () { host = document.getElementById("jpm-workspace"); if (!host) return; host.onclick = click; if (IX) draw(); else load(); } };
})();
