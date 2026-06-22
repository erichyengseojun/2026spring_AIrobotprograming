"""
apple_counter.py
----------------
YOLO 기반 사과 모형 카운팅 (정지 상태에서만 호출되는 무거운 작업).

저장되는 디버그 이미지 (logs/apples/):
  1) 매 vote 프레임마다: apples_{label}_{ts}_vote{N}_n{cnt}.jpg
     - 박스/conf/카운트 오버레이
     - 감지 0개여도 "No apples detected" 표시로 저장
  2) 카운트 최종 결과: apples_{label}_{ts}_FINAL_n{final}.jpg
"""

import os
import time
import cv2
import numpy as np
from statistics import median


class AppleCounter:
    def __init__(self, camera, cfg):
        self.cam = camera
        self.cfg = cfg["yolo"]
        self.draw = bool(self.cfg.get("draw_boxes", True))
        self.save_all_votes = bool(self.cfg.get("save_all_vote_frames", True))
        self.save_dir = self.cfg.get("save_dir", "logs/apples")
        os.makedirs(self.save_dir, exist_ok=True)
        # 미션 시작 시 이전 디버그 이미지 정리 (옵션)
        if self.cfg.get("debug_clear_on_start", False):
            self._clear_dir()
        self.model = None
        self.backend = self.cfg.get("backend", "onnx").lower()
        self._load_model()

    def _clear_dir(self):
        try:
            for f in os.listdir(self.save_dir):
                if f.startswith("apples_") and f.endswith(".jpg"):
                    os.remove(os.path.join(self.save_dir, f))
        except Exception:
            pass

    # ---------- 모델 로딩 ----------
    def _load_model(self):
        path = self.cfg["model_path"]
        if not os.path.exists(path):
            print(f"[AppleCounter] 경고: 모델 파일 없음 → {path}")
            print("[AppleCounter] 카운트 호출 시 0을 반환합니다.")
            self.model = None
            return

        if self.backend == "onnx":
            try:
                import onnxruntime as ort
                providers = ["CPUExecutionProvider"]
                so = ort.SessionOptions()
                so.intra_op_num_threads = 4
                self.model = ort.InferenceSession(path, sess_options=so, providers=providers)
                self.input_name = self.model.get_inputs()[0].name
                self.imgsz = int(self.cfg["imgsz"])
                print(f"[AppleCounter] ONNX 모델 로드 완료: {path}")
            except Exception as e:
                print(f"[AppleCounter] ONNX 로드 실패: {e}")
                self.model = None
        elif self.backend == "ultralytics":
            try:
                from ultralytics import YOLO
                self.model = YOLO(path)
                self.imgsz = int(self.cfg["imgsz"])
                print(f"[AppleCounter] Ultralytics 모델 로드 완료: {path}")
            except Exception as e:
                print(f"[AppleCounter] Ultralytics 로드 실패: {e}")
                self.model = None
        else:
            print(f"[AppleCounter] 알 수 없는 backend: {self.backend}")

    # ---------- 외부 API ----------
    def count(self, label="?"):
        """
        N프레임 추론 후 중앙값 반환.
        ★ 매 vote 프레임마다 디버그 이미지 저장 (감지 0개여도 저장).
        반환: (개수: int, 최종_디버그_이미지_경로: str|None)
        """
        if self.model is None:
            print(f"[AppleCounter] 모델 미로드 → 카운트 0 반환 (label={label})")
            # 모델 없어도 카메라 프레임은 저장해서 진단 도움
            try:
                frame = self.cam.get_frame()
                if frame is not None and self.draw:
                    vis = self._draw(frame, [], 0, f"{label} NO-MODEL")
                    ts = time.strftime("%Y%m%d_%H%M%S")
                    path = os.path.join(self.save_dir,
                                         f"apples_{label}_{ts}_NOMODEL.jpg")
                    cv2.imwrite(path, vis)
                    print(f"[AppleCounter] 원본 프레임만 저장: {path}")
            except Exception:
                pass
            return 0, None

        n_frames = int(self.cfg.get("vote_frames", 5))
        interval = float(self.cfg.get("vote_interval_s", 0.2))
        ts_base = time.strftime("%Y%m%d_%H%M%S")

        counts = []
        last_drawn = None
        last_boxes = []

        for i in range(n_frames):
            frame = self.cam.get_frame()
            if frame is None:
                print(f"[AppleCounter] {label} 프레임{i+1}/{n_frames}: 프레임 읽기 실패")
                time.sleep(interval)
                continue
            cnt, boxes = self._infer(frame)
            counts.append(cnt)
            last_drawn = frame
            last_boxes = boxes
            print(f"[AppleCounter] {label} vote {i+1}/{n_frames}: 사과 {cnt}개")

            # ★ 매 vote 프레임 저장
            if self.draw and self.save_all_votes:
                try:
                    vis = self._draw(frame, boxes, cnt, f"{label} vote{i+1}/{n_frames}")
                    path = os.path.join(
                        self.save_dir,
                        f"apples_{label}_{ts_base}_vote{i+1:02d}_n{cnt}.jpg",
                    )
                    cv2.imwrite(path, vis)
                except Exception as e:
                    print(f"[AppleCounter] vote 이미지 저장 실패: {e}")

            time.sleep(interval)

        if not counts:
            return 0, None

        final = int(round(median(counts)))

        # ★ 최종 결과 이미지 저장
        out_path = None
        if self.draw and last_drawn is not None:
            try:
                vis = self._draw(last_drawn, last_boxes, final, f"{label} FINAL")
                out_path = os.path.join(
                    self.save_dir,
                    f"apples_{label}_{ts_base}_FINAL_n{final}.jpg",
                )
                cv2.imwrite(out_path, vis)
                print(f"[AppleCounter] 최종 디버그 이미지: {out_path}")
            except Exception as e:
                print(f"[AppleCounter] 최종 이미지 저장 실패: {e}")

        return final, out_path

    # ---------- 추론 ----------
    def _infer(self, frame_bgr):
        if self.backend == "onnx":
            return self._infer_onnx(frame_bgr)
        else:
            return self._infer_ultralytics(frame_bgr)

    def _infer_onnx(self, frame_bgr):
        imgsz = self.imgsz
        h0, w0 = frame_bgr.shape[:2]
        scale = min(imgsz / w0, imgsz / h0)
        new_w, new_h = int(w0 * scale), int(h0 * scale)
        resized = cv2.resize(frame_bgr, (new_w, new_h))
        canvas = np.full((imgsz, imgsz, 3), 114, dtype=np.uint8)
        top = (imgsz - new_h) // 2
        left = (imgsz - new_w) // 2
        canvas[top:top + new_h, left:left + new_w] = resized
        img = cv2.cvtColor(canvas, cv2.COLOR_BGR2RGB).astype(np.float32) / 255.0
        img = img.transpose(2, 0, 1)[None]

        outputs = self.model.run(None, {self.input_name: img})
        pred = outputs[0]
        if pred.ndim == 3 and pred.shape[1] < pred.shape[2]:
            pred = pred[0].T
        else:
            pred = pred[0]

        conf_th = float(self.cfg["conf_threshold"])
        iou_th = float(self.cfg["iou_threshold"])
        target_cls = int(self.cfg["class_id"])

        boxes_xywh = pred[:, :4]
        cls_scores = pred[:, 4:]
        cls_ids = np.argmax(cls_scores, axis=1)
        confs = cls_scores[np.arange(len(cls_scores)), cls_ids]

        mask = (confs >= conf_th) & (cls_ids == target_cls)
        boxes_xywh = boxes_xywh[mask]
        confs = confs[mask]
        if len(boxes_xywh) == 0:
            return 0, []

        x, y, w, h = boxes_xywh[:, 0], boxes_xywh[:, 1], boxes_xywh[:, 2], boxes_xywh[:, 3]
        x1 = x - w / 2; y1 = y - h / 2; x2 = x + w / 2; y2 = y + h / 2
        boxes_xyxy = np.stack([x1, y1, x2, y2], axis=1)

        idx = cv2.dnn.NMSBoxes(
            bboxes=[[float(b[0]), float(b[1]), float(b[2] - b[0]), float(b[3] - b[1])]
                    for b in boxes_xyxy],
            scores=confs.tolist(),
            score_threshold=conf_th,
            nms_threshold=iou_th,
        )
        if len(idx) == 0:
            return 0, []
        idx = np.array(idx).flatten()
        boxes_xyxy = boxes_xyxy[idx]
        confs = confs[idx]

        boxes_xyxy[:, [0, 2]] -= left
        boxes_xyxy[:, [1, 3]] -= top
        boxes_xyxy /= scale
        boxes_xyxy[:, [0, 2]] = boxes_xyxy[:, [0, 2]].clip(0, w0 - 1)
        boxes_xyxy[:, [1, 3]] = boxes_xyxy[:, [1, 3]].clip(0, h0 - 1)

        out = []
        for b, c in zip(boxes_xyxy, confs):
            out.append((float(b[0]), float(b[1]), float(b[2]), float(b[3]), float(c)))
        return len(out), out

    def _infer_ultralytics(self, frame_bgr):
        target_cls = int(self.cfg["class_id"])
        results = self.model.predict(
            frame_bgr,
            imgsz=self.imgsz,
            conf=float(self.cfg["conf_threshold"]),
            iou=float(self.cfg["iou_threshold"]),
            verbose=False,
        )
        out = []
        for r in results:
            if r.boxes is None:
                continue
            for b in r.boxes:
                cls = int(b.cls[0].item())
                if cls != target_cls:
                    continue
                conf = float(b.conf[0].item())
                x1, y1, x2, y2 = b.xyxy[0].tolist()
                out.append((x1, y1, x2, y2, conf))
        return len(out), out

    # ---------- 시각화 ----------
    def _draw(self, frame, boxes, count, label):
        vis = frame.copy()
        h, w = vis.shape[:2]

        # 박스 + 신뢰도
        for (x1, y1, x2, y2, c) in boxes:
            cv2.rectangle(vis, (int(x1), int(y1)), (int(x2), int(y2)), (0, 255, 0), 2)
            cv2.putText(vis, f"apple {c:.2f}", (int(x1), int(y1) - 6),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 1)

        # 상단 라벨 + 카운트
        cv2.rectangle(vis, (5, 5), (w - 5, 45), (0, 0, 0), -1)
        cv2.putText(vis, f"[{label}] count = {count}",
                    (15, 33), cv2.FONT_HERSHEY_SIMPLEX, 0.85, (0, 255, 255), 2)

        # 감지 0개 경고
        if not boxes:
            cv2.putText(vis, "No apples detected", (15, 75),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)

        # 하단에 conf 임계값 등 참고 정보
        conf_th = float(self.cfg.get("conf_threshold", 0.4))
        cv2.putText(vis, f"conf_threshold={conf_th:.2f}  imgsz={self.imgsz}",
                    (10, h - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (200, 200, 200), 1)

        return vis