import json
from importlib.metadata import distribution

import pytest
from ranklab import evaluate

from sponsorgraph.decision import prepare_decision
from sponsorgraph.ingest import validate_dataset
from sponsorgraph.models import Criterion, Dataset


def test_unknown_and_confirmed_negative_have_different_semantics(dataset):
    rows = {item["organization"]: item for item in prepare_decision(dataset, "demo").explain()}
    unknown = rows["unmapped"]
    assert unknown["assessed_weight_share"] == 0
    assert unknown["priority_score"] > 0
    assert unknown["nominal_weight_utility_bounds"] == pytest.approx([0, 1])
    access = unknown["criteria"]["outreach_accessibility"]
    assert access["status"] == "unknown"
    assert access["evidence"] == []
    negative = rows["trail"]["criteria"]["outreach_accessibility"]
    assert negative["status"] == "confirmed_negative"
    assert negative["utility"] == dict(low=0, center=0, high=0)
    assert negative["evidence"][0]["claim"]["polarity"] == "negative"
    assert rows["trail"]["assessed_weight_share"] == 1


def test_unadjudicated_claims_are_visible_but_keep_unknown_range(source):
    source["assessments"].pop(0)
    data, _ = validate_dataset(Dataset.model_validate(source))
    north = next(row for row in prepare_decision(data, "demo").explain() if row["organization"] == "north")
    cell = north["criteria"]["mission_alignment"]
    assert cell["status"] == "unknown"
    assert not cell["evidence"]
    assert cell["unadjudicated_evidence"][0]["id"] == "north-mission-alignment"


def test_score_invariants_and_outcome_isolation(dataset):
    before = prepare_decision(dataset, "demo").explain()
    campaign = dataset.campaigns[0]
    campaign.prospect_ids.remove("unmapped")
    dataset.outcomes.clear()
    after = prepare_decision(dataset, "demo").explain()
    assert [row for row in before if row["organization"] != "unmapped"] == after

    for policy in campaign.criteria.values():
        policy.weight *= 2
    rescaled = prepare_decision(dataset, "demo").explain()
    assert [row["priority_score"] for row in rescaled] == pytest.approx(
        [row["priority_score"] for row in after]
    )
    for row in rescaled:
        low, high = row["nominal_weight_utility_bounds"]
        assert 0 <= low <= row["priority_score"] <= high <= 1 + 1e-12


def test_zero_weight_and_ties(dataset):
    campaign = dataset.campaigns[0]
    campaign.prospect_ids = ["north", "unmapped"]
    for criterion, policy in campaign.criteria.items():
        policy.weight = float(criterion == Criterion.ACCESS)
    north = next(row for row in dataset.assessments if row.organization == "north" and row.criterion == Criterion.ACCESS)
    north.utility.low = north.utility.center = north.utility.high = 0.35
    decision = prepare_decision(dataset, campaign.id)
    assert [row["rank"] for row in decision.explain()] == [1, 1]
    assert [row["top_rank_share"] for row in decision.robustness(draws=8)["alternatives"]] == [0.5, 0.5]
    assert all(row["criterion"] == Criterion.ACCESS for row in decision.research_priorities())


def test_research_identifies_missing_capacity_that_can_change_leader(dataset):
    decision = prepare_decision(dataset, "demo")
    priorities = decision.research_priorities(top_k=2)
    assert priorities[0]["criterion"] == Criterion.HISTORY
    row = next(item for item in priorities if item["organization"] == "forge" and item["status"] == "unknown")
    assert row["criterion"] == Criterion.CAPACITY
    assert row["nominal_rank"] == 3
    assert row["endpoint_ranks"] == {"low": 4, "high": 1}
    assert row["changed_top_k_members"]["high"] == ["forge", "north"]
    assert all(row["status"] != "confirmed_negative" for row in priorities)
    with pytest.raises(ValueError, match="top_k"):
        decision.research_priorities(top_k=7)


def test_baselines_disagree_in_constructed_fixture(dataset):
    decision = prepare_decision(dataset, "demo")
    assert decision.explain()[0]["organization"] == "river"
    assert decision.baselines()["mission_only"]["leaders"] == ["skyline"]
    assert decision.baselines()["equal_weight"]["leaders"] == ["forge"]


def test_pinned_ranklab_matches_direct_call_and_reports_sampling_error(dataset):
    provenance = json.loads(distribution("ranklab-decision").read_text("direct_url.json"))
    assert provenance["vcs_info"]["commit_id"] == "30959d2d23bcce056f023a7edaeda4b0fc5a6d13"
    decision = prepare_decision(dataset, "demo")
    args = dict(draws=120, seed=11, concentration=15)
    actual = decision.robustness(**args)
    assert actual == evaluate(decision.matrix(), decision.weights, names=decision.ids, noise=0, **args)
    assert actual == decision.robustness(**args)
    assert sum(row["top_rank_share"] for row in actual["alternatives"]) == pytest.approx(1)
    assert actual["mc_uncertainty"]["nominal_winner_mass"]["standard_error"] > 0
    assert actual["noise"] == 0
    assert decision.robustness(**args, scenario="low") != actual
