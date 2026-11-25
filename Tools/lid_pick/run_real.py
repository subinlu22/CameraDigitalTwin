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
      python run_real.py --stage2   (실물 2단계: 지금 자리에서 맞추며 내려가 살짝 집고 5cm 들기)
"""
from __future__ import annotations

import json
import socket
import sys
import threading
import time
import urllib.request
from pathlib import Path

import cv2

from cam_source import PanelCam, open_cam
import numpy as np

from approach import GRASP_Z, CamModel
from detect_lid import find_lid
from ik import Arm

PANEL = "http://127.0.0.1:8765/api/status"
CMD = ("127.0.0.1", 5061)
TARGET = ("127.0.0.1", 5063)
MOVE_DPS = 15.0                 # 자동 집기 이동 속도 (도/초) — 패널 연동 상한 90°/초보다 훨씬 느리게
OPEN_GRIP = 40.0                # 다가갈 때 집게 벌림 (도). 11/25: 25°는 1cm쯤만 어긋나도 집게 끝이 뚜껑에 닿아 40°로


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
    if not isinstance(cap, PanelCam):                 # 직접 연 카메라: 쌓여 있던 옛 사진 버림 (패널 카메라는 늘 새 사진)
        for _ in range(5):
            cap.read()
    ok, frame = cap.read()
    lid = find_lid(frame) if ok else None
    return None if lid is None else (np.array([lid["cx"], lid["cy"]]), lid["r"])


def stage1(look):
    """실물 1단계 (흰 팔이 실제로 움직임, 11/25 수빈 허락):
    보는 자세 → 뚜껑 위 4cm → 옆으로 1cm씩 옮겨 보기 → 정가운데 위로 맞추기. 안 내려가고 안 집음"""
    from approach import pick
    arm, cam = Arm(), CamModel.load()
    cap = open_cam(0)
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


def stage2(start):
    """실물 2단계 (흰 팔이 실제로 움직임): 지금 자리(뚜껑 위)에서
    ① 0.5cm씩 옮겨 보고 픽셀 관계(J) 재기 ② 뚜껑이 "그 크기에서의 정답 픽셀"에 오게 옆으로 맞추고, 맞으면 0.5cm 내려가기
    ③ 사진 속 뚜껑 반지름이 잡는 크기(69px)가 되면 멈춤 (흰 팔이 처져서 높이 계산값 대신 사진 크기로 높이를 잼)
    ④ 집게를 1°씩 닫다가 뚜껑에 닿으면(명령보다 실제가 1.5° 넘게 덜 닫힘) 닿은 각도 - 1.5°로 살짝 쥠 ⑤ 5cm 들기"""
    from approach import GRASP_Z, aligned_by_r
    arm = Arm()
    cap = open_cam(0)
    link = Link()
    q = list(start)
    link.target = list(q)
    link.cmd(cmd="set_source", source="auto")
    link.cmd(cmd="follow", on=True, dry_run=False)
    # 높이 (실제 각도로 계산한 집게 끝, 받침 기준): 11/25 실측 탁자에 닿는 높이 4.19cm (table_touch.json)
    touch_z = json.loads((Path(__file__).with_name("table_touch.json")).read_text(encoding="utf-8"))["tip"][2]
    # (11/25 실물) 계산 높이는 자세마다 0.5cm쯤 달라서(탁자 닿음 4.19cm는 멀리 뻗은 자세, 정가운데 집은 자리는 3.7cm)
    #   → 멈추는 건 사진 속 뚜껑 크기로: 정가운데로 집었을 때 반지름 70px (sweep 맨 아래 71px)
    #   계산 높이는 안전 바닥으로만: 3.5cm 아래로는 절대 안 내려감
    GRASP_R = 70
    floor_z = 0.035
    try:
        st = status()
        if not (st["follow"] and not st["dry_run"] and st["source"] == "auto"):
            raise SystemExit(f"패널이 연동을 시작하지 않았어요: {st.get('last_error')}")
        print("패널: 실제 연동 시작 — 멈출 땐 패널 창에서 Space")

        def go(q2):
            ok, _ = link.move(q2)
            if not ok:
                raise RuntimeError("흰 팔이 멈췄어요")

        # 연동을 새로 켜면 "지금 실제(처진) 자리"가 명령이 돼서 한 번 더 처짐 → 먼저 1cm 올리고 시작
        keep = arm.tool(q)[1][:3, 2].copy()       # 지금 집게 방향을 끝까지 유지 (정답 픽셀을 잰 방향과 같게)
        tip = arm.tool(q)[0] + np.r_[0, 0, 0.01]
        q, _, _ = arm.solve(tip, q, keep=keep)
        q[5] = OPEN_GRIP                          # 집게 벌리기 (11/25: 2단계에 빠져 있었음)
        go(q)
        got = see(cap)
        if got is None:
            raise RuntimeError("뚜껑이 안 보여요")
        J = np.empty((2, 2))
        for k in range(2):                       # ① 0.5cm씩 옮겨 보기
            qp, _, ok = arm.solve(tip + np.r_[0.005 * np.eye(2)[k], 0], q, keep=keep)
            go(qp)
            gp = see(cap)
            if gp is None:
                raise RuntimeError("옮겨 보다 뚜껑을 놓침")
            J[:, k] = (gp[0] - got[0]) / 0.005
            go(q)
        rJ = got[1]
        start_xy = tip[:2].copy()
        worse = 0
        last_err = None
        print(f"0.5cm 옮기면 {np.round(np.linalg.norm(J, axis=0) * 0.005, 1)}px")
        # ② 안전한 높이에서 옆으로만 맞추기 (집게가 뚜껑에 닿을 수 없는 높이. 내려가면서 옆으로 고치면 뚜껑을 밀어서 쫓아감)
        for step in range(15):
            got = see(cap)
            if got is None:
                raise RuntimeError("뚜껑이 안 보여요")
            uv, r = got
            e = uv - aligned_by_r(r)
            err = float(np.hypot(*e))
            print(f"  맞추기: 반지름 {r:.0f}px · 정답과 {err:.0f}px")
            worse = worse + 1 if last_err is not None and err > last_err + 2 else 0
            last_err = err
            if worse >= 3:
                raise RuntimeError("맞출수록 더 어긋나요 → 멈춤")
            if err <= 12:
                break
            d = -np.linalg.solve(J * (r / rJ), e)
            n = np.linalg.norm(d)
            if n > 0.01:
                d *= 0.01 / n
            tip = tip + np.r_[0.6 * d, 0]
            if np.linalg.norm(tip[:2] - start_xy) > 0.03:
                raise RuntimeError("시작 자리에서 3cm 넘게 옮겨짐 → 멈춤")
            q, mm, ok = arm.solve(tip, q, keep=keep)
            if not ok:
                raise RuntimeError(f"그 자세를 못 만듦 ({mm:.1f}mm)")
            go(q)
        else:
            raise RuntimeError("15번 안에 못 맞춤")

        # ③ 똑바로 내려가기 — 옆으로는 안 고침. 흰 팔이 처지니까 "실제 각도로 계산한 집게 끝"을 보고 명령을 보정
        #    (11/25 실물: 명령만 수직이고 실제는 사선으로 내려가 뚜껑을 5cm 밀었음)
        want = tip.copy()                         # 실제 집게 끝이 있어야 할 곳

        def go_actual(target):
            cmd_tip = target.copy()
            qq = q
            for _ in range(3):                    # 명령 → 실제 위치 재기 → 차이만큼 명령 고치기
                qq, mm, ok = arm.solve(cmd_tip, qq, keep=keep)
                if not ok:
                    raise RuntimeError(f"그 자세를 못 만듦 ({mm:.1f}mm)")
                qq[5] = q[5]
                go(qq)
                act = arm.tool(status()["follower"]["deg"])[0]
                miss = target - act
                if np.linalg.norm(miss) < 0.002:
                    break
                cmd_tip = cmd_tip + miss
            return qq, act

        q, act = go_actual(want)
        print(f"  실제 집게 끝 {np.round(act*100,1)}cm (목표 {np.round(want*100,1)})")
        for step in range(20):
            got = see(cap)
            if got is None:
                raise RuntimeError("뚜껑이 안 보여요")
            uv, r = got
            err = float(np.hypot(*(uv - aligned_by_r(r))))
            print(f"  내려가기: 반지름 {r:.0f}px · 정답과 {err:.0f}px · 실제 높이 {act[2]*100:.1f}cm")
            if err > 30:
                raise RuntimeError("내려가다 정가운데에서 벗어남(뚜껑이 밀렸거나 사선) → 멈춤")
            # 집게 끝이 뚜껑 윗면보다 위(뚜껑 반지름 < 62px)일 때는 내려가면서도 옆으로 맞춤 (11/25: 위에서 한 번만 맞추면
            # 내려가며 15px(약 7mm)쯤 어긋나 집게 끝이 뚜껑에 닿았음). 그보다 아래에선 뚜껑을 밀 수 있어 옆으로 안 고침
            if r < 62 and err > 6:
                d = -np.linalg.solve(J * (r / rJ), uv - aligned_by_r(r))
                n = np.linalg.norm(d)
                if n > 0.005:
                    d *= 0.005 / n                   # 한 번에 5mm까지만
                want = want + np.r_[0.7 * d, 0]
                if np.linalg.norm(want[:2] - start_xy) > 0.03:
                    raise RuntimeError("시작 자리에서 3cm 넘게 옮겨짐 → 멈춤")
                q, act = go_actual(want)
                continue
            if r >= GRASP_R:
                print(f"잡는 높이 도착 (뚜껑 반지름 {r:.0f}px, 실제 높이 {act[2]*100:.1f}cm)"); break
            step_z = 0.005 if r < GRASP_R - 4 else 0.0025        # 가까워지면 2.5mm씩
            if want[2] - step_z < floor_z:
                raise RuntimeError(f"안전 바닥(3.5cm)에 닿음 — 뚜껑 반지름 {r:.0f}px에서 멈춤")
            want = want + np.r_[0, 0, -step_z]
            q, act = go_actual(want)
        else:
            raise RuntimeError("20번 안에 잡는 크기에 못 감")
        tip = want
        # ④ 집게 닫기 (11/25: 1°씩 빨리 닫으면 서보가 늦게 따라와서 "닿음"으로 잘못 봄 → 고침)
        #    시범에서 뚜껑에 닿은 집게 각도 4.1~7.5° → 3°까지 천천히 닫아 보고, 실제가 3°보다 1° 넘게 덜 닫혔으면 뚜껑에 막힌 것
        q[5] = 3.0
        go(q)
        time.sleep(0.6)
        act_g = status()["follower"]["deg"][5]
        if act_g - 3.0 <= 1.0:
            raise RuntimeError(f"집게가 3°까지 다 닫힘(실제 {act_g:.1f}°) — 뚜껑을 못 잡음")
        q[5] = act_g - 1.5                       # 닿은 각도에서 1.5°만 더 쥠
        link.target = list(q)
        print(f"뚜껑에 닿음: 집게 {act_g:.1f}° → {q[5]:.1f}°로 살짝 쥠")
        time.sleep(0.5)
        # ⑤ 5cm 들기
        q2, mm, ok = arm.solve(tip + np.r_[0, 0, 0.05], q, keep=keep)
        q2[5] = q[5]
        go(q2)
        got = see(cap)
        print("들기 끝 —", "뚜껑이 집게 사이에 보임" if got is not None and got[1] > 60 else "뚜껑이 안 보임(떨어졌을 수 있음)")
    except RuntimeError as e:
        print("멈춤:", e)
    finally:
        link.cmd(cmd="stop")
        link.cmd(cmd="set_source", source="leader")
        link.running = False
        cap.release()
        print("자동 연동 끔 — 흰 팔은 그 자리에서 멈춤 (힘 유지)")


def sweep(start):
    """정답 픽셀 재기 (흰 팔이 실제로 움직임, 위로만): 수빈이 리더로 뚜껑 정가운데를 집은 상태에서 시작
    ① 집게를 살짝 벌림(뚜껑은 그 자리) ② 실제 집게 끝을 보며 똑바로 0.5cm씩 5cm까지 올라감
    ③ 높이마다 사진 → (뚜껑 반지름 r, 뚜껑 중심 픽셀) = "정가운데 위일 때 보이는 자리" → aligned_sweep.json"""
    arm = Arm()
    cap = open_cam(0)
    link = Link()
    q = list(start)
    link.target = list(q)
    link.cmd(cmd="set_source", source="auto")
    link.cmd(cmd="follow", on=True, dry_run=False)
    rows = []
    try:
        st = status()
        if not (st["follow"] and not st["dry_run"] and st["source"] == "auto"):
            raise SystemExit(f"패널이 연동을 시작하지 않았어요: {st.get('last_error')}")

        def go(q2):
            ok, _ = link.move(q2)
            if not ok:
                raise RuntimeError("흰 팔이 멈췄어요")

        base = arm.tool(q)[0]
        keep = arm.tool(q)[1][:3, 2].copy()        # 집게 방향 유지 (카메라가 같이 기울지 않게)
        got = see(cap)
        if got is not None:
            rows.append({"h": 0.0, "r": got[1], "uv": got[0].tolist()})
        q[5] = q[5] + 6.0                          # 집게 살짝 벌리기 (뚜껑을 안 건드리게)
        go(q)
        for k in range(1, 11):
            want = base + np.r_[0, 0, 0.005 * k]
            cmd_tip, qq = want.copy(), q
            for _ in range(3):                     # 처짐 보정: 실제 집게 끝이 want에 오게
                qq, mm, ok = arm.solve(cmd_tip, qq, keep=keep)
                qq[5] = q[5]
                go(qq)
                act = arm.tool(status()["follower"]["deg"])[0]
                if np.linalg.norm(want - act) < 0.002:
                    break
                cmd_tip = cmd_tip + (want - act)
            q = qq
            got = see(cap)
            if got is None:
                print(f"  +{k*0.5:.1f}cm: 뚜껑 안 보임"); continue
            rows.append({"h": 0.005 * k, "r": got[1], "uv": got[0].tolist(), "tip": act.tolist()})
            print(f"  +{k*0.5:.1f}cm: 반지름 {got[1]:.0f}px, 중심 {np.round(got[0])}, 실제 끝 {np.round(act*100,1)}cm")
    except RuntimeError as e:
        print("멈춤:", e)
    finally:
        link.cmd(cmd="stop")
        link.cmd(cmd="set_source", source="leader")
        link.running = False
        cap.release()
        Path(__file__).with_name("aligned_sweep.json").write_text(json.dumps(
            {"_설명": "정가운데 위에서 똑바로 올라가며 잰 (반지름 r, 뚜껑 중심 픽셀)", "rows": rows},
            ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"저장 {len(rows)}개 — 흰 팔은 그 자리에서 멈춤")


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
    if "--sweep" in sys.argv:
        return sweep(look)
    if "--stage2" in sys.argv:
        return stage2(look)

    cap = open_cam(0)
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
