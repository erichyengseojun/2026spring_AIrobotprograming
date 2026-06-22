"""
marker_detector.py
------------------
아루코 마커 탐지 - 라즈베리파이4 최적화 버전

핵심 기능:
1) 별도 스레드에서 동작 (메인 제어 루프 안 막힘)
2) 그레이스케일 + 다운스케일로 detectMarkers 가속
3) confirm_streak로 일시 오탐 제거
4) pose estimation (캘리브 있을 시) 또는 픽셀 비율로 거리 판정
5) pause/resume (카운트 중 카메라 동시 접근 방지)
6) ★ 디버그 이미지 저장: 매 N번째 처리 프레임마다 마커 박스 + ID + 거리 정보를
   이미지로 저장. 마커 미감지 프레임도 "No markers"로 저장.
"""

import cv2
import numpy as np
import threading
import time
import os


def _get_aruco_dict(name: str):
    dict_id = getattr(cv2.aruco, name)
    if hasattr(cv2.aruco, "getPredefinedDictionary"):
        return cv2.aruco.getPredefinedDictionary(dict_id)
    return cv2.aruco.Dictionary_get(dict_id)


def _make_detector(aruco_dict):
    if hasattr(cv2.aruco, "ArucoDetector"):
        params = cv2.aruco.DetectorParameters()
        params.adaptiveThreshWinSizeMin = 5
        params.adaptiveThreshWinSizeMax = 15
        params.adaptiveThreshWinSizeStep = 5
        params.minMarkerPerimeterRate = 0.03
        return ("new", cv2.aruco.ArucoDetector(aruco_dict, params))
    else:
        params = cv2.aruco.DetectorParameters_create()
        params.adaptiveThreshWinSizeMin = 5
        params.adaptiveThreshWinSizeMax = 15
        params.adaptiveThreshWinSizeStep = 5
        return ("old", (aruco_dict, params))


class MarkerDetector:
    def __init__(self, camera, cfg):
        self.cam = camera
        self.cfg_marker = cfg["marker"]
        self.cfg_camera = cfg["camera"]

        self.dictionary = _get_aruco_dict(self.cfg_marker["dictionary"])
        self.kind, self.detector_obj = _make_detector(self.dictionary)

        self.scale = float(self.cfg_camera["marker_detect_scale"])
        self.detect_every = max(1, int(self.cfg_marker["detect_every_n_frames"]))
        self.confirm_streak = max(1, int(self.cfg_marker["confirm_streak"]))
        self.roi_top = float(self.cfg_marker["roi_top_ratio"])
        self.roi_bot = float(self.cfg_marker["roi_bottom_ratio"])
        self.approach_dist = float(self.cfg_marker["approach_distance_m"])
        self.approach_pix_ratio = float(self.cfg_marker["approach_pixel_ratio"])
        self.recent_ttl_s = float(self.cfg_marker.get("recent_ttl_s", 0.5))

        # ★ 디버그 이미지 저장 설정
        self.debug_save = bool(self.cfg_marker.get("debug_save_enabled", False))
        self.debug_save_every = max(1, int(self.cfg_marker.get("debug_save_every_n_frames", 5)))
        self.debug_save_dir = self.cfg_marker.get("debug_save_dir", "logs/markers")
        self.debug_max_files = int(self.cfg_marker.get("debug_max_files", 500))
        if self.debug_save:
            os.makedirs(self.debug_save_dir, exist_ok=True)
            # 미션 시작 시 이전 이미지 정리 (선택)
            if self.cfg_marker.get("debug_clear_on_start", True):
                self._clear_debug_dir()
            print(f"[MarkerDetector] 디버그 이미지 저장 ON → {self.debug_save_dir}")
        self._debug_count = 0
        self._debug_total_saved = 0

        # 캘리브
        self.K = None
        self.D = None
        calib = self.cfg_camera.get("calib_file", "")
        if calib and os.path.exists(calib):
            data = np.load(calib)
            self.K = data["camera_matrix"]
            self.D = data["dist_coeffs"]
            print(f"[MarkerDetector] 캘리브레이션 로드: {calib}")
        else:
            print(f"[MarkerDetector] 캘리브레이션 없음 → 픽셀 비율 모드")

        self.marker_size = float(self.cfg_marker["size_m"])

        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._paused = threading.Event()
        self._thread = None
        self._latest = {
            "ids": [], "centers": {}, "sizes": {},
            "distances": {}, "frame_w": None, "frame_h": None, "ts": 0.0,
        }
        self._recent = {}
        self._streak = {}
        self._confirmed = set()
        self._frame_idx = 0

    def _clear_debug_dir(self):
        try:
            for f in os.listdir(self.debug_save_dir):
                if f.startswith("marker_") and f.endswith(".jpg"):
                    os.remove(os.path.join(self.debug_save_dir, f))
        except Exception as e:
            print(f"[MarkerDetector] 디버그 폴더 정리 실패: {e}")

    # ---------- 외부 API ----------
    def start(self):
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._paused.clear()
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=1.0)
        if self.debug_save:
            print(f"[MarkerDetector] 디버그 이미지 총 {self._debug_total_saved}장 저장됨 "
                  f"→ {self.debug_save_dir}")

    def pause(self):
        self._paused.set()

    def resume(self):
        with self._lock:
            self._streak.clear()
            self._confirmed.clear()
        self._paused.clear()

    def get_latest(self):
        with self._lock:
            return dict(self._latest)

    def consume_confirmed(self):
        with self._lock:
            ids = list(self._confirmed)
            self._confirmed.clear()
            return ids

    def is_close_enough(self, marker_id):
        now = time.time()
        with self._lock:
            rec = self._recent.get(marker_id)
            if rec is None:
                return False
            if now - rec["ts"] > self.recent_ttl_s:
                return False
            if rec.get("distance") is not None:
                return rec["distance"] <= self.approach_dist
            if rec.get("size") is not None and rec.get("frame_w"):
                return (rec["size"] / rec["frame_w"]) >= self.approach_pix_ratio
        return False

    # ---------- 내부 루프 ----------
    def _loop(self):
        target_dt = 1.0 / max(1, int(self.cfg_camera.get("fps_target", 15)))
        while not self._stop.is_set():
            t0 = time.time()
            if self._paused.is_set():
                time.sleep(0.05)
                continue
            try:
                frame = self.cam.get_frame()
            except Exception as e:
                print(f"[MarkerDetector] get_frame 오류: {e}")
                time.sleep(0.05)
                continue
            if frame is None:
                time.sleep(0.01)
                continue

            self._frame_idx += 1
            if self._frame_idx % self.detect_every != 0:
                self._sleep_until(t0, target_dt)
                continue

            self._process(frame)
            self._sleep_until(t0, target_dt)

    def _sleep_until(self, t0, target_dt):
        elapsed = time.time() - t0
        if elapsed < target_dt:
            time.sleep(target_dt - elapsed)

    def _process(self, frame):
        h, w = frame.shape[:2]
        y1 = int(h * self.roi_top)
        y2 = int(h * self.roi_bot)
        roi = frame[y1:y2, :]

        gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
        if self.scale != 1.0:
            small = cv2.resize(gray, None, fx=self.scale, fy=self.scale,
                               interpolation=cv2.INTER_AREA)
        else:
            small = gray

        if self.kind == "new":
            corners, ids, _ = self.detector_obj.detectMarkers(small)
        else:
            aruco_dict, params = self.detector_obj
            corners, ids, _ = cv2.aruco.detectMarkers(small, aruco_dict, parameters=params)

        detected_ids = []
        centers = {}
        sizes = {}
        distances = {}
        corners_full_for_pose = []
        corners_dict = {}  # ★ 디버그 이미지용 (원본 좌표계)

        if ids is not None and len(ids) > 0:
            inv_scale = 1.0 / self.scale
            for i, mid in enumerate(ids.flatten().tolist()):
                c = corners[i][0]
                c_full = c * inv_scale
                c_full = c_full.copy()
                c_full[:, 1] += y1

                cx = float(c_full[:, 0].mean())
                cy = float(c_full[:, 1].mean())
                side = float(np.linalg.norm(c_full[0] - c_full[1]))
                detected_ids.append(int(mid))
                centers[int(mid)] = (cx, cy)
                sizes[int(mid)] = side
                corners_dict[int(mid)] = c_full

                pose_corner = c_full.reshape(1, 4, 2).astype(np.float32)
                corners_full_for_pose.append(pose_corner)

            if self.K is not None and self.D is not None and corners_full_for_pose:
                try:
                    rvecs, tvecs, _ = cv2.aruco.estimatePoseSingleMarkers(
                        corners_full_for_pose, self.marker_size, self.K, self.D
                    )
                    if tvecs is not None:
                        for i, mid in enumerate(ids.flatten().tolist()):
                            distances[int(mid)] = float(tvecs[i][0][2])
                except Exception:
                    pass

        # streak + recent 갱신
        now = time.time()
        with self._lock:
            current_set = set(detected_ids)
            for mid in current_set:
                self._streak[mid] = self._streak.get(mid, 0) + 1
                if self._streak[mid] >= self.confirm_streak:
                    self._confirmed.add(mid)
                self._recent[mid] = {
                    "size": sizes.get(mid),
                    "distance": distances.get(mid),
                    "frame_w": w,
                    "ts": now,
                }
            for mid in list(self._streak.keys()):
                if mid not in current_set:
                    self._streak[mid] = 0
            stale = [mid for mid, rec in self._recent.items()
                     if now - rec["ts"] > max(2.0, self.recent_ttl_s * 4)]
            for mid in stale:
                del self._recent[mid]

            self._latest = {
                "ids": detected_ids, "centers": centers, "sizes": sizes,
                "distances": distances, "frame_w": w, "frame_h": h, "ts": now,
            }

        # ★ 디버그 이미지 저장 (락 밖에서 - I/O 길어도 락 점유 안 함)
        if self.debug_save:
            self._debug_count += 1
            if self._debug_count >= self.debug_save_every:
                self._debug_count = 0
                self._save_debug_image(frame, detected_ids, corners_dict,
                                        sizes, distances, w, y1)

    def _save_debug_image(self, frame, ids, corners_dict, sizes, distances, frame_w, y1_offset):
        try:
            vis = frame.copy()

            # ROI 영역 표시 (옅은 색)
            if self.roi_top > 0 or self.roi_bot < 1.0:
                h_full = vis.shape[0]
                ry1 = int(h_full * self.roi_top)
                ry2 = int(h_full * self.roi_bot)
                cv2.rectangle(vis, (0, ry1), (vis.shape[1] - 1, ry2),
                              (128, 128, 128), 1)

            # 각 마커별 박스 + 정보
            for mid in ids:
                if mid not in corners_dict:
                    continue
                pts = corners_dict[mid].astype(int)
                # 사각형 (4개 선)
                for i in range(4):
                    pt1 = tuple(pts[i])
                    pt2 = tuple(pts[(i + 1) % 4])
                    cv2.line(vis, pt1, pt2, (0, 255, 0), 2)

                cx, cy = pts.mean(axis=0).astype(int)
                # ID 라벨
                cv2.putText(vis, f"ID:{mid}", (cx - 30, cy - 8),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)

                # 픽셀 비율 / 거리 정보
                side = sizes.get(mid, 0)
                ratio = side / frame_w if frame_w else 0
                info_lines = [f"side={side:.0f}px", f"ratio={ratio:.3f}"]
                if mid in distances:
                    info_lines.append(f"Z={distances[mid]:.2f}m")
                # 접근 조건 통과 여부 표시
                close_ok = False
                if mid in distances:
                    close_ok = distances[mid] <= self.approach_dist
                else:
                    close_ok = ratio >= self.approach_pix_ratio
                info_lines.append("CLOSE OK" if close_ok else "far")

                y_off = cy + 15
                for line in info_lines:
                    color = (0, 255, 0) if "OK" in line else (200, 200, 200)
                    cv2.putText(vis, line, (cx - 40, y_off),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.45, color, 1)
                    y_off += 16

            # 상단 헤더
            ts_text = time.strftime("%H:%M:%S")
            header = f"{ts_text}  frame#{self._frame_idx}  detected={ids}"
            cv2.putText(vis, header, (10, 22),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 255, 255), 2)

            if not ids:
                cv2.putText(vis, "No markers detected", (10, 50),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)

            # 임계값/접근 조건도 표시 (참고용)
            cfg_text = f"approach: dist<={self.approach_dist:.2f}m or ratio>={self.approach_pix_ratio:.2f}"
            cv2.putText(vis, cfg_text, (10, vis.shape[0] - 10),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.45, (200, 200, 200), 1)

            # 파일명: 타임스탬프 + 프레임번호
            ms = int((time.time() % 1) * 1000)
            ids_str = "-".join(str(i) for i in ids) if ids else "none"
            fname = (time.strftime("marker_%Y%m%d_%H%M%S")
                     + f"_{ms:03d}_f{self._frame_idx}_{ids_str}.jpg")
            path = os.path.join(self.debug_save_dir, fname)
            cv2.imwrite(path, vis)
            self._debug_total_saved += 1

            # 파일 개수 제한
            if self.debug_max_files > 0 and self._debug_total_saved % 50 == 0:
                self._prune_old_files()
        except Exception as e:
            print(f"[MarkerDetector] 디버그 이미지 저장 실패: {e}")

    def _prune_old_files(self):
        """저장 폴더의 파일 개수가 debug_max_files를 넘으면 오래된 것부터 삭제."""
        try:
            files = sorted(
                [f for f in os.listdir(self.debug_save_dir)
                 if f.startswith("marker_") and f.endswith(".jpg")]
            )
            if len(files) <= self.debug_max_files:
                return
            to_delete = files[:len(files) - self.debug_max_files]
            for f in to_delete:
                os.remove(os.path.join(self.debug_save_dir, f))
        except Exception:
            pass