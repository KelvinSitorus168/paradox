"""
train.py  -  Melatih Q-learning untuk penghindar rintangan di simulasi.

Pakai:
    python train.py                 # latih 5000 episode
    python train.py --episodes 5000

Output (di folder hasil/):
    qtable.npy          Q-table hasil latihan
    qtable.h            Q-table versi C untuk firmware ESP32
    kurva_reward.png    grafik reward per episode (untuk paper)
    log_training.csv    data mentah per episode
"""
import argparse
import os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from robot_env import RobotEnv, N_STATES, N_ACTIONS
from export_qtable import export_header


def validate(Q, n=100):
    """Uji policy greedy di 100 arena tetap. Skor = %sukses + 0.5 x %aksi-maju."""
    env = RobotEnv(seed=2024)
    ok = fwd = total = 0
    for _ in range(n):
        s, done, info = env.reset(), False, {"collision": False}
        while not done:
            a = int(np.argmax(Q[s]))
            fwd += a == 0
            total += 1
            s, _, done, info = env.step(a)
        ok += not info["collision"]
    sukses, maju = ok / n * 100, fwd / total * 100
    return sukses + 0.5 * maju, sukses, maju


def train(episodes=5000, alpha=0.1, gamma=0.95, eps_start=1.0, eps_end=0.05, seed=0):
    env = RobotEnv(seed=seed)
    rng = np.random.default_rng(seed)
    Q = np.zeros((N_STATES, N_ACTIONS))
    best_Q, best_score = Q.copy(), -1e9
    log = []

    for ep in range(episodes):
        eps = max(eps_end, eps_start - (eps_start - eps_end) * ep / (0.7 * episodes))
        s = env.reset()
        total, done, info = 0.0, False, {"collision": False}
        while not done:
            if rng.random() < eps:
                a = int(rng.integers(N_ACTIONS))
            else:
                a = int(np.argmax(Q[s]))
            s2, r, done, info = env.step(a)
            # Update Q-learning (Bellman)
            target = r if info["collision"] else r + gamma * np.max(Q[s2])
            Q[s, a] += alpha * (target - Q[s, a])
            s, total = s2, total + r
        log.append((ep, total, env.steps, int(info["collision"]), eps))
        if (ep + 1) % 250 == 0:
            recent = np.array(log[-250:])
            score, sukses, maju = validate(Q)
            tanda = ""
            if score > best_score:
                best_score, best_Q, tanda = score, Q.copy(), "  <- terbaik"
            print(f"Episode {ep+1:5d} | reward {recent[:,1].mean():7.1f} | "
                  f"tabrakan latih {recent[:,3].mean()*100:5.1f}% | eps {eps:.2f} | "
                  f"uji: sukses {sukses:5.1f}% maju {maju:4.0f}%{tanda}")
    return best_Q, np.array(log)


def save_plot(log, path):
    w = 50
    smooth = np.convolve(log[:, 1], np.ones(w) / w, mode="valid")
    coll = np.convolve(log[:, 3], np.ones(w) / w, mode="valid") * 100
    fig, ax = plt.subplots(2, 1, figsize=(8, 6), sharex=True)
    ax[0].plot(log[:, 1], alpha=0.25, label="reward per episode")
    ax[0].plot(np.arange(w - 1, len(log)), smooth, label=f"rata-rata {w} episode")
    ax[0].set_ylabel("Total reward"); ax[0].legend(); ax[0].grid(alpha=.3)
    ax[1].plot(np.arange(w - 1, len(log)), coll, color="tab:red")
    ax[1].set_ylabel("Tingkat tabrakan (%)"); ax[1].set_xlabel("Episode"); ax[1].grid(alpha=.3)
    fig.suptitle("Kurva pelatihan Q-learning - penghindar rintangan")
    fig.tight_layout(); fig.savefig(path, dpi=150); plt.close(fig)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--episodes", type=int, default=5000)
    p.add_argument("--alpha", type=float, default=0.1)
    p.add_argument("--gamma", type=float, default=0.95)
    p.add_argument("--seed", type=int, default=0)
    a = p.parse_args()

    os.makedirs("hasil", exist_ok=True)
    Q, log = train(a.episodes, a.alpha, a.gamma, seed=a.seed)
    np.save("hasil/qtable.npy", Q)
    np.savetxt("hasil/log_training.csv", log, delimiter=",", fmt="%.3f",
               header="episode,total_reward,langkah,tabrakan,epsilon", comments="")
    save_plot(log, "hasil/kurva_reward.png")
    export_header(Q, "hasil/qtable.h")
    print("\nSelesai. File tersimpan di folder hasil/ :")
    print("  qtable.npy, qtable.h, kurva_reward.png, log_training.csv")
    print("Salin hasil/qtable.h ke folder firmware/rl_robot_esp32/ lalu upload ke ESP32.")
