"""
export_qtable.py - Mengubah Q-table (.npy) menjadi header C (qtable.h) untuk ESP32.

Pakai:  python export_qtable.py hasil/qtable.npy hasil/qtable.h
"""
import sys
import numpy as np
from robot_env import N_STATES, N_ACTIONS, ACTION_NAMES


def export_header(Q, path):
    lines = [
        "// File dibuat otomatis oleh export_qtable.py - jangan diedit manual",
        f"// State = kiri*9 + depan*3 + kanan  (0=DEKAT, 1=SEDANG, 2=JAUH)",
        f"// Aksi  = {', '.join(f'{i}:{n}' for i, n in enumerate(ACTION_NAMES))}",
        "#pragma once",
        f"#define N_STATES {N_STATES}",
        f"#define N_ACTIONS {N_ACTIONS}",
        "",
        "float Q_INIT[N_STATES][N_ACTIONS] = {",
    ]
    for s in range(N_STATES):
        row = ", ".join(f"{v:9.3f}f" for v in Q[s])
        best = ACTION_NAMES[int(np.argmax(Q[s]))]
        lines.append(f"  {{{row}}},  // s={s:2d} -> {best}")
    lines.append("};\n")
    with open(path, "w") as f:
        f.write("\n".join(lines))


if __name__ == "__main__":
    src = sys.argv[1] if len(sys.argv) > 1 else "hasil/qtable.npy"
    dst = sys.argv[2] if len(sys.argv) > 2 else "hasil/qtable.h"
    export_header(np.load(src), dst)
    print("Ditulis:", dst)
