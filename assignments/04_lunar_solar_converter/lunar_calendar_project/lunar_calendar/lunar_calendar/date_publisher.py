#!/usr/bin/env python3
"""
[터미널 1] 양력 날짜 퍼블리셔 노드
- 1초마다 랜덤 양력 날짜를 생성하여 'solar_date' 토픽으로 발행
- converter_server가 이 토픽을 구독하여 자동으로 음력 변환 수행
"""
import rclpy                                    # ROS2 Python 클라이언트 라이브러리
from rclpy.node import Node                     # 노드 기본 클래스
from calendar_interfaces.msg import CalendarDate # 커스텀 메시지 타입 (msg/CalendarDate.msg)
import random                                    # 랜덤 날짜 생성용

class DatePublisher(Node):
    def __init__(self):
        super().__init__('date_publisher')       # 노드 이름 설정

        # 퍼블리셔 생성: CalendarDate 타입, 'solar_date' 토픽, 큐 사이즈 10
        self.publisher = self.create_publisher(CalendarDate, 'solar_date', 10)

        # 1초마다 timer_callback 함수 호출하는 타이머 생성
        self.timer = self.create_timer(1.0, self.timer_callback)

        self.get_logger().info('[토픽 퍼블리셔] 양력 날짜 발행 노드 시작!')

    def timer_callback(self):
        """1초마다 호출되어 랜덤 양력 날짜를 발행하는 콜백 함수"""
        msg = CalendarDate()                     # 메시지 객체 생성
        msg.year = random.randint(2020, 2030)    # 2020~2030년 사이 랜덤
        msg.month = random.randint(1, 12)        # 1~12월 랜덤
        msg.day = random.randint(1, 28)          # 1~28일 랜덤 (모든 월 유효)

        self.publisher.publish(msg)              # 토픽으로 메시지 발행
        self.get_logger().info(
            f'[발행] 양력 {msg.year}년 {msg.month}월 {msg.day}일')


def main(args=None):
    rclpy.init(args=args)                        # ROS2 초기화
    node = DatePublisher()                       # 노드 객체 생성
    try:
        rclpy.spin(node)                         # 콜백 함수 반복 실행 (무한 루프)
    except KeyboardInterrupt:                    # Ctrl+C로 종료
        pass
    finally:
        node.destroy_node()                      # 노드 정리
        rclpy.shutdown()                         # ROS2 종료


if __name__ == '__main__':
    main()
