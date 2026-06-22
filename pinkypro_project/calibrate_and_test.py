"""
calibrate_and_test.py
---------------------
현장 셋업용 유틸 - 두 가지 작업을 한 파일에서.

1) 캘리브레이션 결과(calib.npz) 만들기
   $ python3 calibrate_and_test.py calib
   - calib_img/ 폴더의 체커보드(8x6, 25mm) 이미지로 카메라 행렬 계산
   - 결과 calib.npz 저장 → 마커까지의 실제 거리(m) 측정 가능해짐

2) 마커 탐지 라이브 테스트
   $ python3 calibrate_and_test.py test
   - 카메라 영상에 검출된 마커 ID/거리를 출력
   - config.yaml의 confirm_streak, approach_pixel_ratio 튜닝에 사용
"""

import sys
import os
import time
import glob
import cv2
import numpy as np


def calibrate(calib_dir=None, out=None, board=(8, 6), square_size_m=0.025):
    base = os.path.dirname(os.path.abspath(__file__))
    if calib_dir is None:
        calib_dir = os.path.join(base, "calib_img")
    if out is None:
        out = os.path.join(base, "calib.npz")

    images = sorted(glob.glob(os.path.join(calib_dir, "*.jpg")))
    if not images:
        print(f"이미지 없음: {calib_dir}")
        return
    objp = np.zeros((board[0] * board[1], 3), np.float32)
    objp[:, :2] = np.mgrid[0:board[0], 0:board[1]].T.reshape(-1, 2) * square_size_m
    objpoints, imgpoints = [], []
    gray = None
    for f in images:
        img = cv2.imread(f)
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        found, corners = cv2.findChessboardCorners(gray, board, None)
        if found:
            objpoints.append(objp)
            imgpoints.append(corners)
            print(f"  ✓ {f}")
        else:
            print(f"  ✗ {f}")
    if len(objpoints) < 5 or gray is None:
        print("유효 이미지 < 5장, 다시 촬영 필요")
        return
    ret, K, D, _, _ = cv2.calibrateCamera(objpoints, imgpoints, gray.shape[::-1], None, None)
    np.savez(out, camera_matrix=K, dist_coeffs=D)
    print(f"\nRMS={ret:.3f}")
    print("camera_matrix:\n", K)
    print(f"저장 → {out}")


def test_markers(cfg_path=None, duration_s=20):
    from pinkylib import Camera
    from main import load_config  # ★ calib_file 절대경로 변환 등 동일 로직 재사용
    from marker_detector import MarkerDetector

    if cfg_path is None:
        cfg_path = "config.yaml"
    cfg = load_config(cfg_path)

    cam = Camera(); cam.start()
    md = MarkerDetector(cam, cfg)
    md.start()
    t0 = time.time()
    last_print = 0
    try:
        while time.time() - t0 < duration_s:
            snap = md.get_latest()
            now = time.time()
            if now - last_print > 0.5:
                ids = snap["ids"]
                msg = f"[{now-t0:5.1f}s] ids={ids}"
                for mid in ids:
                    if mid in snap.get("distances", {}):
                        msg += f"  id{mid}: Z={snap['distances'][mid]:.2f}m"
                    elif mid in snap.get("sizes", {}):
                        ratio = snap['sizes'][mid] / max(1, snap.get('frame_w', 1))
                        msg += f"  id{mid}: pix_ratio={ratio:.3f}"
                print(msg)
                last_print = now
            time.sleep(0.05)
    finally:
        md.stop()
        cam.close()


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "test"
    if mode == "calib":
        calibrate()
    else:
        test_markers()
