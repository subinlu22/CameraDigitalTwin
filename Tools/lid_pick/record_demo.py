# -*- coding: utf-8 -*-
"""
시범 연속 기록기 — 수빈이 리더로 뚜껑을 집는 동안 1초에 10번씩 기록 (흰 팔은 리더를 따라갈 뿐, 이 프로그램은 읽기만)

  기록: 손목 카메라 사진(320x240) + 흰 팔 각도 + 리더 각도 + 사진 속 뚜껑 중심·크기 + 시각
  저장: demos/demo_01/ (frames/*.jpg, log.jsonl)  — 나중에 LeRobot 같은 학습에도 그대로 씀
  키:   Enter = 기록 시작/끝 (한 번 집을 때마다 시작→끝)   q = 끝내기

실행: python record_demo.py   (패널에서 [리더]+[흰 팔]이 켜진 상태)
"""
import json
import msvcrt
import sys
import time
import urllib.request
from pathlib import Path

import cv2

from cam_source import open_cam

from detect_lid import find_lid

HERE = Path(__file__).resolve().parent
PANEL = "http://127.0.0.1:8765/api/status"


def status():
    return json.load(urllib.request.urlopen(PANEL, timeout=2))["status"]


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    root = HERE / "demos"
    root.mkdir(exist_ok=True)
    cap = open_cam(0)
    print(__doc__)
    rec, out, n, f = False, None, 0, None
    try:
        while True:
            if msvcrt.kbhit():
                k = msvcrt.getwch()
                if k in ("q", "Q"):
                    break
                if k == "\r":
                    if not rec:
                        i = len(list(root.glob("demo_*"))) + 1
                        out = root / f"demo_{i:02d}"
                        (out / "frames").mkdir(parents=True)
                        f = open(out / "log.jsonl", "w", encoding="utf-8")
                        rec, n = True, 0
                        print(f"● 기록 시작 {out.name}")
                    else:
                        rec = False
                        f.close()
                        print(f"■ 기록 끝 {out.name}: {n}장 ({n / 10:.0f}초)")
            ok, frame = cap.read()
            if not rec or not ok:
                time.sleep(0.02)
                continue
            st = status()
            lid = find_lid(frame)
            small = cv2.resize(frame, (320, 240))
            cv2.imwrite(str(out / "frames" / f"{n:05d}.jpg"), small)
            f.write(json.dumps({"i": n, "t": time.time(), "follower": st["follower"]["deg"],
                                "leader": st["leader"]["deg"], "follow": st["follow"],
                                "lid": None if lid is None else [lid["cx"], lid["cy"], lid["r"]]}) + "\n")
            n += 1
            time.sleep(0.1)
    finally:
        if f and not f.closed:
            f.close()
        cap.release()
        print("기록기 끝")


if __name__ == "__main__":
    main()
