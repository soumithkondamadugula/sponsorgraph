"""Run reproducible robustness and baseline comparisons on fictional data."""

import argparse
from importlib.metadata import version
import json
from pathlib import Path
import platform

from sponsorgraph.decision import prepare_decision
from sponsorgraph.ingest import load_dataset


def summarize(report):
    return {
        "nominal_leaders": report["nominal_winners"],
        "nominal_leaders_top_rank_share": report["nominal_winner_mass"],
        "sampling_error": report["mc_uncertainty"]["nominal_winner_mass"],
        "expected_ranks": {row["name"]: row["expected_rank"] for row in report["alternatives"]},
    }


def experiment(*, quick=False):
    dataset, _ = load_dataset(Path(__file__).with_name("synthetic.json"))
    decision = prepare_decision(dataset, "demo")
    runs = []
    for scenario in ("low", "center", "high"):
        for concentration in (12, 60):
            report = decision.robustness(scenario=scenario, concentration=concentration,
                                         draws=30 if quick else 5000, seed=23)
            runs.append({"utility_scenario": scenario, "concentration": concentration,
                         "draws": report["draws"], "seed": 23, **summarize(report)})

    convergence = []
    for draws in ((30, 100) if quick else (500, 10000)):
        for seed in (7, 23, 101):
            report = decision.robustness(draws=draws, seed=seed)
            convergence.append({"draws": draws, "seed": seed, **summarize(report)})

    return {
        "dataset_kind": dataset.kind,
        "environment": {"python": platform.python_version(), "numpy": version("numpy")},
        "nominal": [
            {key: row[key] for key in ("organization", "rank", "priority_score", "assessed_weight_share")}
            for row in decision.explain()
        ],
        "baselines": decision.baselines(),
        "top_2_research_priorities": decision.research_priorities(top_k=2),
        "utility_and_weight_scenarios": runs,
        "monte_carlo_convergence_center_concentration_30": convergence,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--quick", action="store_true", help="run only small smoke-test simulations")
    args = parser.parse_args()
    print(json.dumps(experiment(quick=args.quick), indent=2, allow_nan=False))
