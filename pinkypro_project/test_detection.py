#!/usr/bin/python3.12

"""
test_detection.py
-----------------
탐지 부분만 떼어서 테스트하는 도구.
모터/라인트레이싱 없이 카메라로 마커·YOLO 인식을 확인.

사용법:
  python3 test_detection.py marker          # 마커 30초간 라이브 (1초마다 박스 이미지 저장)
  python3 test_detection.py marker --once   # 마커 1장만 캡처
  python3 test_detection.py apple           # YOLO 5회 카운트
  python3 test_detection.py apple --once    # YOLO 1회만
  python3 test_detection.py both            # 둘 다 결합 (FPS 측정)

결과 이미지는 logs/ 폴더에 저장됨.
SSH 사용자는 scp로 받아서 맥에서 확인:
  scp -r pinky@192.168.4.1:~/orchard_mission/logs/ ~/Downloads/

Jupyter 사용자는 display_jupyter 모드 사용 가능:
  python3 test_detection.py marker --jupyter
"""

import os
import sys
import time
import cv2
import yaml

from pinkylib import Camera
from marker_detector import MarkerDetector
from apple_counter import AppleCounter


CONFIG_PATH = "config.yaml"
LOG_DIR = "logs"


# ==============================================================
#  공통 유틸
# ==============================================================
def load_config():
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    os.makedirs(LOG_DIR, exist_ok=True)
    return cfg


def draw_markers_on_frame(frame, snap):
    """MarkerDetector 결과를 프레임에 박스로 그리기."""
    vis = frame.copy()
    ids = snap.get("ids", [])
    if not ids:
        cv2.putText(vis, "no markers", (10, 30),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)
        return vis

    for mid in ids:
        if mid not in snap.get("centers", {}):
            continue
        cx, cy = snap["centers"][mid]
        size = snap["sizes"].get(mid, 50)
        half = size / 2
        # 박스
        cv2.rectangle(vis,
                      (int(cx - half), int(cy - half)),
                      (int(cx + half), int(cy + half)),
                      (0, 255, 0), 2)
        # 텍스트 (ID + 거리 또는 픽셀비율)
        label = f"ID:{mid}"
        if mid in snap.get("distances", {}):
            label += f"  Z={snap['distances'][mid]:.2f}m"
        elif snap.get("frame_w"):
            ratio = size / snap["frame_w"]
            label += f"  pix_ratio={ratio:.2f}"
        cv2.putText(vis, label,
                    (int(cx - half), int(cy - half - 8)),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
    return vis


def maybe_display(cam, vis, use_jupyter):
    """Jupyter 환경이면 display_jupyter, 아니면 패스."""
    if use_jupyter and hasattr(cam, "display_jupyter"):
        try:
            cam.display_jupyter(vis)
        except Exception:
            pass


# ==============================================================
#  1. 마커 단독 테스트
# ==============================================================
def test_marker(cfg, duration=30.0, interval=1.0, once=False, use_jupyter=False):
    print("=" * 50)
    print(" 마커 인식 테스트")
    print("=" * 50)
    print("마커를 카메라 앞에 놓고 거리/각도를 바꿔보세요.")
    print(f"결과 이미지가 {LOG_DIR}/marker_test_*.jpg 로 저장됩니다.\n")

    cam = Camera()
    cam.start()
    md = MarkerDetector(cam, cfg)
    md.start()

    # 마커 탐지가 한번 돌 시간을 주기 위해 잠시 대기
    time.sleep(0.5)

    try:
        if once:
            _capture_and_save_marker(cam, md, 0, use_jupyter)
            return

        t0 = time.time()
        last_save = 0
        idx = 0
        while time.time() - t0 < duration:
            now = time.time()
            if now - last_save >= interval:
                _capture_and_save_marker(cam, md, idx, use_jupyter)
                idx += 1
                last_save = now
            time.sleep(0.05)
    except KeyboardInterrupt:
        print("\n중단됨")
    finally:
        md.stop()
        cam.close()
        print(f"\n총 {idx if not once else 1}장 저장됨. {LOG_DIR}/ 확인.")


def _capture_and_save_marker(cam, md, idx, use_jupyter):
    frame = cam.get_frame()
    if frame is None:
        print("  ! 프레임 읽기 실패")
        return
    snap = md.get_latest()
    vis = draw_markers_on_frame(frame, snap)

    fname = os.path.join(LOG_DIR, f"marker_test_{idx:03d}.jpg")
    cv2.imwrite(fname, vis)

    ids = snap.get("ids", [])
    info = f"ids={ids}"
    for mid in ids:
        if mid in snap.get("distances", {}):
            info += f"  id{mid}:Z={snap['distances'][mid]:.2f}m"
        elif snap.get("frame_w"):
            ratio = snap["sizes"].get(mid, 0) / snap["frame_w"]
            info += f"  id{mid}:pix={ratio:.2f}"
    print(f"  [{idx:03d}] {info}  → {fname}")
    maybe_display(cam, vis, use_jupyter)


# ==============================================================
#  2. YOLO 사과 단독 테스트
# ==============================================================
def test_apple(cfg, count=5, interval=2.0, once=False, use_jupyter=False):
    print("=" * 50)
    print(" YOLO 사과 카운트 테스트")
    print("=" * 50)
    print("사과 모형(또는 사과 그림)을 카메라 앞에 놓으세요.")
    print(f"박스가 그려진 이미지가 {LOG_DIR}/apples_*.jpg 로 저장됩니다.\n")

    cam = Camera()
    cam.start()

    # 단발성에 맞게 vote_frames를 줄임
    cfg_fast = dict(cfg)
    cfg_fast["yolo"] = dict(cfg["yolo"])
    cfg_fast["yolo"]["vote_frames"] = 3  # 빠른 테스트용 (기본 5에서 줄임)

    counter = AppleCounter(cam, cfg_fast)
    if counter.model is None:
        print("\n✗ YOLO 모델 로드 실패. config.yaml의 yolo.model_path 확인:")
        print(f"  현재 설정: {cfg['yolo']['model_path']}")
        cam.close()
        return

    try:
        n_total = 1 if once else count
        for i in range(n_total):
            print(f"\n[{i+1}/{n_total}] 카운트 중...")
            t0 = time.time()
            n, path = counter.count(label=f"test_{i:02d}")
            dt = time.time() - t0
            print(f"  → 사과 {n}개  ({dt:.2f}초 소요)")
            if path:
                print(f"    이미지: {path}")
                if use_jupyter:
                    img = cv2.imread(path)
                    maybe_display(cam, img, True)
            if i < n_total - 1:
                print(f"  {interval}초 후 다음 카운트...")
                time.sleep(interval)
    except KeyboardInterrupt:
        print("\n중단됨")
    finally:
        cam.close()


# ==============================================================
#  3. 결합 테스트 (마커 백그라운드 + YOLO 정지 카운트)
# ==============================================================
def test_both(cfg, duration=30.0, yolo_interval=5.0, use_jupyter=False):
    print("=" * 50)
    print(" 결합 테스트: 마커(백그라운드) + YOLO(주기적)")
    print("=" * 50)
    print("미션 실행 시의 부하 상황을 시뮬레이션합니다.")
    print(f"{duration}초간 진행, {yolo_interval}초마다 YOLO 추론.\n")

    cam = Camera()
    cam.start()
    md = MarkerDetector(cam, cfg)
    md.start()

    cfg_fast = dict(cfg)
    cfg_fast["yolo"] = dict(cfg["yolo"])
    cfg_fast["yolo"]["vote_frames"] = 1  # 단발 추론으로 시간 측정
    counter = AppleCounter(cam, cfg_fast)
    yolo_ok = counter.model is not None
    if not yolo_ok:
        print("(YOLO 모델 없음 — 마커만 측정)\n")

    t0 = time.time()
    last_yolo = 0
    last_print = 0
    yolo_idx = 0
    frame_count = 0

    try:
        while time.time() - t0 < duration:
            now = time.time()

            # 마커 백그라운드 캐시 모니터링 (메인은 그냥 빠르게 폴링)
            snap = md.get_latest()
            frame_count += 1

            # 일정 주기마다 마커 상태 출력
            if now - last_print >= 1.0:
                ids = snap.get("ids", [])
                print(f"[{now-t0:5.1f}s] markers={ids}  marker_loop_count={frame_count}")
                last_print = now

            # 일정 주기마다 YOLO 추론
            if yolo_ok and now - last_yolo >= yolo_interval:
                print("  → YOLO 추론 (정지 시뮬레이션)...")
                yt0 = time.time()
                n, path = counter.count(label=f"both_{yolo_idx:02d}")
                yt = time.time() - yt0
                print(f"  ← 사과 {n}개  추론시간={yt*1000:.0f}ms  {path or ''}")
                yolo_idx += 1
                last_yolo = now

            time.sleep(0.05)
    except KeyboardInterrupt:
        print("\n중단됨")
    finally:
        md.stop()
        cam.close()
        print(f"\n총 진행: {time.time()-t0:.1f}s,  YOLO {yolo_idx}회")


# ==============================================================
#  엔트리
# ==============================================================
def main():
    args = sys.argv[1:]
    if not args or args[0] in ("-h", "--help"):
        print(__doc__)
        return

    cmd = args[0]
    use_jupyter = "--jupyter" in args
    once = "--once" in args

    cfg = load_config()

    if cmd == "marker":
        test_marker(cfg, once=once, use_jupyter=use_jupyter)
    elif cmd == "apple":
        test_apple(cfg, once=once, use_jupyter=use_jupyter)
    elif cmd == "both":
        test_both(cfg, use_jupyter=use_jupyter)
    else:
        print(f"알 수 없는 명령: {cmd}")
        print(__doc__)


if __name__ == "__main__":
    main()