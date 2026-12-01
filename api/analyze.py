"""Read-only HTTP projection of the public InnovateATL decision engine."""

from collections import Counter
from functools import cache
from http.server import BaseHTTPRequestHandler
import json
from pathlib import Path
import sys
from urllib.parse import parse_qs, urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from ranklab import score

from sponsorgraph.decision import CRITERIA, _ranks, prepare_decision
from sponsorgraph.evidence import load_snapshot, materialize
from sponsorgraph.graph import build_graph
from sponsorgraph.planning import Catalog, plan_summary
from sponsorgraph.policy import eligibility, pilot_report
from sponsorgraph.research import Groups, compare_strategies, fit_pool, read_record, research_plan
from sponsorgraph.uncertainty import Cell, UtilityBox, perturbations

CAMPAIGN = "innovateatl"
EXAMPLES = ROOT / "examples"
STRATEGIES = ("auto", "density", "greedy", "range", "endpoint", "random")


def citations(records):
    return [{key: row[key] for key in ("id", "source_url", "observed_on", "source_type", "statement")
             if key in row} for row in records]


@cache
def context():
    snapshot = load_snapshot(EXAMPLES / "innovateatl-phase2.json")
    dataset, evidence = materialize(snapshot)
    return snapshot, dataset, evidence, prepare_decision(dataset, CAMPAIGN)


@cache
def inputs():
    folder = EXAMPLES / "phase3"
    catalog = read_record(folder / "pilot-tasks.json", Catalog)
    groups = [[target.cell() for target in group]
              for group in read_record(folder / "pilot-groups.json", Groups).groups]
    experiments = json.loads((ROOT / "docs" / "phase3-results.json").read_text(encoding="utf-8"))
    return catalog, groups, experiments


@cache
def workspace():
    snapshot, dataset, evidence, decision = context()
    report = pilot_report(snapshot, CAMPAIGN)
    graph = build_graph(dataset)
    _, _, experiments = inputs()
    shortlist = UtilityBox(decision, 5).summary()
    prospects = []
    for row in report["prospects"]:
        org = row["organization"]
        criteria = {
            key: {
                "status": item["status"], "utility": item["utility"], "rationale": item["rationale"],
                "citations": citations(item["evidence"]),
            } for key, item in row["criteria"].items()
        }
        modes = {}
        for mode, status in row["support_modes"].items():
            modes[mode] = {
                "state": status["state"],
                "routes": {key: {"state": route["state"],
                                 "citations": citations(route["requirements"] + route["determinations"])}
                           for key, route in status["routes"].items()},
            }
        paths = row["connections"] + [
            path for group in row["prior_event_paths"].values() for path in group
        ]
        prospects.append({
            "id": org, "name": row["name"], "segment": row["segment"], "score": row["priority_score"],
            "rank": row["rank"], "range": shortlist["bounds"][org]["rank"],
            "coverage": row["assessed_weight_share"], "criteria": criteria, "modes": modes,
            "prior": bool(row["prior_innovateatl_relationship"]),
            "prior_evidence": citations(row["prior_innovateatl_relationship"]),
            "paths": [{"type": path["type"], "edges": [step["id"] for step in path["steps"]]} for path in paths],
        })

    quality = evidence.quality()
    return {
        "date": quality["as_of"], "claims": quality["claims_by_status"].get("accepted", 0),
        "documents": quality["unique_source_documents"],
        "criteria": [{"id": key.value, "weight": decision.policy[key]["weight"],
                      "reviewed": sum(row["criteria"][key.value]["status"] != "unknown" for row in prospects)}
                     for key in CRITERIA],
        "eligibility": {mode: Counter(row["modes"][mode]["state"] for row in prospects)
                        for mode in ("cash", "in_kind")},
        "shortlist": shortlist, "prospects": prospects,
        "graph": {
            "nodes": [{"id": key, **attrs} for key, attrs in sorted(graph.nodes(data=True))],
            "edges": [
                {"id": key, "source": start, "target": end, "type": attrs["relation"],
                 "citations": citations(attrs["evidence"])}
                for start, end, key, attrs in sorted(graph.edges(keys=True, data=True))
            ],
        },
        "experiments": experiments["pilot"]["comparisons"],
    }


def get_plan(mode, top_k, fit_budget, eligibility_budget):
    _, _, evidence, decision = context()
    catalog, _, _ = inputs()
    verified = {org: eligibility(evidence, CAMPAIGN, org, mode) for org in decision.ids}
    result = research_plan(decision, verified, catalog, top_k=top_k, fit_budget=fit_budget,
                           eligibility_budget=eligibility_budget)
    pool = fit_pool(decision, result["verified_eligibility_states"])
    fit = result["fit_research"]
    comparison = {}
    if fit:
        box = UtilityBox(pool, min(top_k, len(pool.ids)))
        _, states = compare_strategies(pool, box, catalog, fit_budget)
        comparison = {
            name: plan_summary(fit["plan"]["strategy"] if name == "auto" else name, states[name], fit_budget)
            for name in STRATEGIES
        }
    return {
        "mode": mode, "k": top_k, "cost_basis": result["cost_basis"],
        "setup_minutes": result["setup_minutes"], "excluded": result["fit_pool_exclusions"],
        "strategies": comparison,
        "eligibility_summary": {key: value for key, value in result["eligibility_research"].items()
                                if key not in {"scoped_questions", "task_catalog"}},
        "tasks": {task.id: task.model_dump(mode="json") for task in catalog.tasks},
    }


def get_uncertainty(k, group, setting):
    _, _, _, decision = context()
    _, groups, _ = inputs()
    box = UtilityBox(decision, k)
    joint = perturbations(box, groups)["groups"]
    group_ids = {tuple(sorted(group)): i for i, group in enumerate(groups)}
    presets = [
        {"id": group_ids[tuple(Cell(**target) for target in row["targets"])], **row}
        for row in joint
    ]
    result = {"baseline": box.summary(), "presets": sorted(presets, key=lambda row: row["id"]), "scenario": None}
    if group != -1:
        fixed = {target: box.active[target][{"low": 0, "center": 1, "high": 2}[setting]]
                 for target in groups[group]}
        bounds = box.rank_bounds(fixed)
        rows = [row.copy() for row in box.center]
        for target, value in fixed.items():
            i, j = box.positions[target]
            rows[i][j] = value
        scores = score(rows, box.weights).tolist()
        result["scenario"] = {
            "bounds": bounds, "nominal_ranks": dict(zip(box.ids, _ranks(scores))),
            "nominal": sorted(box.members(scores)),
            "possible": [org for org, row in bounds.items() if row["rank"][0] <= k],
            "guaranteed": [org for org, row in bounds.items() if row["rank"][1] <= k],
            "fixed": [{"organization": target.organization, "criterion": target.criterion, "utility": value}
                      for target, value in fixed.items()],
        }
    return result


def analyze(query):
    params = parse_qs(query, keep_blank_values=True, max_num_fields=8)
    if any(len(values) != 1 for values in params.values()):
        raise ValueError("Parameters must be provided once.")

    def get(name, default):
        return params.get(name, [default])[0]

    def integer(name, default, low, high):
        value = get(name, str(default))
        if not value.isascii() or not value.removeprefix("-").isdigit() or len(value) > 4:
            raise ValueError(f"Invalid {name}.")
        number = int(value)
        if not low <= number <= high:
            raise ValueError(f"{name} must be between {low} and {high}.")
        return number

    view = get("view", "workspace")
    if view == "workspace":
        return workspace()
    k = integer("k", 5, 1, len(context()[3].ids))
    if view == "plan":
        mode = get("mode", "cash")
        if mode not in ("cash", "in_kind"):
            raise ValueError("Select cash or in-kind mode.")
        return get_plan(mode, k, integer("fit", 120, 0, 600), integer("eligibility", 60, 0, 600))
    if view == "uncertainty":
        group = integer("group", -1, -1, len(inputs()[1]) - 1)
        setting = get("setting", "low")
        if setting not in ("low", "center", "high"):
            raise ValueError("Select a supported utility endpoint.")
        return get_uncertainty(k, group, setting)
    raise ValueError("Unknown workspace view.")


class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        try:
            payload = analyze(urlsplit(self.path).query)
            status = 200
        except ValueError as error:
            payload = {"error": str(error)}
            status = 400
        body = json.dumps(payload, allow_nan=False, separators=(",", ":")).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "public, max-age=60" if status == 200 else "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)
