"""
collect_dataset.py
------------------
PinkyPro 카메라로 학습 이미지 모으기.
스페이스/엔터 → 1장 저장, q → 종료.

실행: python3 collect_dataset.py [출력폴더]
기본 경로: dataset_raw/
"""
import sys
import os
import time
import cv2

from pinkylib import Camera


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "dataset_raw"
    os.makedirs(out, exist_ok=True)
    cam = Camera()
    cam.start()
    print(f"저장 폴더: {out}")
    print("엔터 = 1장 저장, q + 엔터 = 종료")
    n = len([f for f in os.listdir(out) if f.endswith(".jpg")])
    try:
        while True:
            cmd = input(f"[{n}장 저장됨] > ").strip().lower()
            if cmd == "q":
                break
            frame = cam.get_frame()
            if frame is None:
                print("프레임 읽기 실패")
                continue
            ts = time.strftime("%Y%m%d_%H%M%S")
            path = os.path.join(out, f"apple_{ts}_{n:04d}.jpg")
            cv2.imwrite(path, frame)
            n += 1
            print(f"  저장 → {path}")
    finally:
        cam.close()
        print(f"종료. 총 {n}장.")


if __name__ == "__main__":
    main()
