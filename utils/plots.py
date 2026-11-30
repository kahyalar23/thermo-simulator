"""T-s, P-v and comparison plots built from each cycle's real process paths."""
from __future__ import annotations

import matplotlib.pyplot as plt
import numpy as np

COLORS = ["#c8102e", "#1a73e8", "#e37400", "#188038", "#7b1fa2", "#00838f"]


def _dome(cycle):
    return cycle.saturation_dome() if hasattr(cycle, "saturation_dome") else None


def _finish(fig, ax, title, xlabel, ylabel, save_path, show):
    ax.set_title(title, fontsize=13, fontweight="bold")
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    ax.grid(alpha=0.3)
    ax.legend(fontsize=8, loc="best")
    fig.tight_layout()
    if save_path:
        fig.savefig(save_path, dpi=150)
    if show:
        plt.show()
    plt.close(fig)
    return fig


def plot_ts_diagram(cycle, title=None, save_path=None, show=False):
    fig, ax = plt.subplots(figsize=(8, 6))
    dome = _dome(cycle)
    if dome is not None:
        ax.plot(dome["s"], dome["T"] - 273.15, color="#888", lw=1, ls="--", label="Saturation dome")
    for i, (label, p) in enumerate(cycle.processes):
        ax.plot(p["s"], p["T"] - 273.15, color=COLORS[i % len(COLORS)], lw=2.2, label=label)
    s_all = np.concatenate([p["s"] for _, p in cycle.processes])
    T_all = np.concatenate([p["T"] for _, p in cycle.processes]) - 273.15
    ax.fill(s_all, T_all, color="orange", alpha=0.12, label=f"Net work  (η = {cycle.eta_th:.1%})")
    for k, st in cycle.states.items():
        ax.plot(st["s"], st["T_C"], "ko", ms=4)
        ax.annotate(k, (st["s"], st["T_C"]), textcoords="offset points", xytext=(6, 4), fontsize=10, fontweight="bold")
    return _finish(fig, ax, title or f"{type(cycle).__name__}: T-s diagram", "Entropy s [kJ/(kg·K)]",
                   "Temperature T [°C]", save_path, show)


def plot_pv_diagram(cycle, title=None, save_path=None, show=False):
    fig, ax = plt.subplots(figsize=(8, 6))
    dome = _dome(cycle)
    if dome is not None:
        ax.plot(dome["v"], dome["P"], color="#888", lw=1, ls="--", label="Saturation dome")
    for i, (label, p) in enumerate(cycle.processes):
        ax.plot(p["v"], p["P"], color=COLORS[i % len(COLORS)], lw=2.2, label=label)
    for k, st in cycle.states.items():
        ax.plot(st["v"], st["P"], "ko", ms=4)
        ax.annotate(k, (st["v"], st["P"]), textcoords="offset points", xytext=(6, 4), fontsize=10, fontweight="bold")
    ax.set_xscale("log")
    ax.set_yscale("log")
    return _finish(fig, ax, title or f"{type(cycle).__name__}: P-v diagram", "Specific volume v [m³/kg]",
                   "Pressure P [MPa]", save_path, show)


def plot_cycle_comparison(cycles, titles=None, save_path=None, show=False):
    titles = titles or [type(c).__name__ for c in cycles]
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(11, 4.2))
    eta = [c.eta_th * 100 for c in cycles]
    wnet = [c.results["w_net"] for c in cycles]
    a1.bar(titles, eta, color=COLORS[:len(cycles)])
    a1.set_ylabel("Thermal efficiency [%]")
    for i, v in enumerate(eta):
        a1.text(i, v + 0.5, f"{v:.1f}%", ha="center")
    a2.bar(titles, wnet, color=COLORS[:len(cycles)])
    a2.set_ylabel("Net work [kJ/kg]")
    for a in (a1, a2):
        a.grid(axis="y", alpha=0.3)
    fig.suptitle("Cycle comparison", fontweight="bold")
    fig.tight_layout()
    if save_path:
        fig.savefig(save_path, dpi=150)
    if show:
        plt.show()
    plt.close(fig)
    return fig
