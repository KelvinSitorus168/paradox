"""
keyboard_control.py - Kendali robot lewat keyboard (versi rapi dari program dosen).

Pakai:  python keyboard_control.py --port COM9
Ketik lalu Enter:
    1 = MAJU   2 = KIRI   3 = KANAN   4 = MUNDUR   0 = STOP
    a = MODE OTOMATIS RL (butuh sensor)   q = keluar
"""
import argparse
import serial

PERINTAH = {"1": "MAJU", "2": "BELOK KIRI", "3": "BELOK KANAN",
            "4": "MUNDUR", "0": "STOP", "a": "OTOMATIS RL"}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--port", default="COM9")
    p.add_argument("--baud", type=int, default=115200)
    a = p.parse_args()
    try:
        ser = serial.Serial(a.port, a.baud, timeout=1)
    except Exception as e:
        raise SystemExit(f"Gagal membuka port {a.port}: {e}\n"
                         "Cek nomor COM dan tutup Serial Monitor Arduino.")
    print(f"Terhubung ke {a.port}. Perintah: 1/2/3/4/0/a, q = keluar")
    try:
        while True:
            cmd = input("Input: ").strip().lower()
            if cmd == "q":
                break
            if cmd in PERINTAH:
                ser.write(cmd.encode())
                print("Kirim:", cmd, f"({PERINTAH[cmd]})")
            else:
                print("Perintah tidak dikenal.")
    finally:
        ser.write(b"0")
        ser.close()
        print("Robot STOP, program selesai.")


if __name__ == "__main__":
    main()
