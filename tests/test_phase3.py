from itertools import combinations, product
import json
from pathlib import Path
from random import Random

import pytest
from ranklab import score

from sponsorgraph.cli import main
from sponsorgraph.decision import CRITERIA, TIE_TOLERANCE, Decision
from sponsorgraph.planning import Catalog, Choice, optimize
from sponsorgraph.research import ApplicantScenario, applicant_report, load_context
from sponsorgraph.uncertainty import Cell, UtilityBox, perturbations

ROOT = Path(__file__).resolve().parents[1]
PILOT = ROOT / "examples" / "innovateatl-phase2.json"
EXAMPLES = ROOT / "examples" / "phase3"


def decision(rows, weights):
    policy = {criterion: {"weight": weight}
              for criterion, weight in zip(CRITERIA, [*weights, *([0] * (5 - len(weights)))])}
    cells = [
        [{"status": "assessed", "utility": dict(zip(("low", "center", "high"),
                                                  (x, x, x) if isinstance(x, (int, float)) else x))}
         for x in [*row, *([0] * (5 - len(row)))]]
        for row in rows
    ]
    return Decision("demo", policy, [chr(97 + i) for i in range(len(cells))], cells)


def exhaustive(box, fixed=None):
    settings = {target: values[::2] for target, values in box.active.items()}
    settings.update({key: (value,) for key, value in (fixed or {}).items()})
    all_scores, all_ranks = [], []
    for values in product(*settings.values()):
        utility = [row.copy() for row in box.center]
        for cell, value in zip(settings, values):
            i, j = box.positions[cell]
            utility[i][j] = value
        scores = score(utility, box.weights).tolist()
        all_scores.append(scores)
        all_ranks.append([1 + sum(other > value + TIE_TOLERANCE for other in scores) for value in scores])
    return {
        org: {"score": [min(scores[i] for scores in all_scores), max(scores[i] for scores in all_scores)],
              "rank": [min(ranks[i] for ranks in all_ranks), max(ranks[i] for ranks in all_ranks)]}
        for i, org in enumerate(box.ids)
    }


@pytest.mark.parametrize("seed", range(24))
def test_exact_bounds_match_exhaustive_box_vertices(seed):
    rng = Random(seed)
    rows = [[tuple(sorted(rng.choice(range(6)) / 5 for _ in range(3))) for _ in range(2)]
            for _ in range(rng.choice((2, 3, 4)))]
    box = UtilityBox(decision(rows, [1, rng.choice((0, 1, 2))]), rng.randint(1, len(rows)))
    assert box.rank_bounds() == exhaustive(box)
    if box.active:
        target = next(iter(box.active))
        value = sum(box.active[target][::2]) / 2
        original = box.rank_bounds()
        assert box.rank_bounds({target: value}) == exhaustive(box, {target: value})
        assert box.rank_bounds() == original


def test_ties_and_rounding_tolerance_include_cutoff():
    box = UtilityBox(decision([[.5], [.5 + 5e-13], [(0.49, 0.50, 0.51)]], [1]), 1)
    assert box.members(box.score_center) == {"a", "b", "c"}
    assert box.rank_bounds()["a"]["rank"] == [1, 2]
    assert box.membership_bounds() == ({"a", "b", "c"}, set())
    assert box.rank_bounds() == exhaustive(box)


def test_individually_silent_pair_and_triple():
    b = [Cell("b", criterion.value) for criterion in CRITERIA[:3]]
    pair = UtilityBox(decision([[.56, .56], [(.45, .45, .65)] * 2], [1, 1]), 1)
    out = perturbations(pair, pairs=True)
    assert out["collective_with_all_singletons_silent"] == 1
    assert out["groups"][0]["witnesses"]["b"] == ["high", "high"]
    triple = UtilityBox(decision([[.65] * 3, [(.4, .4, .7)] * 3], [1, 1, 1]), 1)
    out = perturbations(triple, [b], pairs=True)
    assert out["groups_tested"] == 4
    assert out["material_groups"] == 1
    assert out["groups"][0]["witnesses"]["b"] == ["high"] * 3


def test_invalid_box_and_inactive_group_targets():
    instance = decision([[.65, .7], [(.45, .5, .55), (.45, .5, .55)]], [1, 0])
    with pytest.raises(ValueError, match="top_k"):
        UtilityBox(instance, 3)
    box = UtilityBox(instance, 1)
    with pytest.raises(ValueError, match="inactive"):
        perturbations(box, [[Cell("b", key.value) for key in CRITERIA[:2]]])
    with pytest.raises(ValueError, match="outside"):
        box.rank_bounds({Cell("b", CRITERIA[0].value): 1})


def make_choice(key, minutes, targets, deps=""):
    return Choice(key, minutes, frozenset(deps), frozenset(targets))


def test_shared_setup_complementarity_and_overlap():
    choices = [make_choice("a", 2, "x", "s"), make_choice("b", 2, "y", "s"),
               make_choice("c", 5, "z"), make_choice("d", 4, "x")]
    points, setups = dict(x=6, y=8, z=8), dict(s=5)
    method, result = optimize(choices, points, setups, 9)
    assert (method, result.ids, result.points, result.minutes) == ("exact", ("a", "b"), 14, 9)
    assert optimize(choices, points, setups, 0)[1].ids == ()
    _, state = optimize(choices, points, setups, 30)
    assert state.points == 22
    assert state.targets == {"x", "y", "z"}


@pytest.mark.parametrize("seed", range(20))
def test_exact_budget_solution_matches_independent_subset_enumeration(seed):
    rng = Random(seed)
    choices = [make_choice(name, rng.randint(1, 8), rng.sample("xyzuv", rng.randint(1, 3)),
                           rng.choice(("", "s", "t", "st"))) for name in "abcdefg"]
    points = {key: rng.randint(1, 9) for key in "xyzuv"}
    setups = dict(s=2, t=3)
    budget = rng.randint(4, 18)
    feasible = []
    for count in range(len(choices) + 1):
        for subset in combinations(choices, count):
            deps = set().union(*(candidate.dependencies for candidate in subset))
            targets = set().union(*(candidate.targets for candidate in subset))
            minutes = sum(candidate.minutes for candidate in subset) + sum(setups[d] for d in deps)
            if minutes <= budget:
                feasible.append((-sum(points[t] for t in targets), minutes, tuple(item.id for item in subset)))
    _, exact = optimize(choices, points, setups, budget)
    assert exact.order() == min(feasible)
    for method in ("density", "greedy", "random"):
        _, approx = optimize(choices, points, setups, budget, strategy=method)
        assert approx.minutes <= budget
        assert approx.points <= exact.points


def test_catalog_rejects_invalid_minutes_and_dependencies():
    task = {"id": "check", "description": "Scratch fixture", "minutes": 3, "eligibility": ["org"]}
    with pytest.raises(ValueError, match="unknown setup"):
        Catalog.model_validate({"cost_basis": "Synthetic", "tasks": [{**task, "dependencies": ["missing"]}]})
    with pytest.raises(ValueError, match="valid integer"):
        Catalog.model_validate({"cost_basis": "Synthetic", "setup_minutes": {"a": True}, "tasks": [task]})
    with pytest.raises(ValueError, match="duplicate"):
        Catalog.model_validate({"cost_basis": "Synthetic", "tasks": [task, task]})


def test_applicant_scenario_is_nonbinding_and_cannot_override_verified_state():
    before = PILOT.read_bytes()
    decision, verified, _ = load_context(PILOT, "innovateatl", ledger=True)
    scenario = ApplicantScenario(label="Example", assumptions="Assume a qualifying applicant.",
                                 eligibility={"delta-cu": "eligible"})
    result = applicant_report(decision, verified, scenario, 5)
    assert result["verified_states"]["delta-cu"] == "unknown"
    assert result["hypothetical_states"]["delta-cu"] == "eligible"
    assert result["conditional_fit"]["assumed_eligible_only"]["guaranteed"] == ["delta-cu"]
    assert "actionable_shortlist" not in result
    assert PILOT.read_bytes() == before
    invalid = scenario.model_copy(update={"eligibility": {"truist": "eligible"}})
    with pytest.raises(ValueError, match="unknown verified eligibility"):
        applicant_report(decision, verified, invalid, 5)


def test_new_cli_commands_and_budget_gate(capsys):
    base = [str(PILOT), "innovateatl", "--ledger", "--top-k", "5"]
    assert main(["joint", *base, "--groups", str(EXAMPLES / "pilot-groups.json")]) == 0
    joint = json.loads(capsys.readouterr().out)
    assert len(joint["possible"]) == 25 and not joint["guaranteed"]
    assert joint["perturbations"]["groups_tested"] == 3

    assert main(["plan", *base, "--catalog", str(EXAMPLES / "pilot-tasks.json"),
                 "--fit-budget", "60", "--eligibility-budget", "60"]) == 0
    plans = json.loads(capsys.readouterr().out)
    assert plans["fit_pool_exclusions"] == ["blank", "truist", "ups"]
    fit = plans["fit_research"]["plan"]
    eligibility = plans["eligibility_research"]
    assert 0 < fit["used_minutes"] <= 60
    assert 0 < eligibility["used_minutes"] <= 60
    assert all(plans["verified_eligibility_states"][org] == "unknown"
               for org in eligibility["covered_targets"])
    assert set(fit["tasks"]).isdisjoint(eligibility["tasks"])

    assert main(["applicant", *base, "--scenario", str(EXAMPLES / "applicant-example.json")]) == 0
    assert json.loads(capsys.readouterr().out)["status"] == "hypothetical_applicant_scenario"
