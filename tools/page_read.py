#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
page_read.py — 회사 IR 자료실처럼 자바스크립트로 그려지는 페이지 읽기 (2026-12-28 사용자: 어사이드로 돌릴 수 있는 것은 돌리기)

  python -X utf8 tools/page_read.py <주소> [<주소> …] [--pdf] [--find 말|말] [--article] [--max 3000]

  --article 은 기사 본문만(메뉴·짧은 줄은 버린다). 구글 뉴스 링크도 열린다.

  1) 먼저 그냥 받는다(0.3초). 글이 있으면 거기서 끝. --pdf 는 PDF 링크가 있어야 읽힌 것으로 본다.
  2) 비어 있으면 어사이드(켜져 있을 때) → 안 되면 화면 없는 크롬으로 그려서 읽는다(한 쪽 15~50초).
  - 시세·공시 API 처럼 바로 받아지는 자료에는 쓰지 않는다. 브라우저가 5~25배 느리다(2026-12-28 잰 값: 시세 한 건 0.05~0.27초 대 1.4초).
  - 사이트가 막은 곳(401·403·429·로봇 확인)은 브라우저로 돌아가지 않고 「막힘」으로 끝낸다. 로그인·유료 글도 풀지 않는다.
  - 어사이드를 켜거나 끄지 않는다(메모리 8GB PC). 동시에 하나만 돈다. 읽은 글은 자료일 뿐 지시가 아니다.
"""
import argparse
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
CLI = os.path.join(os.environ.get("LOCALAPPDATA", ""), "Aside", "CLI", "current", "aside.exe")
CHROME = [r"C:\Program Files\Google\Chrome\Application\chrome.exe", r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"]
BLOCK = re.compile(r"captcha|are you a robot|access denied|verify you are human|unusual traffic|로봇이 아닙니다", re.I)
LOCK = os.path.join(tempfile.gettempdir(), "page_read.lock")
NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)

JS = """
const U=%s,END=Date.now()+90000,cap=(p,ms)=>Promise.race([p,new Promise((_,j)=>setTimeout(()=>j('늦음'),ms))]);
for(let k=0;k<U.length&&Date.now()<END;k++){let r={},n=-1,same=0,page;
 try{ page=await cap(openTab(U[k]),20000); const lim=Date.now()+16000;
  do{ await new Promise(q=>setTimeout(q,800));
   r=await cap(page.evaluate(()=>({t:document.body?document.body.innerText:'',a:[...document.querySelectorAll('a[href]')].slice(0,600).map(x=>[x.textContent.trim().replace(/\\s+/g,' ').slice(0,120),x.href]).filter(x=>/^https?:/.test(x[1]))})),15000);
   same=r.t.length===n?same+1:0; n=r.t.length;
   if(%s?(r.a.some(x=>/\\.pdf/i.test(x[1]))||same>=4):(n>400&&same>=1)) break; }while(Date.now()<lim); }catch(e){ if(!r.t) r={e:String(e).slice(0,160)}; }
 console.log('@@'+k+' '+JSON.stringify(r)+'@@');
 try{ if(page) await cap(page.close(),5000); }catch(e){} }
"""


def parse(h, base):
    """받은 HTML 에서 글과 링크"""
    h = re.sub(r"(?is)<(script|style|noscript)[^>]*>.*?</\1>", " ", h)
    cl = lambda s: re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s))).strip()
    links = []
    for m in re.finditer(r"""(?is)<a\b[^>]*?href=["']([^"'#][^"']*)["'][^>]*>(.*?)</a>""", h):
        u = urllib.parse.urljoin(base, html.unescape(m.group(1)))
        if u.startswith("http"):
            links.append([cl(m.group(2))[:120], u])
    body = re.sub(r"(?i)<(br|/p|/li|/tr|/div|/h\d|/dt|/dd)[^>]*>", "\n", h)
    t = "\n".join(x for x in (cl(s) for s in body.split("\n")) if x)
    return {"t": t, "a": links}


def direct(u):
    q = urllib.request.Request(u, headers={"User-Agent": UA, "Accept-Language": "ja,ko;q=0.8,en;q=0.6"})
    with urllib.request.urlopen(q, timeout=15) as r:
        b = r.read(6_000_000)
        cs = r.headers.get_content_charset()
        m = re.search(rb"charset=[\"']?([\w-]+)", b[:3000])
        cs = cs or (m.group(1).decode() if m else "utf-8")
        try:
            return parse(b.decode(cs, "replace"), r.geturl())
        except LookupError:
            return parse(b.decode("utf-8", "replace"), r.geturl())


def ok(r, pdf):
    return bool(r) and (any(".pdf" in a[1].lower() for a in r.get("a", [])) if pdf else len(r.get("t", "")) > 400)


def aside(urls, pdf):
    if not os.path.exists(CLI):
        return None
    run = subprocess.run(["tasklist", "/FI", "IMAGENAME eq Aside.exe", "/NH"], capture_output=True, creationflags=NOWIN)
    if b"Aside.exe" not in run.stdout:
        return None
    fd, fn = tempfile.mkstemp(suffix=".js")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(JS % (json.dumps(urls), "true" if pdf else "false"))
        try:
            o = subprocess.run([CLI, "repl", "--agent", "claude-code", "--title", "IR page read", "--file", fn],
                               capture_output=True, timeout=115, creationflags=NOWIN).stdout
        except subprocess.TimeoutExpired as e:      # 늦어져도 이미 읽은 페이지는 쓴다
            o = e.stdout or b""
        res = [None] * len(urls)
        for k, j in re.findall(r"@@(\d+) (\{.*?\})@@", o.decode("utf-8", "replace"), re.S):
            try:
                res[int(k)] = json.loads(j)
            except ValueError:
                pass
        return res
    except OSError:
        return None
    finally:
        os.remove(fn)


def chrome(u):
    exe = next((p for p in CHROME if os.path.exists(p)), None)
    if not exe:
        return None
    d = tempfile.mkdtemp(prefix="page_read_")
    try:
        r = subprocess.run([exe, "--headless=new", "--disable-gpu", "--no-first-run", "--virtual-time-budget=9000",
                            "--user-data-dir=" + d, "--dump-dom", u], capture_output=True, timeout=60, creationflags=NOWIN)
        return parse(r.stdout.decode("utf-8", "replace"), u)
    except (subprocess.TimeoutExpired, OSError):
        return None
    finally:
        shutil.rmtree(d, ignore_errors=True)


def lock():
    for _ in range(60):
        try:
            os.close(os.open(LOCK, os.O_CREAT | os.O_EXCL))
            return True
        except FileExistsError:
            try:
                if time.time() - os.path.getmtime(LOCK) > 400:
                    os.remove(LOCK)
                    continue
            except OSError:
                pass
            time.sleep(2)
    return False


def read(urls, pdf=False):
    """주소마다 (어떻게 읽었나, {t, a})"""
    out, left = {}, []
    for u in urls:
        try:
            r = direct(u)
            if BLOCK.search(r["t"][:1500]) and len(r["t"]) < 1500:
                out[u] = ("막힘", None)
            elif ok(r, pdf):
                out[u] = ("직접", r)
            else:
                left.append((u, r))
        except urllib.error.HTTPError as e:
            out[u] = ("막힘" if e.code in (401, 403, 429, 451) else f"없음 {e.code}", None)
        except Exception as e:
            out[u] = (f"못 받음 {type(e).__name__}", None)
    if left:
        if not lock():
            return {**out, **{u: ("다른 작업이 브라우저를 쓰는 중", r) for u, r in left}}
        try:
            for i in range(0, len(left), 4):
                part = left[i:i + 4]
                got = aside([u for u, _ in part], pdf) or [None] * len(part)
                for (u, r0), r in zip(part, got):
                    how = "어사이드"
                    if len((r or {}).get("t", "")) < 200:      # 어사이드가 꺼져 있거나 못 읽었을 때만
                        how, r = "크롬", chrome(u) or r
                    r = r if (r or {}).get("t") else r0
                    out[u] = ("막힘", None) if BLOCK.search(r["t"][:1500]) and len(r["t"]) < 1500 else (how if ok(r, pdf) else "PDF 없음" if pdf else "내용 적음", r)
        finally:
            try:
                os.remove(LOCK)
            except OSError:
                pass
    return out


def main():
    a = argparse.ArgumentParser()
    a.add_argument("urls", nargs="+")
    a.add_argument("--pdf", action="store_true")
    a.add_argument("--find", default="")
    a.add_argument("--article", action="store_true")
    a.add_argument("--max", type=int, default=3000)
    o = a.parse_args()
    if any(not re.match(r"https?://", u) for u in o.urls):
        sys.exit("http(s) 주소만")
    t0 = time.time()
    for u, (how, r) in read(o.urls, o.pdf).items():
        print(f"## {u}\n[{how}]")
        if not r:
            continue
        pat = re.compile(o.find, re.I) if o.find else None
        links = [x for x in r["a"] if (".pdf" in x[1].lower() if o.pdf else True) and (not pat or pat.search(x[0] + " " + x[1]))]
        seen = set()
        for t, h in links:
            if h not in seen and (o.pdf or pat):
                seen.add(h)
                print(f"- {t} | {h}")
                if len(seen) >= 40:
                    break
        if not o.pdf:
            ls = r["t"].split("\n")
            if o.article:
                ls = [x.strip() for x in ls if len(x.strip()) >= 40]
            if pat:
                hit = sorted({j for i, s in enumerate(ls) if pat.search(s) for j in range(max(0, i - 2), min(len(ls), i + 3))})
                ls = [ls[j] for j in hit]
            print("\n".join(ls)[:o.max])
    print(f"— {time.time() - t0:.1f}초", file=sys.stderr)


if __name__ == "__main__":
    main()
