# AI 로봇 프로그래밍 (2026)

PinkyPro(라즈베리파이 5 기반 교육용 로봇)를 활용한 한 학기 수업 자료와
최종 프로젝트 — **과수원 미션(라인트레이싱 + 아루코 마커 분기 + YOLO 사과 카운트)** — 를
정리한 레포입니다.

## 📂 구성

| 폴더 | 내용 |
|---|---|
| [`practice/`](./practice) | 주차별 실습 코드 (센서, ROS2, 라인트레이싱, 아루코) |
| [`assignments/`](./assignments) | 과제 (RQT, QoS, 터틀심, 양/음력 변환기) |
| [`final_project/`](./final_project) | 최종 프로젝트 — PinkyPro 과수원 미션 |
| [`docs/`](./docs) | 수업 실습 자료 PDF |
| [`notes/`](./notes) | 개인 정리 노트 |

## 🤖 환경

- **로봇**: PinkyPro (라즈베리파이 5)
- **OS**: Ubuntu 24.04 LTS (PC), Raspberry Pi OS (로봇)
- **ROS**: ROS2 Jazzy
- **Python**: 3.10+
- **주요 라이브러리**: OpenCV, NumPy, PyYAML, Ultralytics(YOLOv8), ONNX Runtime

## 🚀 빠른 시작

```bash
git clone <this-repo-url>
cd ai-robot-programming-2026
pip install -r requirements.txt
```

최종 프로젝트 실행은 [`final_project/README.md`](./final_project/README.md) 참고.

## 🍎 최종 프로젝트 미리보기

![과수원 맵](./docs/과수원_맵.png)

PinkyPro가 과수원 맵을 자율 주행하면서:
1. **IR 3센서 라인트레이싱**으로 검은 선을 따라 주행
2. **아루코 마커**를 카메라로 인식해 분기점에서 좌/우 회전 결정
3. 과수원 도착 지점에서 **YOLOv8** 으로 사과 모형 개수 카운트
4. 모든 과수원 방문 후 하차장에서 결과 집계

자세한 내용은 [`final_project/README.md`](./final_project/README.md).

## 📚 참고

- PinkLab 공식 깃허브: https://github.com/pinklab-art/pinky_pro
- ROS2 Jazzy 문서: https://docs.ros.org/en/jazzy/

## 📝 라이선스

본 레포의 코드는 [MIT License](./LICENSE) 하에 배포됩니다.
수업 자료 PDF의 원저작권은 PinkLab 및 담당 교수님에게 있습니다.
