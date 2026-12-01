"""Create publication-ready SVG figures from the saved Phase 3 results."""

import argparse
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
INK = "#15223a"
BLUE = "#155d93"
GOLD = "#a85020"

plt.rcParams.update({
    "svg.hashsalt": "sponsorgraph-phase3",
    "svg.fonttype": "none",
    "font.family": "DejaVu Sans",
    "font.size": 11,
    "text.color": INK,
    "axes.labelcolor": INK,
    "xtick.color": INK,
    "ytick.color": INK,
    "axes.spines.right": False,
    "axes.spines.top": False,
})


def save(fig, path):
    fig.savefig(path, bbox_inches="tight", metadata={"Date": None})
    plt.close(fig)
    path = Path(path)
    if path.suffix == ".svg":
        lines = path.read_text(encoding="utf-8").splitlines()
        path.write_text("\n".join(line.rstrip() for line in lines) + "\n", encoding="utf-8")


def rank_ranges(results, target):
    joint = results["pilot_joint_all_prospects"]
    ranks = joint["bounds"]
    ids = sorted(ranks, key=lambda org: (joint["nominal_ranks"][org], org))
    fig, (ax, bx) = plt.subplots(1, 2, figsize=(9.5, 8.3), sharey=True, layout="constrained")
    bx.axvspan(0.7, 5.5, color="#d8ebf5", zorder=0, label="Top-five ranks, ties included")
    for index, org in enumerate(ids):
        low, high = ranks[org]["score"]
        ax.hlines(index, low, high, linewidth=2, color=BLUE)
        ax.plot(joint["nominal_scores"][org], index, "o", markersize=4, color=GOLD)
        low, high = ranks[org]["rank"]
        bx.hlines(index, low, high, linewidth=2, color=BLUE)
        bx.plot(joint["nominal_ranks"][org], index, "o", markersize=4, color=GOLD)
    ax.set_yticks(range(len(ids)), labels=ids, fontsize=9)
    ax.invert_yaxis()
    ax.set(xlim=(0, 1), xlabel="Attainable fit score")
    bx.set(xticks=[1, 5, 10, 15, 20, 25], xlim=(0.7, 25.5), xlabel="Attainable competition rank")
    for axis in (ax, bx):
        axis.grid(axis="x", alpha=0.24)
        axis.spines["left"].set_visible(False)
        axis.tick_params(axis="y", length=0)
    ax.plot([], [], "o", color=GOLD, label="Nominal score or rank")
    ax.legend(loc="upper center", bbox_to_anchor=(.5, -0.048), frameon=False, fontsize=9)
    bx.legend(loc="upper center", bbox_to_anchor=(.5, -0.048), frameon=False, fontsize=9)
    fig.suptitle("InnovateATL fit under joint utility uncertainty", fontweight="bold")
    save(fig, target)


def budget_performance(results, target):
    fig, (ax, bx) = plt.subplots(2, 1, figsize=(7.8, 7.1), layout="constrained")
    comparisons = results["pilot"]["comparisons"]
    styles = {
        "density": ("Marginal gain per minute", BLUE, "o"),
        "greedy": ("Greedy marginal gain", "#65568d", "s"),
        "endpoint": ("One-at-a-time rank sensitivity", GOLD, "^"),
        "range": ("Largest utility range", "#24735b", "D"),
        "random_10_seeds": ("Random, mean of 10 seeds", "#59616e", "x"),
    }
    for key, (label, color, marker) in styles.items():
        x = [row["budget"] for row in comparisons]
        spans = [row["strategies"][key]["rank_span_reduction"] for row in comparisons]
        ax.plot(x, [entry["mean"] for entry in spans], label=label, color=color, marker=marker)
        if key == "density":
            ax.fill_between(x, [entry["min"] for entry in spans], [entry["max"] for entry in spans],
                            alpha=.12, color=color, label="Gain/minute range across test worlds")
        bx.plot(x, [row["strategies"][key]["membership_ambiguity_reduction"]["mean"] for row in comparisons],
                color=color, marker=marker)
    for axis in (ax, bx):
        axis.set_xticks(x)
        axis.grid(axis="y", alpha=0.22)
        axis.set_ylim(bottom=0)
    ax.set_ylabel("Reduction in summed rank spans")
    bx.set(xlabel="Hypothetical research budget (minutes)", ylabel="Prospects with resolved\ntop-five membership")
    ax.legend(loc="upper left", fontsize=8.5, frameon=False)
    fig.suptitle("InnovateATL research plans across 12 hypothetical resolution worlds", fontweight="bold")
    save(fig, target)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, default=ROOT / "docs" / "phase3-results.json")
    parser.add_argument("--out", type=Path, default=ROOT / "docs" / "figures")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    data = json.loads(args.results.read_text(encoding="utf-8"))
    rank_ranges(data, args.out / "phase3-rank-ranges.svg")
    budget_performance(data, args.out / "phase3-budget-performance.svg")
