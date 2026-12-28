# -*- coding: utf-8 -*-
"""여러 곳을 동시에 받되 차례는 그대로 (2026-12-28 사용자: 데이터 모으는 것 빠르게)

  for c, r, e in pfetch.each(fn, codes):   # r = fn(c), 실패하면 r=None·e=예외
  - 네 곳씩 동시에, 앞으로 12곳까지만 미리 받는다(메모리 8GB PC). 돌려주는 차례는 codes 와 같아 결과 파일이 전과 같다.
  - 429(너무 많이 부름)·연결 끊김은 5초·15초 쉬고 다시. 429 가 나오면 그때부터 모두 1초씩 쉬며 받는다. 404 는 바로 실패로 넘긴다.
"""
import time
import urllib.error
from collections import deque
from concurrent.futures import ThreadPoolExecutor

PAUSE = 0.1   # 한 줄기가 한 곳 받고 쉬는 초


def each(fn, codes, workers=4):
    slow = {"s": PAUSE}

    def one(c):
        for i in range(3):
            try:
                r = fn(c)
                time.sleep(slow["s"])
                return r, None
            except urllib.error.HTTPError as e:
                if e.code == 429:
                    slow["s"] = 1.0
                elif e.code < 500:
                    return None, e
                err = e
            except (OSError, ValueError) as e:   # 연결 끊김·시간 초과·깨진 답
                err = e
            except Exception as e:
                return None, e
            if i < 2:
                time.sleep((5, 15)[i])
        return None, err

    with ThreadPoolExecutor(workers) as ex:
        q, it = deque(), iter(codes)
        while True:
            while len(q) < workers * 3:
                c = next(it, None)
                if c is None:
                    break
                q.append((c, ex.submit(one, c)))
            if not q:
                return
            c, f = q.popleft()
            r, e = f.result()
            yield c, r, e
