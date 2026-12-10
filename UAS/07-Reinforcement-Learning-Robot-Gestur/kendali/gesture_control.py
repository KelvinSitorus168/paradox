"""
gesture_control.py - Kendali robot dengan gestur tangan lewat kamera (kabel USB / serial).

Memakai protokol yang sama dengan program dari dosen:
    '1' = MAJU   '2' = BELOK KIRI   '3' = BELOK KANAN   '4' = MUNDUR   '0' = STOP

Gestur:
    1 jari = MAJU      ('1')
    2 jari = STOP      ('0')
    3 jari = MUNDUR    ('4')
    4 jari = KIRI      ('2')
    5 jari = KANAN     ('3')

Cara pakai:
    1. Colok ESP32 robot ke laptop pakai USB, cek nomor COM-nya (contoh: COM9).
    2. python gesture_control.py --port COM9
       python gesture_control.py --port COM9 --kamera 1     (webcam lain)
       python gesture_control.py --tanpa-robot              (tes kamera saja)
    3. Tekan q untuk keluar (robot otomatis STOP).

Laptop tetap bisa internetan. Model tangan MediaPipe (~8 MB) diunduh otomatis saat pertama kali dijalankan.
"""
import argparse
import math
import os
import time
import urllib.request

import cv2
import mediapipe as mp
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision

MODEL_URL = ("https://storage.googleapis.com/mediapipe-models/hand_landmarker/"
             "hand_landmarker/float16/latest/hand_landmarker.task")
MODEL_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "hand_landmarker.task")


# Ruas jari pada model MediaPipe: (ujung, sendi tengah)
JARI = [(8, 6), (12, 10), (16, 14), (20, 18)]   # telunjuk, tengah, manis, kelingking
KONEKSI = [(0, 1), (1, 2), (2, 3), (3, 4), (0, 5), (5, 6), (6, 7), (7, 8),
           (5, 9), (9, 10), (10, 11), (11, 12), (9, 13), (13, 14), (14, 15),
           (15, 16), (13, 17), (17, 18), (18, 19), (19, 20), (0, 17)]


def jarak(a, b):
    return math.hypot(a.x - b.x, a.y - b.y)


def hitung_jari(lm):
    """Menghitung jari yang berdiri dari 21 titik tangan MediaPipe."""
    n = 0
    for ujung, sendi in JARI:
        # jari berdiri bila ujungnya lebih jauh dari pergelangan daripada sendinya
        if jarak(lm[ujung], lm[0]) > jarak(lm[sendi], lm[0]) * 1.1:
            n += 1
    # jempol terbuka bila ujungnya menjauh dari pangkal kelingking & telunjuk
    if (jarak(lm[4], lm[17]) > jarak(lm[3], lm[17]) * 1.1
            and jarak(lm[4], lm[5]) > jarak(lm[0], lm[5]) * 0.45):
        n += 1
    return n


def siapkan_model():
    if not os.path.exists(MODEL_PATH):
        print("Mengunduh model tangan MediaPipe (sekali saja)...")
        urllib.request.urlretrieve(MODEL_URL, MODEL_PATH)
    opts = vision.HandLandmarkerOptions(
        base_options=mp_python.BaseOptions(model_asset_path=MODEL_PATH),
        running_mode=vision.RunningMode.VIDEO,
        num_hands=1,
        min_hand_detection_confidence=0.6,
        min_hand_presence_confidence=0.6,
        min_tracking_confidence=0.5,
    )
    return vision.HandLandmarker.create_from_options(opts)



# jumlah jari -> (nama perintah, byte yang dikirim ke robot)
GESTUR = {
    1: ("MAJU", b"1"),
    2: ("STOP", b"0"),
    3: ("MUNDUR", b"4"),
    4: ("KIRI", b"2"),
    5: ("KANAN", b"3"),
}
WARNA = {"MAJU": (0, 200, 0), "STOP": (0, 0, 255), "MUNDUR": (0, 165, 255),
         "KIRI": (255, 200, 0), "KANAN": (255, 200, 0)}
BYTE_STOP = b"0"


class RobotSerial:
    def __init__(self, port, baud, aktif=True):
        self.ser = None
        if aktif:
            import serial
            self.ser = serial.serial_for_url(port, baud, timeout=1)
            print(f"Terhubung ke {port} pada {baud} baud.")

    def kirim(self, data):
        if self.ser:
            self.ser.write(data)

    def tutup(self):
        if self.ser:
            self.ser.write(BYTE_STOP)
            self.ser.close()


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--port", default="COM9", help="port serial kontroler robot")
    p.add_argument("--baud", type=int, default=115200)
    p.add_argument("--kamera", default="0", help="indeks webcam atau URL stream")
    p.add_argument("--stabil", type=int, default=6, help="frame stabil sebelum ganti perintah")
    p.add_argument("--tanpa-robot", action="store_true")
    a = p.parse_args()

    try:
        robot = RobotSerial(a.port, a.baud, aktif=not a.tanpa_robot)
    except Exception as e:
        raise SystemExit(f"Gagal membuka port {a.port}: {e}\n"
                         "Cek nomor COM di Device Manager / Arduino IDE, "
                         "dan tutup Serial Monitor yang memakai port itu.")

    src = int(a.kamera) if a.kamera.isdigit() else a.kamera
    cap = cv2.VideoCapture(src)
    if not cap.isOpened():
        raise SystemExit(f"Kamera {a.kamera} tidak bisa dibuka.")
    model = siapkan_model()

    perintah, kandidat, sama = "STOP", None, 0
    t0, t_kirim = time.time(), 0.0
    robot.kirim(BYTE_STOP)
    print("Siap. 1=MAJU 2=STOP 3=MUNDUR 4=KIRI 5=KANAN. Tekan q untuk keluar.")

    try:
        while True:
            ok, frame = cap.read()
            if not ok:
                print("Frame kamera tidak terbaca."); break
            frame = cv2.flip(frame, 1)
            h, w = frame.shape[:2]
            hasil = model.detect_for_video(
                mp.Image(image_format=mp.ImageFormat.SRGB,
                         data=cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)),
                int((time.time() - t0) * 1000))

            n = None
            if hasil.hand_landmarks:
                lm = hasil.hand_landmarks[0]
                n = hitung_jari(lm)
                for i, j in KONEKSI:
                    cv2.line(frame, (int(lm[i].x * w), int(lm[i].y * h)),
                             (int(lm[j].x * w), int(lm[j].y * h)), (255, 255, 255), 2)

            g = GESTUR.get(n, (None, None))[0]
            if g and g == kandidat:
                sama += 1
            else:
                kandidat, sama = g, (1 if g else 0)
            if kandidat and sama >= a.stabil and kandidat != perintah:
                perintah = kandidat
                robot.kirim(GESTUR[[k for k, v in GESTUR.items() if v[0] == perintah][0]][1])
                t_kirim = time.time()
                print("Kirim:", perintah)

            # kirim ulang tiap 0,5 s supaya perintah tidak hilang
            if time.time() - t_kirim > 0.5:
                kode = [v[1] for v in GESTUR.values() if v[0] == perintah][0]
                robot.kirim(kode); t_kirim = time.time()

            cv2.rectangle(frame, (0, 0), (w, 70), (30, 30, 30), -1)
            cv2.putText(frame, f"Jari: {n if n is not None else '-'}", (10, 45),
                        cv2.FONT_HERSHEY_SIMPLEX, 1.1, (255, 255, 255), 2)
            cv2.putText(frame, perintah, (w - 230, 48), cv2.FONT_HERSHEY_SIMPLEX, 1.5,
                        WARNA[perintah], 3)
            cv2.putText(frame, "1 MAJU 2 STOP 3 MUNDUR 4 KIRI 5 KANAN  q=keluar",
                        (10, h - 15), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 2)
            cv2.imshow("Kendali Gestur Robot RL", frame)
            if cv2.waitKey(1) & 0xFF == ord("q"):
                break
    finally:
        robot.tutup()
        cap.release(); cv2.destroyAllWindows()
        print("Selesai, robot STOP.")


if __name__ == "__main__":
    main()
