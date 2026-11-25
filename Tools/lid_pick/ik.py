# -*- coding: utf-8 -*-
"""
IK (역기구학) — "집게 끝을 여기에, 집게는 똑바로 아래를 보게" → 관절 각도

  1) 정기구학(각도 → 위치, core/workspace.py)으로 지금 집게 끝 위치·방향을 계산
  2) 목표와의 차이(위치 3개 + 집게가 아래를 보는지 2개)를 구함
  3) 관절을 아주 조금씩 움직여 보며 차이가 어떻게 바뀌는지(야코비안) 재고,
     차이가 줄어드는 쪽으로 관절을 고침 (감쇠 최소제곱) → 차이가 1mm 안이 될 때까지 반복
  4) 관절은 흰 팔 안전 범위 안에서만. 손목 회전(4번)·집게(5번)는 안 건드림
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "so101_bridge"))
from core.safety import Safety  # noqa: E402
from core.workspace import Kinematics  # noqa: E402

URDF = HERE.parents[1] / "Assets" / "URDF" / "SO101" / "so101_new_calib_camera.urdf"
CFG = HERE.parent / "so101_bridge" / "config" / "so101_config.json"
TILT_OK = 20.0              # 집게 기울기 이만큼(°)은 괜찮음 (시범 4~14°, 멀리 뻗으면 손목이 90° 끝이라 더 기울어짐)
ARM = [0, 1, 2, 3]          # IK가 움직이는 관절 (어깨 회전·어깨 들기·팔꿈치·손목 굽힘)


class Arm:
    def __init__(self):
        self.kin = Kinematics(URDF)
        self.safety = Safety(json.loads(CFG.read_text(encoding="utf-8")))
        self.tcp = self.kin.joints["gripper_frame_joint"]["T"][:3, 3]   # 집게 끝 (gripper_link 기준)
        self.lo_hi = [self.safety.safe_range(i) for i in range(6)]

    def tool(self, deg):
        """각도 → (집게 끝 위치, gripper_link 4x4)"""
        T = self.kin.links(deg)["gripper_link"]
        return T[:3, :3] @ self.tcp + T[:3, 3], T

    def _err(self, deg, target, keep=None):
        p, T = self.tool(deg)
        z = T[:3, 2]
        if keep is not None:
            # 집게 방향을 keep 그대로 유지 (손목 카메라가 같이 기울어서, 방향이 바뀌면 사진 속 뚜껑이 튐 — 11/25 실물)
            return np.concatenate([(p - target) * 100, (z[:2] - keep[:2]) * 20])
        # 집을 때 gripper_link z축이 위를 향함 = 집게가 아래를 봄
        # 멀리 뻗으면 손목이 범위 끝(90°)이라 완전히 수직은 못 함 → 기울기 TILT_OK까지는 벌점 없음 (시범도 4~14° 기울었음)
        tilt = math.asin(min(1.0, math.hypot(z[0], z[1])))
        over = max(0.0, tilt - math.radians(TILT_OK)) / (tilt + 1e-9)
        return np.concatenate([(p - target) * 100, [z[0] * 5 * over, z[1] * 5 * over]])   # 위치는 cm

    def solve(self, target, seed, iters=200, keep=None):
        """target: 받침 기준 집게 끝 위치(m). seed: 시작 각도(6). → (각도, 위치 오차 mm, 성공?)"""
        q = list(map(float, seed))
        lam = 0.5
        e = self._err(q, target, keep)
        for _ in range(iters):
            J = np.empty((e.size, len(ARM)))
            for k, i in enumerate(ARM):
                d = list(q); d[i] += 0.01
                J[:, k] = (self._err(d, target, keep) - e) / 0.01
            dq = -np.linalg.solve(J.T @ J + lam * np.eye(len(ARM)), J.T @ e)
            dq = np.clip(dq, -10, 10)                         # 한 번에 10°까지만
            q2 = list(q)
            for k, i in enumerate(ARM):
                lo, hi = self.lo_hi[i]
                q2[i] = min(hi, max(lo, q[i] + dq[k]))
            e2 = self._err(q2, target, keep)
            if e2 @ e2 < e @ e:
                q, e, lam = q2, e2, max(lam * 0.5, 1e-3)
            else:
                lam *= 4
            if np.linalg.norm(e[:3]) < 0.1 and np.linalg.norm(e[3:]) < 0.05:
                break
        pos_mm = float(np.linalg.norm(e[:3]) * 10)
        z = self.tool(q)[1][:3, 2]
        tilt_deg = math.degrees(math.asin(min(1.0, math.hypot(z[0], z[1]))))
        return q, pos_mm, pos_mm < 2 and tilt_deg < TILT_OK + 3


if __name__ == "__main__":
    # 시험: 시범 집은 자세 → FK로 집게 끝 위치 → 그 위치를 IK로 다시 풀어서 같은 곳에 가는지
    sys.stdout.reconfigure(encoding="utf-8")
    arm = Arm()
    for n in ["", "1", "2", "3", "4", "5"]:
        d = json.loads((HERE / f"grab{n}_pose.json").read_text(encoding="utf-8"))["deg"]
        p, T = arm.tool(d)
        look = json.loads((HERE / f"look{n}_pose.json").read_text(encoding="utf-8"))["deg"]
        q, mm, ok = arm.solve(p, look)
        print(f"시범 {n or 0}: 목표 {np.round(p*100,1)}cm → 오차 {mm:.2f}mm {'성공' if ok else '실패'}  "
              f"각도 {[round(v,1) for v in q[:4]]} (실제 집은 각도 {[round(v,1) for v in d[:4]]}, 집게 기울기 {math.degrees(math.acos(min(1,T[2,2]))):.0f}°)")
