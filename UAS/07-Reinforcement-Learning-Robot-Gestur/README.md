# 07 — Reinforcement Learning untuk Robot Penghindar Rintangan dengan Kendali Gestur Tangan

**Bagian:** UAS · **Status:** ✅ simulasi RL · ✅ kendali gestur → serial ESP32 (uji laptop) · ⬜ video gerak robot di lantai

| | |
|---|---|
| **Nama** | Kelvin Sitorus · NPM 24081010341 |
| **Mata Kuliah** | Robotika · Dosen: Prof. Basuki Rahmat |
| **Platform** | Robot beroda lab (ESP32 DevKit V1 + driver L298N, 2 motor DC gearbox, roda caster) |
| **Tanggal** | 10 Desember 2026 |

## Abstrak

Eksperimen ini menerapkan *reinforcement learning* (RL) pada robot beroda differential-drive dan menambahkan kendali gestur tangan berbasis kamera. Agen **Q-learning tabular** dilatih di simulasi 2D dengan 3 sensor jarak (kiri 45°, depan, kanan 45°), 27 state diskret, dan 4 aksi (maju, kiri, kanan, mundur). Setelah 5.000 episode, kebijakan terbaik menyelesaikan **91,0 %** dari 300 arena acak tanpa tabrakan (maksimal 500 langkah), sedangkan robot yang bergerak acak **0 %**. Q-table hasil latihan diekspor menjadi `qtable.h` untuk firmware ESP32. Untuk kendali manual, laptop membaca jumlah jari dengan **MediaPipe Hand Landmarker**, lalu mengirim karakter `1/0/4/2/3` (maju/stop/mundur/kiri/kanan) lewat serial USB, sama dengan protokol program dosen. Uji di laptop menunjukkan gestur 1–4 jari terbaca dan perintahnya terkirim ke ESP32 di COM9. Video gerak robot di lantai belum direkam saat laporan ini disusun.

## 1. Pendahuluan

Robot bergerak perlu menghindari rintangan tanpa aturan yang ditulis manual satu per satu. RL memberi cara lain: robot **belajar dari hadiah dan hukuman** hasil interaksinya dengan lingkungan. Empat paper acuan dari dosen menunjukkan arah penelitian saat ini:

| Paper | Inti | Kaitan dengan eksperimen ini |
|---|---|---|
| Liu dkk., *Neurocomputing* 2026 | Actor–critic RL + fuzzy logic untuk formasi multi-robot beroda non-holonomik dengan *artificial potential field* untuk menghindari rintangan | Model robot differential-drive yang sama; penghindaran rintangan masuk ke fungsi biaya |
| Karthikeyan & Sheela Rani, *Knowledge-Based Systems* 2025 | Adaptive Deep RL (ADRL) + Revised Pine Cone Optimization untuk path planning robot indoor | Reward dibentuk dari jarak ke rintangan dan kecepatan, seperti reward di eksperimen ini |
| Lai dkk., *Knowledge-Based Systems* 2025 | RL dengan *implicit policy* berbasis fungsi Lyapunov (SAC + ET-MOPO) | Paper ini mencatat masalah robot **berputar di tempat** saat dilatih (Fig. 9); masalah yang sama muncul di sini |
| Zhou dkk., *Expert Systems with Applications* 2026 | MAPPO + LSTM (CTDE) untuk banyak robot lompat di medan tidak rata | Arah pengembangan: multi-robot dan deep RL |

Eksperimen ini mengambil versi paling sederhana yang bisa dijalankan di mikrokontroler, yaitu Q-learning tabular. Q-table 27×4 cukup kecil untuk disimpan di ESP32 tanpa jaringan saraf.

## 2. Tujuan
1. Merumuskan penghindaran rintangan sebagai *Markov Decision Process* (state, aksi, reward).
2. Melatih agen Q-learning di simulasi dan mengukur keberhasilannya dibanding gerak acak.
3. Memindahkan kebijakan ke firmware ESP32 (*sim-to-real*).
4. Membuat kendali gestur tangan dari kamera laptop dengan protokol serial yang sama dengan program dosen.

## 3. Metode

### 3.1 Arsitektur sistem

```
           (A) Mode gestur / keyboard / YOLO                      (B) Mode otomatis RL
Kamera laptop ─► gesture_control.py ─┐                         3x HC-SR04 ─► ESP32
                 (MediaPipe, hitung jari)                                     │ Q-table (qtable.h)
keyboard_control.py ────────────────┼─► USB Serial 115200 ─► ESP32 ─► L298N ─► 2 motor DC
yolo_robot.py (program dosen) ──────┘   '1' '2' '3' '4' '0'
```

### 3.2 Perangkat keras

Pin mengikuti program lab [`Robot.ino`](firmware/Robot/Robot.ino):

| Motor | IN1 | IN2 | Enable (PWM 30 kHz, duty 215/255) |
|---|---|---|---|
| Kiri | GPIO 22 | GPIO 23 | GPIO 21 |
| Kanan | GPIO 17 | GPIO 18 | GPIO 16 |

Sensor HC-SR04 untuk mode otomatis (opsional; ECHO lewat pembagi tegangan 1 kΩ/2 kΩ): kiri TRIG 25/ECHO 34, depan 26/35, kanan 27/39.

### 3.3 Perumusan RL

| Komponen | Isi |
|---|---|
| **State** (27) | Jarak 3 sensor, masing-masing didiskretkan menjadi DEKAT (< 30 cm), SEDANG (30–60 cm), JAUH (> 60 cm). Indeks = kiri·9 + depan·3 + kanan |
| **Aksi** (4) | 0 maju 12 cm · 1 putar kiri 25° · 2 putar kanan 25° · 3 mundur 6 cm |
| **Reward** | maju +1,5 · belok −0,5 · mundur −1 · ada sensor DEKAT −3 · tabrakan −50 (episode selesai) |
| **Algoritma** | Q-learning: $Q(s,a) \leftarrow Q(s,a) + \alpha\,[\,r + \gamma \max_{a'} Q(s',a') - Q(s,a)\,]$ |
| **Hiperparameter** | α = 0,1 · γ = 0,95 · ε turun linear 1,0 → 0,05 pada 70 % episode · 5.000 episode |

**Lingkungan simulasi** ([`robot_env.py`](simulasi/robot_env.py)): arena 3 × 3 m, 4–8 rintangan lingkaran (jari-jari 10–25 cm) di posisi acak setiap episode, robot berjari-jari 15 cm, sensor *ray-casting* dengan jangkauan 150 cm dan derau Gaussian σ = 2 cm.

**Pemilihan checkpoint:** setiap 250 episode, kebijakan greedy diuji di 100 arena tetap dengan skor = % sukses + 0,5 × % aksi maju. Kebijakan dengan skor tertinggi yang disimpan.

### 3.4 Kendali gestur

[`gesture_control.py`](kendali/gesture_control.py) memakai MediaPipe Hand Landmarker (21 titik tangan). Jari dihitung berdiri jika ujungnya lebih jauh dari pergelangan daripada sendi tengahnya (×1,1). Jempol dihitung dari jaraknya ke pangkal kelingking. Perintah baru dikirim setelah gestur stabil 6 frame, lalu dikirim ulang setiap 0,5 s.

| Jari | Perintah | Karakter serial |
|---|---|---|
| 1 | MAJU | `1` |
| 2 | STOP | `0` |
| 3 | MUNDUR | `4` |
| 4 | BELOK KIRI | `2` |
| 5 | BELOK KANAN | `3` |

## 4. Hasil

### 4.1 Pelatihan

![Kurva reward dan tingkat tabrakan selama pelatihan](img/kurva_reward.png)

| Rata-rata | 500 episode pertama | 500 episode terakhir |
|---|---|---|
| Tingkat tabrakan (dengan eksplorasi ε) | 99,6 % | 36,2 % |
| Total reward per episode | −124,1 | +21,9 |

Tabrakan saat pelatihan masih tinggi karena agen tetap melakukan aksi acak 5 % dari waktu (ε = 0,05). Kinerja sebenarnya diukur tanpa eksplorasi di bagian berikut.

### 4.2 Evaluasi kebijakan (300 arena acak, maksimal 500 langkah)

| Metode | Sukses tanpa tabrakan | Rata-rata langkah bertahan |
|---|---|---|
| **Q-learning (greedy)** | **91,0 %** | **468** |
| Gerak acak | 0,0 % | 80 |

![Lintasan robot dengan kebijakan Q-learning di 3 arena](img/lintasan.png)

### 4.3 Uji kendali gestur di laptop

![Uji gestur: 1 jari MAJU, 2 jari STOP, 3 jari MUNDUR, 4 jari KIRI](img/uji_gestur_laptop.jpg)

Di laptop (Windows, Python 3.14, MediaPipe 1.3.0), program tersambung ke ESP32 di **COM9, 115200 baud**, dan gestur 1–4 jari menghasilkan perintah MAJU, STOP, MUNDUR, dan KIRI yang tercatat di terminal (`Kirim: ...`). Gerak roda di lantai belum terekam di video uji ini.

## 5. Pembahasan

1. **Robot berputar di tempat.** Dengan reward awal (maju +1, belok −0,2), kebijakan memilih belok di 90 % langkah: robot "aman" karena tidak pernah maju. Lai dkk. (2025) melaporkan gejala yang sama. Menaikkan reward maju dan hukuman belok mengubah proporsi aksi maju dari 5 % menjadi sekitar 50 %, dengan tingkat sukses yang tetap tinggi.
2. **Hasil pelatihan tidak stabil.** Tingkat sukses saat validasi naik-turun antara 48 % dan 100 % dari checkpoint ke checkpoint. Penyebabnya adalah state tabular yang kasar (27 state) dan rintangan yang bisa berada di celah antar-sensor (±22,5°). Pemilihan checkpoint terbaik membuat hasil akhir lebih andal.
3. **Kebijakan yang dipelajari sederhana.** Robot hanya maju jika ketiga sensor JAUH. Di state lain, robot cenderung putar kiri atau mundur. Kebijakan ini konservatif tapi aman. Paper acuan memakai state kontinu dan deep RL (ADRL, SAC, MAPPO) untuk gerak yang lebih halus.
4. **Kendala saat pemasangan di robot lab:**
   - Pin motor awalnya ditebak dari foto dan salah. Pin yang benar diambil dari program lab (`Robot.ino`).
   - `ledcSetup`/`ledcAttachPin` sudah dihapus di Arduino-ESP32 core 3.x. Program lab diperbaiki supaya bisa di-compile di core 2.x dan 3.x.
   - Upload sering gagal (`Wrong boot mode`, `chip stopped responding`). Solusinya: baterai OFF saat upload, tahan BOOT sambil menekan EN saat `Connecting...`, dan upload speed 115200.
   - Port serial hanya bisa dibuka oleh satu program. Serial Monitor harus ditutup sebelum menjalankan Python.

## 6. Kesimpulan

1. Q-learning tabular dengan 27 state dan 4 aksi mampu belajar menghindari rintangan di simulasi: **91 % sukses** dibanding **0 %** untuk gerak acak.
2. Desain reward sangat menentukan perilaku. Hukuman belok yang terlalu kecil membuat robot hanya berputar di tempat.
3. Q-table cukup kecil (27×4 float) untuk dijalankan langsung di ESP32.
4. Kendali gestur dengan MediaPipe berhasil mengirim perintah ke ESP32 lewat protokol serial yang sama dengan program dosen, sehingga program YOLO dosen, kendali keyboard, dan kendali gestur bisa saling bergantian dipakai.

**Rencana lanjutan:** merekam video robot bergerak dengan gestur; memasang 3 sensor HC-SR04 untuk mode otomatis RL (`a`) dan membandingkan hasil di dunia nyata dengan simulasi; mengganti Q-table dengan DQN untuk state kontinu.

## 7. Struktur Folder & Cara Menjalankan

| Folder / file | Isi |
|---|---|
| [`simulasi/`](simulasi/) | `robot_env.py` (lingkungan), `train.py` (pelatihan), `evaluate.py` (uji + gambar), `export_qtable.py` (Q-table → C) |
| [`hasil/`](hasil/) | `kurva_reward.png`, `lintasan.png`, `log_training.csv`, `qtable.npy`, `qtable.h` |
| [`firmware/Robot/Robot.ino`](firmware/Robot/Robot.ino) | Program lab (diperbaiki untuk core 3.x): perintah serial `1/2/3/4/5/0` |
| [`firmware/robot_rl_serial/`](firmware/robot_rl_serial/) | Firmware dengan mode otomatis RL (`a`, butuh sensor) dan tes motor (`t`) |
| [`kendali/gesture_control.py`](kendali/gesture_control.py) | Kendali gestur tangan (MediaPipe) |
| [`kendali/keyboard_control.py`](kendali/keyboard_control.py) | Kendali keyboard |
| [`kendali/yolo_robot.py`](kendali/yolo_robot.py) | Program YOLOv8 dosen (dirapikan): ada objek → STOP, tidak ada → MAJU |

```bash
# Simulasi (dari folder simulasi/)
python train.py                               # ~15 detik, hasil baru di simulasi/hasil/
python evaluate.py --qtable ../hasil/qtable.npy   # uji Q-table laporan di 300 arena + gambar lintasan

# Robot (upload firmware/Robot/Robot.ino dulu, tutup Serial Monitor)
python kendali/gesture_control.py --port COM9
python kendali/keyboard_control.py --port COM9
python kendali/yolo_robot.py --port COM9
```

## Referensi
1. X. Liu, L. Liu, P. Duan, B. Li, G. Wen, R. Peng, "Cooperative optimization formation control with obstacle avoidance of multi-nonholonomic wheeled mobile robots via reinforcement learning strategy," *Neurocomputing*, vol. 672, 132734, 2026. https://doi.org/10.1016/j.neucom.2026.132734
2. R. Karthikeyan, B. Sheela Rani, "An innovative approach for obstacle avoidance and path planning of mobile robot using adaptive deep reinforcement learning for indoor environment," *Knowledge-Based Systems*, vol. 326, 114058, 2025. https://doi.org/10.1016/j.knosys.2025.114058
3. J. Lai, Z. Wu, Z. Ren, Q. Tan, S. Xie, "Trajectory planning of mobile robot: A Lyapunov-based reinforcement learning approach with implicit policy," *Knowledge-Based Systems*, vol. 325, 113870, 2025. https://doi.org/10.1016/j.knosys.2025.113870
4. Q. Zhou, G. Li, Y. Xu, W. Zhang, L. Peng, Q. Shi, "Efficient deployment of multiple jumping robots in uneven terrains using deep reinforcement learning," *Expert Systems with Applications*, vol. 296, 129159, 2026. https://doi.org/10.1016/j.eswa.2025.129159
5. R. S. Sutton, A. G. Barto, *Reinforcement Learning: An Introduction*, 2nd ed., MIT Press, 2018. http://incompleteideas.net/book/RLbook2018.pdf
6. D. Silver, *UCL Course on Reinforcement Learning* (video lectures). https://davidstarsilver.wordpress.com/teaching/
7. D. Britz, *reinforcement-learning* (implementasi algoritma RL). https://github.com/dennybritz/reinforcement-learning
8. A. A. Rasjid, B. Rahmat, A. N. Sihananto, "Implementasi YOLOv8 Pada Robot Deteksi Objek," *JTSI*, 1(3), 2024. https://doi.org/10.47134/jtsi.v1i3.2969
9. R. Raudmäe dkk., "ROBOTONT – Open-source and ROS-supported omnidirectional mobile robot for education and research," *HardwareX* 14, e00436, 2023. https://doi.org/10.1016/j.ohx.2023.e00436
10. Google, *MediaPipe Hand Landmarker*. https://ai.google.dev/edge/mediapipe/solutions/vision/hand_landmarker
