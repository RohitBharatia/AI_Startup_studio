"""Before / after figure of one game (proposal, Section 5 "Inspectable output")."""
from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

from .play import GameRecord

COLORS = {
    "alive": "#6aa84f",
    "protected": "#3d85c6",
    "removed": "#cc0000",
    "chance": "#8e44ad",
    "secondary": "#e69138",
}
LABELS = {
    "alive": "alive",
    "protected": "protected",
    "removed": "removed by attacker",
    "chance": "lost by chance",
    "secondary": "lost in cascade",
}


def _layout(net):
    """Two rows: first group (plants) on top, second group (pollinators) below."""
    order = list(dict.fromkeys(net.groups))
    pos = {}
    for row, grp in enumerate(order):
        members = [v for v in range(net.n) if net.groups[v] == grp]
        for k, v in enumerate(members):
            pos[v] = ((k + 0.5) / len(members), 1.0 - row)
    return pos, order


def _status(rec: GameRecord, v: int) -> str:
    bit = 1 << v
    if rec.final.protected & bit:
        return "protected"
    if rec.removed & bit:
        return "removed"
    if rec.chance_lost & bit:
        return "chance"
    if rec.secondary & bit:
        return "secondary"
    return "alive"


def plot_game(rec: GameRecord, path: str, labels: bool = True):
    net = rec.game.net
    pos, groups = _layout(net)
    fig, axes = plt.subplots(1, 2, figsize=(14, 5.5))
    for ax, after in zip(axes, (False, True)):
        alive = rec.final.alive if after else net.full_mask
        for u, v in net.edges():
            both = (alive >> u) & 1 and (alive >> v) & 1
            (x1, y1), (x2, y2) = pos[u], pos[v]
            ax.plot([x1, x2], [y1, y2], color="#888" if both else "#ddd",
                    lw=1.0 if both else 0.6, ls="-" if both else ":", zorder=1)
        for v in range(net.n):
            st = _status(rec, v) if after else "alive"
            x, y = pos[v]
            ax.scatter(x, y, s=60 + 25 * net.degree(v), color=COLORS[st], zorder=2,
                       edgecolors="black" if st == "protected" else "white", linewidths=1.5,
                       marker="X" if st in ("removed", "chance") else "o")
            if labels:
                ax.text(x, y + (0.09 if y > 0.5 else -0.09), net.names[v], fontsize=7,
                        ha="center", va="bottom" if y > 0.5 else "top", rotation=30)
        ax.set_xlim(-0.05, 1.05)
        ax.set_ylim(-0.45, 1.45)
        ax.set_yticks([0, 1])
        ax.set_yticklabels(list(reversed(groups)) if len(groups) == 2 else [])
        ax.set_xticks([])
        for side in ("top", "right", "bottom"):
            ax.spines[side].set_visible(False)
        ax.set_title("Before" if not after else
                     f"After: {rec.final.alive.bit_count()}/{net.n} survive  (U = {rec.payoff:.2f})")
    handles = [Line2D([], [], marker="X" if k in ("removed", "chance") else "o", ls="",
                      color=c, markersize=9, label=LABELS[k]) for k, c in COLORS.items()]
    fig.legend(handles=handles, loc="lower center", ncol=5, frameon=False)
    fig.suptitle(f"{rec.attacker} attacker vs {rec.defender} defender   "
                 f"(kA={rec.game.cfg.attacker_budget}, kD={rec.game.cfg.defender_budget}, "
                 f"p={rec.game.cfg.p_chance}, seed={rec.seed})")
    fig.tight_layout(rect=(0, 0.07, 1, 1))
    fig.savefig(path, dpi=120)
    plt.close(fig)
    return path
