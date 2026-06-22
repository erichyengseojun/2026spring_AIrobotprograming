# Week 03 — ROS2 기본 구동

PinkyPro를 ROS2로 제어하는 기본기.

## 🎯 학습 목표

- ROS2 Jazzy 환경에서 PinkyPro bringup 실행
- `teleop_twist_keyboard`로 원격 조종
- `cmd_vel` 토픽의 `linear.x` / `angular.z` 의미 이해
- `/odom`의 `pose` 정보로 로봇 위치 확인

## 📝 핵심 명령어

```bash
# 1. PinkyPro 터미널에서 bringup
ros2 launch pinky_bringup bringup_robot.launch.xml

# 2. 메인 PC 터미널에서 토픽 확인
ros2 topic list
ros2 topic echo /odom

# 3. 키보드 조종
ros2 run teleop_twist_keyboard teleop_twist_keyboard
```