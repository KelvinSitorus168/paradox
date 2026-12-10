/*
 * robot_rl_serial.ino  -  Robot RL dikendalikan lewat kabel USB (Serial)
 * Board  : ESP32 Dev Module          Driver : L298N (2 motor DC)
 * Sensor : 3x HC-SR04 (OPSIONAL, hanya untuk mode otomatis RL)
 *
 * Perintah dari laptop (1 karakter, 115200 baud) - sama dengan program dosen:
 *   '1' = MAJU        '2' = BELOK KIRI     '3' = BELOK KANAN
 *   '4' = MUNDUR      '0' = STOP
 *   'a' = MODE OTOMATIS RL (robot menghindar sendiri pakai Q-table)
 *         -> hanya jalan kalau SENSOR_TERPASANG = true
 *
 * Program laptop yang bisa dipakai:
 *   python gesture_control.py --port COM9    (gestur tangan)
 *   python keyboard_control.py --port COM9  (keyboard, mirip program dosen)
 *
 *   't' = TES MOTOR (motor A lalu motor B, masing-masing 1 detik)
 *
 * Kalau tidak ada perintah selama FAILSAFE_MS, robot STOP (0 = nonaktif).
 */
#include "qtable.h"

// =================== PENGATURAN ===================
const bool SENSOR_TERPASANG = false;   // ubah ke true kalau 3 HC-SR04 sudah dipasang
const unsigned long FAILSAFE_MS = 0;   // contoh 2000 = stop otomatis 2 detik tanpa perintah

// ---- Pin driver L298N (sama dengan program lab Robot.ino) ----
const int ENA = 21, IN1 = 22, IN2 = 23;   // motor KIRI
const int ENB = 16, IN3 = 17, IN4 = 18;   // motor KANAN
// Kalau robot belok saat diperintah MAJU / KIRI-KANAN tertukar -> SWAP_LR = true
const bool SWAP_LR = false;

// ---- Pin HC-SR04 (ECHO lewat pembagi tegangan 1k/2k!) ----
// (pin dipilih agar tidak bentrok dengan pin motor; 34/35/39 input-only, cocok untuk ECHO)
const int TRIG_L = 25, ECHO_L = 34;
const int TRIG_F = 26, ECHO_F = 35;
const int TRIG_R = 27, ECHO_R = 39;

// ---- Kecepatan (0..255) & arah ----
int SPEED_FWD = 180, SPEED_TURN = 160, SPEED_BACK = 150;
float TRIM_L = 1.00, TRIM_R = 1.00;          // kurangi motor yang lebih cepat
bool INVERT_L = false, INVERT_R = false;     // ubah ke true kalau arah roda terbalik

// ---- Parameter RL (sama dengan simulasi Python) ----
const float NEAR_CM = 30.0, MID_CM = 60.0;
int MS_FWD = 250, MS_TURN = 180, MS_BACK = 200;

// =================== PROGRAM ===================
enum Mode { M_STOP, M_MAJU, M_KIRI, M_KANAN, M_MUNDUR, M_AUTO };
Mode mode = M_STOP;
const char* NAMA[] = {"STOP", "MAJU", "KIRI", "KANAN", "MUNDUR", "OTOMATIS RL"};
const char* AKSI[] = {"MAJU", "KIRI", "KANAN", "MUNDUR"};
unsigned long lastCmdMs = 0;

void setMotor(int en, int a, int b, int speed, bool inv, float trim) {
  if (inv) speed = -speed;
  digitalWrite(a, speed > 0 ? HIGH : LOW);
  digitalWrite(b, speed < 0 ? HIGH : LOW);
  analogWrite(en, constrain((int)(abs(speed) * trim), 0, 255));
}
void drive(int l, int r) {
  if (SWAP_LR) { int tmp = l; l = r; r = tmp; }
  setMotor(ENA, IN1, IN2, l, INVERT_L, TRIM_L);
  setMotor(ENB, IN3, IN4, r, INVERT_R, TRIM_R);
}

void applyMode() {
  switch (mode) {
    case M_STOP:   drive(0, 0); break;
    case M_MAJU:   drive(SPEED_FWD, SPEED_FWD); break;
    case M_KIRI:   drive(-SPEED_TURN, SPEED_TURN); break;
    case M_KANAN:  drive(SPEED_TURN, -SPEED_TURN); break;
    case M_MUNDUR: drive(-SPEED_BACK, -SPEED_BACK); break;
    case M_AUTO:   break;   // diatur oleh rlStep()
  }
}

void setMode(Mode m) {
  lastCmdMs = millis();
  if (m == M_AUTO && !SENSOR_TERPASANG) {
    Serial.println("# Mode otomatis butuh sensor (SENSOR_TERPASANG = false)");
    return;
  }
  if (m != mode) {
    mode = m;
    applyMode();
    Serial.printf("# %s\n", NAMA[mode]);
  }
}

// ---------- sensor ----------
float readCm(int trig, int echo) {
  digitalWrite(trig, LOW);  delayMicroseconds(3);
  digitalWrite(trig, HIGH); delayMicroseconds(10);
  digitalWrite(trig, LOW);
  unsigned long us = pulseIn(echo, HIGH, 25000);
  return us == 0 ? 150.0 : min(150.0f, us / 58.0f);
}
int bin(float d) { return d < NEAR_CM ? 0 : (d < MID_CM ? 1 : 2); }

// ---------- satu langkah RL (mode otomatis) ----------
void rlStep() {
  float dL = readCm(TRIG_L, ECHO_L); delay(10);
  float dF = readCm(TRIG_F, ECHO_F); delay(10);
  float dR = readCm(TRIG_R, ECHO_R);
  int s = bin(dL) * 9 + bin(dF) * 3 + bin(dR);
  int a = 0;
  for (int i = 1; i < N_ACTIONS; i++) if (Q_INIT[s][i] > Q_INIT[s][a]) a = i;

  int ms = MS_FWD;
  if (a == 0) drive(SPEED_FWD, SPEED_FWD);
  else if (a == 1) { drive(-SPEED_TURN, SPEED_TURN); ms = MS_TURN; }
  else if (a == 2) { drive(SPEED_TURN, -SPEED_TURN); ms = MS_TURN; }
  else { drive(-SPEED_BACK, -SPEED_BACK); ms = MS_BACK; }
  Serial.printf("%lu,%.0f,%.0f,%.0f,%d,%s\n", millis(), dL, dF, dR, s, AKSI[a]);

  unsigned long t = millis();            // tetap dengarkan perintah saat bergerak
  while (millis() - t < (unsigned long)ms) {
    if (Serial.available()) { drive(0, 0); return; }
    delay(5);
  }
  drive(0, 0);
  delay(40);
}

// Tes: motor A maju 1 dtk, lalu motor B maju 1 dtk (kirim 't')
void tesMotor() {
  mode = M_STOP;
  Serial.println("# TES: motor A (ENA/IN1/IN2) maju 1 detik");
  setMotor(ENA, IN1, IN2, 200, false, 1.0); setMotor(ENB, IN3, IN4, 0, false, 1.0);
  delay(1000);
  Serial.println("# TES: motor B (ENB/IN3/IN4) maju 1 detik");
  setMotor(ENA, IN1, IN2, 0, false, 1.0); setMotor(ENB, IN3, IN4, 200, false, 1.0);
  delay(1000);
  drive(0, 0);
  Serial.println("# TES selesai");
}

void setup() {
  Serial.begin(115200);
  int outs[] = {ENA, IN1, IN2, ENB, IN3, IN4, TRIG_L, TRIG_F, TRIG_R};
  for (int p : outs) pinMode(p, OUTPUT);
  pinMode(ECHO_L, INPUT); pinMode(ECHO_F, INPUT); pinMode(ECHO_R, INPUT);
  drive(0, 0);
  delay(300);
  Serial.println("\n=== Robot RL (Serial) siap ===");
  Serial.println("1=MAJU 2=KIRI 3=KANAN 4=MUNDUR 0=STOP a=OTOMATIS RL t=TES MOTOR");
  Serial.printf("Sensor terpasang: %s\n", SENSOR_TERPASANG ? "YA" : "TIDAK");
}

void loop() {
  while (Serial.available()) {
    char c = Serial.read();
    if (c == '1') setMode(M_MAJU);
    else if (c == '2') setMode(M_KIRI);
    else if (c == '3') setMode(M_KANAN);
    else if (c == '4') setMode(M_MUNDUR);
    else if (c == '0') setMode(M_STOP);
    else if (c == 'a' || c == 'A') setMode(M_AUTO);
    else if (c == 't' || c == 'T') tesMotor();
  }

  if (FAILSAFE_MS > 0 && mode != M_STOP && millis() - lastCmdMs > FAILSAFE_MS) {
    Serial.println("# Tidak ada perintah -> STOP");
    setMode(M_STOP);
  }

  if (mode == M_AUTO) rlStep();
  else delay(5);
}
