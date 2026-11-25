# -*- coding: utf-8 -*-
"""
손목 카메라 맡기기 (11/25) — 카메라는 한 프로그램만 열 수 있어서 패널이 대표로 열고 나눠 줌

  1) 패널이 켜질 때 손목 카메라(기본 0번)를 열고, 계속 최신 사진 1장을 들고 있음
  2) 유니티로: 작게 줄인 JPEG(320x240)을 UDP(기본 5065)로 1초에 15번 보냄 → WristCamView.cs가 화면에 띄움
  3) 파이썬 도구(자동 집기·기록기)로: 패널 주소 /api/cam.jpg 로 원본 크기 JPEG를 줌
  카메라가 없거나 열리지 않으면 5초마다 다시 시도 (패널은 그대로 돔)
설정: so101_config.json "wrist_camera": {"index": 0, "udp_out": ["127.0.0.1:5065"], "fps": 15}
"""
from __future__ import annotations

import socket
import threading
import time

try:
    import cv2
except ImportError:          # OpenCV가 없으면 카메라 기능만 꺼짐
    cv2 = None


class CameraFeed:
    def __init__(self, cfg: dict, log=print):
        c = cfg.get("wrist_camera", {})
        self.index = int(c.get("index", 0))
        self.fps = float(c.get("fps", 15))
        self.out = [(a.split(":")[0], int(a.split(":")[1])) for a in c.get("udp_out", ["127.0.0.1:5065"])]
        self.enabled = bool(c.get("enabled", True)) and cv2 is not None
        self.log = log
        self.frame = None
        self.t = 0.0
        self.cond = threading.Condition()
        self.state = "꺼짐" if not self.enabled else "여는 중"
        self.running = True
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        if self.enabled:
            threading.Thread(target=self._loop, daemon=True).start()

    def _loop(self):
        cap, last_send = None, 0.0
        while self.running:
            if cap is None:
                cap = cv2.VideoCapture(self.index, cv2.CAP_DSHOW)
                if not cap.isOpened():
                    cap.release(); cap = None
                    self.state = f"카메라 {self.index}번을 못 엶 (다른 프로그램이 쓰는 중?)"
                    time.sleep(5); continue
                self.state = "켜짐"
                self.log(f"손목 카메라 {self.index}번 켬 → 유니티 {self.out}")
            ok, frame = cap.read()
            if not ok:
                cap.release(); cap = None
                self.state = "카메라 끊김 — 다시 여는 중"
                time.sleep(1); continue
            with self.cond:
                self.frame, self.t = frame, time.time()
                self.cond.notify_all()
            now = time.time()
            if now - last_send >= 1 / self.fps:
                last_send = now
                ok, buf = cv2.imencode(".jpg", cv2.resize(frame, (320, 240)), [cv2.IMWRITE_JPEG_QUALITY, 70])
                if ok and len(buf) < 60000:
                    for a in self.out:
                        try:
                            self.sock.sendto(buf.tobytes(), a)
                        except OSError:
                            pass
        if cap is not None:
            cap.release()

    def jpeg(self, after: float = 0.0, wait: float = 1.0) -> bytes | None:
        """원본 크기 JPEG. after보다 새 사진이 올 때까지 최대 wait초 기다림 (팔이 움직인 뒤 옛 사진을 안 쓰게)"""
        with self.cond:
            end = time.time() + wait
            while (self.frame is None or self.t <= after) and time.time() < end:
                self.cond.wait(end - time.time())
            if self.frame is None:
                return None
            frame = self.frame
        ok, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 90])
        return buf.tobytes() if ok else None

    def stop(self):
        self.running = False
