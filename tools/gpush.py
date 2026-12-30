# -*- coding: utf-8 -*-
"""커밋·푸시 — 두 컴퓨터가 같은 저장소에 올릴 때(2026-10-28) 밀리면 받아 와서 다시 올린다.

  python tools/gpush.py "<커밋 제목>" <경로…>
  python tools/gpush.py --pull        받아 오기만(작업 시작 전). 리서치 상태가 바뀌어 있으면 먼저 커밋해 둔다

  - 리서치 상태 docs/data/jp/research/index.json 이 바뀌어 있으면 늘 같이 커밋한다(남아 있으면 rebase 가 막힘).
  - 밀리면 git fetch → git merge origin/main(2026-11-05까지는 rebase — 빈 rebase-merge 폴더가 남아 막혀서 바꿈).
    충돌이 JSON 파일에서만 나면(어느 JSON 이든, 2026-10-30) 회사(키)별로 합친다:
    한쪽만 바꾼 키는 바꾼 쪽, 둘 다 바꾼 키는 내 것. docs/data/ 안의 JSON 이 아닌 데이터 파일과 한쪽이 지운
    데이터 파일은 받아 온 쪽을 쓴다(2026-12-04). 코드 등 그 밖 파일에서 충돌하면 merge --abort 하고 멈춤(사람이 봄).
  - 강제 푸시·reset·stash 는 쓰지 않는다.
  - 한 컴퓨터에서 회차가 겹쳐도 git 작업은 한 번에 하나만(tools/gitlock.py 잠금, 2026-10-28).
    시작할 때 남은 rebase(다른 작업이 죽으며 남긴 것)가 있으면 abort 로 치우고 시작한다.
  - 옛 내용으로 돌아갔거나 지워진 파일이 스무 개 넘게 섞여 있으면 커밋하지 않고 지금 판으로 되돌린다(2026-12-28,
    남아 있던 삭제 970개·옛 내용 742개가 자동 커밋에 딸려 올라갔던 일). 정말 많이 지울 때만 환경변수 GPUSH_DELETE=1.
  - 커밋 안 된 다른 변경이 1분 넘게 rebase 를 막으면 그 파일들을 '남은 변경 자동 커밋'으로 치우고 계속한다(2026-10-30).
"""
import json
import os
import re
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gitlock  # noqa: E402

if hasattr(sys.stdout, "reconfigure"):   # cp949 창에서 '멈춤' 메시지 출력하다 죽던 것(2026-10-28)
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IDX = "docs/data/jp/research/index.json"
PDFJ = "docs/data/jp/pdf.json"
TAIL = "\n\nCo-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>"


def git(*a, ok=False):
    for i in range(13):   # 다른 깃이 쓰는 중이면 2분까지 기다린다(2026-12-27, 10초 → 2분: 컴퓨터가 바쁠 때 자동 작업이 줄줄이 못 올림)
        r = subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
                           env={**os.environ, "GIT_EDITOR": "true"})
        if "index.lock" in (r.stderr or "") and i < 12:
            time.sleep(10)
            continue
        break
    if not ok and r.returncode:
        raise RuntimeError(f"git {' '.join(a)}: {r.stderr.strip()[:300]}")
    return r


def show(stage, path):
    """합치기 중인 파일의 한쪽 내용. 못 읽으면 예외 — 예전에는 {} 로 넘어가, 컴퓨터 자원이 모자라던 2026-12-27 22:38 에
    리포트 목록 등 20개 파일이 빈 파일로 합쳐져 올라갔다."""
    for i in range(4):
        r = git("show", f":{stage}:{path}", ok=True)
        if r.returncode == 0:
            return json.loads(r.stdout)
        time.sleep(5)
    raise RuntimeError(f"합칠 원본을 못 읽음 {stage} {path}: {(r.stderr or '').strip()[:160]}")


def merge(base, up, me):
    """키별 3방향 합치기. up = 받아 온 쪽, me = 내 커밋."""
    if not (isinstance(base, dict) and isinstance(up, dict) and isinstance(me, dict)):
        return me if me != base else up
    out = {}
    for k in list(up) + [k for k in me if k not in up]:
        b, u, m = base.get(k), up.get(k), me.get(k)
        if k not in me and k in base:          # 내가 지운 키
            if u == b:
                continue
            out[k] = u
        elif k not in up and k in base:        # 저쪽이 지운 키
            if m == b:
                continue
            out[k] = m
        elif m == b:
            out[k] = u
        elif u == b or u is None:
            out[k] = m
        elif isinstance(u, dict) and isinstance(m, dict):
            out[k] = merge(b if isinstance(b, dict) else {}, u, m)
        else:
            out[k] = m
    return out


MANY = 20   # 이만큼 넘게 한꺼번에 지워지거나 옛 내용으로 돌아가면 사람이 한 일이 아니라고 본다


def names(*a):
    return [f for f in git(*a, "-z").stdout.split("\0") if f]


def feed(files, *a):
    """파일 이름이 많아도 되게(윈도 명령 길이 제한) 표준 입력으로 넘긴다."""
    r = subprocess.run(["git", *a, "--pathspec-from-file=-", "--pathspec-file-nul"], cwd=ROOT, capture_output=True,
                       input="\0".join(files).encode("utf-8"))
    if r.returncode:
        raise RuntimeError(f"git {a[0]}: {r.stderr.decode('utf-8', 'replace').strip()[:300]}")


def older(files):
    """작업 폴더 내용이 같은 파일의 예전 커밋 내용과 똑같은 것(= 옛 내용으로 돌아간 파일)."""
    r = subprocess.run(["git", "hash-object", "--stdin-paths"], cwd=ROOT, capture_output=True,
                       input="\n".join(files).encode("utf-8"))
    ids = r.stdout.decode().split()
    if r.returncode or len(ids) != len(files):
        return []
    r = subprocess.run(["git", "cat-file", "--batch-check=%(objecttype)"], cwd=ROOT, capture_output=True, input="\n".join(ids).encode())
    known = {f: i for f, i, t in zip(files, ids, r.stdout.decode().splitlines()) if t == "blob"}   # 새로 쓴 내용은 깃이 모르는 내용
    if len(known) <= MANY:
        return []
    seen = set()
    for ln in git("log", "--raw", "--no-abbrev", "--no-renames", "-z", "--format=", "--since=60.days", "HEAD").stdout.split("\0:"):
        m, _, f = ln.lstrip(":\0\n").partition("\0")
        m = m.split()
        if len(m) >= 4:
            f = f.split("\0")[0]
            seen.update(((f, m[2]), (f, m[3])))
    return [f for f, i in known.items() if (f, i) in seen]


def guard(paths=()):
    """커밋하기 전에: 남이 올려 둔 채 남은 것·한꺼번에 사라진 파일·옛 내용으로 돌아간 파일을 걸러 지금 판(HEAD)으로 되돌린다."""
    pre = names("diff", "--cached", "--name-only", "--no-renames")
    mine = [p.replace("\\", "/").rstrip("/") for p in paths]
    extra = [f for f in pre if not any(f == p or f.startswith(p + "/") or p == "." for p in mine)]
    if len(extra) > MANY:
        feed(extra, "restore", "--staged")
        print("남아 있던 올릴 목록 비움:", len(extra), "개")
    if os.environ.get("GPUSH_DELETE") != "1":
        gone = [f for f in names("diff", "HEAD", "--name-only", "--no-renames", "--diff-filter=D")
                if not os.path.exists(os.path.join(ROOT, f))]
        if len(gone) > MANY:
            feed(gone, "restore", "--source=HEAD", "--staged", "--worktree")
            print("한꺼번에 사라진 파일 되돌림:", len(gone), "개 (정말 지우려면 GPUSH_DELETE=1)")
    mod = [f for f in names("diff", "HEAD", "--name-only", "--no-renames", "--diff-filter=M") if os.path.isfile(os.path.join(ROOT, f))]
    if len(mod) > MANY:
        old = older(mod)
        if len(old) > MANY:
            feed(old, "restore", "--source=HEAD", "--staged", "--worktree")
            print("옛 내용으로 돌아간 파일 되돌림:", len(old), "개")


def unbroken():
    """올릴 목록에서 못 읽는 JSON 을 뺀다. 2분 넘게 그대로인 것은 쓰다 죽은 흔적이라 지금 판(HEAD)으로 되돌린다
    (2026-12-31, 디스크가 꽉 차 빈 파일이 된 선행지표 6곳이 사이트에 올라갔던 일)."""
    bad = []
    for f in names("diff", "--cached", "--name-only", "--no-renames", "--diff-filter=AM"):
        p = os.path.join(ROOT, f)
        if f.endswith(".json") and os.path.isfile(p):
            try:
                json.load(open(p, encoding="utf-8-sig"))
            except ValueError:
                bad.append(f)
    if not bad:
        return
    feed(bad, "restore", "--staged")
    old = [f for f in bad if time.time() - os.path.getmtime(os.path.join(ROOT, f)) > 120
           and git("cat-file", "-e", f"HEAD:{f}", ok=True).returncode == 0]
    if old:
        feed(old, "restore", "--source=HEAD", "--worktree")
    print("깨진 JSON 은 안 올림:", len(bad), "개, 되돌림", len(old), "개 —", ", ".join(bad[:5]))


def blocked():
    """받아 올 파일을 여기서도 고친 채 커밋 안 했는가 — git merge 를 불렀다 실패하면 깃이 폴더를 되돌리는 중에 꼬일 수 있어 먼저 본다."""
    inc = set(names("diff", "--name-only", "--no-renames", "HEAD...origin/main"))
    return bool(inc & set(names("diff", "HEAD", "--name-only", "--no-renames")))


VER = re.compile(r"([\w./-]+\.(?:js|css))\?v=(\d+)")


def ver_only(f):
    """HTML 이 파일 버전 줄(app.js?v=192)에서만 부딪혔으면 합친 내용을 돌려준다. 아니면 None(사람이 봄).
    양쪽이 다 올린 파일은 큰 수 + 1, 한쪽만 올렸으면 그 수 — 2026-12-28, 두 폴더가 각자 버전을 올려 한 시간 막혔던 일."""
    raw = [subprocess.run(["git", "show", f":{i}:{f}"], cwd=ROOT, capture_output=True).stdout.decode("utf-8") for i in (1, 2, 3)]
    if not all(raw):
        return None
    v = [{k: int(n) for k, n in VER.findall(t)} for t in raw]
    def pick(m):
        b, me, up = (d.get(m[1]) for d in v)
        top = max(x for x in (b, me, up) if x is not None)
        return f"{m[1]}?v={top + 1 if None not in (b, me, up) and me != b and up != b else top}"
    with tempfile.TemporaryDirectory() as d:
        ps = []
        for i, t in enumerate(raw):
            ps.append(os.path.join(d, str(i)))
            open(ps[-1], "w", encoding="utf-8", newline="").write(VER.sub(pick, t))
        r = subprocess.run(["git", "merge-file", "-p", ps[1], ps[0], ps[2]], cwd=ROOT, capture_output=True)
    return r.stdout.decode("utf-8") if r.returncode == 0 and r.stdout else None


def rebase():
    """받아 와 합친다. 2026-11-05부터 rebase 대신 merge — rebase 가 .git/rebase-merge 빈 폴더를 남기고
    샌드박스에서는 그 폴더를 못 지워 푸시가 몇 시간씩 막혔음(11/4·11/5). merge 는 .git 안에 폴더를 만들지 않는다."""
    git("fetch", "-q", "origin", "main")
    for i in range(9):   # 같은 폴더의 다른 작업(동기화)이 파일을 쓰는 중이면 merge 가 안 됨 → 20초씩 기다림
        if not blocked():
            r = git("merge", "-q", "--no-edit", "-m", "merge: origin/main" + TAIL, "origin/main", ok=True)
            if r.returncode == 0 or not any(w in (r.stderr or "") for w in ("would be overwritten", "stash failed", "index.lock")):   # 뒤 둘 = 다른 깃과 순간 겹침, 진짜 충돌 아님(2026-12-27)
                break
        if i >= 2:   # 1분 넘게 남아 있으면 주인 없는 변경(죽은 작업의 흔적) — 멀쩡한 파일만 커밋해 치움(2026-10-30, 14시부터 푸시가 막혔던 일)
            sweep()
            continue
        time.sleep(20)
    else:
        print("보류: 커밋 안 된 다른 변경이 있어 못 받아 옴 — 커밋은 남아 있고 다음 gpush 때 같이 올라감")
        return False
    if r.returncode == 0:
        return True
    bad = [f for f in git("diff", "--name-only", "--diff-filter=U").stdout.split() if f]
    # 충돌 처리(2026-12-04 — lead.html·usre/*.js 충돌로 12/02부터 이틀 넘게 '멈춤'이 이어졌던 일 뒤로):
    #   JSON → 키별로 합침(2026-10-30)
    #   docs/data/ 안의 JSON 이 아닌 파일(매번 다시 만드는 데이터) → 받아 온 쪽
    #   한쪽이 지운 파일 → docs/data/ 안이면 받아 온 쪽(있으면 그 내용, 저쪽도 지웠으면 지움)
    #   HTML 의 파일 버전 줄(?v=숫자)만 부딪힘 → 큰 수로 합침(2026-12-28)
    #   코드 등 그 밖 파일 → 지금처럼 멈춤(사람이 봄)
    stages = {}
    for line in git("ls-files", "-u", "-z").stdout.split("\0"):
        if line:
            meta, path = line.split("\t", 1)
            stages.setdefault(path, set()).add(meta.split()[2])
    def data(f):
        return f.startswith("docs/data/")
    def one_side(f):
        return not {"2", "3"} <= stages.get(f, set())
    vers = {f: ver_only(f) for f in bad if f.endswith(".html") and not data(f) and not one_side(f)}
    vers = {f: t for f, t in vers.items() if t}
    stop = [f for f in bad if not data(f) and f not in vers and (one_side(f) or not f.endswith(".json"))]
    if not bad or stop:
        git("merge", "--abort", ok=True)
        print("멈춤: 합칠 수 없는 충돌 —", ", ".join(stop or bad) or ((r.stderr or "") + (r.stdout or "")).strip()[:200])
        return False
    for f in bad:   # merge 중에는 :2 = 내 쪽(HEAD), :3 = 받아 온 쪽
        if f in vers:
            open(os.path.join(ROOT, f), "w", encoding="utf-8", newline="").write(vers[f])
            git("add", "--", f)
            print("버전 줄 충돌 풀었음:", f)
            continue
        if one_side(f) or not f.endswith(".json"):
            if "3" in stages.get(f, set()):
                git("checkout", "--theirs", "--", f)
                git("add", "--", f)
            else:
                git("rm", "-q", "--", f)
            continue
        try:
            up_, me_ = show(3, f), show(2, f)
            m = merge(show(1, f) if "1" in stages.get(f, set()) else {}, up_, me_)
            if not m and (up_ or me_):
                raise RuntimeError(f"합친 결과가 비었음 {f}")
        except (RuntimeError, ValueError) as e:
            git("merge", "--abort", ok=True)
            print("보류:", e, "— 커밋은 남아 있고 다음 gpush 때 같이 올라감")
            return False
        json.dump(m, open(os.path.join(ROOT, f), "w", encoding="utf-8"), ensure_ascii=False,
                  indent=1 if f == IDX else None)
        git("add", f)
    if git("commit", "-q", "--no-edit", ok=True).returncode == 0:
        return True
    git("merge", "--abort", ok=True)
    return False


def sweep():
    """커밋 안 된 채 남은 변경(추적 중인 파일만)을 커밋한다. JSON 은 읽히는 것만(쓰는 도중 잘린 파일은 두고 다음에)."""
    guard()
    ok = []
    for ln in git("-c", "core.quotepath=off", "status", "--porcelain", "--untracked-files=no").stdout.splitlines():
        f = ln[3:].strip().strip('"')
        if ln[:2].strip() not in ("M", "MM", "AM") or not os.path.isfile(os.path.join(ROOT, f)):
            continue
        if f.endswith(".json"):
            try:
                json.load(open(os.path.join(ROOT, f), encoding="utf-8"))
            except (ValueError, OSError):
                continue
        ok.append(f)
    if ok:
        for i in range(0, len(ok), 200):   # 한 번에 다 넘기면 윈도 명령 길이 제한(WinError 206)에 걸림(2026-12-27)
            git("add", "--", *ok[i:i + 200])
        # 고른 파일만 커밋한다 — 경로 없이 커밋하면 누가 올려 둔 채 남긴 삭제까지 딸려 간다(2026-12-28)
        r = subprocess.run(["git", "commit", "-q", "-m", "data: 남은 변경 자동 커밋" + TAIL, "--pathspec-from-file=-", "--pathspec-file-nul"],
                           cwd=ROOT, capture_output=True, input="\0".join(ok).encode("utf-8"))
        if r.returncode == 0:
            print("남은 변경 커밋:", len(ok), "개")
    time.sleep(5)


def heal():
    """잠금을 잡은 뒤라 지금 rebase·merge 중인 다른 작업은 없다 — 남아 있는 것은 죽은 작업의 흔적."""
    if os.path.isfile(os.path.join(ROOT, ".git", "MERGE_HEAD")):
        git("merge", "--abort", ok=True)
        print("남은 merge 치움")
    for d in ("rebase-merge", "rebase-apply"):
        p = os.path.join(ROOT, ".git", d)
        if not os.path.isdir(p):
            continue
        git("rebase", "--abort", ok=True)
        if os.path.isdir(p) and not os.listdir(p):   # 빈 폴더만 남으면 abort 도 못 함(10/28 실제로 있었음)
            try:
                os.rmdir(p)
            except OSError:   # 샌드박스에서는 못 지우는 때가 있음(11/4·11/5) — 사람이 지워야 함
                print(f"멈춤: .git/{d} 빈 폴더를 못 지움(권한) — 사람이 지워야 함")
                sys.exit(1)
        print(f"남은 rebase 치움({d})")


def main():
    with gitlock.held():
        heal()
        run()


def run():
    if sys.argv[1:] == ["--pull"]:
        if git("status", "--porcelain", "--", IDX).stdout.strip():
            git("add", "--", IDX)
            git("commit", "-q", "-m", "research: 대기열 상태" + TAIL)
        if not rebase():
            sys.exit(1)
        print("받아 옴:", git("log", "--oneline", "-1").stdout.strip())
        return
    if len(sys.argv) < 3:
        print(__doc__)
        sys.exit(1)
    msg, paths = sys.argv[1], sys.argv[2:]
    if git("status", "--porcelain", "--", IDX).stdout.strip():
        paths.append(IDX)
    if git("status", "--porcelain", "--", PDFJ).stdout.strip():   # 결산단신 PDF 목록(research_queue 가 단신을 받으면 갱신, 2026-11-13)
        paths.append(PDFJ)
    pend = os.path.join(ROOT, "tools", ".fill_paths.json")   # fill_report.py 가 채운 파일(2026-12-22) — 부른 쪽이 몰라도 같이 올린다
    if os.path.exists(pend):
        try:
            paths += [p for p in json.load(open(pend, encoding="utf-8")) if p not in paths and os.path.exists(os.path.join(ROOT, p))]
        except ValueError:
            pass
    guard(paths)
    git("add", "--", *paths)
    unbroken()
    if os.path.exists(pend):
        os.remove(pend)
    if git("diff", "--cached", "--quiet", ok=True).returncode == 0:
        git("fetch", "-q", "origin", ok=True)   # 다른 회차가 커밋만 하고 못 올린 것(자동 커밋 등)이 남아 있으면 그것만 올린다(2026-11-03)
        if git("rev-list", "--count", "origin/main..HEAD", ok=True).stdout.strip() in ("", "0"):
            print("올릴 것 없음")
            return
    else:
        git("commit", "-q", "-m", msg + TAIL)
    for _ in range(4):
        if git("push", "-q", "origin", "main", ok=True).returncode == 0:
            print("올림:", git("log", "--oneline", "-1").stdout.strip())
            return
        if not rebase():
            sys.exit(1)
    print("멈춤: 4번 밀림")
    sys.exit(1)


if __name__ == "__main__":
    main()
