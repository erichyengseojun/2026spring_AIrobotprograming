"""
main.py
-------
PinkyPro 과수원 미션 메인 실행기.

행동 흐름:
  turn_left/turn_right : 분기 회전 + 라인 재추적
  count_apples         : 카운트 → U턴 → 메인 도로 복귀 → T자 자동 회전
  unload               : 하차 → U턴 → 메인 도로 복귀 → T자 자동 회전
  follow_to_end        : 마커 무시, 라인 끝까지 주행

★ 자동 복귀 (count_apples/unload 후):
  가지에서 U턴 → 라인트레이싱 → 메인 도로 T자(분기 IR) → 정지 →
  이전 sequence 단계의 turn 방향으로 다시 회전 → 다음 단계로

  복귀 회전 방향 결정:
    sequence에 'return_turn: left|right' 명시 → 우선
    없으면 이전 sequence 단계의 turn_left/turn_right와 동일 (자동)
    그것도 없으면 회전 안 함
"""

import os
import sys
import time
import yaml
import json
import signal

try:
    from pinkylib import Camera, Pinky
except Exception:
    try:
        from pinkylib import Camera
        Pinky = None
    except Exception:
        Camera = None
        Pinky = None

from marker_detector import MarkerDetector
from apple_counter import AppleCounter
from line_tracer import LineTracer


class PinkyAdapter:
    def __init__(self):
        if Pinky is not None:
            self.bot = Pinky()
            self._unified = True
        else:
            from pinkylib import IR, Motor
            self.ir = IR()
            self.motor = Motor()
            self._unified = False

    def enable(self):
        if self._unified:
            if hasattr(self.bot, "enable_motor"):
                self.bot.enable_motor()
        else:
            if hasattr(self.motor, "enable_motor"):
                self.motor.enable_motor()

    def disable(self):
        if self._unified:
            if hasattr(self.bot, "disable_motor"):
                self.bot.disable_motor()
            self.bot.stop()
        else:
            self.motor.stop()
            if hasattr(self.motor, "disable_motor"):
                self.motor.disable_motor()

    def read_ir(self):
        if self._unified:
            return self.bot.read_ir()
        return self.ir.read_ir()

    def move(self, l, r):
        if self._unified:
            return self.bot.move(l, r)
        return self.motor.move(l, r)

    def stop(self):
        if self._unified:
            return self.bot.stop()
        return self.motor.stop()

    def close(self):
        try:
            if self._unified and hasattr(self.bot, "close"):
                self.bot.close()
            elif not self._unified:
                if hasattr(self.ir, "close"): self.ir.close()
                if hasattr(self.motor, "close"): self.motor.close()
        except Exception:
            pass


class MissionRunner:
    def __init__(self, cfg):
        self.cfg = cfg
        log_path = self.cfg["log"].get("state_log_path", "logs/mission_log.txt")
        log_dir = os.path.dirname(log_path) or "."
        os.makedirs(log_dir, exist_ok=True)

        if Camera is None:
            raise RuntimeError("pinkylib을 불러올 수 없습니다.")
        self.cam = Camera()
        self.cam.start()
        self.pinky = PinkyAdapter()

        self.markers = MarkerDetector(self.cam, cfg)
        self.tracer = LineTracer(self.pinky, cfg["linetrace"])
        self.counter = AppleCounter(self.cam, cfg)

        self.results = {}
        self._apple_counts = []
        self.seq_idx = 0
        self.sequence = cfg["sequence"]
        self.id_to_name = {v: k for k, v in cfg["marker"]["ids"].items()}

        self._fail_reason = None
        self._shutdown = False
        signal.signal(signal.SIGINT, self._sigint)

    def _sigint(self, *args):
        print("\n[Mission] Ctrl+C → 안전 정지")
        self._shutdown = True

    def run(self):
        print("=" * 50)
        print(" PinkyPro 과수원 미션 시작")
        print("=" * 50)
        self.markers.start()
        self.pinky.enable()
        time.sleep(0.5)

        try:
            while not self._shutdown and self.seq_idx < len(self.sequence):
                target = self.sequence[self.seq_idx]
                action = target["action"]
                label = target.get("label", "")
                target_id_raw = target.get("marker", -1)
                target_id = int(target_id_raw) if target_id_raw is not None else -1

                print(f"\n[Step {self.seq_idx+1}/{len(self.sequence)}] "
                      f"→ 마커: {target_id} "
                      f"({self.id_to_name.get(target_id, '-')}), 행동: {action}")

                self.markers.consume_confirmed()

                if action == "follow_to_end":
                    self._follow_to_line_end()
                    self.seq_idx += 1
                    continue

                reached = self._line_trace_until_marker(target_id)
                if self._shutdown:
                    break
                if not reached:
                    self._fail_reason = f"마커 {target_id} 도달 실패 (라인 이탈)"
                    print(f"[Mission] ⛔ {self._fail_reason}. 미션 중단.")
                    self._shutdown = True
                    break

                self.pinky.stop()
                time.sleep(self.cfg["mission"]["stop_before_count_s"])

                self._do_action(target)
                self.seq_idx += 1

            print("\n✅ 미션 종료. 결과:")
            print(json.dumps(self.results, ensure_ascii=False, indent=2))
            self._save_log()
        finally:
            self._cleanup()

    def _line_trace_until_marker(self, target_id):
        dual_gate = bool(self.cfg["linetrace"].get("dual_gate_enabled", True))
        timeout_s = float(self.cfg["linetrace"].get("dual_gate_timeout_s", 3.0))
        approach_forward = float(self.cfg["mission"].get("approach_forward_s", 0.0))
        slow_scale = float(self.cfg["linetrace"].get("slow_scale_after_marker", 0.5))

        marker_seen = False
        marker_seen_at = None

        self.tracer.speed_scale = 1.0

        while not self._shutdown:
            ok = self.tracer.step()
            if not ok:
                print("[Mission] 라인 이탈 시간 초과.")
                self.pinky.stop()
                self.tracer.speed_scale = 1.0
                return False

            if not marker_seen:
                confirmed = self.markers.consume_confirmed()
                if confirmed and self.cfg["log"]["print_marker_ids"]:
                    print(f"  · 확정 마커 ID: {confirmed}")
                if target_id in confirmed and self.markers.is_close_enough(target_id):
                    marker_seen = True
                    marker_seen_at = time.time()
                    self.tracer.reset_branch_counters()
                    self.tracer.speed_scale = slow_scale
                    if dual_gate:
                        print(f"  · 목표 마커 {target_id} 확정 + 접근. "
                              f"감속 (x{slow_scale}) + 분기 IR 대기 (최대 {timeout_s:.1f}s)...")
                    else:
                        self._do_approach_extra(approach_forward)
                        self.tracer.speed_scale = 1.0
                        return True

            if marker_seen and dual_gate:
                if self.tracer.at_branch_or_crossroad():
                    if self.tracer.at_branch() and not self.tracer.at_crossroad():
                        print("  · 분기 가지 IR 확정 (좌/우 검은선 감지). 정지.")
                    elif self.tracer.at_crossroad():
                        print("  · 교차로 IR 확정 (BBB). 정지.")
                    self._quick_brake()
                    self._branch_offset_correction()
                    self._do_approach_extra(approach_forward)
                    self.tracer.speed_scale = 1.0
                    return True
                if time.time() - marker_seen_at > timeout_s:
                    print(f"  · 경고: 마커 후 {timeout_s:.1f}s 내 분기 IR 없음. "
                          f"마커만으로 분기.")
                    self._do_approach_extra(approach_forward)
                    self.tracer.speed_scale = 1.0
                    return True

            time.sleep(0.02)

        self.tracer.speed_scale = 1.0
        return False

    def _quick_brake(self):
        brake_s = float(self.cfg["linetrace"].get("brake_pulse_s", 0.0))
        if brake_s <= 0:
            self.pinky.stop()
            return
        sp = int(self.cfg["linetrace"]["base_speed"])
        self.pinky.move(-sp, -sp)
        time.sleep(brake_s)
        self.pinky.stop()
        time.sleep(0.05)

    def _branch_offset_correction(self):
        back_s = float(self.cfg.get("mission", {}).get("branch_back_s", 0.0))
        if back_s <= 0:
            return
        sp = int(self.cfg["linetrace"]["base_speed"])
        print(f"  ⬅ 분기점 보정 후진 ({back_s:.2f}s)")
        self.pinky.move(-sp, -sp)
        t0 = time.time()
        while time.time() - t0 < back_s and not self._shutdown:
            time.sleep(0.02)
        self.pinky.stop()
        time.sleep(0.1)

    def _follow_to_line_end(self):
        print("  · 라인 끝까지 주행 모드 (라인 종료 = 정상 종료)")
        self.tracer.speed_scale = 1.0
        while not self._shutdown:
            ok = self.tracer.step()
            if not ok:
                print("  · 라인 종료 감지 → 미션 정상 종료")
                self.pinky.stop()
                self.results["finished"] = True
                self._shutdown = True
                return
            time.sleep(0.02)

    def _do_approach_extra(self, dur):
        if dur <= 0:
            return
        t0 = time.time()
        while time.time() - t0 < dur and not self._shutdown:
            if not self.tracer.step():
                break
            time.sleep(0.01)

    # ---------- ★ 자동 복귀: 가지 → 메인 도로 T자 → 회전 ----------
    def _previous_turn_direction(self):
        """이전 sequence 단계의 turn_left/turn_right 방향 반환."""
        for i in range(self.seq_idx - 1, -1, -1):
            a = self.sequence[i]["action"]
            if a == "turn_left":
                return "left"
            if a == "turn_right":
                return "right"
            if a in ("count_apples", "unload"):
                # 그 이전 분기까지 거슬러 올라가지 않음 (직전 진입 회전만 본다)
                break
        return None

    def _return_to_main_road(self, target):
        """
        가지에서 U턴 직후 호출.
        라인트레이싱으로 메인 도로 T자까지 진행, 분기 IR 감지 시 정지 + 회전.

        회전 방향:
          1순위: target.get("return_turn") (sequence 명시)
          2순위: 직전 turn 단계의 방향 (자동 추론)
        """
        # 회전 방향 결정
        return_turn = target.get("return_turn", None)
        if not return_turn:
            return_turn = self._previous_turn_direction()
        if not return_turn:
            print("  · 메인 도로 복귀: 회전 방향 결정 불가. 직진만 진행.")
            return

        timeout_s = float(self.cfg.get("mission", {}).get("return_timeout_s", 15.0))
        slow_scale = float(self.cfg["linetrace"].get("slow_scale_after_marker", 0.5))

        print(f"  · 메인 도로 복귀 모드. T자 분기 IR 대기 후 {return_turn} 회전 "
              f"(최대 {timeout_s:.1f}s)")

        self.tracer.reset_branch_counters()
        self.tracer.speed_scale = 1.0  # 가지에선 정상 속도로 빨리

        t0 = time.time()
        slowed = False
        while not self._shutdown and time.time() - t0 < timeout_s:
            ok = self.tracer.step()
            if not ok:
                print("  · 메인 도로 복귀 중 라인 이탈 → 그냥 회전 시도")
                self.pinky.stop()
                break

            # 후반엔 감속 (T자 근처에서 천천히)
            if not slowed and time.time() - t0 > 1.0:
                self.tracer.speed_scale = slow_scale
                slowed = True

            if self.tracer.at_branch_or_crossroad():
                print("  · 메인 도로 T자 분기 IR 감지. 정지.")
                self._quick_brake()
                self._branch_offset_correction()
                break
            time.sleep(0.02)
        else:
            print(f"  · 경고: 복귀 {timeout_s:.1f}s 내 T자 못 찾음. 그대로 회전.")

        self.tracer.speed_scale = 1.0
        # T자에서 회전
        self._turn(deg=90, direction=return_turn)
        self._post_turn_forward()

    # ---------- 분기 행동 ----------
    def _do_action(self, target):
        action = target["action"]
        label = target.get("label", "")
        marker_id_raw = target.get("marker", -1)
        marker_id = int(marker_id_raw) if marker_id_raw is not None else -1

        if action == "forward":
            return
        elif action == "turn_left":
            self._turn(deg=90, direction="left")
            self._post_turn_forward()
        elif action == "turn_right":
            self._turn(deg=90, direction="right")
            self._post_turn_forward()
        elif action == "turn_around":
            self._turn(deg=180, direction="left")
            self._post_turn_forward()
        elif action == "count_apples":
            self.markers.pause()
            try:
                n, img = self.counter.count(label=label or str(marker_id))
            finally:
                self.markers.resume()
            self.results[label or f"id{marker_id}"] = n
            self._apple_counts.append(n)
            print(f"  ★ 과수원 {label} 사과 수 = {n}")
            # U턴
            self._turn(deg=180, direction="left")
            self._post_turn_forward()
            # ★ 메인 도로 복귀 + T자 회전 (자동)
            self._return_to_main_road(target)
        elif action == "unload":
            apples = sum(self._apple_counts)
            sub = int(self.cfg["mission"]["apple_count_subtract"])
            final = apples - sub
            self.results["total_apples"] = apples
            self.results["unload_value"] = final
            print(f"  ★ 하차장: 총 사과 {apples}개, 저장값 {final} (= {apples} - {sub})")
            # U턴
            self._turn(deg=180, direction="left")
            self._post_turn_forward()
            # ★ 메인 도로 복귀 + T자 회전 (자동)
            self._return_to_main_road(target)
            action="finish"
        elif action == "finish":
            print("  ★ 도착점 마커 확인, 미션 종료")
            self.results["finished"] = True
            self._shutdown = True
        else:
            print(f"  ! 알 수 없는 행동: {action}")

    def _turn(self, deg=90, direction="left"):
        sp = int(self.cfg["turning"]["in_place_speed"])
        if deg == 180:
            dur = float(self.cfg["turning"]["turn_180_duration_s"])
        else:
            dur = float(self.cfg["turning"]["turn_90_duration_s"])

        print(f"  ↻ 회전: {direction} {deg}도 ({dur:.2f}s)")
        if direction == "left":
            self.pinky.move(-sp, sp)
        else:
            self.pinky.move(sp, -sp)
        t0 = time.time()
        while time.time() - t0 < dur and not self._shutdown:
            time.sleep(0.02)
        self.pinky.stop()
        time.sleep(0.2)

    def _post_turn_forward(self):
        dur = float(self.cfg["turning"]["post_turn_forward_s"])
        if dur <= 0:
            return
        t0 = time.time()
        while time.time() - t0 < dur and not self._shutdown:
            if not self.tracer.step():
                self.pinky.stop()
                return
            time.sleep(0.02)
        self.pinky.stop()

    def _cleanup(self):
        print("[Mission] 정리 중...")
        try:
            self.pinky.stop()
            time.sleep(0.1)
            self.pinky.disable()
        except Exception:
            pass
        try:
            self.markers.stop()
        except Exception:
            pass
        try:
            self.pinky.close()
        except Exception:
            pass
        try:
            self.cam.close()
        except Exception:
            pass
        if self._fail_reason:
            print(f"[Mission] 실패 사유: {self._fail_reason}")

    def _save_log(self):
        path = self.cfg["log"].get("state_log_path", "logs/mission_log.txt")
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        with open(path, "a", encoding="utf-8") as f:
            f.write("=" * 40 + "\n")
            f.write(time.strftime("%Y-%m-%d %H:%M:%S") + "\n")
            f.write(json.dumps(self.results, ensure_ascii=False, indent=2))
            if self._fail_reason:
                f.write(f"\nFAIL: {self._fail_reason}")
            f.write("\n")
        print(f"[Mission] 로그 저장 완료 → {path}")


def load_config(path="config.yaml"):
    base_dir = os.path.dirname(os.path.abspath(__file__))
    abs_cfg_path = path if os.path.isabs(path) else os.path.join(base_dir, path)
    with open(abs_cfg_path, "r", encoding="utf-8") as f:
        cfg = yaml.safe_load(f)

    def _abs(p):
        if not p:
            return p
        return p if os.path.isabs(p) else os.path.join(base_dir, p)

    if "camera" in cfg and "calib_file" in cfg["camera"]:
        cfg["camera"]["calib_file"] = _abs(cfg["camera"]["calib_file"])
    if "yolo" in cfg:
        if "model_path" in cfg["yolo"]:
            cfg["yolo"]["model_path"] = _abs(cfg["yolo"]["model_path"])
        if "save_dir" in cfg["yolo"]:
            cfg["yolo"]["save_dir"] = _abs(cfg["yolo"]["save_dir"])
    if "log" in cfg and "state_log_path" in cfg["log"]:
        cfg["log"]["state_log_path"] = _abs(cfg["log"]["state_log_path"])

    return cfg


if __name__ == "__main__":
    cfg_path = sys.argv[1] if len(sys.argv) > 1 else "config.yaml"
    cfg = load_config(cfg_path)
    runner = MissionRunner(cfg)
    runner.run()