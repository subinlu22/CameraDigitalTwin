# -*- coding: utf-8 -*-
"""
흰 팔 집게 끝을 같은 높이에서 옆으로 조금 옮기기 (정가운데 맞추기용, 흰 팔이 실제로 움직임)

  방향 (로봇 받침 기준): far = 받침에서 먼 쪽, near = 받침 쪽, belt = 벨트 쪽(로봇 앞 +x), away = 벨트 반대쪽,
        right = 로봇 오른쪽(-y), left = 로봇 왼쪽(+y)
  far/near는 받침 → 집게 끝 방향으로 계산
실행: python nudge.py far 1.0     (cm, 기본 1cm, 최대 2cm)
"""
import sys

import numpy as np

from ik import Arm
from run_real import Link, status


def main():
    sys.stdout.reconfigure(encoding="utf-8"); sys.stderr.reconfigure(encoding="utf-8")
    way = sys.argv[1]
    cm = min(2.0, float(sys.argv[2]) if len(sys.argv) > 2 else 1.0)
    st = status()
    if st["follow"]:
        raise SystemExit("흰 팔이 연동 중이에요. [흰 팔]을 끄고 다시")
    q0 = list(st["follower"]["deg"])
    arm = Arm()
    tip = arm.tool(q0)[0]
    radial = np.array([tip[0], tip[1], 0.0]); radial /= np.linalg.norm(radial)
    d = {"far": radial, "near": -radial, "belt": np.array([1.0, 0, 0]), "away": np.array([-1.0, 0, 0]),
         "right": np.array([0, -1.0, 0]), "left": np.array([0, 1.0, 0])}[way]
    q, mm, ok = arm.solve(tip + d * cm / 100, q0)
    if not ok:
        raise SystemExit(f"그 자리 자세를 못 만듦 (오차 {mm:.1f}mm)")
    link = Link()
    link.target = q0
    link.cmd(cmd="set_source", source="auto")
    link.cmd(cmd="follow", on=True, dry_run=False)
    try:
        ok, st = link.move(q)
        print(f"{way} {cm}cm 옮김:", "도착" if ok else "멈춤", [round(v, 1) for v in st["follower"]["deg"]])
    finally:
        link.cmd(cmd="stop")
        link.cmd(cmd="set_source", source="leader")
        link.running = False


if __name__ == "__main__":
    main()
