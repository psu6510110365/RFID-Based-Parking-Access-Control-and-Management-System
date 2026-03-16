# lpr_pc.py
import cv2, re, time, os, requests
import numpy as np
from collections import Counter
from ultralytics import YOLO
import easyocr

RTSP_URL = "rtsp://root:Axis_2025@192.168.1.101//axis-media/media.amp"
DET_MODEL = "det_best.pt"
FLASK_API = "http://192.168.1.100:5000/api/lpr/entry"

IMG_SIZE = 640
FRAME_SKIP = 3
OCR_INTERVAL = 0.8
DEVICE = "cuda"

SNAPSHOT_DIR = "snapshots"
os.makedirs(SNAPSHOT_DIR, exist_ok=True)

reader = easyocr.Reader(['th','en'], gpu=(DEVICE=="cuda"))
det_model = YOLO(DET_MODEL)

cap = cv2.VideoCapture(RTSP_URL, cv2.CAP_FFMPEG)

last_boxes = []
plate_buffer = []
last_ocr_time = 0
last_sent_plate = ""
last_sent_time = 0
DUPLICATE_TIMEOUT = 10

# 🔥 เพิ่มตัวแปรกันอ่านซ้ำขณะรถยังอยู่
last_detected_plate = ""
plate_present = False


# ================== CROP ROI ==================
def crop_roi(frame):
    h, w, _ = frame.shape
    return frame[int(h*0.55):h, int(w*0.25):int(w*0.75)]


# ================== PREPROCESS ==================
def preprocess(img):
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

    # ขยายภาพ
    gray = cv2.resize(gray, None, fx=2.0, fy=2.0, interpolation=cv2.INTER_CUBIC)

    # ลด noise
    gray = cv2.GaussianBlur(gray, (3,3), 0)

    # เพิ่ม contrast
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8,8))
    gray = clahe.apply(gray)

    cv2.imshow("PREPROC", gray)
    return gray


def fix_plate(p):
    p = p.replace("O", "0")
    if p.startswith("0"):
        p = "9" + p[1:]
    return p


frame_id = 0
print("[INFO] LPR System Started")

while True:
    cap.grab()
    ok, frame = cap.read()
    if not ok:
        continue

    frame = crop_roi(frame)
    frame_id += 1

    if frame_id % FRAME_SKIP == 0:
        res = det_model.predict(
            frame,
            imgsz=IMG_SIZE,
            conf=0.25,
            iou=0.5,
            device=DEVICE,
            verbose=False
        )[0]

        last_boxes = res.boxes.xyxy.cpu().numpy() if res.boxes else []

    for box in last_boxes:
        x1,y1,x2,y2 = map(int, box)
        roi = frame[y1:y2, x1:x2]
        if roi.size == 0:
            continue

        cv2.imshow("CROPPED", roi)

        now = time.time()
        if now - last_ocr_time < OCR_INTERVAL:
            continue
        last_ocr_time = now

        proc = preprocess(roi)

        # ================== OCR ==================
        results = reader.readtext(
            proc,
            detail=1,
            allowlist="กขฃคฅฆงจฉชซฌญฎฏฐฑฒณดตถทธนบปผฝพฟภมยรลวศษสหฬอ0123456789",
            paragraph=False
        )

        raw = ""
        for _, text, conf in results:
            if conf > 0.30:
                raw += text

        raw = raw.replace(" ", "").replace("O","0")
        raw = re.sub(r"กรุงเทพมหานคร","",raw)

        candidates = re.findall(r"[ก-ฮ]{1,2}[0-9]{3,4}", raw)
        if not candidates:
            continue

        plate = fix_plate(max(candidates, key=len))

        plate_buffer.append(plate)
        if len(plate_buffer) > 8:
            plate_buffer.pop(0)

        final_plate = Counter(plate_buffer).most_common(1)[0][0]

        # ================== กันอ่านซ้ำขณะรถยังอยู่ ==================
        if final_plate == last_detected_plate and plate_present:
            continue

        # ================== กันบันทึกซ้ำตามเวลา ==================
        if final_plate == last_sent_plate and now - last_sent_time < DUPLICATE_TIMEOUT:
            continue

        ts = time.strftime("%Y%m%d_%H%M%S")
        img_path = f"{SNAPSHOT_DIR}/{final_plate}_{ts}.jpg"
        cv2.imwrite(img_path, roi)

        print("Plate:", final_plate)

        try:
            requests.post(FLASK_API, json={
                "plate_no": final_plate,
                "image_path": img_path
            }, timeout=3)
        except Exception as e:
            print("API error:", e)

        # 🔥 อัปเดตสถานะ
        last_sent_plate = final_plate
        last_sent_time = now
        last_detected_plate = final_plate
        plate_present = True

        cv2.rectangle(frame,(x1,y1),(x2,y2),(0,255,0),2)
        cv2.putText(frame, final_plate,(x1,y1-10),
                    cv2.FONT_HERSHEY_SIMPLEX,0.9,(0,255,0),2)

    # ================== รีเซ็ตเมื่อรถออกจากเฟรม ==================
    if len(last_boxes) == 0:
        plate_present = False
        plate_buffer.clear()

    cv2.imshow("LPR", frame)
    if cv2.waitKey(1)==27:
        break

cap.release()
cv2.destroyAllWindows()
