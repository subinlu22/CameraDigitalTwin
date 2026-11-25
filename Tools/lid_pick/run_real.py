# -*- coding: utf-8 -*-
"""
실물 흰 팔로 자동 뚜껑 집기 — 지금은 연습 모드(흰 팔 안 움직임)만

연습 모드에서 하는 일 (흰 팔은 그 자리 그대로):
  1) 수빈이 리더로 흰 팔을 보는 자세에 두고 [흰 팔]을 끈 상태에서 시작 (흰 팔 지금 각도 = 보는 자세)
  2) 손목 카메라 사진 → 뚜껑 중심 → 대충 위치 (카메라 보정 값)
  3) 그 위 4cm 자세를 IK로 계산
  4) 패널을 "입력 소스 = auto, 연습 모드 연동"으로 두고 그 자세를 천천히(15°/초) 보냄
     → 패널(브리지)이 안전 범위·속도·벨트 충돌 방지로 자르는지 확인 (흰 팔엔 안 씀)
  5) 결과를 보여주고 연동을 끄고 입력 소스를 리더로 되돌림
※ 팔이 안 움직이니 "옆으로 1cm 옮겨 보고 픽셀 재기"부터는 연습 모드로 못 함 → 실물 동작 단계에서

패널과는 HTTP(상태) + UDP 5061(명령) + UDP 5063(목표 자세, "src":"auto")로 말함
실행: python run_real.py            (연습 모드)
      python run_real.py --stage1   (실물 1단계: 실제로 움직임. 뚜껑 위 4cm에서 정가운데 맞추기만, 안 내려감)
"""
from __future__ import annotations

import json
import socket
import sys
import threading
import time
import urllib.request

import cv2
import numpy as np

from approach import GRASP_Z, CamModel
from detect_lid import find_lid
from ik import Arm

PANEL = "http://127.0.0.1:8765/api/status"
CMD = ("127.0.0.1", 5061)
TARGET = ("127.0.0.1", 5063)
MOVE_DPS = 15.0                 # 자동 집기 이동 속도 (도/초) — 패널 연동 상한 90°/초보다 훨씬 느리게
OPEN_GRIP = 25.0                # 다가갈 때 집게 벌림 (도)


def status():
    return json.load(urllib.request.urlopen(PANEL, timeout=2))["status"]


class Link:
    """패널(브리지)에 명령·목표 자세를 보냄. 목표는 30Hz로 계속 보내야 함 (0.3초 끊기면 패널이 자동 정지)"""

    def __init__(self):
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.target = None
        self.seq = 0
        self.running = True
        threading.Thread(target=self._stream, daemon=True).start()

    def cmd(self, **kw):
        self.sock.sendto(json.dumps({"type": "so101_cmd", "id": int(time.time()), **kw}).encode(), CMD)
        time.sleep(0.2)

    def _stream(self):
        while self.running:
            if self.target is not None:
                self.seq += 1
                self.sock.sendto(json.dumps({"type": "so101_target", "src": "auto", "seq": self.seq,
                                             "t": time.time(), "deg": [float(v) for v in self.target]}).encode(), TARGET)
            time.sleep(1 / 30)

    def move(self, q, timeout=30.0):
        """지금 명령 각도에서 q까지 MOVE_DPS로 천천히 (중간 목표를 조금씩 보냄). 도착하면 True"""
        st = status()
        cur = np.array(st["cmd_deg"] if st["cmd_deg"] else st["follower"]["deg"], float)
        goal = np.array(q, float)
        n = max(1, int(np.max(np.abs(goal - cur)) / MOVE_DPS * 30))
        for k in range(1, n + 1):
            self.target = (cur + (goal - cur) * k / n).tolist()
            time.sleep(1 / 30)
        t0 = time.time()
        while time.time() - t0 < timeout:
            st = status()
            if not st["follow"]:
                return False, st                      # 정지·비상 정지·신호 끊김
            if st["cmd_deg"] and np.max(np.abs(np.array(st["cmd_deg"])[:4] - goal[:4])) < 0.5:
                if st["dry_run"]:
                    return True, st
                # 실제: 흰 팔이 실제로 따라올 때까지 (최대 3초) 기다린 뒤 흔들림이 멎게 조금 더
                t1 = time.time()
                while time.time() - t1 < 3.0:
                    st = status()
                    if not st["follow"]:
                        return False, st
                    if np.max(np.abs(np.array(st["follower"]["deg"])[:4] - goal[:4])) < 1.5:
                        break
                    time.sleep(0.1)
                time.sleep(0.4)
                return True, st
            time.sleep(0.1)
        return False, status()


def see(cap):
    for _ in range(5):
        cap.read()                                    # 쌓여 있던 옛 사진 버림
    ok, frame = cap.read()
    lid = find_lid(frame) if ok else None
    return None if lid is None else (np.array([lid["cx"], lid["cy"]]), lid["r"])


def stage1(look):
    """실물 1단계 (흰 팔이 실제로 움직임, 11/25 수빈 허락):
    보는 자세 → 뚜껑 위 4cm → 옆으로 1cm씩 옮겨 보기 → 정가운데 위로 맞추기. 안 내려가고 안 집음"""
    from approach import pick
    arm, cam = Arm(), CamModel.load()
    cap = cv2.VideoCapture(0, cv2.CAP_DSHOW)
    link = Link()
    link.target = list(look)
    link.cmd(cmd="set_source", source="auto")
    link.cmd(cmd="follow", on=True, dry_run=False)
    try:
        st = status()
        if not (st["follow"] and not st["dry_run"] and st["source"] == "auto"):
            raise SystemExit(f"패널이 연동을 시작하지 않았어요: {st.get('last_error')}")
        print("패널: 입력 소스 auto, 실제 연동 시작 — 멈출 땐 Space")

        def move(q):
            ok, st2 = link.move(q)
            if not ok:
                raise RuntimeError("흰 팔이 멈췄어요 (정지·비상 정지·신호 끊김·도착 못 함)")

        q, hist = pick(arm, cam, look, lambda q: see(cap), move, hovers=(0.04,), hover_only=True,
                       open_grip=OPEN_GRIP, log=print)
        print("1단계 결과:", "정가운데 위 4cm 도착" if q is not None else "중간에 멈춤")
        for h in hist:
            print("  ", h[0], np.round(np.array(h[1]) * 100, 1), "cm", *(f"{x:.0f}px" for x in h[2:]))
    except RuntimeError as e:
        print("멈춤:", e)
    finally:
        link.cmd(cmd="stop")                           # 흰 팔 그 자리에서 힘 준 채 멈춤
        link.cmd(cmd="set_source", source="leader")
        link.running = False
        cap.release()
        print("자동 연동 끔 — 흰 팔은 그 자리에서 멈춤, 입력 소스 = 리더 (돌아갈 땐 리더를 흰 팔 자세에 맞춘 뒤 [리더]+[흰 팔])")


def main():
    sys.stdout.reconfigure(encoding="utf-8"); sys.stderr.reconfigure(encoding="utf-8")
    st = status()
    if not st["follower"]["connected"]:
        raise SystemExit("흰 팔이 패널에 연결돼 있지 않아요")
    if st["follow"]:
        raise SystemExit("흰 팔이 연동 중이에요. 패널에서 [흰 팔]을 끄고 다시 실행해 주세요")
    look = list(st["follower"]["deg"])
    print("보는 자세(흰 팔 지금 각도):", [round(v, 1) for v in look])
    if "--stage1" in sys.argv:
        return stage1(look)

    cap = cv2.VideoCapture(0, cv2.CAP_DSHOW)
    got = see(cap)
    cap.release()
    if got is None:
        raise SystemExit("사진에서 뚜껑을 못 찾았어요")
    arm, cam = Arm(), CamModel.load()
    surface = "table"
    est = arm.tool(look)[0]           # 첫 짐작 = 집게 끝 바로 아래 (approach.py와 같음)
    print(f"뚜껑 중심 픽셀 {np.round(got[0])}, 반지름 {got[1]:.0f}px → 첫 짐작 {np.round(est[:2]*100,1)}cm (집게 끝 아래, 오차 몇 cm 가능)")
    seed = list(look); seed[5] = OPEN_GRIP
    q, mm, ok = arm.solve(np.array([est[0], est[1], GRASP_Z[surface] + 0.04]), seed)
    print(f"그 위 4cm 자세: {[round(float(v),1) for v in q]} (IK 오차 {mm:.1f}mm, {'가능' if ok else '못 만듦'})")
    if not ok:
        return

    link = Link()
    link.target = list(look)                          # 먼저 지금 자세를 보내 둠 (연동 시작 때 안 튐)
    link.cmd(cmd="set_source", source="auto")
    link.cmd(cmd="follow", on=True, dry_run=True)
    try:
        st = status()
        if not (st["follow"] and st["dry_run"] and st["source"] == "auto"):
            raise SystemExit(f"패널이 연습 모드 연동을 시작하지 않았어요: {st.get('last_error')}")
        print("패널: 입력 소스 auto, 연습 모드 연동 시작 (흰 팔 안 움직임)")
        arrived, st = link.move(q)
        clipped = [i for i, c in enumerate(st["clipped"]) if c]
        bg = st.get("belt_guard") or {}
        print(f"결과: {'도착' if arrived else '도착 못 함'} · 명령 각도 {st['cmd_deg']}")
        print(f"      안전 범위에 잘린 관절: {clipped or '없음'} · 벨트 여유 {bg.get('clear_cm')}cm · 막힘 {bg.get('blocked')}")
    finally:
        link.cmd(cmd="follow", on=False)
        link.cmd(cmd="set_source", source="leader")
        link.running = False
        print("연습 모드 연동 끔, 입력 소스 = 리더로 되돌림")


if __name__ == "__main__":
    main()
