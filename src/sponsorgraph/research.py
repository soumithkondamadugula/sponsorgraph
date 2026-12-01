"""Read-only orchestration for joint analysis and constrained research plans."""

from dataclasses import replace
from pathlib import Path
from typing import Literal

from pydantic import Field

from .decision import prepare_decision
from .evidence import load_snapshot, materialize
from .ingest import _json, load_dataset
from .models import Identifier, Record, Text
from .planning import Catalog, FitTarget, choices_from_catalog, fit_importance, optimize, plan_summary
from .policy import eligibility
from .uncertainty import UtilityBox, perturbations


class Groups(Record):
    groups: list[list[FitTarget]]


class ApplicantScenario(Record):
    label: Text
    assumptions: Text
    eligibility: dict[Identifier, Literal["eligible", "ineligible"]] = Field(default_factory=dict)


def read_record(path, schema):
    return schema.model_validate(_json(Path(path).read_text(encoding="utf-8")))


def load_context(path, campaign, *, ledger=False, mode="cash"):
    if ledger:
        dataset, evidence = materialize(load_snapshot(path))
        decision = prepare_decision(dataset, campaign)
        verified = {org: eligibility(evidence, campaign, org, mode) for org in decision.ids}
    else:
        dataset, _ = load_dataset(path)
        decision = prepare_decision(dataset, campaign)
        verified = {org: {"state": "unknown", "routes": {}} for org in decision.ids}
    return decision, verified, dataset.kind


def fit_pool(decision, states):
    included = [(org, row) for org, row in zip(decision.ids, decision.cells) if states[org] != "ineligible"]
    return replace(decision, ids=[org for org, _ in included], cells=[row for _, row in included])


def applicant_report(decision, verified, scenario, top_k):
    if not 1 <= top_k <= len(decision.ids):
        raise ValueError("top_k must be between 1 and the number of prospects")
    states = {org: row["state"] for org, row in verified.items()}
    if any(states.get(org) != "unknown" for org in scenario.eligibility):
        raise ValueError("scenario overrides must name prospects with unknown verified eligibility")
    assumed = states | scenario.eligibility
    pools = {}
    for name, allowed in (("assumed_eligible_only", {"eligible"}), ("including_still_unknown", {"eligible", "unknown"})):
        subset = {org: state if state in allowed else "ineligible" for org, state in assumed.items()}
        pool = fit_pool(decision, subset)
        pools[name] = UtilityBox(pool, min(top_k, len(pool.ids))).summary() if pool.ids else None
    return {
        "status": "hypothetical_applicant_scenario",
        "label": scenario.label,
        "assumptions": scenario.assumptions,
        "verified_states": states,
        "hypothetical_states": assumed,
        "requested_top_k": top_k,
        "conditional_fit": pools,
    }


def compare_strategies(decision, box, catalog, budget):
    info = fit_importance(box)
    points = {cell: item["points"] for cell, item in info.items()}
    choices = choices_from_catalog(catalog, points)
    endpoint_rows = decision.research_priorities(top_k=box.top_k)
    endpoint = {(row["organization"], row["criterion"]): len(endpoint_rows) - i
                for i, row in enumerate(endpoint_rows)}
    priorities = {
        "endpoint": {choice.id: max(endpoint.get((target.organization, target.criterion), 0)
                                     for target in choice.targets) for choice in choices},
        "range": {choice.id: max(info[target]["utility_range"][2] - info[target]["utility_range"][0]
                                 for target in choice.targets) for choice in choices},
    }
    return info, {
        strategy: optimize(choices, points, catalog.setup_minutes, budget, strategy=strategy,
                           priority=priorities.get(strategy), seed=23)[1]
        for strategy in ("auto", "density", "greedy", "range", "endpoint", "random")
    }


def research_plan(decision, verified, catalog, *, top_k, fit_budget, eligibility_budget):
    if not 1 <= top_k <= len(decision.ids):
        raise ValueError("top_k must be between 1 and the number of prospects")
    if type(fit_budget) is not int or fit_budget < 0:
        raise ValueError("fit budget must be a nonnegative integer number of minutes")
    universe = set(decision.ids)
    for task in catalog.tasks:
        if not ({target.organization for target in task.fit} | set(task.eligibility)) <= universe:
            raise ValueError(f"{task.id}: unknown organization in research task")
    states = {org: row["state"] for org, row in verified.items()}
    eligible_points = {org: int(state == "unknown") for org, state in states.items()}
    candidates = choices_from_catalog(catalog, eligible_points, eligibility=True)
    method, chosen = optimize(candidates, eligible_points, catalog.setup_minutes, eligibility_budget)
    eligibility_plan = plan_summary(method, chosen, eligibility_budget)
    eligibility_plan["scoped_questions"] = {org: verified[org] for org in chosen.targets}

    pool = fit_pool(decision, states)
    fit = None
    if pool.ids:
        box = UtilityBox(pool, min(top_k, len(pool.ids)))
        info = fit_importance(box)
        positive = {cell: values["points"] for cell, values in info.items()}
        choices = choices_from_catalog(catalog, positive)
        method, selection = optimize(choices, positive, catalog.setup_minutes, fit_budget)
        fit = {
            "uncertainty": box.summary(),
            "targets": [{"target": vars(cell), **values} for cell, values in sorted(info.items())],
            "plan": plan_summary(method, selection, fit_budget),
        }
        fit["task_catalog"] = [task.model_dump(mode="json") for task in catalog.tasks if task.fit]
    eligibility_plan["task_catalog"] = [task.model_dump(mode="json") for task in catalog.tasks if task.eligibility]
    return {
        "campaign": decision.campaign,
        "requested_top_k": top_k,
        "cost_basis": catalog.cost_basis,
        "setup_minutes": catalog.setup_minutes,
        "fit_pool_exclusions": sorted(universe - set(pool.ids)),
        "verified_eligibility_states": states,
        "fit_research": fit,
        "eligibility_research": eligibility_plan,
    }


def joint_report(decision, top_k, *, pairs=False, groups=None):
    box = UtilityBox(decision, top_k)
    choices = [[target.cell() for target in group] for group in groups.groups] if groups else []
    return {**box.summary(), "perturbations": perturbations(box, choices, pairs=pairs)}
