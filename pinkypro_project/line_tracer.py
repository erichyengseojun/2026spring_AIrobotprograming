"""
line_tracer.py
--------------
IR 3개(좌/중/우) 기반 라인트레이싱.

분기 감지:
  - at_crossroad(): BBB가 crossroad_streak 프레임 연속
  - at_branch():    L 또는 R이 branch_streak 프레임 연속 검

★ speed_scale (동적 속도 조절):
  marker_seen 이후 분기 감지까지 천천히 가도록 main에서 1.0 → 0.5 등으로 낮춤.
  step()에서 base/diff/hard에 자동 적용.
"""

import time


class LineTracer:
    def __init__(self, pinky, cfg):
        self.pinky = pinky
        self.th = int(cfg["threshold"])
        self.base = int(cfg["base_speed"])
        self.diff = int(cfg["turn_speed_diff"])
        self.hard = int(cfg["hard_turn_speed"])
        self.search = int(cfg["search_speed"])
        self.search_timeout = float(cfg["search_timeout_s"])
        self.crossroad_streak = int(cfg.get("crossroad_streak", 2))
        self.branch_streak = int(cfg.get("branch_streak", 2))

        # ★ 동적 속도 배율 (외부에서 조정 가능)
        self.speed_scale = 1.0

        self._last_dir = 0
        self._lost_since = None
        self._crossroad_count = 0
        self._at_crossroad = False
        self._branch_count = 0
        self._at_branch = False

    def _is_black(self, val):
        return val >= self.th

    def reset_branch_counters(self):
        self._crossroad_count = 0
        self._at_crossroad = False
        self._branch_count = 0
        self._at_branch = False

    def step(self):
        ir_vals = self.pinky.read_ir()
        left, center, right = ir_vals[0], ir_vals[1], ir_vals[2]
        L = self._is_black(left)
        C = self._is_black(center)
        R = self._is_black(right)

        # ★ 속도 배율 적용
        base = int(self.base * self.speed_scale)
        diff = int(self.diff * self.speed_scale)
        hard = int(self.hard * self.speed_scale)
        # 너무 작아지지 않도록 최소 보장
        base = max(base, 10)

        l_speed, r_speed = base, base

        if not L and C and not R:
            self._lost_since = None
            self._last_dir = 0
        elif L and C and not R:
            l_speed = base - diff
            r_speed = base + diff
            self._last_dir = -1
            self._lost_since = None
        elif not L and C and R:
            l_speed = base + diff
            r_speed = base - diff
            self._last_dir = 1
            self._lost_since = None
        elif L and not C and not R:
            l_speed = base - hard
            r_speed = base + hard
            self._last_dir = -1
            self._lost_since = None
        elif not L and not C and R:
            l_speed = base + hard
            r_speed = base - hard
            self._last_dir = 1
            self._lost_since = None
        elif L and C and R:
            self._lost_since = None
            self._last_dir = 0
        else:
            if self._lost_since is None:
                self._lost_since = time.time()
            if time.time() - self._lost_since > self.search_timeout:
                self.pinky.stop()
                return False
            if self._last_dir <= 0:
                l_speed, r_speed = -self.search, self.search
            else:
                l_speed, r_speed = self.search, -self.search

        # streak 갱신
        if L and C and R:
            self._crossroad_count += 1
            if self._crossroad_count >= self.crossroad_streak:
                self._at_crossroad = True
        else:
            self._crossroad_count = 0
            self._at_crossroad = False

        if L or R:
            self._branch_count += 1
            if self._branch_count >= self.branch_streak:
                self._at_branch = True
        else:
            self._branch_count = 0
            self._at_branch = False

        self.pinky.move(int(l_speed), int(r_speed))
        return True

    def at_crossroad(self):
        return self._at_crossroad

    def at_branch(self):
        return self._at_branch

    def at_branch_or_crossroad(self):
        return self._at_branch or self._at_crossroad

    def stop(self):
        self.pinky.stop()