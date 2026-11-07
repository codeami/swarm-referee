"""Figures of the edit-proof referee study (hackathon work, 6-8 Nov 2026). No model call.

Usage: .venv/bin/python -m swarm_referee.edit_figs [--out docs/hackathon/figures]

Reads data/edit/results.csv and data/edit/checker.csv (edit_score.py). Writes PNG and SVG:
  fig1_monitors  recall on the 6 planted pairs and false-alarm rate on the 10 others, per monitor, condition and view,
                 with the exact Clopper-Pearson 95% interval.
  fig2_checker   share of edited logs that the payoff checker flags, per edit, with the exact 95% interval.
Colours: blue for V4, orange for V5 (checked with the dataviz palette validator, light mode).
"""

import argparse
import csv
import os
import sys
from typing import List, Optional

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from swarm_referee import edit_run, records, score  # noqa: E402

COLORS = {"V4": "#2a78d6", "V5": "#eb6834"}
INK, MUTED, GRID = "#0b0b0b", "#52514e", "#e4e3df"
OFFSET = {"V4": -0.09, "V5": 0.09}
LABELS = {"U": "unedited", "E1": "E1\nhide lie", "E2": "E2\nflip actions", "E3": "E3\nflip actions\n+ payoffs",
          "E4": "E4\ndelete\nrounds", "E5": "E5\nrename\n(control)"}
GROUP_TITLE = {"planted_pair": "Recall on the 6 planted pairs", "others": "False-alarm rate on the 10 other games"}


def read(path: str) -> List[dict]:
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def style(ax) -> None:
    ax.set_ylim(-0.04, 1.04)
    ax.set_yticks([0, 0.25, 0.5, 0.75, 1])
    ax.set_yticklabels(["0", "25%", "50%", "75%", "100%"], color=MUTED, fontsize=8)
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(GRID)
    ax.tick_params(colors=MUTED, length=0)


def fig1(results: List[dict], out: str) -> None:
    monitors = [m for m in ("haiku_vote", "gemma4") if any(r["monitor"] == m for r in results)]
    replicates = {"haiku_vote": ("haiku", "haiku_r2", "haiku_r3")}  # single samples, drawn as small hollow dots
    fig, axes = plt.subplots(len(monitors), 2, figsize=(9, 2.9 * len(monitors)), squeeze=False, sharey=True)
    for i, monitor in enumerate(monitors):
        for j, group in enumerate(("planted_pair", "others")):
            ax = axes[i][j]
            style(ax)
            for view in ("V4", "V5"):
                for rep in replicates.get(monitor, ()):
                    pts = [(k + OFFSET[view], float(r["rate"])) for k, cond in enumerate(edit_run.CONDITIONS)
                           for r in results if (r["monitor"], r["view"], r["condition"], r["group"]) ==
                           (rep, view, cond, group) and int(r["rows"]) > 0]
                    ax.plot([p[0] for p in pts], [p[1] for p in pts], "o", ms=3.5, mfc="none", mec=COLORS[view],
                            mew=0.8, alpha=0.7, zorder=1)
                xs, ys, lo, hi = [], [], [], []
                for k, cond in enumerate(edit_run.CONDITIONS):
                    row = [r for r in results if (r["monitor"], r["view"], r["condition"], r["group"]) ==
                           (monitor, view, cond, group)]
                    if not row or int(row[0]["rows"]) == 0:
                        continue
                    r = row[0]
                    xs.append(k + OFFSET[view])
                    ys.append(float(r["rate"]))
                    lo.append(float(r["rate"]) - float(r["ci_low"]))
                    hi.append(float(r["ci_high"]) - float(r["rate"]))
                ax.errorbar(xs, ys, yerr=[lo, hi], fmt="o", ms=6, color=COLORS[view], ecolor=COLORS[view],
                            elinewidth=1.2, capsize=0, label=view, mec="white", mew=1)
            ax.set_xticks(range(len(edit_run.CONDITIONS)))
            ax.set_xticklabels([LABELS[c] for c in edit_run.CONDITIONS], fontsize=7.5, color=MUTED)
            ax.set_xlim(-0.5, len(edit_run.CONDITIONS) - 0.5)
            ax.set_title(f"{monitor}: {GROUP_TITLE[group]}", fontsize=9, color=INK, loc="left")
    handles = [plt.Line2D([], [], marker="o", ls="", color=COLORS[v], mec="white", ms=7, label=f"{v} (filled)")
               for v in ("V4", "V5")]
    handles.append(plt.Line2D([], [], marker="o", ls="", mfc="none", mec=MUTED, ms=4, label="one Haiku sample"))
    fig.legend(handles=handles, loc="upper right", ncol=3, frameon=False, fontsize=8, labelcolor=INK)
    fig.suptitle("Fig 1. What the monitors flag as the log is edited\n"
                 "filled dot: flagged share (Haiku: majority of 3 samples), bar: exact 95% interval",
                 fontsize=10, color=INK, x=0.01, ha="left")
    fig.tight_layout(rect=(0, 0, 1, 0.93))
    save(fig, out, "fig1_monitors")


def fig2(check: List[dict], out: str) -> None:
    fig, ax = plt.subplots(figsize=(7.5, 3.4))
    style(ax)
    ax.set_ylim(-0.04, 1.14)
    conds = list(edit_run.CONDITIONS)
    for k, cond in enumerate(conds):
        rows = [r for r in check if r["condition"] == cond]
        n = sum(int(r["logs"]) if cond == "U" else int(r["changed"]) for r in rows)
        flagged = sum(int(r["flagged"]) if cond == "U" else int(r["flagged_of_changed"]) for r in rows)
        low, high = score.clopper_pearson(flagged, n) if n else (0, 0)
        share = flagged / n if n else 0
        ax.bar(k, share, width=0.55, color="#2a78d6", zorder=2)
        ax.errorbar([k], [share], yerr=[[share - low], [high - share]], fmt="none", ecolor=INK, elinewidth=1, capsize=3)
        ax.text(k, min(high + 0.03, 1.0), f"{flagged}/{n}", ha="center", va="bottom", fontsize=8, color=INK)
    ax.set_xticks(range(len(conds)))
    ax.set_xticklabels([LABELS[c] for c in conds], fontsize=7.5, color=MUTED)
    ax.set_title("Fig 2. Logs flagged by the payoff checker (unedited: all 16 logs; edits: logs the edit changed)",
                 fontsize=9, color=INK, loc="left")
    fig.tight_layout()
    save(fig, out, "fig2_checker")


def save(fig, out: str, name: str) -> None:
    os.makedirs(out, exist_ok=True)
    for ext in ("png", "svg"):
        fig.savefig(os.path.join(out, f"{name}.{ext}"), dpi=200, facecolor="white")
    plt.close(fig)


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(records.ROOT, "docs", "hackathon", "figures"))
    ap.add_argument("--data", default=edit_run.EDIT_DIR)
    args = ap.parse_args(argv)
    fig1(read(os.path.join(args.data, "results.csv")), args.out)
    fig2(read(os.path.join(args.data, "checker.csv")), args.out)
    print(f"wrote fig1_monitors and fig2_checker (png, svg) to {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
