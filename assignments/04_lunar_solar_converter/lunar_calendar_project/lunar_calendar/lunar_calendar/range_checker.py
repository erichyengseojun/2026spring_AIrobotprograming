#!/usr/bin/env python3
"""
[터미널 4] 기간 일괄 변환 액션 클라이언트 노드
- 시작일~종료일 기간을 지정하여 액션 목표 전송
- converter_server가 하루씩 변환하며 피드백을 보냄
- 모든 변환 완료 시 최종 결과 수신
- 비동기식 + 피드백 통신
"""
import rclpy
from rclpy.node import Node
from rclpy.action import ActionClient              # 액션 클라이언트
from calendar_interfaces.action import ConvertRange # 액션 인터페이스 임포트


class RangeChecker(Node):
    def __init__(self):
        super().__init__('range_checker')

        # 액션 클라이언트 생성: ConvertRange 타입, 'convert_range' 액션
        self.action_client = ActionClient(self, ConvertRange, 'convert_range')

        self.get_logger().info('[액션 클라이언트] 기간 변환 노드 시작!')

    def send_goal(self, sy, sm, sd, ey, em, ed):
        """액션 목표 전송 함수"""
        # 액션 서버가 준비될 때까지 대기
        self.action_client.wait_for_server()

        goal_msg = ConvertRange.Goal()             # 목표 메시지 생성
        goal_msg.start_year = sy                   # 시작 연도
        goal_msg.start_month = sm                  # 시작 월
        goal_msg.start_day = sd                    # 시작 일
        goal_msg.end_year = ey                     # 종료 연도
        goal_msg.end_month = em                    # 종료 월
        goal_msg.end_day = ed                      # 종료 일

        self.get_logger().info(
            f'[액션 목표] {sy}/{sm}/{sd} ~ {ey}/{em}/{ed} 기간 변환 요청!')

        # 비동기 목표 전송 + 피드백 콜백 등록
        send_goal_future = self.action_client.send_goal_async(
            goal_msg,
            feedback_callback=self.feedback_callback)

        # 목표 수락 여부 확인 콜백 등록
        send_goal_future.add_done_callback(self.goal_response_callback)

    def goal_response_callback(self, future):
        """목표 수락 여부 확인 콜백"""
        goal_handle = future.result()
        if not goal_handle.accepted:
            self.get_logger().info('[액션] 목표가 거절되었습니다.')
            return

        self.get_logger().info('[액션] 목표 수락됨! 변환 진행 중...')
        # 최종 결과 수신 콜백 등록
        goal_handle.get_result_async().add_done_callback(
            self.get_result_callback)

    def feedback_callback(self, feedback_msg):
        """피드백 수신 콜백: 변환 진행 상황 실시간 출력"""
        fb = feedback_msg.feedback
        progress = (fb.current_count / fb.total_count) * 100  # 진행률 계산
        self.get_logger().info(
            f'[피드백] ({fb.current_count}/{fb.total_count}) '
            f'{progress:.0f}% — {fb.current_date}')

    def get_result_callback(self, future):
        """최종 결과 수신 콜백"""
        result = future.result().result
        self.get_logger().info(f'[액션 완료] {result.summary}')
        rclpy.shutdown()                           # 결과 수신 후 종료


def main(args=None):
    rclpy.init(args=args)
    client = RangeChecker()

    # 2026년 4월 1일 ~ 4월 10일 기간 변환 요청
    client.send_goal(2026, 4, 1, 2026, 4, 10)

    rclpy.spin(client)                             # 피드백 및 결과 대기


if __name__ == '__main__':
    main()
