# 과제 03 — 터틀심(Turtlesim) 실습

## 🎯 과제 개요

**Turtlesim**은 ROS2의 가장 기본적인 시뮬레이션 패키지로,
2D 평면 위의 거북이를 토픽/서비스로 제어하면서 ROS2의 핵심 개념
(노드, 토픽, 서비스, 파라미터)을 학습합니다.

## 🐢 핵심 기본 명령어

```bash
# 1. 터틀심 노드 실행 (창이 뜸)
ros2 run turtlesim turtlesim_node

# 2. 키보드로 거북이 조종
ros2 run turtlesim turtle_teleop_key

# 3. 활성 토픽/서비스 확인
ros2 topic list
ros2 service list
```

## 🔧 주요 토픽/서비스

| 종류 | 이름 | 용도 |
|---|---|---|
| 토픽 (구독) | `/turtle1/cmd_vel` | 거북이 속도 명령 (`geometry_msgs/Twist`) |
| 토픽 (발행) | `/turtle1/pose` | 거북이 현재 위치/자세 |
| 서비스 | `/spawn` | 새 거북이 생성 |
| 서비스 | `/kill` | 거북이 제거 |
| 서비스 | `/clear` | 화면 잔상(경로) 지우기 |
| 서비스 | `/turtle1/set_pen` | 펜 색/굵기 변경 |
| 서비스 | `/turtle1/teleport_absolute` | 절대 위치로 순간이동 |
