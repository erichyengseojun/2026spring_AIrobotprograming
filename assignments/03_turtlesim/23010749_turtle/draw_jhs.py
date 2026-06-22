import rclpy
from rclpy.node import Node
from geometry_msgs.msg import Twist
from turtlesim.srv import TeleportAbsolute, SetPen
import time
import math


class TurtleDrawer(Node):
    def __init__(self):
        super().__init__('turtle_drawer')
        self.pub = self.create_publisher(Twist, '/turtle1/cmd_vel', 10)
        self.teleport_client = self.create_client(TeleportAbsolute, '/turtle1/teleport_absolute')
        self.pen_client = self.create_client(SetPen, '/turtle1/set_pen')

        self.teleport_client.wait_for_service(timeout_sec=5.0)
        self.pen_client.wait_for_service(timeout_sec=5.0)
        time.sleep(1.0)

        # 현재 위치 추적
        self.current_x = 5.5
        self.current_y = 5.5
        self.current_theta = 0.0

    # ──────────────────────────────────────────
    # 펜 제어
    # ──────────────────────────────────────────

    def pen_up(self):
        """펜 올리기 (이동해도 선 안 그려짐)"""
        req = SetPen.Request()
        req.off = 1
        self.pen_client.call_async(req)
        time.sleep(0.15)

    def pen_down(self, r=255, g=255, b=255, width=3):
        """펜 내리기. 색상: r, g, b (0~255), 굵기: width"""
        req = SetPen.Request()
        req.r = r
        req.g = g
        req.b = b
        req.width = width
        req.off = 0
        self.pen_client.call_async(req)
        time.sleep(0.15)

    # ──────────────────────────────────────────
    # 이동 제어
    # ──────────────────────────────────────────

    def jump(self, x, y):
        """펜 올리고 (x, y)로 순간이동 (선 안 그려짐)"""
        self.pen_up()
        req = TeleportAbsolute.Request()
        req.x = float(x)
        req.y = float(y)
        req.theta = self.current_theta
        self.teleport_client.call_async(req)
        self.current_x = float(x)
        self.current_y = float(y)
        time.sleep(0.4)

    def line(self, x2, y2, speed=2.0):
        """현재 위치에서 (x2, y2)까지 직선으로 이동 (펜 상태 유지)

        사용 예:
            self.jump(3.0, 9.0)       # 시작점으로 이동
            self.pen_down(255, 0, 0)  # 펜 내리기
            self.line(3.0, 6.0)       # (3,9) -> (3,6) 직선
            self.line(5.0, 6.0)       # (3,6) -> (5,6) 직선
        """
        dx = x2 - self.current_x
        dy = y2 - self.current_y
        distance = math.sqrt(dx**2 + dy**2)

        if distance < 0.001:
            return

        theta = math.atan2(dy, dx)
        req = TeleportAbsolute.Request()
        req.x = self.current_x
        req.y = self.current_y
        req.theta = float(theta)
        self.teleport_client.call_async(req)
        time.sleep(0.3)

        msg = Twist()
        msg.linear.x = float(speed)
        duration = distance / speed
        end = time.time() + duration
        while time.time() < end:
            self.pub.publish(msg)
            time.sleep(0.05)

        self.pub.publish(Twist())
        time.sleep(0.2)

        self.current_x = float(x2)
        self.current_y = float(y2)

    def arc(self, cx, cy, angle_deg, speed=1.5):
        """(cx, cy)를 중심으로 원호를 그림

        angle_deg: 그릴 각도 (양수=반시계방향, 음수=시계방향)
        현재 위치에서 시작해서 원호를 그림

        사용 예:
            # 현재 위치에서 중심(2,7) 기준 반시계 180도 반원
            self.arc(2.0, 7.0, 180)

            # 현재 위치에서 중심(2,7) 기준 시계 180도 반원
            self.arc(2.0, 7.0, -180)
        """
        dx = self.current_x - cx
        dy = self.current_y - cy
        radius = math.sqrt(dx**2 + dy**2)

        if radius < 0.001:
            return

        start_angle = math.atan2(dy, dx)
        total_angle = math.radians(angle_deg)

        angular = speed / radius
        if angle_deg < 0:
            angular = -angular

        duration = abs(total_angle) / abs(angular)

        if angle_deg > 0:
            theta = start_angle + math.pi / 2
        else:
            theta = start_angle - math.pi / 2

        req = TeleportAbsolute.Request()
        req.x = self.current_x
        req.y = self.current_y
        req.theta = float(theta)
        self.teleport_client.call_async(req)
        time.sleep(0.3)

        msg = Twist()
        msg.linear.x = float(speed)
        msg.angular.z = float(angular)
        end = time.time() + duration
        while time.time() < end:
            self.pub.publish(msg)
            time.sleep(0.05)

        self.pub.publish(Twist())
        time.sleep(0.2)

        end_angle = start_angle + total_angle
        self.current_x = cx + radius * math.cos(end_angle)
        self.current_y = cy + radius * math.sin(end_angle)

    # ──────────────────────────────────────────
    # 글자 그리기 (직접 작성하세요!)
    # ──────────────────────────────────────────

    def draw_all(self):
        """
        turtlesim 좌표계:
            - 범위: x(0~11), y(0~11)
            - 좌하단(0,0) / 우상단(11,11)

        사용 가능한 함수:
            self.jump(x, y)                      -> 펜 올리고 순간이동
            self.pen_down(r, g, b, width)        -> 펜 내리기
            self.pen_up()                        -> 펜 올리기
            self.line(x2, y2)                   -> 현재->(x2,y2) 직선
            self.arc(cx, cy, angle_deg)         -> 원호 그리기

        예시 - 삼각형:
            self.jump(5.0, 8.0)
            self.pen_down(255, 0, 0)
            self.line(3.0, 5.0)
            self.line(7.0, 5.0)
            self.line(5.0, 8.0)
        """

        # ── J ──────────────────────────────────
        # 여기에 J 그리기


        # ── H ──────────────────────────────────
        # 여기에 H 그리기


        # ── S ──────────────────────────────────
        # 여기에 S 그리기

        self.get_logger().info('Done!')


def main(args=None):
    rclpy.init(args=args)
    node = TurtleDrawer()
    node.draw_all()
    node.destroy_node()
    rclpy.shutdown()


if __name__ == '__main__':
    main()
