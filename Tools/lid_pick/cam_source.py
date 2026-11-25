# -*- coding: utf-8 -*-
"""
손목 카메라 읽기 — 패널이 카메라를 들고 있으면 패널에서 받고(/api/cam.jpg), 아니면 직접 엶
(카메라는 한 프로그램만 열 수 있어서, 패널이 켜져 있을 때 직접 열면 실패함)
cv2.VideoCapture와 같은 모양: read() → (ok, frame), release()
"""
import time
import urllib.request

import cv2
import numpy as np

URL = "http://127.0.0.1:8765/api/cam.jpg"


class PanelCam:
    def read(self):
        """요청한 때보다 새로 찍힌 사진 (팔이 움직인 뒤 옛 사진을 안 쓰게)"""
        try:
            data = urllib.request.urlopen(f"{URL}?after={time.time():.3f}", timeout=3).read()
        except Exception:
            return False, None
        frame = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
        return frame is not None, frame

    def isOpened(self):
        return True

    def release(self):
        pass


def open_cam(index: int = 0):
    cam = PanelCam()
    ok, _ = cam.read()
    if ok:
        return cam
    return cv2.VideoCapture(index, cv2.CAP_DSHOW)     # 패널 없이 쓸 때
