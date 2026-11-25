# -*- coding: utf-8 -*-
"""
보는 자세 저장 — 흰 팔 지금 각도 + 손목 카메라 사진 1장 (팔은 안 움직임, 읽기만)

  1) 패널(http://127.0.0.1:8765)에서 흰 팔 지금 각도를 읽음
  2) 손목 카메라(기본 0번)로 사진을 찍음
  3) <이름>_pose.json(각도)과 <이름>.jpg(사진)로 이 폴더에 저장
     집게는 "실제 각도"와 "명령 각도"를 같이 저장 → 둘의 차이 = 얼마나 세게 쥐었는지
     (위치 제어 서보라 명령이 실제보다 더 닫혀 있을수록 세게 누름. 뚜껑이 가볍고 둥글어 세게 쥐면 튕겨 나감)

실행: python capture_look.py --name look   (보는 자세)
      python capture_look.py --name grab   (집은 자세)
"""
import argparse
import json
import time
import urllib.request
from pathlib import Path

import cv2

from cam_source import open_cam

HERE = Path(__file__).resolve().parent


def read_status() -> dict:
    st = json.load(urllib.request.urlopen("http://127.0.0.1:8765/api/status", timeout=2))["status"]
    f = st["follower"]
    if not f["connected"] or any(d is None for d in f["deg"]):
        raise SystemExit("흰 팔이 패널에 연결돼 있지 않아요")
    return st


def grab(cam: int):
    cap = open_cam(cam)
    if not cap.isOpened():
        raise SystemExit(f"카메라 {cam}번을 못 열었어요")
    for _ in range(15):                      # 처음 몇 장은 밝기 맞추는 중이라 버림
        ok, frame = cap.read()
        time.sleep(0.03)
    cap.release()
    if not ok:
        raise SystemExit("사진을 못 읽었어요")
    return frame


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cam", type=int, default=0)
    ap.add_argument("--name", default="look")
    a = ap.parse_args()
    st = read_status()
    deg = st["follower"]["deg"]
    frame = grab(a.cam)
    cv2.imwrite(str(HERE / f"{a.name}.jpg"), frame)
    cmd = st.get("cmd_deg")
    (HERE / f"{a.name}_pose.json").write_text(json.dumps(
        {"_설명": "흰 팔 각도(도). gripper_squeeze = 명령 - 실제 (음수일수록 더 세게 쥠)",
         "deg": [round(d, 2) for d in deg], "cmd_deg": cmd, "leader_deg": st["leader"]["deg"],
         "gripper_squeeze": None if not cmd else round(cmd[5] - deg[5], 2), "cam": a.cam,
         "size": [frame.shape[1], frame.shape[0]], "t": time.strftime("%Y-%m-%d %H:%M")},
        ensure_ascii=False, indent=2), encoding="utf-8")
    print("저장:", a.name, [round(d, 1) for d in deg], "집게 명령-실제:", None if not cmd else round(cmd[5] - deg[5], 2))


if __name__ == "__main__":
    main()
