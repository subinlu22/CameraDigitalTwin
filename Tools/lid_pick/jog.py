# -*- coding: utf-8 -*-
"""
키보드로 흰 팔 집게 끝을 같은 높이에서 조금씩 옮기기 (흰 팔이 실제로 움직임, 15°/초)

  ↑ 로봇 앞(벨트 쪽)   ↓ 로봇 뒤   ← 로봇 왼쪽   → 로봇 오른쪽
  + / -  한 번에 옮기는 거리 (0.2 · 0.5 · 1.0cm)
  Enter  "지금이 정가운데 위" → 사진 저장 (hover_aligned.jpg / hover_aligned_pose.json)
  Space  패널 비상 정지와 같음 (패널 창에서)      q  끝내기 (흰 팔은 그 자리에서 멈춤)

실행: python jog.py   (패널에서 [흰 팔]이 꺼진 상태에서)
"""
import msvcrt
import subprocess
import sys

import numpy as np

from ik import Arm
from run_real import Link, status

STEPS = [0.2, 0.5, 1.0]
KEYS = {"H": (1, 0), "P": (-1, 0), "K": (0, 1), "M": (0, -1)}   # 화살표 키 코드 → (x, y) 방향


def main():
    sys.stdout.reconfigure(encoding="utf-8"); sys.stderr.reconfigure(encoding="utf-8")
    st = status()
    if st["follow"]:
        raise SystemExit("흰 팔이 연동 중이에요. 패널에서 [흰 팔]을 끄고 다시")
    arm = Arm()
    q = list(st["follower"]["deg"])
    tip = arm.tool(q)[0]
    link = Link()
    link.target = list(q)
    link.cmd(cmd="set_source", source="auto")
    link.cmd(cmd="follow", on=True, dry_run=False)
    step = 1
    print(__doc__)
    print(f"시작 — 한 번에 {STEPS[step]}cm")
    try:
        while True:
            k = msvcrt.getwch()
            if k in ("q", "Q"):
                break
            if k in ("+", "="):
                step = min(2, step + 1); print(f"한 번에 {STEPS[step]}cm"); continue
            if k == "-":
                step = max(0, step - 1); print(f"한 번에 {STEPS[step]}cm"); continue
            if k == "\r":
                subprocess.run([sys.executable, "capture_look.py", "--name", "hover_aligned"])
                subprocess.run([sys.executable, "detect_lid.py", "hover_aligned.jpg"])
                print("저장했어요. 더 옮기거나 q로 끝내기")
                continue
            if k in ("\x00", "\xe0"):
                k2 = msvcrt.getwch()
                if k2 not in KEYS:
                    continue
                dx, dy = KEYS[k2]
                goal = tip + np.array([dx, dy, 0.0]) * STEPS[step] / 100
                q2, mm, ok = arm.solve(goal, q)
                if not ok:
                    print(f"그쪽으로는 못 가요 (자세 오차 {mm:.1f}mm)"); continue
                done, st = link.move(q2)
                if not done:
                    print("흰 팔이 멈췄어요 (정지·비상 정지) → 끝냄"); break
                q, tip = q2, goal
                print(f"집게 끝 {np.round(tip[:2]*100, 1)}cm")
    finally:
        link.cmd(cmd="stop")
        link.cmd(cmd="set_source", source="leader")
        link.running = False
        print("끝 — 흰 팔은 그 자리에서 멈춤")


if __name__ == "__main__":
    main()
