"""
yolo_robot.py - Program dari dosen (YOLOv8), dirapikan.
Kalau kamera melihat benda dengan keyakinan > 70% -> robot STOP ('0'),
kalau tidak ada benda -> robot MAJU ('1').

Pakai:  python yolo_robot.py --port COM9
Tekan q untuk keluar (robot otomatis STOP).
"""
import argparse
import math

import cv2
import serial
from ultralytics import YOLO

p = argparse.ArgumentParser()
p.add_argument("--port", default="COM9")
p.add_argument("--baud", type=int, default=115200)
p.add_argument("--kamera", type=int, default=0)
a = p.parse_args()

try:
    ser = serial.Serial(a.port, a.baud, timeout=1)
    print(f"Terhubung ke {a.port} pada {a.baud} baudrate.")
except Exception as e:
    raise SystemExit(f"Gagal membuka port {a.port}: {e}\n"
                     "Tutup Serial Monitor Arduino dan cek nomor COM.")

cap = cv2.VideoCapture(a.kamera)
cap.set(3, 640)
cap.set(4, 480)
model = YOLO("yolov8n.pt")          # diunduh otomatis saat pertama kali
classNames = model.names
perintah_terakhir = None

try:
    while True:
        success, img = cap.read()
        if not success:
            print("Kamera tidak terbaca."); break

        ada_benda = False
        for r in model(img, stream=True, verbose=False):
            for box in r.boxes:
                x1, y1, x2, y2 = map(int, box.xyxy[0])
                confidence = math.ceil((box.conf[0] * 100)) / 100
                cls = int(box.cls[0])
                cv2.rectangle(img, (x1, y1), (x2, y2), (255, 0, 255), 3)
                cv2.putText(img, f"{classNames[cls]} {confidence}", (x1, y1 - 10),
                            cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 0, 0), 2)
                if confidence > 0.70:
                    ada_benda = True

        perintah = b"0" if ada_benda else b"1"
        ser.write(perintah)
        if perintah != perintah_terakhir:
            print("Kirim:", "STOP (ada benda)" if ada_benda else "MAJU")
            perintah_terakhir = perintah

        cv2.putText(img, "STOP" if ada_benda else "MAJU", (10, 40),
                    cv2.FONT_HERSHEY_SIMPLEX, 1.2, (0, 0, 255) if ada_benda else (0, 200, 0), 3)
        cv2.imshow("Webcam", img)
        if cv2.waitKey(1) == ord("q"):
            break
finally:
    ser.write(b"0")
    ser.close()
    cap.release()
    cv2.destroyAllWindows()
    print("Robot STOP, program selesai.")
