#!/usr/bin/env python3
"""
[터미널 2] 양력-음력 변환 서버 노드
- 'solar_date' 토픽을 구독하여 자동으로 음력 변환 (토픽)
- 'solar_to_lunar' 서비스 요청 처리 (서비스)
- 'convert_range' 액션 목표 처리 (액션)
- korean_lunar_calendar 라이브러리를 사용하여 실제 양력→음력 변환 수행
"""
import rclpy
from rclpy.node import Node
from rclpy.callback_groups import ReentrantCallbackGroup  # 동시 처리를 위한 콜백 그룹
from rclpy.executors import MultiThreadedExecutor          # 멀티 스레드 실행기
from rclpy.action import ActionServer                      # 액션 서버

from calendar_interfaces.msg import CalendarDate           # 토픽 메시지
from calendar_interfaces.srv import SolarToLunar           # 서비스 인터페이스
from calendar_interfaces.action import ConvertRange        # 액션 인터페이스

from korean_lunar_calendar import KoreanLunarCalendar      # 양력-음력 변환 라이브러리
from datetime import date, timedelta                       # 날짜 계산용
import time


class ConverterServer(Node):
    def __init__(self):
        super().__init__('converter_server')

        # korean_lunar_calendar 라이브러리 객체 생성
        self.calendar = KoreanLunarCalendar()

        # 동시에 여러 콜백을 처리하기 위한 ReentrantCallbackGroup
        self.cb_group = ReentrantCallbackGroup()

        # 1. [토픽] 'solar_date' 토픽 구독 → 자동 음력 변환
        self.subscription = self.create_subscription(
            CalendarDate,                          # 메시지 타입
            'solar_date',                          # 토픽 이름
            self.topic_callback,                   # 콜백 함수
            10,                                    # QoS 큐 사이즈
            callback_group=self.cb_group)

        # 2. [서비스] 'solar_to_lunar' 서비스 서버 생성
        self.service = self.create_service(
            SolarToLunar,                          # 서비스 타입
            'solar_to_lunar',                      # 서비스 이름
            self.service_callback,                 # 콜백 함수
            callback_group=self.cb_group)

        # 3. [액션] 'convert_range' 액션 서버 생성
        self.action_server = ActionServer(
            self,
            ConvertRange,                          # 액션 타입
            'convert_range',                       # 액션 이름
            self.action_callback,                  # 콜백 함수
            callback_group=self.cb_group)

        self.get_logger().info('[변환 서버] 양력-음력 변환 서버 시작! (토픽/서비스/액션 대기 중)')

    def solar_to_lunar(self, year, month, day):
        """양력 → 음력 변환 함수 (korean_lunar_calendar 라이브러리 사용)"""
        try:
            self.calendar.setSolarDate(year, month, day)  # 양력 날짜 설정
            lunar_year = self.calendar.lunarYear           # 음력 연도
            lunar_month = self.calendar.lunarMonth         # 음력 월
            lunar_day = self.calendar.lunarDay             # 음력 일
            is_leap = self.calendar.isIntercalation        # 윤달 여부
            return lunar_year, lunar_month, lunar_day, is_leap, True
        except Exception as e:
            self.get_logger().error(f'변환 실패: {e}')
            return 0, 0, 0, False, False

    def topic_callback(self, msg):
        """[토픽 콜백] 양력 날짜 수신 시 자동으로 음력 변환하여 로그 출력"""
        ly, lm, ld, leap, ok = self.solar_to_lunar(msg.year, msg.month, msg.day)
        if ok:
            leap_str = ' (윤달)' if leap else ''
            self.get_logger().info(
                f'[토픽 수신] 양력 {msg.year}/{msg.month}/{msg.day} '
                f'→ 음력 {ly}/{lm}/{ld}{leap_str}')

    def service_callback(self, request, response):
        """[서비스 콜백] 양력→음력 변환 요청 처리 후 응답 반환"""
        ly, lm, ld, leap, ok = self.solar_to_lunar(
            request.solar_year, request.solar_month, request.solar_day)

        if ok:
            response.lunar_year = ly
            response.lunar_month = lm
            response.lunar_day = ld
            response.is_leap_month = leap
            leap_str = ' (윤달)' if leap else ''
            response.result_message = (
                f'양력 {request.solar_year}/{request.solar_month}/{request.solar_day} '
                f'→ 음력 {ly}/{lm}/{ld}{leap_str}')
            self.get_logger().info(f'[서비스 응답] {response.result_message}')
        else:
            response.result_message = '변환 실패: 유효하지 않은 날짜입니다.'

        return response

    def action_callback(self, goal_handle):
        """[액션 콜백] 기간 내 모든 날짜를 음력으로 변환하며 피드백 전송"""
        self.get_logger().info(
            f'[액션 시작] {goal_handle.request.start_year}/{goal_handle.request.start_month}/'
            f'{goal_handle.request.start_day} ~ {goal_handle.request.end_year}/'
            f'{goal_handle.request.end_month}/{goal_handle.request.end_day} 기간 변환 시작')

        # 시작일과 종료일 설정
        start = date(goal_handle.request.start_year,
                     goal_handle.request.start_month,
                     goal_handle.request.start_day)
        end = date(goal_handle.request.end_year,
                   goal_handle.request.end_month,
                   goal_handle.request.end_day)

        total_days = (end - start).days + 1        # 총 변환할 일 수 계산
        feedback = ConvertRange.Feedback()          # 피드백 메시지 객체
        converted_count = 0

        current = start
        while current <= end:
            # 양력 → 음력 변환
            ly, lm, ld, leap, ok = self.solar_to_lunar(
                current.year, current.month, current.day)

            converted_count += 1

            # 피드백 전송: 현재 진행 상황을 클라이언트에 알림
            feedback.current_count = converted_count
            feedback.total_count = total_days
            feedback.current_date = (
                f'양력 {current.year}/{current.month}/{current.day} '
                f'→ 음력 {ly}/{lm}/{ld}')
            goal_handle.publish_feedback(feedback)

            current += timedelta(days=1)           # 다음 날짜로 이동
            time.sleep(0.3)                        # 피드백 확인용 딜레이

        # 액션 성공 처리 및 최종 결과 반환
        goal_handle.succeed()
        result = ConvertRange.Result()
        result.total_converted = converted_count
        result.summary = f'총 {converted_count}일 변환 완료!'
        self.get_logger().info(f'[액션 완료] {result.summary}')
        return result


def main(args=None):
    rclpy.init(args=args)
    node = ConverterServer()
    # MultiThreadedExecutor: 토픽/서비스/액션을 동시에 처리 가능
    executor = MultiThreadedExecutor()
    try:
        rclpy.spin(node, executor=executor)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
