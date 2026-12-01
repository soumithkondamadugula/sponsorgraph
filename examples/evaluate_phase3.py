"""Reproduce interval analysis and hypothetical research-budget experiments."""

import argparse
from importlib.metadata import version
import json
from pathlib import Path
import platform
from random import Random
from statistics import mean, median
from time import perf_counter
import tracemalloc

from sponsorgraph.decision import CRITERIA, Decision
from sponsorgraph.planning import Catalog, choices_from_catalog, optimize
from sponsorgraph.research import (
    Groups, compare_strategies, fit_pool, joint_report, load_context, read_record, research_plan,
)
from sponsorgraph.uncertainty import UtilityBox

EXAMPLES = Path(__file__).resolve().parent
CASES = (("small", 6, 11), ("medium", 30, 23), ("large", 120, 47))
BUDGETS = (30, 60, 120)
WORLDS = 12


def synthetic(size, seed):
    rng = Random(seed)
    ids = [f"org-{i:03}" for i in range(size)]
    weights = (0.35, 0.25, 0.20, 0.12, 0.08)
    policy = {criterion: {"weight": weight} for criterion, weight in zip(CRITERIA, weights)}
    cells = []
    tasks = []
    for i, org in enumerate(ids):
        row = []
        for j, criterion in enumerate(CRITERIA):
            middle = round(rng.uniform(0.38, 0.72), 2)
            width = round(rng.uniform(0.05, 0.30), 2)
            row.append({"status": "assessed", "utility": {
                "low": max(0, middle - width), "center": middle, "high": min(1, middle + width),
            }})
            if j < 2:
                tasks.append({"id": f"t-{i:03}-{j}", "description": "Fictional evidence investigation.",
                              "minutes": rng.randint(5, 17), "dependencies": [f"g-{i % 4}"],
                              "fit": [{"organization": org, "criterion": criterion.value}]})
        cells.append(row)
    if size >= 8:
        for i in range(0, size - 1, 4):
            tasks.append({"id": f"bundle-{i:03}", "description": "Fictional shared-source research.",
                          "minutes": rng.randint(10, 23), "dependencies": [f"g-{i % 4}"],
                          "fit": [{"organization": org, "criterion": CRITERIA[0].value} for org in ids[i:i + 2]]})
    catalog = Catalog.model_validate({
        "cost_basis": "Synthetic investigation and setup minutes.",
        "setup_minutes": {f"g-{i}": cost for i, cost in enumerate((3, 7, 4, 6))},
        "tasks": tasks,
    })
    return Decision("synthetic", policy, ids, cells), catalog


def collective_fixture():
    """B needs all three 0.1 score gains to overtake A at 0.65."""
    policy = {criterion: {"weight": int(j < 3)} for j, criterion in enumerate(CRITERIA)}
    cells = [[{"status": "assessed", "utility": {"low": x, "center": x, "high": y}}
              for x, y in row] for row in ([(0.65, 0.65)] * 5, [(0.4, 0.7)] * 3 + [(0, 0)] * 2)]
    box = UtilityBox(Decision("triple", policy, ["a", "b"], cells), 1)
    group = [{"organization": "b", "criterion": criterion.value} for criterion in CRITERIA[:3]]
    groups = Groups.model_validate({"groups": [group]})
    decision = Decision("triple", policy, ["a", "b"], cells)
    result = joint_report(decision, 1, pairs=True, groups=groups)
    assert box.membership_bounds() == ({"a", "b"}, set())
    return result


def world_metrics(box, state, worlds):
    starting = box.rank_bounds()
    width = sum(row["rank"][1] - row["rank"][0] for row in starting.values())
    uncertain = len(box.summary()["ambiguous"])
    reductions = []
    for world in worlds:
        fixed = {cell: world[cell] for cell in state.targets}
        bounds = box.rank_bounds(fixed)
        span = sum(row["rank"][1] - row["rank"][0] for row in bounds.values())
        still_ambiguous = sum(row["rank"][0] <= box.top_k < row["rank"][1] for row in bounds.values())
        reductions.append((width - span, uncertain - still_ambiguous))

    def summarize(values):
        return {"min": min(values), "mean": round(mean(values), 4), "max": max(values)}

    span_changes, membership_changes = zip(*reductions)
    return {
        "coverage_points": state.points,
        "used_minutes": state.minutes,
        "tasks": list(state.ids),
        "resolved_targets": len(state.targets),
        "rank_span_reduction": summarize(span_changes),
        "membership_ambiguity_reduction": summarize(membership_changes),
    }


def scenario_values(box, seed):
    """Seeded endpoint stresses shared across every strategy; these are test worlds."""
    rng = Random(seed)
    worlds = [{cell: values[j] for cell, values in box.active.items()} for j in range(3)]
    worlds.extend({cell: values[rng.choice((0, 2))] for cell, values in box.active.items()}
                  for _ in range(WORLDS - 3))
    return worlds


def case_result(decision, catalog, *, budgets, top_k):
    box = UtilityBox(decision, top_k)
    worlds = scenario_values(box, 2026)
    comparisons = []
    for budget in budgets:
        info, strategies = compare_strategies(decision, box, catalog, budget)
        points = {cell: item["points"] for cell, item in info.items()}
        choices = choices_from_catalog(catalog, points)
        random_trials = [
            world_metrics(box, optimize(choices, points, catalog.setup_minutes, budget,
                                        strategy="random", seed=seed)[1], worlds)
            for seed in range(10)
        ]
        reports = {key: world_metrics(box, value, worlds) for key, value in strategies.items()
                   if key != "random"}
        reports["random_10_seeds"] = {
            key: round(mean(trial[key] for trial in random_trials), 4)
            for key in ("coverage_points", "used_minutes", "resolved_targets")
        }
        for metric in ("rank_span_reduction", "membership_ambiguity_reduction"):
            reports["random_10_seeds"][metric] = {
                "min": min(trial[metric]["min"] for trial in random_trials),
                "mean": round(mean(trial[metric]["mean"] for trial in random_trials), 4),
                "max": max(trial[metric]["max"] for trial in random_trials),
            }
        for row in reports.values():
            row["budget_utilization"] = round(row["used_minutes"] / budget, 4)
        comparisons.append({"budget": budget, "positive_tasks": len(choices), "strategies": reports})
    return {"shortlist": box.summary(), "comparisons": comparisons}


def profile_case(decision, catalog):
    box = UtilityBox(decision, 5)
    functions = {
        "construct_box_and_rank_bounds": lambda: UtilityBox(decision, 5).rank_bounds(),
        "plan_comparison": lambda: compare_strategies(decision, box, catalog, 120),
    }
    result = {}
    for name, run in functions.items():
        times = []
        for _ in range(5):
            start = perf_counter()
            run()
            times.append((perf_counter() - start) * 1000)
        tracemalloc.start()
        try:
            run()
            _, peak = tracemalloc.get_traced_memory()
        finally:
            tracemalloc.stop()
        result[name] = {"median_ms": round(median(times), 4), "python_peak_kib": round(peak / 1024, 2)}
    return result


def exact_audit():
    results = []
    for size in (4, 6, 8):
        for seed in range(10, 14):
            decision, catalog = synthetic(size, seed)
            catalog = catalog.model_copy(update={"tasks": catalog.tasks[:18]})
            box = UtilityBox(decision, 2)
            report = case_result(decision, catalog, budgets=(45,), top_k=box.top_k)["comparisons"][0]
            plans = report["strategies"]
            optimum = plans["auto"]["coverage_points"]
            density = plans["density"]["coverage_points"]
            results.append({
                "prospects": size, "seed": seed,
                "positive_tasks": report["positive_tasks"], "exact_points": optimum,
                "density_points": density, "density_ratio": round(density / optimum, 4) if optimum else 1,
            })
    return results


def run(*, quick=False, profile=False):
    pilot, verified, _ = load_context(EXAMPLES / "innovateatl-phase2.json", "innovateatl", ledger=True)
    catalog = read_record(EXAMPLES / "phase3" / "pilot-tasks.json", Catalog)
    groups = read_record(EXAMPLES / "phase3" / "pilot-groups.json", Groups)
    pool = fit_pool(pilot, {org: row["state"] for org, row in verified.items()})
    joint = joint_report(pilot, 5, pairs=not quick, groups=groups)
    witnesses = joint["perturbations"]["groups"]
    pairs = [row for row in witnesses if len(row["targets"]) == 2]
    pair_examples = pairs[:4]
    silent = next((row for row in pairs if row["all_singletons_silent"] and row not in pair_examples), None)
    if silent:
        pair_examples.append(silent)
    selected_groups = [row for row in witnesses if len(row["targets"]) > 2]
    joint["perturbations"]["groups"] = [*pair_examples, *selected_groups]
    joint["perturbations"]["retained_group_witnesses"] = len(pair_examples) + len(selected_groups)
    result = {
        "experiment_basis": "Hypothetical costs and fully resolved test cells. World means are descriptive stress-test summaries.",
        "environment": {"python": platform.python_version(), "numpy": version("numpy")},
        "known_collective_fixture": collective_fixture(),
        "pilot": case_result(pool, catalog, budgets=BUDGETS, top_k=5),
        "pilot_joint_all_prospects": joint,
        "pilot_eligibility": research_plan(pilot, verified, catalog, top_k=5, fit_budget=60,
                                           eligibility_budget=60)["eligibility_research"]["covered_targets"],
        "synthetic": {},
        "exact_audit": [] if quick else exact_audit(),
    }
    for name, size, seed in CASES[:1] if quick else CASES:
        decision, tasks = synthetic(size, seed)
        result["synthetic"][name] = case_result(decision, tasks, budgets=BUDGETS, top_k=5)
        if profile:
            result["synthetic"][name]["performance"] = profile_case(decision, tasks)
    if profile:
        result["pilot"]["performance"] = profile_case(pool, catalog)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--quick", action="store_true")
    parser.add_argument("--profile", action="store_true")
    args = parser.parse_args()
    print(json.dumps(run(quick=args.quick, profile=args.profile), indent=2, allow_nan=False))
