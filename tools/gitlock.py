# -*- coding: utf-8 -*-
"""한 컴퓨터 안에서 git·대기열 쓰기를 한 번에 하나만(2026-10-28 사용자).
  예약 작업 회차가 겹쳐 여러 세션이 같은 폴더에서 동시에 rebase 하다가 빈 rebase-merge 가 남아
  이후 회차가 전부 '멈춤'으로 끝난 일이 있어서 만든 잠금. 파일은 .git 안이라 커밋되지 않는다.

  with gitlock.held():  ...      잠금을 잡고 실행(같은 프로세스 안에서는 다시 잡아도 됨)
"""
import contextlib
import os
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOCK = os.path.join(ROOT, ".git", "screener.lock")
STALE = 600    # 초 — 이보다 오래됐고 잡은 프로그램이 이미 끝났으면 죽은 잠금으로 보고 치운다
STALE_MAX = 5400   # 초 — 잡은 프로그램이 살아 있어도 이만큼 지나면 멈춘 것으로 본다
WAIT = 900     # 초 — 이만큼 기다려도 못 잡으면 포기
_depth = 0


def alive():
    """잠금을 잡은 프로그램이 아직 도는가. 느린 날 10분 넘게 걸린 gpush 를 죽은 것으로 보고 둘이 겹쳐 돌아 자료가 비워졌다(2026-12-27)."""
    try:
        pid = int(open(LOCK).read().split()[0])
    except (OSError, ValueError, IndexError):
        return False
    if os.name != "nt":
        try:
            os.kill(pid, 0)
            return True
        except ProcessLookupError:
            return False
        except OSError:
            return True
    import ctypes
    k = ctypes.windll.kernel32
    k.OpenProcess.restype = ctypes.c_void_p
    h = k.OpenProcess(0x1000, False, pid)
    if not h:
        return k.GetLastError() == 5      # 권한이 없을 뿐이면 살아 있음
    code = ctypes.c_ulong()
    ok = k.GetExitCodeProcess(ctypes.c_void_p(h), ctypes.byref(code))
    k.CloseHandle(ctypes.c_void_p(h))
    return not ok or code.value == 259


@contextlib.contextmanager
def held():
    global _depth
    if _depth:   # 이미 잡고 있음(gpush 안에서 research_queue 를 부르는 경우 등)
        _depth += 1
        try:
            yield
        finally:
            _depth -= 1
        return
    end = time.time() + WAIT
    while True:
        try:
            fd = os.open(LOCK, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.write(fd, f"{os.getpid()} {time.strftime('%H:%M:%S')}".encode())
            os.close(fd)
            break
        except FileExistsError:
            try:
                age = time.time() - os.path.getmtime(LOCK)
                if age > STALE_MAX or (age > STALE and not alive()):
                    os.remove(LOCK)
                    continue
            except OSError:
                continue
            if time.time() > end:
                raise RuntimeError("잠금 대기 시간 초과 — 다른 작업이 git 을 오래 붙잡고 있음")
            time.sleep(3)
    _depth = 1
    try:
        yield
    finally:
        _depth = 0
        try:
            os.remove(LOCK)
        except OSError:
            pass
