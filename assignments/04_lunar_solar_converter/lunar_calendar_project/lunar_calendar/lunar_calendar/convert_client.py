#!/usr/bin/env python3
"""
[터미널 3] 양력→음력 변환 서비스 클라이언트 노드
- 사용자가 입력한 양력 날짜를 서비스 요청으로 보냄
- converter_server가 음력으로 변환하여 응답
- 동기식 양방향 통신 (요청 → 대기 → 응답 수신)
"""
import rclpy
from rclpy.node import Node
from calendar_interfaces.srv import SolarToLunar   # 서비스 인터페이스 임포트


class ConvertClient(Node):
    def __init__(self):
        super().__init__('convert_client')

        # 서비스 클라이언트 생성: SolarToLunar 타입, 'solar_to_lunar' 서비스
        self.client = self.create_client(SolarToLunar, 'solar_to_lunar')

        # 서비스 서버가 준비될 때까지 대기
        while not self.client.wait_for_service(timeout_sec=1.0):
            self.get_logger().info('[서비스 클라이언트] 변환 서버 대기 중...')

        self.get_logger().info('[서비스 클라이언트] 서버 연결됨! 날짜를 입력하세요.')

    def send_request(self, year, month, day):
        """서비스 요청 전송 함수"""
        request = SolarToLunar.Request()           # 요청 메시지 생성
        request.solar_year = year                  # 양력 연도
        request.solar_month = month                # 양력 월
        request.solar_day = day                    # 양력 일

        # 비동기 요청 전송 후 결과 대기
        self.future = self.client.call_async(request)
        rclpy.spin_until_future_complete(self, self.future)
        return self.future.result()


def main(args=None):
    rclpy.init(args=args)
    client = ConvertClient()

    try:
        while True:
            # 사용자로부터 양력 날짜 입력 받기
            print('\n--- 양력 → 음력 변환 ---')
            year = int(input('양력 연도 입력 (예: 2026): '))
            month = int(input('양력 월 입력 (예: 4): '))
            day = int(input('양력 일 입력 (예: 24): '))

            client.get_logger().info(
                f'[서비스 요청] 양력 {year}/{month}/{day} 변환 요청 중...')

            # 서비스 요청 전송 및 응답 수신
            response = client.send_request(year, month, day)

            client.get_logger().info(
                f'[서비스 응답] {response.result_message}')
            if response.is_leap_month:
                client.get_logger().info('※ 이 날은 윤달입니다!')

    except KeyboardInterrupt:                      # Ctrl+C로 종료
        pass
    except ValueError:
        client.get_logger().error('숫자를 입력해주세요!')
    finally:
        client.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
