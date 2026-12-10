"""
robot_env.py
Lingkungan simulasi 2D untuk robot differential-drive (2 roda + caster)
dengan 3 sensor jarak (kiri, depan, kanan) dan rintangan acak.

State  : jarak 3 sensor yang didiskretkan (DEKAT / SEDANG / JAUH) -> 3^3 = 27 state
Action : 0 = MAJU, 1 = BELOK KIRI, 2 = BELOK KANAN, 3 = MUNDUR
Reward : maju +1.5, belok -0.5, mundur -1,
         dekat rintangan -3, tabrakan -50 (episode selesai)

Definisi state & action SAMA PERSIS dengan firmware ESP32,
sehingga Q-table hasil latihan bisa langsung dipakai di robot asli.
"""
import math
import numpy as np

# ------------------ Parameter (samakan dengan robot asli) ------------------
ARENA = 300.0            # ukuran arena (cm), persegi
ROBOT_R = 15.0           # jari-jari robot (cm) -- robot di foto diameter ~30 cm
STEP_FWD = 12.0          # jarak maju per langkah (cm)
STEP_TURN = math.radians(25)   # sudut belok per langkah
SENSOR_ANGLES = [math.radians(45), 0.0, math.radians(-45)]  # kiri, depan, kanan
SENSOR_MAX = 150.0       # jangkauan maksimum sensor (cm)
NEAR = 30.0              # batas DEKAT (cm), diukur dari tepi robot
MID = 60.0               # batas SEDANG (cm)

N_ACTIONS = 4
N_STATES = 27
ACTION_NAMES = ["MAJU", "KIRI", "KANAN", "MUNDUR"]


def discretize(d):
    """0 = DEKAT, 1 = SEDANG, 2 = JAUH"""
    if d < NEAR:
        return 0
    if d < MID:
        return 1
    return 2


def state_index(dists):
    l, f, r = (discretize(d) for d in dists)
    return l * 9 + f * 3 + r


class RobotEnv:
    def __init__(self, n_obstacles=(4, 8), seed=None, noise_cm=2.0):
        self.rng = np.random.default_rng(seed)
        self.n_obstacles = n_obstacles
        self.noise_cm = noise_cm
        self.reset()

    # ---------------------------------------------------------------
    def reset(self):
        n = self.rng.integers(self.n_obstacles[0], self.n_obstacles[1] + 1)
        self.obstacles = []
        for _ in range(n):
            r = self.rng.uniform(10, 25)
            x = self.rng.uniform(r, ARENA - r)
            y = self.rng.uniform(r, ARENA - r)
            self.obstacles.append((x, y, r))
        # posisi awal robot yang tidak menabrak
        for _ in range(1000):
            self.x = self.rng.uniform(ROBOT_R + 5, ARENA - ROBOT_R - 5)
            self.y = self.rng.uniform(ROBOT_R + 5, ARENA - ROBOT_R - 5)
            if self._clearance(self.x, self.y) > 30:
                break
        self.th = self.rng.uniform(-math.pi, math.pi)
        self.steps = 0
        self.path = [(self.x, self.y)]
        return state_index(self.sense())

    # ---------------------------------------------------------------
    def _clearance(self, x, y):
        """jarak tepi robot ke benda terdekat (negatif = tabrakan)"""
        c = min(x, y, ARENA - x, ARENA - y) - ROBOT_R
        for ox, oy, r in self.obstacles:
            c = min(c, math.hypot(x - ox, y - oy) - r - ROBOT_R)
        return c

    def _ray(self, ang):
        """ray-casting sederhana: jarak dari tepi robot ke benda pada arah ang"""
        dx, dy = math.cos(ang), math.sin(ang)
        x0 = self.x + dx * ROBOT_R
        y0 = self.y + dy * ROBOT_R
        best = SENSOR_MAX
        # dinding
        for t in (
            (-x0 / dx) if dx < 0 else ((ARENA - x0) / dx) if dx > 0 else 1e9,
            (-y0 / dy) if dy < 0 else ((ARENA - y0) / dy) if dy > 0 else 1e9,
        ):
            if 0 <= t < best:
                best = t
        # rintangan lingkaran
        for ox, oy, r in self.obstacles:
            fx, fy = x0 - ox, y0 - oy
            b = fx * dx + fy * dy
            c = fx * fx + fy * fy - r * r
            disc = b * b - c
            if disc >= 0:
                t = -b - math.sqrt(disc)
                if 0 <= t < best:
                    best = t
        return best

    def sense(self):
        d = [self._ray(self.th + a) for a in SENSOR_ANGLES]
        if self.noise_cm:
            d = [max(0.0, v + self.rng.normal(0, self.noise_cm)) for v in d]
        return d

    # ---------------------------------------------------------------
    def step(self, action):
        if action == 0:
            self.x += STEP_FWD * math.cos(self.th)
            self.y += STEP_FWD * math.sin(self.th)
        elif action == 1:
            self.th += STEP_TURN
        elif action == 2:
            self.th -= STEP_TURN
        elif action == 3:
            self.x -= 0.5 * STEP_FWD * math.cos(self.th)
            self.y -= 0.5 * STEP_FWD * math.sin(self.th)
        self.th = (self.th + math.pi) % (2 * math.pi) - math.pi
        self.steps += 1
        self.path.append((self.x, self.y))

        dists = self.sense()
        s = state_index(dists)

        if self._clearance(self.x, self.y) <= 0:
            return s, -50.0, True, {"collision": True, "dists": dists}

        reward = {0: 1.5, 1: -0.5, 2: -0.5, 3: -1.0}[action]
        if min(dists) < NEAR:
            reward -= 3.0
        done = self.steps >= 500
        return s, reward, done, {"collision": False, "dists": dists}
