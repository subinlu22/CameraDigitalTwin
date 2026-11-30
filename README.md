# CameraDigitalTwin — SO-101 로봇팔 학습 시뮬레이터 (Unity)

실물 로봇팔(SO-ARM101)과 똑같이 움직이는 **디지털 로봇팔 학습 시뮬레이터**입니다. 실습실에 로봇팔은 한 대뿐이라, 여러 학생이 Unity 안에서 같은 실습(관절 조작, 자세 저장·재생, 컨베이어 위 뚜껑 집기)을 하고, 같은 동작을 실제 로봇팔로 재현할 수 있게 했습니다. 기반은 산업용 카메라 검사 결과를 Unity 컨베이어 위에 재현하는 디지털트윈입니다.

🔗 [Portfolio](https://subinlu22.github.io) · 연동 프로젝트: [CameraNumberDetect (카메라 검사)](https://github.com/subinlu22/CameraNumberDetect)

<p align="center">
  <img src="docs/images/hq/thumb_ui.jpg" alt="학습 시뮬레이터 화면"><br>
  <sub>포토리얼 버전(HDRP 경로 추적) 렌더 + 시뮬레이터 패널 UI</sub>
</p>

## 데모

**로봇팔** (이미지를 누르면 영상이 열립니다)

[![기능 소개 데모릴](docs/images/demo/so101-reel.jpg)](https://subinlu22.github.io/assets/videos/so101-reel.mp4)

기능 소개 데모릴 (70초) — 관제 화면 → 관절 수동 제어 → 자동 자세(벨트 피해서 이동) → 자세 저장·순서대로 재생(Unity 연습 ↔ 실물) → 동작 녹화

| [![실물 집기](docs/images/demo/so101-real-pick.jpg)](https://subinlu22.github.io/assets/videos/so101-real-pick.mp4) | [![로봇 없이 연습](docs/images/demo/so101-practice.jpg)](https://subinlu22.github.io/assets/videos/so101-practice.mp4) |
|---|---|
| 실물 집기 — Unity에서 저장한 자세 그대로 흰 팔(팔로워)이 뚜껑을 집어 컨베이어에 올림 | 로봇 없이 연습 — 같은 자세 목록을 Unity 팔만으로 재생 (연습용 뚜껑) |
| [![미러링](docs/images/demo/so101-demo.jpg)](https://subinlu22.github.io/assets/videos/so101-demo.mp4) | [![동작 녹화](docs/images/demo/so101-motion.jpg)](https://subinlu22.github.io/assets/videos/so101-motion.mp4) |
| 미러링 — 리더 팔을 움직이면 Unity 팔·흰 팔이 같은 각도로 따라 움직임 | 동작 녹화 — 팔을 움직이며 녹화한 동작을 절반 속도로 다시 재생 |

**컨베이어 검사 디지털트윈** (기반 프로젝트)

[![완성 데모](https://subinlu22.github.io/assets/videos/twin-demo-poster.webp)](https://subinlu22.github.io/assets/videos/twin-demo.mp4)

완성 데모 — 실물 컨베이어 → 카메라 판정 → Unity 디지털트윈 실시간 연동

| [![제품 스폰 시뮬레이션](https://img.youtube.com/vi/XKPuIZVpcmo/hqdefault.jpg)](https://youtu.be/XKPuIZVpcmo) | [![비전 판정 검사](https://img.youtube.com/vi/QqhlZ-_pYNY/hqdefault.jpg)](https://youtu.be/QqhlZ-_pYNY) |
|---|---|
| 제품 스폰 시뮬레이션 및 이송 과정 | 적색 임계값 기반 비전 판정 검사 |

## 화면

**리얼타임 버전 / 포토리얼 버전** — 같은 장면·같은 카메라

| 리얼타임 (가벼운 렌더 · 실습용) | 포토리얼 (실사 렌더 · 사진·영상용) |
|---|---|
| ![리얼타임 버전](docs/images/hq/realtime.jpg) | ![포토리얼 버전](docs/images/hq/photoreal.jpg) |
| Built-in Render Pipeline, 실시간 — 이 저장소 `main` | HDRP + 경로 추적(Path Tracing) — 같은 장면에서 조명·재질만 조정 |

**포토리얼 버전 장면**

| | |
|---|---|
| ![컨베이어 장면](docs/images/hq/scene_main.jpg) | ![뚜껑 집기 + 패널](docs/images/hq/pick_ui.jpg) |
| 검사 카메라·링라이트·컨베이어·로봇팔 (실물 팔로워 팔과 같은 흰색) | 뚜껑 집기 직전 자세와 패널 관절 값 |
| ![집게 가까이](docs/images/hq/pick_close.jpg) | ![컨베이어에 올리기](docs/images/hq/place_on_belt.jpg) |
| 뚜껑을 집기 직전 (집게 가까이) | 집은 뚜껑을 컨베이어에 내려놓는 장면 |

## 주요 기능

| 기능 | 상태 |
|---|---|
| 리더 팔을 Unity 팔이 따라 하기 (30Hz, 미러링) | ✅ |
| Unity에서 6관절 조작 (관절 고르기 → 슬라이더·±15°) → 팔로워 팔이 따라감 | ✅ 실물 확인 |
| 벨트를 피해서 자세 옮기기 (위로 들기 → 어깨 회전 → 내려가기) | ✅ |
| 자세 저장 — 그룹(동작)별 자세 목록, 이름 바꾸기·순서·삭제 | ✅ |
| 저장한 자세를 순서대로 재생 → 실물로 뚜껑 집어 컨베이어에 올리기 | ✅ 실물 확인 |
| 로봇 없이 연습 (패널·로봇 연결 없이 Unity 팔만) | ✅ |
| 연속 동작 녹화 → 절반 속도 재생 | ✅ (실물 재생은 확인 전) |
| Unity 안에서 뚜껑 집기 (재생 중 연습용 뚜껑을 손가락 사이에 놓음) | ✅ |
| 가벼운 연습 룩 ↔ 데모 룩(F5), FPS 표시(F4) | ✅ 에디터 확인 |
| 화면 아래 버튼: 로봇 조종 패널 띄우기, 렌더 룩 콘솔 띄우기(F6), 벨트 방향 바꾸기 | ✅ |
| 렌더 룩 콘솔 (따로 뜨는 창에서 조명·부위 재질을 골라 실시간 반영) | ✅ 에디터 확인 |
| 카메라 검사 결과 → 같은 색·숫자 뚜껑을 벨트 위에 재현 | ✅ |
| 빌드 exe 하나로 연습 모드·자세 저장(껐다 켜도 남음)·동작 녹화 | ✅ exe 확인 (실물 모드는 편집기에서 확인한 같은 컨트롤 패널) |

## 기술 스택

| 구분 | 내용 |
|---|---|
| 엔진 | Unity 6 (6000.3.11f1) — 리얼타임 버전: Built-in RP / 포토리얼 버전: HDRP 17 + 경로 추적 |
| 언어 | C# (Unity), Python (리더 허브·로봇 브리지·컨트롤 패널·렌더 룩 콘솔) |
| 로봇 | URDF Importer(`Packages`에 직접 포함) + ArticulationBody, 시리얼(pyserial) |
| 모델링 | Maya, Substance Painter (컨베이어·카메라·링라이트·뚜껑 9종) |
| 환경 에셋 | Poly Haven HDRI·모델, ambientCG 재질 (CC0) |
| 통신 | UDP (같은 PC 안) |
| UI | Unity UGUI(코드로 생성), 로컬 웹(컨트롤 패널·렌더 룩 콘솔, Edge 앱 창) |

## 개요

| 항목 | 내용 |
|---|---|
| 기간 | 2026.09 ~ 2026.11 (컨베이어 디지털트윈 2026.09 ~ / 로봇팔 2026.10 ~) |
| 인원 / 역할 | 1인 — 3D 모델링, Unity 구현, 로봇 연동(Python), UI, 렌더 |
| 목적 | 실물과 같은 디지털 로봇팔로 여러 명이 동시에 실습 → 시뮬레이션한 동작을 실물에서 그대로 재현 |
| 로봇 | SO-ARM101 리더 팔(손으로 움직이는 조종기) + 팔로워 팔(실제로 일하는 팔), Feetech STS3215 서보 각 6개 |

## 시스템 구조

```
[리더 팔] ─USB─▶ leader_hub ─UDP 5060─▶ Unity (LeaderArmReceiver) ── 미러링
                                     │
                              Unity 팔 6관절 목표 각도
                              (RobotJointTester: 초당 속도 제한)
                                     │
                 UnityTargetSender ─UDP 5063─▶ [컨트롤 패널 브리지] ─USB─▶ [팔로워 팔]
                 UnityToFollowerGUI ─UDP 5061(명령) / 5062(상태)─┘
                                      안전 범위 자르기 · 속도 제한 · 0.3초 끊김 정지 · 벨트 충돌 검사

[카메라 검사 프로그램] ─UDP 5053─▶ DigitalTwinReceiver ─▶ 같은 색·숫자 뚜껑 생성 → 벨트 이동

[렌더 룩 콘솔(웹)] ─UDP 5070/5071─▶ RenderLookCore ─▶ 조명·부위 재질 실시간 반영
```

| 스크립트 / 도구 | 역할 |
|---|---|
| `UnityToFollowerGUI` | 모드 전환 (리더 / 연습 / 실물 / 로봇 없이 연습), 브리지 명령·상태 |
| `RobotJointTester` | 관절 목표 각도를 초당 정한 속도로만 넣음 |
| `ArmPoseMover` | 벨트를 피하는 경유 자세 계산 |
| `PoseLibrary` | 자세·그룹·녹화 동작 저장(`StreamingAssets/so101_poses.json`), 순서대로 재생 |
| `PracticeLid` / `GripperGrab` | 연습용 뚜껑 놓기 / 두 손가락이 닿고 더 쥐면 잡고, 벌리면 놓음 |
| `TwinSidePanel` (+ `.Poses`) | 오른쪽 패널: 장비 현황·관절 표·수동 제어 / [자세] 탭 |
| `DigitalTwinReceiver` · `LidMover` | 카메라 판정 수신 → 뚜껑 생성 → 벨트 등속 이동 → 끝에서 낙하 |
| `Assets/RenderLookConsole` | 어느 장면에나 붙는 렌더 룩 플러그인 (부위 자동 찾기, 원래대로 복원) |
| `Tools/leader_hub` | 리더 팔 6관절을 읽어 UDP로 보냄 (읽기 전용) |
| `Tools/so101_bridge` | 팔로워 팔에 쓰는 유일한 길 — 안전 규칙 담당, 컨트롤 패널 |
| `Tools/render_console` | 렌더 룩 콘솔 (실사 라이브러리, 레퍼런스 색 맞추기, 부위 대조) |

메시지 형식: [`docs/so101_messages.md`](docs/so101_messages.md) · [`docs/render_look_messages.md`](docs/render_look_messages.md) · 안전 규칙: [`docs/so101_safety.md`](docs/so101_safety.md)

## 안전 설계

| 결정 | 이유 |
|---|---|
| 팔로워 팔에 쓰는 건 브리지 하나뿐 | 안전 범위·속도·끊김 정지를 한곳에서 확인 |
| [흰 팔 실제로 움직이기]는 두 번 눌러야 시작, 6관절 차이 2° 안일 때만 | 켜는 순간 튀는 것 방지 |
| Unity 쪽도 속도 제한 | 슬라이더를 확 끌어도 실물은 천천히 |
| 크게 움직일 땐 위로 든 뒤 옮김, 쉬는 자세는 어깨 +45° 먼저 | 한꺼번에 움직이면 집게가 벨트·뚜껑을 밀었음 |
| 로봇 없이 연습 모드는 브리지로 아무것도 안 보냄 | 연결이 나중에 생겨도 실물이 갑자기 안 움직이게 |
| 집게는 "보낸 명령 각도"로 저장 | 막혀서 멈춘 실제 각도로 재생하면 쥐는 힘이 빠져 놓침 |
| 신호 0.3초 끊기면 자동 정지, Space = 비상 정지 | 통신 문제·실수에 대비 |

## 사용 방법

### Unity에서

1. Unity Hub에서 **Unity 6000.3.11f1**로 프로젝트를 엽니다.
2. 환경 에셋(HDRI·재질)은 용량 때문에 git에서 제외 → `python Tools/fetch_polyhaven.py`로 받습니다.
3. `SampleScene`을 열고 Play.
4. **로봇 없이 연습**: 오른쪽 패널 로봇 카드 → [로봇 없이 연습] → [자세] 탭에서 그룹 고르고 [▶ 순서대로 재생]
5. **실물**: 화면 아래 [로봇 조종 패널] (또는 `Tools/so101_bridge/panel_start.bat`) → [두 팔 연결] → Unity [유니티로 조종] → 차이 2° 안이면 [흰 팔 실제로 움직이기] 두 번
6. **녹화**: [● 녹화] → 팔 움직이기 → [■ 멈춤] → [▶ 동작 재생 ½]
7. **렌더 룩 콘솔**: 화면 아래 [렌더 룩 콘솔]·F6 (또는 `Tools/render_console/start.bat`) → 룩 카드·부위 재질을 고르면 Unity에 바로 반영
8. **카메라 검사 연동**: [CameraNumberDetect](https://github.com/subinlu22/CameraNumberDetect)를 실행하면 판정한 뚜껑이 벨트 위에 생성됩니다 (UDP 5053).

### exe 하나로 (Unity 없이)

Unity를 설치하지 않아도 빌드한 `SO101_Simulator.exe` 하나로 실습합니다.

| 화면 아래 버튼 | 하는 일 |
|---|---|
| [로봇 조종 패널] | 실물 로봇팔 컨트롤 패널을 띄움 → 두 팔 연결, 미러링, 실물 재생 |
| [렌더 룩 콘솔] (F6) | 조명·재질 룩을 고르는 콘솔 창을 띄움 |
| [벨트 방향] | 컨베이어가 나르는 방향을 반대로 |

- 로봇이 없어도 [로봇 없이 연습]으로 실제 공장 같은 장면에서 관절 조작, 자세 저장·재생, 뚜껑 집기를 해 볼 수 있습니다.
- 조종 패널과 렌더 룩 콘솔은 Python으로 동작합니다 → exe와 같은 프로젝트 안의 `Tools` 폴더와 Python(pyserial)이 필요합니다.
- 빌드한 `Builds/SO101_Simulator/SO101_Simulator.exe`를 실행하고, 위 4~7번을 화면 아래 버튼으로 합니다. 빌드 결과물은 git에 넣지 않으므로 Unity에서 Windows로 빌드합니다.

## 기반 프로젝트 — 컨베이어 검사 디지털트윈

산업용 카메라 검사 프로그램([CameraNumberDetect](https://github.com/subinlu22/CameraNumberDetect))의 판정 결과를 UDP로 받아, Unity 컨베이어 위에 같은 색·숫자의 뚜껑을 실시간으로 재현합니다. 벨트·카메라·링라이트·뚜껑은 Maya로 모델링하고 Substance Painter로 텍스처링했습니다.

<p align="center">
  <img src="docs/images/model.png" alt="모델 단독" width="400">
  <img src="docs/images/real-setup.jpg" alt="실제 장비" width="400"><br>
  <sub>직접 모델링한 장비(뚜껑 9종: 색 3 × 숫자 3)와 대응하는 실제 장비</sub>
</p>

| type (UDP 5053) | 동작 |
|---|---|
| `inspection` | 검사 결과 1건 → 같은 색·숫자의 뚜껑 생성, 통계 갱신, 판정 테두리 효과 |
| `criterion` | 검사 기준 변경 → 양품/불량 집계를 0부터 다시 시작 (총 검사·색상별·숫자별은 유지) |

개발하면서 만난 문제와 해결 과정은 [포트폴리오](https://subinlu22.github.io)의 프로젝트 카드(Problem Solving)에 정리했습니다.

---

🔗 [Portfolio](https://subinlu22.github.io) · [GitHub 프로필](https://github.com/subinlu22)
