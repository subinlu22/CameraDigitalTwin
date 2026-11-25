# -*- coding: utf-8 -*-
"""
사진 → 위치 계산 맞추기 (손목 카메라 보정) — 팔은 안 움직임, 저장한 시범 자료만 씀

자료: 시범마다 (보는 자세 각도 + 그 사진 속 뚜껑 중심) + (집은 자세 각도 + 그 사진 속 뚜껑 중심)
  - 집은 자세 각도 → 정기구학(FK) → 뚜껑이 실제로 있던 곳 (집게 기준점)
  - 같은 뚜껑이 보는 사진·집은 사진 어디에 찍혔는지 알고 있음

모르는 값 (자료에서 거꾸로 구함):
  - 손목 카메라가 집게(gripper_link)에 달린 위치·방향 (6개)
  - 렌즈 배율 f (픽셀)
  - 집게 기준점 = 정가운데로 잡을 때 뚜껑 중심이 집게 어디에 오는지 (3개)
  - 뚜껑 윗면 중심이 잡는 점보다 얼마나 위인지 (1개)
→ "카메라가 그 자리에서 그 점을 보면 사진 어디에 찍히나"를 계산한 값과 실제 픽셀의 차이를 가장 작게 (최소제곱, LM)

확인: 하나 빼고 맞춘 다음, 뺀 시범의 보는 사진 픽셀만으로 뚜껑 위치를 맞혀 보고 실제와의 차이(cm)를 잼
실행: python calib.py   → camera_calib.json 저장
"""
import json
import math
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "so101_bridge"))
from core.workspace import Kinematics  # noqa: E402

sys.path.insert(0, str(HERE))
import cv2  # noqa: E402
from detect_lid import find_lid  # noqa: E402

URDF = HERE.parents[1] / "Assets" / "URDF" / "SO101" / "so101_new_calib_camera.urdf"
CX, CY = 320.0, 240.0          # 사진 가운데 (640x480) — 렌즈 중심은 가운데라고 둠
NAMES = ["", "1", "2", "3", "4", "5"]


def rotvec(r):
    th = np.linalg.norm(r)
    if th < 1e-12:
        return np.eye(3)
    k = r / th
    K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
    return np.eye(3) + math.sin(th) * K + (1 - math.cos(th)) * K @ K


def load(kin):
    out = []
    for n in NAMES:
        s = {}
        for kind in ("look", "grab"):
            d = json.loads((HERE / f"{kind}{n}_pose.json").read_text(encoding="utf-8"))
            lid = find_lid(cv2.imread(str(HERE / f"{kind}{n}.jpg")))
            s[kind] = {"T": kin.links(d["deg"])["gripper_link"], "uv": np.array([lid["cx"], lid["cy"]]), "r": lid["r"]}
        s["name"] = n or "0"
        out.append(s)
    return out


# p = [t(3) 잡는 점(집게 좌표), r(3) 카메라 방향, c(3) 카메라 위치(집게 좌표), log f, dz, log 뚜껑 반지름]
# 자료가 6쌍뿐이라 답이 여러 개 나옴 → "대략 이 근처" 조건(사전값)을 같이 넣음:
#   잡는 점 ≈ URDF 집게 끝(±1cm), 카메라 위치 ≈ URDF 손목 카메라(±2cm), 뚜껑 반지름 ≈ 2cm(±0.5cm)
#   그리고 사진 속 뚜껑 크기(반지름 px) = f × 반지름 / 거리 → 거리·배율을 같이 잡아 줌
PRIOR = {}
def lid_world(p, s):
    T = s["grab"]["T"]
    return T[:3, :3] @ p[0:3] + T[:3, 3]


def project(p, Tg, X):
    Rc, pc, f = rotvec(p[3:6]), p[6:9], math.exp(min(max(p[9], 4.0), 8.5))   # f는 55~5000px 안
    Xg = Tg[:3, :3].T @ (X - Tg[:3, 3])          # 받침 좌표 → 집게 좌표
    Xc = Rc.T @ (Xg - pc)                         # 집게 좌표 → 카메라 좌표 (z = 앞)
    if Xc[2] <= 1e-4:
        return np.array([1e4, 1e4, 1e4])
    return np.array([f * Xc[0] / Xc[2] + CX, f * Xc[1] / Xc[2] + CY, f * math.exp(p[11]) / Xc[2]])


def residual(p, data):
    r = []
    for s in data:
        X = lid_world(p, s) + np.array([0, 0, p[10]])
        for kind in ("look", "grab"):
            u, v, rad = project(p, s[kind]["T"], X)
            r.append([u - s[kind]["uv"][0], v - s[kind]["uv"][1], rad - s[kind]["r"]])
    r.append((p[0:3] - PRIOR["tcp"]) / 0.01 * 10)
    r.append((p[6:9] - PRIOR["cam"]) / 0.02 * 10)
    r.append([(math.exp(p[11]) - 0.02) / 0.005 * 10])
    return np.concatenate([np.ravel(x) for x in r])


def lm(p, data, iters=300):
    lam = 1e-2
    r = residual(p, data)
    for _ in range(iters):
        J = np.empty((r.size, p.size))
        for i in range(p.size):
            d = np.zeros_like(p); d[i] = 1e-6
            J[:, i] = (residual(p + d, data) - r) / 1e-6
        A, g = J.T @ J, J.T @ r
        while True:
            step = np.linalg.solve(A + lam * np.diag(np.diag(A) + 1e-9), -g)
            r2 = residual(p + step, data) if np.all(np.isfinite(step)) and np.linalg.norm(step) < 2 else None
            if r2 is not None and np.all(np.isfinite(r2)) and r2 @ r2 < r @ r:
                p, r, lam = p + step, r2, lam * 0.3
                break
            lam *= 10
            if lam > 1e8:
                return p, r
        if np.linalg.norm(step) < 1e-9:
            break
    return p, r


def fit(data, kin):
    tcp = kin.joints["gripper_frame_joint"]["T"][:3, 3]               # URDF 집게 끝 기준점 (시작값)
    cam = (kin.joints["wrist_camera_mount_joint"]["T"] @ kin.joints["wrist_camera_joint"]["T"])[:3, 3]
    PRIOR.update(tcp=tcp, cam=cam)
    best = None
    rng = np.random.default_rng(0)
    for k in range(60):                                                 # 카메라 방향 시작값을 여러 개 시도
        p0 = np.concatenate([tcp, rng.normal(size=3) * 2, cam, [math.log(500)], [0.008], [math.log(0.02)]])
        p, r = lm(p0, data, 80)
        if best is None or r @ r < best[1] @ best[1]:
            best = (p, r)
    return lm(best[0], data)


def locate(p, Tg, uv, z):
    """보는 자세 + 사진 픽셀 → 높이 z인 면 위의 뚜껑 윗면 중심 (받침 좌표)"""
    Rc, pc, f = rotvec(p[3:6]), p[6:9], math.exp(min(max(p[9], 4.0), 8.5))
    d_cam = np.array([(uv[0] - CX) / f, (uv[1] - CY) / f, 1.0])
    o = Tg[:3, :3] @ pc + Tg[:3, 3]
    d = Tg[:3, :3] @ (Rc @ d_cam)
    return o + d * (z - o[2]) / d[2]


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    kin = Kinematics(URDF)
    data = load(kin)
    p, r = fit(data, kin)
    n_img = 3 * 2 * len(data)
    rms = math.sqrt(np.mean(r[:n_img].reshape(-1, 3)[:, :2] ** 2))
    print(f"전체 맞춤: 픽셀 오차 RMS {rms:.1f}px, f={math.exp(p[9]):.0f}px, 뚜껑 윗면 = 잡는 점 +{p[10]*100:.1f}cm, 뚜껑 반지름 {math.exp(p[11])*100:.2f}cm")
    print("잡는 점(집게 좌표, cm):", np.round(p[0:3] * 100, 2), " URDF 집게 끝:",
          np.round(kin.joints["gripper_frame_joint"]["T"][:3, 3] * 100, 2))
    print("카메라 위치(집게 좌표, cm):", np.round(p[6:9] * 100, 2))
    # 하나 빼고 맞혀 보기
    errs = []
    for i, s in enumerate(data):
        rest = data[:i] + data[i + 1:]
        q, _ = lm(p.copy(), rest)
        truth = lid_world(q, s) + np.array([0, 0, q[10]])
        guess = locate(q, s["look"]["T"], s["look"]["uv"], truth[2])
        e = np.linalg.norm((guess - truth)[:2]) * 100
        errs.append(e)
        print(f"  시범 {s['name']}: 사진만으로 맞힌 위치 오차 {e:.2f}cm")
    print(f"하나 빼고 맞히기 평균 {np.mean(errs):.2f}cm, 최대 {np.max(errs):.2f}cm")
    (HERE / "camera_calib.json").write_text(json.dumps({
        "_설명": "손목 카메라 보정 (calib.py). 좌표는 gripper_link 기준, m. 카메라 방향은 회전 벡터",
        "grasp_point": p[0:3].tolist(), "cam_rotvec": p[3:6].tolist(), "cam_pos": p[6:9].tolist(),
        "f_px": math.exp(p[9]), "cx": CX, "cy": CY, "lid_top_above_grasp_m": p[10],
        "lid_radius_m": math.exp(p[11]), "rms_px": rms, "loo_err_cm": errs}, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
