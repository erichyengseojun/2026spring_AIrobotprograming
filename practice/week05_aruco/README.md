# Week 05 — 아루코 마커

OpenCV ArUco로 마커 인식 + Pose Estimation.

## 🎯 학습 목표

- 아루코 마커 생성기로 고유 ID 마커 인쇄
- `pinky.detect_aruco()`로 ID + tvec(x, y, z) 추출
- 카메라 좌표계(OpenCV 기준) 이해

## 📐 카메라 좌표계 (tvec 의미)

| 축 | 방향 | 의미 |
|---|---|---|
| **X** | 렌즈 기준 우측이 (+) | 마커가 화면 오른쪽이면 양수 |
| **Y** | 렌즈 기준 아래쪽이 (+) | 화면 아래에 있으면 양수 (일반 수학 그래프와 반대!) |
| **Z** | 렌즈가 바라보는 정면이 (+) | 카메라에서 마커까지 직선거리 (m 단위) |

> 예: `z = 1.5` 면 카메라로부터 1.5m 떨어진 것.

## 🧪 기본 예제 (참고)

```python
from pinkylib import Camera

pinky = Camera()
pinky.set_calibration()
pinky.start()

frame = pinky.get_frame()
output_frame, pose = pinky.detect_aruco(frame, marker_size=0.050)
pinky.display_jupyter(output_frame)

# pose[0] = [id, x, y, z]
print(f"id: {pose[0][0]}, x: {pose[0][1]}, y: {pose[0][2]}, z: {pose[0][3]}")

pinky.close()
```

## 📂 드래그앤드롭

마커 인식 단독 코드, 마커별 분기 예제(예: ID 1 → 좌회전) 등을 이 폴더에 넣어주세요.
최종 프로젝트의 백그라운드 스레드 버전은 [`final_project/marker_detector.py`](../../final_project/) 참고.
