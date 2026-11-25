# -*- coding: utf-8 -*-
"""
뚜껑 중심 찾기 — 손목 카메라 사진에서 색 있는 둥근 뚜껑의 정가운데(픽셀)를 찾음

  1) 사진을 HSV(색·진하기·밝기)로 바꿈
  2) 색이 진한 곳(채도 높음)만 남김 → 흰 탁자·흰 집게·검은 선은 빠지고 빨강·파랑 뚜껑만 남음
  3) 남은 덩어리 중 가장 크고 동그란 것 = 뚜껑
  4) 그 덩어리의 무게중심 = 뚜껑 정가운데, 같은 넓이 원의 반지름 = 크기
     (가운데 숫자 글씨나 집게에 조금 가려져도 무게중심은 거의 안 흔들림)
  5) 확인용 그림(<이름>_detect.jpg)에 중심(+)과 원을 그려 저장

실행: python detect_lid.py look.jpg grab.jpg
※ 흰 뚜껑은 흰 탁자와 색이 같아 이 방법으론 못 찾음 (확인 못 함) → 나중에 밝기·모양 방법 추가
"""
import json
import math
import sys
from pathlib import Path

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
MIN_SAT = 90          # 이보다 채도가 높아야 "색 있음"
MIN_VAL = 50          # 너무 어두운 곳(검은 선·그림자)은 뺌
MIN_AREA = 300        # 이보다 작은 덩어리는 잡티


def find_lid(img):
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    h = hsv[..., 0]
    not_belt = (h < 35) | (h > 85)                         # 초록 벨트(색상 35~85)는 뚜껑 색이 아니라서 뺌
    mask = ((hsv[..., 1] > MIN_SAT) & (hsv[..., 2] > MIN_VAL) & not_belt).astype(np.uint8) * 255
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, k)      # 숫자 글씨 구멍 메우기
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, k)       # 작은 잡티 지우기
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    best = None
    for c in contours:
        area = cv2.contourArea(c)
        if area < MIN_AREA:
            continue
        per = cv2.arcLength(c, True)
        round_ = 4 * math.pi * area / (per * per)         # 1 = 완전한 원
        score = area * round_
        if best is None or score > best["score"]:
            m = cv2.moments(c)
            inside = np.zeros(mask.shape, np.uint8)
            cv2.drawContours(inside, [c], -1, 255, -1)      # 색은 이 덩어리 안에서만 (초록 벨트 등 다른 색 섞이지 않게)
            hue = int(np.median(hsv[..., 0][(inside > 0) & (mask > 0)]))
            best = {"cx": m["m10"] / m["m00"], "cy": m["m01"] / m["m00"],
                    "r": math.sqrt(area / math.pi), "round": round_, "score": score,
                    "color": "red" if hue < 10 or hue > 160 else "blue" if 90 < hue < 135 else f"hue{hue}",
                    "contour": c}
    return best


def main():
    for name in sys.argv[1:] or ["look.jpg"]:
        p = Path(name) if Path(name).is_absolute() else HERE / name
        img = cv2.imread(str(p))
        if img is None:
            print(name, "사진을 못 읽었어요"); continue
        lid = find_lid(img)
        if lid is None:
            print(name, "뚜껑 못 찾음"); continue
        out = img.copy()
        cv2.drawContours(out, [lid["contour"]], -1, (0, 255, 0), 1)
        c = (round(lid["cx"]), round(lid["cy"]))
        cv2.circle(out, c, round(lid["r"]), (255, 255, 0), 2)
        cv2.drawMarker(out, c, (0, 255, 0), cv2.MARKER_CROSS, 20, 2)
        cv2.imwrite(str(p.with_name(p.stem + "_detect.jpg")), out)
        res = {k: (round(v, 1) if isinstance(v, float) else v) for k, v in lid.items() if k not in ("contour", "score")}
        print(name, json.dumps(res, ensure_ascii=False))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
