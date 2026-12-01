"""Evaluate the InnovateATL snapshot without network access or outcome labels."""

import argparse
from collections import Counter
from importlib.metadata import version
import json
from pathlib import Path
import platform
import statistics
from time import perf_counter

from ranklab import score

from sponsorgraph.decision import CRITERIA, _ranks, prepare_decision
from sponsorgraph.evidence import document_url, load_snapshot, materialize
from sponsorgraph.policy import pilot_report

PILOT = Path(__file__).with_name("innovateatl-phase2.json")


def coverage_adjusted_matrix(decision):
    """Keep assessed centers. Stress unknown cells at their lower policy bound."""
    return [[cell["utility"]["low" if cell["status"] == "unknown" else "center"]
             for cell in row] for row in decision.cells]


def compare_ranks(reference, alternative, k):
    first = {org for org, rank in reference.items() if rank <= k}
    second = {org for org, rank in alternative.items() if rank <= k}
    return {
        "top_k": sorted(second, key=lambda org: (alternative[org], org)),
        "top_k_overlap": len(first & second),
        "top_k_jaccard": len(first & second) / len(first | second),
        "mean_absolute_rank_shift": statistics.mean(abs(rank - alternative[org]) for org, rank in reference.items()),
    }


def graph_signal(prospect):
    """Check documented prior-event familiarity and whether a path adds a new source URL."""
    used_urls = {
        document_url(source["source_url"])
        for criterion in prospect["criteria"].values() for source in criterion["evidence"]
    }
    history = [path for paths in prospect["prior_event_paths"].values() for path in paths]
    direct = [path for path in history if path["type"] == "documented_link"]
    indirect = [path for path in history if path["type"] == "partner_connection"]
    prior_paths = direct + indirect
    independent_path = any(
        all(any(document_url(source["source_url"]) not in used_urls for source in step["evidence"])
            for step in path["steps"]) for path in prior_paths
    )
    return {
        "direct_prior_event_link": bool(direct),
        "partner_path_to_prior_event": bool(indirect),
        "path_has_separate_citations": independent_path,
    }


def evaluation(path=PILOT, *, quick=False, timings=False, top_k=5):
    snapshot = load_snapshot(path)
    dataset, evidence = materialize(snapshot)
    campaign = "innovateatl"
    report = pilot_report(snapshot, campaign)
    decision = prepare_decision(dataset, campaign)
    prospects = report["prospects"]
    for row in prospects:
        row["segment"] = row["segment"] or "unclassified"
    ranks = {row["organization"]: row["rank"] for row in prospects}
    if not 1 <= top_k <= len(ranks):
        raise ValueError("top_k outside prospect range")

    comparisons = {
        name: compare_ranks(ranks, result["ranks"], top_k)
        for name, result in decision.baselines().items()
    }
    lower = dict(zip(decision.ids, _ranks(score(coverage_adjusted_matrix(decision), decision.weights).tolist())))
    comparisons["unknown_lower_bound"] = compare_ranks(ranks, lower, top_k)
    graph = {row["organization"]: graph_signal(row) for row in prospects}
    prior_ranks = dict(zip(decision.ids, _ranks([int(graph[org]["direct_prior_event_link"]) for org in decision.ids])))
    comparisons["graph_only_prior_familiarity"] = compare_ranks(ranks, prior_ranks, top_k)
    comparisons["graph_only_prior_familiarity"]["note"] = (
        "A binary diagnostic with ties included. It is not an actionable ranking."
    )

    priorities = decision.research_priorities(top_k=top_k)
    runs = {}
    for scenario in ("low", "center", "high"):
        result = decision.robustness(draws=50 if quick else 5000, seed=23, scenario=scenario)
        runs[scenario] = {
            "nominal_winners": result["nominal_winners"],
            "nominal_winner_mass": result["nominal_winner_mass"],
            "sampling_error": result["mc_uncertainty"]["nominal_winner_mass"],
            "draws": result["draws"],
        }
    results = {
        "environment": {"python": platform.python_version(), "numpy": version("numpy")},
        "prospect_count": len(prospects),
        "weighted_shortlist_before_eligibility": [org for org, rank in ranks.items() if rank <= top_k],
        "comparisons": comparisons,
        "criterion_coverage": {
            key.value: sum(row["criteria"][key.value]["status"] != "unknown" for row in prospects)
            for key in CRITERIA
        },
        "coverage_by_cohort": {
            cohort: statistics.mean(row["assessed_weight_share"] for row in prospects if row["cohort"] == cohort)
            for cohort in sorted({row["cohort"] for row in prospects})
        },
        "coverage_by_segment": {
            segment: {
                "prospects": sum(row["segment"] == segment for row in prospects),
                "mean_assessed_weight_share": statistics.mean(
                    row["assessed_weight_share"] for row in prospects if row["segment"] == segment
                ),
                "policy_top_k": sum(row["segment"] == segment and ranks[row["organization"]] <= top_k
                                    for row in prospects),
                "unknown_lower_bound_top_k": sum(
                    row["segment"] == segment and lower[row["organization"]] <= top_k for row in prospects
                ),
            } for segment in sorted({row["segment"] or "unclassified" for row in prospects})
        },
        "coverage_by_prospect": {row["organization"]: row["assessed_weight_share"] for row in prospects},
        "eligibility": {mode: dict(Counter(row["support_modes"][mode]["state"] for row in prospects))
                        for mode in ("cash", "in_kind")},
        "actionable_shortlist": report["actionable_shortlist"],
        "official_routes_documented": sum(any(claim["kind"] == "route" and claim["status"] == "accepted"
                                             for claim in row["supplemental_evidence"]) for row in prospects),
        "graph_feature_counts": {
            key: sum(features[key] for features in graph.values())
            for key in next(iter(graph.values()))
        },
        "graph_features": graph,
        "edges": len(dataset.relationships),
        "evidence_quality": evidence.quality(),
        "outcome_count": len(dataset.outcomes),
        "research_cells_changing_top_k": sum(any(row["changed_top_k_members"].values()) for row in priorities),
        "highest_endpoint_sensitivities": priorities[:5],
        "weight_simulation": runs,
    }
    if timings:
        targets = {
            "load_and_materialize": lambda: materialize(load_snapshot(path)),
            "full_pilot_report": lambda: pilot_report(snapshot, campaign),
            "endpoint_scan": lambda: decision.research_priorities(top_k=top_k),
            "robustness_5000": lambda: decision.robustness(draws=5000, seed=23),
        }
        results["performance_ms_median_of_five"] = {}
        for name, run in targets.items():
            samples = []
            for _ in range(5):
                start = perf_counter()
                run()
                samples.append((perf_counter() - start) * 1000)
            results["performance_ms_median_of_five"][name] = round(statistics.median(samples), 2)
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=PILOT)
    parser.add_argument("--top-k", type=int, default=5)
    parser.add_argument("--quick", action="store_true")
    parser.add_argument("--timings", action="store_true")
    args = parser.parse_args()
    print(json.dumps(evaluation(args.data, quick=args.quick, timings=args.timings, top_k=args.top_k),
                     indent=2, allow_nan=False))
