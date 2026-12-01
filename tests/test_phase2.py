import importlib.util
import json
from pathlib import Path

import pytest

from sponsorgraph.cli import main
from sponsorgraph.decision import prepare_decision
from sponsorgraph.evidence import (
    Claim, Source, append_review, canonical_url, digest, document_url, load_snapshot,
    materialize, snapshot_report,
)
from sponsorgraph.policy import pilot_report

ROOT = Path(__file__).resolve().parents[1]
PILOT = ROOT / "examples" / "innovateatl-phase2.json"


@pytest.fixture
def pilot():
    return load_snapshot(PILOT)


def claim(pilot, key):
    return next(row for row in pilot.ledger.claims if row.id == key)


def accept(pilot, key, day="2026-11-30"):
    return append_review(pilot, claim_id=key, review_id=f"test-{key}", reviewer="fixture-reviewer",
                         reviewed_on=day, action="accept", rationale="Synthetic regression fixture.")


def record(pilot, identifier, basis, **changes):
    payload = claim(pilot, basis).model_dump()
    payload.update(id=identifier, **changes)
    if payload["kind"] == "eligibility":
        payload["applicant_scope_sha256"] = digest(pilot.ledger.applicant_scope)
    row = Claim.model_validate(payload)
    pilot.ledger.claims.append(row)
    return row


def prospect(report, org):
    return next(row for row in report["prospects"] if row["organization"] == org)


def test_snapshot_preserves_baseline_rubric_and_provenance(pilot):
    materialized, evidence = materialize(pilot)
    baseline = json.loads((ROOT / "examples" / "innovateatl-pilot.json").read_text())
    campaign = next(row for row in materialized.campaigns if row.id == "innovateatl")
    assert campaign.model_dump(mode="json")["criteria"] == baseline["campaigns"][0]["criteria"]
    assert len(campaign.prospect_ids) == len(set(campaign.prospect_ids)) == 25
    assert len(pilot.ledger.prospect_segments) == 25
    assert not materialized.outcomes
    assert all(evidence.status(row) == "accepted" for row in evidence.claims.values())


def test_review_does_not_mutate_snapshot_and_revocation_invalidates_judgment(pilot):
    before = snapshot_report(pilot)
    key = "delta-mission-alignment"
    revised = append_review(pilot, claim_id=key, review_id="revoke-delta", reviewer="fixture-reviewer",
                            reviewed_on="2026-12-01", action="reject", rationale="Synthetic withdrawal.")
    record_after = prospect(pilot_report(revised, "innovateatl"), "delta")
    assert record_after["criteria"]["mission_alignment"]["status"] == "unknown"
    after = snapshot_report(revised)
    assert after["snapshot_sha256"] != before["snapshot_sha256"]
    assert after["dataset_sha256"] != before["dataset_sha256"]
    assert after["quality"]["review_events"] == before["quality"]["review_events"] + 1
    assert snapshot_report(pilot) == before
    assert snapshot_report(revised) == after


def test_unreviewed_extraction_never_creates_graph_edges(pilot):
    record(pilot, "draft-link", "delta-ja-future-bound", origin="extracted", key="draft-link",
           edge_target="innovateatl", relation="partnered_with")
    unreviewed = prospect(pilot_report(pilot, "innovateatl"), "delta")
    assert unreviewed["connections"] == []
    out = snapshot_report(pilot)
    assert out["quality"]["claims_by_status"]["unreviewed"] == 1

    revised = accept(pilot, "draft-link")
    reviewed = prospect(pilot_report(revised, "innovateatl"), "delta")
    assert reviewed["connections"][0]["steps"][0]["id"] == "draft-link"


def test_unreviewed_reviewer_assessment_cannot_set_utility(pilot):
    key = "delta-mission-alignment"
    item = claim(pilot, key)
    updated = Claim.model_validate({**item.model_dump(), "origin": "extracted"})
    pilot.ledger.claims[pilot.ledger.claims.index(item)] = updated
    pilot.ledger.reviews = [row for row in pilot.ledger.reviews if row.claim_id != key]
    before, _ = materialize(pilot)
    assert not any(row.organization == "delta" and row.criterion == "mission_alignment" for row in before.assessments)
    after, _ = materialize(accept(pilot, key))
    assert any(row.organization == "delta" and row.criterion == "mission_alignment" for row in after.assessments)


def test_conflict_removes_accepted_criterion_and_surfaces_ids(pilot):
    key = "delta-mission-alignment"
    record(pilot, "delta-counterclaim", key, key="different-proposition-label", polarity="negative",
           statement="Fictional conflicting fixture.")
    revised = accept(pilot, "delta-counterclaim")
    dataset, evidence = materialize(revised)
    assert evidence.quality()["conflicting_claim_ids"] == sorted([key, "delta-counterclaim"])
    cells = {row["organization"]: row["criteria"] for row in prepare_decision(dataset, "innovateatl").explain()}
    assert cells["delta"]["mission_alignment"]["status"] == "unknown"


def test_conflicting_relationship_removes_the_edge_even_with_different_label(pilot):
    record(pilot, "edge-denial", "delta-ja-future-bound", key="another-label",
           polarity="negative", statement="Fictional contradictory statement.")
    data, reviewed = materialize(accept(pilot, "edge-denial"))
    assert not any(row.source == "delta" and row.target == "future-bound-2026" for row in data.relationships)
    assert reviewed.quality()["conflicting_claim_ids"] == ["delta-ja-future-bound", "edge-denial"]


def test_reverse_partnerships_merge_into_one_edge(pilot):
    record(pilot, "reverse-partner", "tsv-engage-partner", organization="engage",
           edge_source="engage", edge_target="tsv", statement="Fictional corroborating fixture.")
    data, _ = materialize(accept(pilot, "reverse-partner"))
    row = next(item for item in data.relationships if {item.source, item.target} == {"tsv", "engage"})
    assert sorted(row.evidence_ids) == ["reverse-partner", "tsv-engage-partner"]


@pytest.mark.parametrize("change", ["source", "statement"])
def test_fingerprint_blocks_silent_edits(pilot, change):
    item = claim(pilot, "delta-mission-alignment")
    if change == "source":
        source = next(row for row in pilot.ledger.sources if row.id == item.source_id)
        source.publisher = "Changed publisher"
    else:
        item.statement = "Changed claim"
    with pytest.raises(ValueError, match="changed after review"):
        materialize(pilot)


def test_observed_source_aliases_and_deduplication(pilot):
    item = claim(pilot, "delta-mission-alignment")
    original = next(row for row in pilot.ledger.sources if row.id == item.source_id)
    alias = Source(id="duplicate-source", url=f"{original.url}?utm_source=tracking", publisher=original.publisher,
                   source_type="primary")
    pilot.ledger.sources.append(alias)
    _, evidence = materialize(pilot)
    assert ["delta-ja", "duplicate-source"] in evidence.quality()["duplicate_source_aliases"]
    assert document_url("https://example.org/guidelines?download=1#page=2") == "https://example.org/guidelines?download=1"
    assert canonical_url("https://example.org/path?x=1&gclid=2#page=4") == "https://example.org/path?x=1#page=4"
    record(pilot, "duplicate-observation", item.id, source_id=alias.id)
    with pytest.raises(ValueError, match="duplicate source observation"):
        materialize(pilot)


def test_entity_resolution_rewrites_ledger_at_projection(pilot):
    original = next(row for row in pilot.base.organizations if row.id == "delta")
    pilot.base.organizations.append(original.model_copy(update={"id": "z-alias"}))
    record(pilot, "alias-program", "delta-program", organization="z-alias", key="other-program",
           statement="Fictional alias testing fixture.")
    revised = accept(pilot, "alias-program")
    _, evidence = materialize(revised)
    assert evidence.aliases == {"z-alias": "delta"}
    assert any(row["id"] == "alias-program"
               for row in prospect(pilot_report(revised, "innovateatl"), "delta")["supplemental_evidence"])


def test_invalid_chronology_and_unverified_source(pilot):
    with pytest.raises(ValueError, match="later than"):
        accept(pilot, "delta-program")
    record(pilot, "new-draft", "delta-program", key="draft", statement="Fictional draft")
    with pytest.raises(ValueError, match="chronology"):
        accept(pilot, "new-draft", "2026-01-01")
    pilot.ledger.sources.append(Source(id="draft-source", url="https://example.org/", publisher="Fixture",
                                       source_type="unverified"))
    claim(pilot, "new-draft").source_id = "draft-source"
    with pytest.raises(ValueError, match="cannot be accepted"):
        accept(pilot, "new-draft")


def test_eligibility_blocks_weighted_leader_from_action_list(pilot):
    high = pilot_report(pilot, "innovateatl")["prospects"][0]["organization"]
    assert high == "delta-cu"
    record(pilot, "fixture-ineligible", "delta-cu-event-sponsorship", kind="eligibility", polarity="negative",
           statement="Fictional test ineligibility for this cash route.")
    report = pilot_report(accept(pilot, "fixture-ineligible"), "innovateatl")
    row = report["prospects"][0]
    assert row["organization"] == high and row["rank"] == 1
    assert row["support_modes"]["cash"]["state"] == "ineligible"
    assert row["support_modes"]["cash"]["action"] == "blocked"
    assert row["support_modes"]["in_kind"]["state"] == "unknown"
    assert high not in report["actionable_shortlist"]


def test_eligible_route_must_have_reviewed_fresh_requirements_and_determination(pilot):
    record(pilot, "fixture-eligible", "delta-cu-event-sponsorship", kind="eligibility",
           statement="Synthetic test assumes the applicant satisfied this documented route.")
    revised = accept(pilot, "fixture-eligible")
    report = pilot_report(revised, "innovateatl")
    assert report["actionable_shortlist"] == ["delta-cu"]
    stale = append_review(revised, claim_id="delta-program", review_id="future-review", reviewer="fixture-reviewer",
                          reviewed_on="2027-12-01", action="reject", rationale="Advance cutoff in fixture.")
    report = pilot_report(stale, "innovateatl")
    assert not report["actionable_shortlist"]
    assert "fixture-eligible" in report["quality"]["stale_claim_ids"]
    assert prospect(report, "delta-cu")["support_modes"]["cash"]["state"] == "unknown"
    assert prospect(report, "truist")["support_modes"]["cash"]["state"] == "ineligible"


def test_eligibility_composes_routes_without_generalizing_exclusions(pilot):
    report = pilot_report(pilot, "innovateatl", mode="in_kind")
    assert not report["actionable_shortlist"]
    regions = prospect(report, "regions")["support_modes"]["cash"]
    assert regions["state"] == "unknown"
    assert regions["routes"]["foundation-invitation"]["state"] == "ineligible"
    assert regions["routes"]["corporate-sponsorship"]["state"] == "unknown"
    assert prospect(report, "microsoft")["support_modes"]["in_kind"]["support_evidence"]


def test_pilot_prior_path_and_cohort_are_scoped(pilot):
    rows = pilot_report(pilot, "innovateatl")["prospects"]
    prior = {row["organization"] for row in rows if row["prior_innovateatl_relationship"]}
    assert prior == {"ceismc", "create-x", "engage", "microsoft", "redline", "tsv"}
    graph_paths = next(row for row in rows if row["organization"] == "engage")["prior_event_paths"]["innovateatl-2026"]
    assert {path["type"] for path in graph_paths} == {"documented_link", "partner_connection"}
    assert all(row["connections"] == [] for row in rows)


def test_review_cli_and_snapshot_round_trip(capsys, tmp_path):
    assert main(["review", str(PILOT), "delta-program", "reject", "--review-id", "cli-test",
                 "--reviewer", "fixture-reviewer", "--date", "2026-12-01", "--rationale", "Fixture."]) == 0
    new = tmp_path / "new.json"
    new.write_text(capsys.readouterr().out)
    assert main(["snapshot", str(new)]) == 0
    assert json.loads(capsys.readouterr().out)["quality"]["claims_by_status"]["rejected"] == 1
    assert main(["pilot", str(new), "innovateatl", "--mode", "in_kind"]) == 0
    assert json.loads(capsys.readouterr().out)["mode"] == "in_kind"


def test_evaluation_is_reproducible_and_contains_no_outcomes():
    spec = importlib.util.spec_from_file_location("phase2_evaluation", ROOT / "examples" / "evaluate_phase2.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    report = module.evaluation(quick=True)
    assert report == module.evaluation(quick=True)
    assert report["prospect_count"] == 25
    assert report["outcome_count"] == 0
    assert report["graph_feature_counts"]["direct_prior_event_link"] == 6
    assert report["comparisons"]["graph_only_prior_familiarity"]["top_k_overlap"] == 1


def test_conflicting_cash_determinations_leave_eligibility_unknown(pilot):
    record(pilot, "fixture-opposite", "truist-foundation-grant-decision", polarity="support",
           statement="Fictional contradictory test determination.")
    report = pilot_report(accept(pilot, "fixture-opposite"), "innovateatl")
    assert prospect(report, "truist")["support_modes"]["cash"]["state"] == "unknown"
    assert set(report["quality"]["conflicting_claim_ids"]) == {
        "fixture-opposite", "truist-foundation-grant-decision",
    }
    assert not report["actionable_shortlist"]


def test_eligibility_cannot_be_asserted_without_reviewed_route(pilot):
    record(pilot, "fixture-no-route", "delta-cu-event-sponsorship", kind="eligibility",
           key="unreviewed-route", statement="Fixture has no matching requirement.")
    report = pilot_report(accept(pilot, "fixture-no-route"), "innovateatl")
    assert not report["actionable_shortlist"]
    assert prospect(report, "delta-cu")["support_modes"]["cash"]["state"] == "unknown"


def test_applicant_changes_invalidate_existing_determinations(pilot):
    record(pilot, "fixture-old-applicant", "delta-cu-event-sponsorship", kind="eligibility",
           statement="Fixture applicant meets this route.")
    prior = accept(pilot, "fixture-old-applicant")
    assert pilot_report(prior, "innovateatl")["actionable_shortlist"] == ["delta-cu"]
    prior.ledger.applicant_scope = "A different fictional applicant with a different request."
    report = pilot_report(prior, "innovateatl")
    assert report["actionable_shortlist"] == []
    assert prospect(report, "delta-cu")["support_modes"]["cash"]["state"] == "unknown"
