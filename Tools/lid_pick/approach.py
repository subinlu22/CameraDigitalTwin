# -*- coding: utf-8 -*-
"""
다가가며 보정하는 뚜껑 집기 순서 (방법 A) — 팔·카메라는 밖에서 끼워 넣음 (가짜 세상 / 유니티 / 실물)

  1) 보는 자세에서 사진 → 뚜껑 중심 픽셀 → 대충 위치 (카메라 보정 값, 오차 ±3cm)
  2) 그 위 8cm로 이동 → 사진 → 다시 계산 (가까워져서 오차가 줄어듦)
  3) 그 위 4cm로 이동 → 사진 → 다시 계산
  4) 잡는 높이로 천천히 내려감 → 마지막 사진: 뚜껑이 정답 픽셀(정가운데로 잡혔을 때 자리) 근처인지 확인
     멀면 4cm 위로 올라가 다시 (최대 2번)
  5) 집게 닫기 (닿는 각도 + 시범에서 잰 만큼만 더) → 5cm 들기

높이(받침 기준, 집게 끝 m): 시범 실측 — 탁자에서 잡을 때 4.3cm, 벨트 위 11.4cm (시범 4번 1개뿐)
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np

from ik import Arm

HERE = Path(__file__).resolve().parent
GRASP_Z = {"table": 0.043, "belt": 0.114}
TOP_ABOVE_GRASP = 0.008           # 뚜껑 윗면 = 잡는 높이 + 0.8cm (뚜껑 높이 1.6cm의 반)
HOVERS = [0.04, 0.02]             # 다가가며 사진 찍는 높이 (잡는 높이 위). 8cm는 받침 가까이서 손목 굽힘 한계(90°)라 못 감
ALIGNED_PX = (322.0, 345.0)       # 정가운데로 잡혔을 때 뚜껑 중심 픽셀 (시범 6번 평균)

SQUEEZE_DEG = -1.5                # 닿은 뒤 더 조이는 각도 (시범 -0.5 ~ -2.6°)


def rotvec(r):
    th = np.linalg.norm(r)
    if th < 1e-12:
        return np.eye(3)
    k = np.asarray(r) / th
    K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
    return np.eye(3) + math.sin(th) * K + (1 - math.cos(th)) * K @ K


class CamModel:
    """손목 카메라 모델 (calib.py 결과): 집게 좌표 안 카메라 위치·방향 + 배율"""

    def __init__(self, c: dict):
        self.R, self.p = rotvec(c["cam_rotvec"]), np.array(c["cam_pos"])
        self.f, self.cx, self.cy = c["f_px"], c["cx"], c["cy"]

    @classmethod
    def load(cls):
        return cls(json.loads((HERE / "camera_calib.json").read_text(encoding="utf-8")))

    def ray(self, Tg, uv):
        d = np.array([(uv[0] - self.cx) / self.f, (uv[1] - self.cy) / self.f, 1.0])
        return Tg[:3, :3] @ self.p + Tg[:3, 3], Tg[:3, :3] @ (self.R @ d)

    def locate(self, Tg, uv, z):
        o, d = self.ray(Tg, uv)
        return o + d * (z - o[2]) / d[2]

    def project(self, Tg, X):
        Xc = self.R.T @ (Tg[:3, :3].T @ (X - Tg[:3, 3]) - self.p)
        return None if Xc[2] <= 1e-4 else np.array([self.f * Xc[0] / Xc[2] + self.cx, self.f * Xc[1] / Xc[2] + self.cy])


LID_R = 0.02                      # 뚜껑 반지름(m) — 사진 속 반지름(px)으로 "1cm = 몇 px"를 잼 (실물 크기 확인 못 함)
# 정가운데로 맞췄을 때 뚜껑이 보이는 픽셀 (잡는 높이 위 h m 마다). 0 = 시범 실측. 나머지는 실측 전 임시값
ALIGNED_BY_H = {0.0: ALIGNED_PX}


ALIGNED_R = 70.0                  # 정가운데로 잡혔을 때 사진 속 뚜껑 반지름 (시범 평균 69~71px)
IMG_C = np.array([320.0, 240.0])  # 사진 가운데


# (11/25 실측) 정가운데 위일 때 뚜껑 반지름(px) → 뚜껑 중심 픽셀. 높이 대신 사진 속 크기로 고름
#   - 흰 팔이 무게로 처져서(어깨 들기 2.3°, 팔꿈치 3.3°) 명령한 높이보다 1cm쯤 낮음 → 높이 계산값은 못 믿음
#   - 카메라가 비스듬히 내려다봐서 높이가 조금만 바뀌어도 정답 픽셀이 크게 움직임 (1.3cm에 59px)
#   r=70: 정가운데로 잡은 자세 (시범 6번 평균), r=63: 수빈이 키보드로 맞춘 잡는 높이 +1.3cm (hover_aligned)
ALIGNED_BY_R = {70.0: (322.0, 345.0), 63.2: (381.2, 311.9)}


def _sweep_fit():
    """aligned_sweep.json (정가운데로 집은 자리에서 똑바로 올라가며 잰 값)이 있으면 픽셀 = a + b·r 직선으로 맞춤"""
    f = HERE / "aligned_sweep.json"
    if not f.exists():
        return None
    rows = json.loads(f.read_text(encoding="utf-8"))["rows"]
    if len(rows) < 4:
        return None
    A = np.c_[np.ones(len(rows)), [x["r"] for x in rows]]
    uv = np.array([x["uv"] for x in rows])
    coef, *_ = np.linalg.lstsq(A, uv, rcond=None)
    return coef, (min(x["r"] for x in rows), max(x["r"] for x in rows))


SWEEP = _sweep_fit()


def aligned_by_r(r):
    if SWEEP is not None:                        # 11/25 실측(10개, 위로 5cm)이 있으면 그걸 씀. 잰 범위 밖은 끝값으로
        coef, (lo, hi) = SWEEP
        rr = min(hi, max(lo - 5, r))
        return coef[0] + coef[1] * rr
    (r1, a1), (r0, a0) = sorted(ALIGNED_BY_R.items())[-1], sorted(ALIGNED_BY_R.items())[0]
    # r1(가까움)=0 … r0(멂)=1. 카메라가 똑바로 위아래로만 움직이면 뚜껑 픽셀은 반지름 r에 대해 직선으로 움직임
    #   (가운데에서 벗어난 정도 ∝ 1/거리 ∝ r) → 더 높은 곳(r 작음)은 직선으로 늘려 씀
    #   잡는 크기보다 가까운 쪽(r > r1)은 늘리지 않음 (11/25 실물: 늘렸더니 목표가 달아나며 팔이 밖으로 뻗음)
    t = max(0.0, (r - r1) / (r0 - r1))
    return np.array(a1) + t * (np.array(a0) - np.array(a1))


def aligned_px(h, r=None):
    """높이 h에서 "정가운데 위"일 때 뚜껑이 보일 픽셀.
    높이별 실측이 없으면: 사진 가운데에서 정답 픽셀까지의 거리가 뚜껑 크기(r)에 비례해 줄어든다고 봄
    (멀어지면 뚜껑도 작아지고 가운데에서 벗어난 정도도 같은 비율로 작아짐 — 렌즈가 가운데를 본다고 가정, 확인 못 함)"""
    if len(ALIGNED_BY_H) == 1 and r is not None:
        return IMG_C + (np.array(ALIGNED_BY_H[0.0]) - IMG_C) * (r / ALIGNED_R)
    hs = sorted(ALIGNED_BY_H)
    if h <= hs[0] or len(hs) == 1:
        return np.array(ALIGNED_BY_H[hs[0]] if h <= hs[0] or len(hs) == 1 else ALIGNED_BY_H[hs[-1]])
    for a, b in zip(hs, hs[1:]):
        if h <= b:
            t = (h - a) / (b - a)
            return (1 - t) * np.array(ALIGNED_BY_H[a]) + t * np.array(ALIGNED_BY_H[b])
    return np.array(ALIGNED_BY_H[hs[-1]])


def pick(arm: Arm, cam: CamModel, look_deg, see, move, surface="table", log=print, hovers=(0.04, 0.02),
         hover_only=False, open_grip=None):
    """see(deg) → (중심 픽셀, 반지름 px) 또는 None, move(deg) → 그 자세로 (천천히) 이동.
    다가가며 보정: 높이마다 "뚜껑이 정가운데 자리 픽셀에 올 때까지" 옆으로 조금씩 옮김 (카메라 계산식은 방향만 대충 씀)
    돌려줌: (잡을 자세 각도 또는 None, 기록)"""
    gz = GRASP_Z[surface]
    top = gz + TOP_ABOVE_GRASP
    q = list(look_deg)
    move(q)
    got = see(q)
    if got is None:
        log("보는 자세에서 뚜껑을 못 찾음"); return None, []
    # 첫 짐작 = 보는 자세의 집게 끝 바로 아래 (시범 5번 비교: 오차 0.4~5.5cm, 카메라 계산식은 3~10cm라 안 씀)
    xy = arm.tool(q)[0][:2].copy()
    hist = [("look", xy.copy())]
    J = rJ = None
    log(f"보는 자세: 픽셀 {np.round(got[0])} → 첫 짐작 = 집게 끝 아래 {np.round(xy*100,1)}cm")
    if open_grip is not None:
        q[5] = open_grip
    for h in list(hovers) + ([] if hover_only else [0.0]):
        tol = 8 + 60 * h                     # 높을수록 넉넉히 (4cm 위 ±10px, 잡는 높이 ±8px). 5px로 조여도 정확도는 거의 같고 멈춤만 늘어남
        for it in range(8):
            q2, mm, ok = arm.solve(np.array([xy[0], xy[1], gz + h]), q)
            if not ok:
                log(f"{h*100:.0f}cm 위 자세를 못 만듦 (오차 {mm:.1f}mm, 목표 {np.round(xy*100,1)}cm)"); return None, hist
            q = q2
            move(q)
            got = see(q)
            if got is None:
                log(f"{h*100:.0f}cm 위에서 뚜껑이 안 보임"); return None, hist
            uv, r = got
            e = uv - aligned_px(h, r)
            if np.hypot(*e) <= tol:
                break
            # 픽셀 차이 → 옆으로 옮길 거리. 카메라 계산식 대신 "직접 재 본 관계"를 씀:
            #   처음 한 번, 옆으로 1cm씩(앞뒤·좌우) 옮겨 보고 뚜껑이 사진에서 몇 px 움직이는지 잼 (J, 2x2)
            #   높이가 바뀌면 사진 속 뚜껑 크기(r) 비율만큼 늘이고 줄임
            if J is None:
                J, rJ = np.empty((2, 2)), r
                for k in range(2):
                    probe = xy + 0.01 * np.eye(2)[k]
                    qp, _, okp = arm.solve(np.array([probe[0], probe[1], gz + h]), q)
                    move(qp)
                    gp = see(qp) if okp else None
                    if gp is None:
                        log("옆으로 옮겨 보다 뚜껑을 놓침"); return None, hist
                    J[:, k] = (gp[0] - uv) / 0.01
                log(f"1cm 옮기면 사진에서 {np.round(np.linalg.norm(J, axis=0) / 100, 1)}px 움직임")
            d = -np.linalg.solve(J * (r / rJ), e)
            n = np.linalg.norm(d)
            if n > 0.02:
                d *= 0.02 / n                                    # 한 번에 2cm까지만
            xy = xy + 0.8 * d
        hist.append((f"h{h*100:.0f}", xy.copy(), float(np.hypot(*e))))
        log(f"{h*100:.0f}cm 위: 정가운데 자리와 {np.hypot(*e):.0f}px 차이 ({it+1}번 옮김)")
        if np.hypot(*e) > tol * 2:
            log("정가운데에 못 맞춤 → 멈춤"); return None, hist
    return q, hist


# ------------------------------------------------------------------ 가짜 세상 시험
def fake_world_test(n=200, seed=1):
    """'진짜' 카메라·관절은 모델과 조금 다르게(오차) 만들어 놓고, 모델만 아는 순서가 정가운데를 잡는지 확인"""
    rng = np.random.default_rng(seed)
    arm, cam = Arm(), CamModel.load()
    c = json.loads((HERE / "camera_calib.json").read_text(encoding="utf-8"))
    look_deg = json.loads((HERE / "look_pose.json").read_text(encoding="utf-8"))["deg"]
    errs, fails = [], 0
    for _ in range(n):
        tc = dict(c)                                                   # 진짜 카메라 = 모델 + 오차
        tc["f_px"] = c["f_px"] * rng.uniform(0.8, 1.25)
        tc["cam_pos"] = (np.array(c["cam_pos"]) + rng.normal(0, 0.007, 3)).tolist()
        tc["cam_rotvec"] = (np.array(c["cam_rotvec"]) + rng.normal(0, 0.04, 3)).tolist()
        true_cam = CamModel(tc)
        joint_bias = rng.normal(0, 1.0, 6)                             # 관절 영점 오차 ±1°
        true_T = lambda q: arm.tool([a + b for a, b in zip(q, joint_bias)])[1]
        # 뚜껑: 보는 자세 아래 탁자 위 ±4cm 아무 데나
        base = cam.locate(arm.tool(look_deg)[1], (320, 260), GRASP_Z["table"] + TOP_ABOVE_GRASP)
        lid = np.array([base[0] + rng.uniform(-0.04, 0.04), base[1] + rng.uniform(-0.04, 0.04),
                        GRASP_Z["table"] + TOP_ABOVE_GRASP])
        state = {"q": None}

        def move(q):
            state["q"] = list(q)

        def see(q):
            T = true_T(q)
            uv = true_cam.project(T, lid)
            if uv is None or not (0 <= uv[0] < 640 and 0 <= uv[1] < 480):
                return None
            dist = np.linalg.norm(lid - (T[:3, :3] @ true_cam.p + T[:3, 3]))
            return uv + rng.normal(0, 2, 2), true_cam.f * LID_R / dist

        # 진짜 세상의 "정가운데 자리 픽셀" (높이마다) = 실물에서 재는 값과 같은 방법으로: 정가운데로 맞춘 뒤 곧게 올려 찍음
        ALIGNED_BY_H.clear()
        for h in (0.0, 0.02, 0.04, 0.08):
            qa, _, _ = arm.solve(np.array([lid[0], lid[1], GRASP_Z["table"] + h]), look_deg)
            Ta = true_T(qa)
            tip = Ta[:3, :3] @ arm.tcp + Ta[:3, 3]
            ALIGNED_BY_H[h] = tuple(true_cam.project(Ta, np.array([tip[0], tip[1], lid[2]])) + rng.normal(0, 3, 2))
        q, _ = pick(arm, cam, look_deg, see, move, log=lambda *_: None)
        if q is None:
            fails += 1; continue
        T = true_T(q)
        tip = T[:3, :3] @ arm.tcp + T[:3, 3]
        errs.append(np.linalg.norm((tip - lid)[:2]) * 1000)
    errs = np.array(errs)
    print(f"가짜 세상 {n}번: 성공(멈추지 않고 잡음) {len(errs)}번, 멈춤 {fails}번")
    if len(errs):
        print(f"  집게 끝 ↔ 뚜껑 정가운데 거리: 평균 {errs.mean():.1f}mm, 95% {np.percentile(errs,95):.1f}mm, 최대 {errs.max():.1f}mm")
        print(f"  5mm 안: {np.mean(errs < 5)*100:.0f}%")


if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8")
    fake_world_test()
