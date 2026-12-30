"""Shared chart style (PNG): one fixed, colour-blind-checked palette."""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

SERIES = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
TEXT, TEXT2, GRID = "#191919", "#666666", "#e6e6e6"

plt.rcParams.update({
    "figure.dpi": 150, "savefig.dpi": 150, "savefig.bbox": "tight",
    "font.size": 10, "axes.titlesize": 11, "axes.titleweight": "normal",
    "axes.edgecolor": GRID, "axes.labelcolor": TEXT2, "xtick.color": TEXT2, "ytick.color": TEXT2,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6,
    "axes.spines.top": False, "axes.spines.right": False,
    "legend.frameon": False, "lines.linewidth": 1.6,
})


def save(fig, path) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, facecolor="white")
    plt.close(fig)


def title(ax, main: str) -> None:
    """Short descriptive panel title; explanations belong in the caption."""
    ax.set_title(main, loc="left", color=TEXT, pad=6)


def signed(x: float, spec: str = "+.2f") -> str:
    """Format a number with a true minus sign (U+2212) for chart labels."""
    return format(x, spec).replace("-", "\u2212")


def mark_events(ax, events, y=0.98) -> None:
    for d, label in events:
        ax.axvline(d, color=TEXT2, lw=0.8, ls=":")
        ax.text(d, y, " " + label, transform=ax.get_xaxis_transform(), va="top", fontsize=8, color=TEXT2)
