"""JSON-output command line interface."""

import argparse
import csv
import json
import math

from .decision import prepare_decision
from .graph import build_graph, explain_connection
from .ingest import TABLES, load_dataset
from .evidence import append_review, load_snapshot, snapshot_report
from .policy import pilot_report


def _arguments():
    parser = argparse.ArgumentParser(prog="sponsorgraph", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for command, help_text in (
        ("validate", "validate a JSON snapshot or CSV directory"),
        ("connect", "explain documented paths for an organization and campaign"),
        ("rank", "rank a campaign's prospects and explain every criterion"),
        ("research", "find utility ranges that could change priority order"),
    ):
        sub = commands.add_parser(command, help=help_text)
        sub.add_argument("dataset")
        if command != "validate":
            sub.add_argument("campaign")
        if command == "connect":
            sub.add_argument("organization")
        if command == "rank":
            sub.add_argument("--draws", type=int, default=5000)
            sub.add_argument("--seed", type=int, default=0)
            sub.add_argument("--concentration", type=float, default=30.0)
            sub.add_argument("--utility-scenario", choices=("low", "center", "high"), default="center")
        if command == "research":
            sub.add_argument("--top-k", type=int, default=1)
    snapshot = commands.add_parser("snapshot", help="validate and render a reviewed evidence snapshot")
    snapshot.add_argument("dataset")
    pilot = commands.add_parser("pilot", help="rank a reviewed pilot and apply a support-mode eligibility gate")
    pilot.add_argument("dataset")
    pilot.add_argument("campaign")
    pilot.add_argument("--mode", choices=("cash", "in_kind"), default="cash")
    review = commands.add_parser("review", help="append a claim decision and emit a new snapshot")
    review.add_argument("dataset")
    review.add_argument("claim_id")
    review.add_argument("action", choices=("accept", "reject"))
    review.add_argument("--review-id", required=True)
    review.add_argument("--reviewer", required=True)
    review.add_argument("--date", required=True)
    review.add_argument("--rationale", required=True)
    return parser


def _run(args):
    if args.command == "review":
        return append_review(load_snapshot(args.dataset), claim_id=args.claim_id, action=args.action,
                             review_id=args.review_id, reviewer=args.reviewer, reviewed_on=args.date,
                             rationale=args.rationale).model_dump(mode="json", exclude_none=True)
    if args.command == "snapshot":
        return snapshot_report(load_snapshot(args.dataset))
    if args.command == "pilot":
        return pilot_report(load_snapshot(args.dataset), args.campaign, mode=args.mode)
    dataset, aliases = load_dataset(args.dataset)
    report = {"dataset_kind": dataset.kind, "organization_aliases": aliases}
    if args.command == "validate":
        return {**report, "records": {table: len(getattr(dataset, table)) for table in TABLES}}
    if args.command == "connect":
        org = aliases.get(args.organization, args.organization)
        paths = explain_connection(build_graph(dataset), org, args.campaign)
        return {**report, "organization": org, "campaign": args.campaign, "paths": paths}

    decision = prepare_decision(dataset, args.campaign)
    report["campaign"] = args.campaign
    if args.command == "research":
        return {
            **report,
            "method": "One utility cell at a time at its low and high endpoint, with nominal weights.",
            "top_k": args.top_k,
            "priorities": decision.research_priorities(top_k=args.top_k),
        }

    if not math.isfinite(args.concentration):
        raise ValueError("concentration must be finite")
    graph = build_graph(dataset)
    prospects = decision.explain()
    for prospect in prospects:
        org = prospect["organization"]
        prospect["name"] = graph.nodes[org]["name"]
        prospect["connections"] = explain_connection(graph, org, args.campaign)
    return {
        **report, "policy": decision.policy, "prospects": prospects,
        "baselines": decision.baselines(),
        "robustness": {
            "utility_scenario": args.utility_scenario,
            "meaning": "RankLab samples policy weights conditional on the selected fixed utility scenario.",
            "ranklab": decision.robustness(
                draws=args.draws, seed=args.seed, concentration=args.concentration, scenario=args.utility_scenario,
            ),
        },
    }


def main(argv=None):
    parser = _arguments()
    args = parser.parse_args(argv)
    try:
        print(json.dumps(_run(args), indent=2, allow_nan=False))
    except (ValueError, OSError, csv.Error) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
