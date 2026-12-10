"""
evaluate.py - Menguji Q-table hasil latihan & membandingkan dengan robot acak.

Pakai:  python evaluate.py            (pakai hasil/qtable.npy)
        python evaluate.py --animasi  (tampilkan animasi gerak robot)

Output: hasil/lintasan.png (gambar lintasan, bisa dipakai di paper)
        Tabel tingkat keberhasilan di terminal.
"""
import argparse
import os
import numpy as np
import matplotlib
import matplotlib.pyplot as plt
from matplotlib.patches import Circle

from robot_env import RobotEnv, ARENA, ROBOT_R, N_ACTIONS


def run(env, Q, policy="rl", rng=None):
    s, done, info, total = env.reset(), False, {"collision": False}, 0.0
    while not done:
        a = int(np.argmax(Q[s])) if policy == "rl" else int(rng.integers(N_ACTIONS))
        s, r, done, info = env.step(a)
        total += r
    return total, env.steps, info["collision"]


def benchmark(Q, n=300):
    rng = np.random.default_rng(123)
    print(f"\nUji {n} episode (maks 500 langkah, rintangan acak)")
    print(f"{'Metode':<12}{'Sukses(%)':>10}{'Langkah':>10}{'Reward':>10}")
    for name in ("rl", "acak"):
        env = RobotEnv(seed=999)
        res = np.array([run(env, Q, name, rng) for _ in range(n)])
        sukses = (1 - res[:, 2].mean()) * 100
        print(f"{'Q-learning' if name=='rl' else 'Acak':<12}{sukses:>10.1f}"
              f"{res[:,1].mean():>10.0f}{res[:,0].mean():>10.1f}")


def plot_paths(Q, path="hasil/lintasan.png"):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fig, axes = plt.subplots(1, 3, figsize=(13, 4.5))
    for i, ax in enumerate(axes):
        env = RobotEnv(seed=50 + i)
        _, steps, coll = run(env, Q)
        for ox, oy, r in env.obstacles:
            ax.add_patch(Circle((ox, oy), r, color="tab:blue"))
        p = np.array(env.path)
        ax.plot(p[:, 0], p[:, 1], "-", color="tab:orange", lw=1)
        ax.add_patch(Circle(p[0], ROBOT_R, fill=False, color="green", lw=2))
        ax.add_patch(Circle(p[-1], ROBOT_R, fill=False, color="red", lw=2))
        ax.set_xlim(0, ARENA); ax.set_ylim(0, ARENA); ax.set_aspect("equal")
        ax.set_title(f"Skenario {i+1}: {steps} langkah, {'TABRAK' if coll else 'aman'}")
        ax.set_xlabel("x (cm)"); ax.set_ylabel("y (cm)")
    fig.suptitle("Lintasan robot dengan kebijakan Q-learning (hijau=awal, merah=akhir)")
    fig.tight_layout(); fig.savefig(path, dpi=150); plt.close(fig)
    print("Gambar lintasan:", path)


def animate(Q):
    env = RobotEnv(seed=7)
    s, done = env.reset(), False
    plt.ion(); fig, ax = plt.subplots(figsize=(6, 6))
    while not done:
        s, _, done, info = env.step(int(np.argmax(Q[s])))
        ax.clear()
        for ox, oy, r in env.obstacles:
            ax.add_patch(Circle((ox, oy), r, color="tab:blue"))
        p = np.array(env.path); ax.plot(p[:, 0], p[:, 1], color="tab:orange")
        ax.add_patch(Circle((env.x, env.y), ROBOT_R, color="tab:red"))
        ax.arrow(env.x, env.y, 20*np.cos(env.th), 20*np.sin(env.th), head_width=6)
        ax.set_xlim(0, ARENA); ax.set_ylim(0, ARENA); ax.set_aspect("equal")
        ax.set_title(f"langkah {env.steps}"); plt.pause(0.02)
    plt.ioff(); plt.show()


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--qtable", default="hasil/qtable.npy")
    p.add_argument("--animasi", action="store_true")
    a = p.parse_args()
    Q = np.load(a.qtable)
    if a.animasi:
        animate(Q)
    else:
        matplotlib.use("Agg")
        benchmark(Q)
        plot_paths(Q)
