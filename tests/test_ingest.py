import csv
import json
from copy import deepcopy

import pytest

from sponsorgraph.ingest import JSON_COLUMNS, TABLES, load_dataset, validate_dataset
from sponsorgraph.models import Criterion, Dataset


def check(raw):
    return validate_dataset(Dataset.model_validate(raw))


def test_duplicate_alias_rewrites_references(source):
    original = Dataset.model_validate(source)
    data, aliases = validate_dataset(original)
    assert aliases == {"river-copy": "river"}
    assert len(data.organizations) == 6
    assert "river-copy" in original.campaigns[0].prospect_ids
    assert data.campaigns[0].prospect_ids.count("river") == 1
    assert all(item.organization != "river-copy" for item in data.assessments)
    evidence = next(item for item in data.evidence if item.id == "river-copy-mission-alignment")
    assert evidence.claim.organization == "river"
    assert data.outcomes[0].organization == "river"


def test_deduplication_is_independent_of_input_order(source):
    source["organizations"].reverse()
    assert check(source)[1] == {"river-copy": "river"}


def test_same_domain_or_name_alone_does_not_merge(source):
    source["organizations"].extend([
        {"id": "division", "name": "River Foundation", "website": "https://river.example.org"},
        {"id": "unverified", "name": "River Market Group"},
    ])
    data, aliases = check(source)
    assert set(aliases) == {"river-copy"}
    assert {"division", "unverified"} <= {org.id for org in data.organizations}


def test_duplicate_assessments_after_dedup_are_rejected(source):
    duplicate = deepcopy(next(row for row in source["assessments"] if row["organization"] == "river-copy"))
    duplicate["organization"] = "river"
    source["assessments"].append(duplicate)
    with pytest.raises(ValueError, match="duplicate assessment"):
        check(source)


@pytest.mark.parametrize(("table", "index", "field", "value", "message"), [
    ("organizations", 0, "website", "file:///tmp/a", "website"),
    ("organizations", 0, "name", "   ", "name"),
    ("organizations", 0, "id", "demo", "duplicate node ID"),
    ("campaigns", 0, "prospect_ids", ["nowhere"], "unknown prospect IDs"),
    ("campaigns", 0, "prospect_ids", ["north", "north"], "duplicate prospect ID"),
    ("campaigns", 0, "criteria", {}, "all five criteria"),
    ("evidence", 0, "source_url", "https://u:p@example.org", "must not contain credentials"),
    ("evidence", 0, "observed_on", "2026-02-30", "observed_on"),
    ("evidence", 0, "observed_on", "2026-11-30T00:00:00", "ISO calendar date"),
    ("evidence", 0, "observed_on", 0, "ISO calendar date"),
    ("evidence", 0, "directness", "indirect", "require direct"),
    ("evidence", 0, "source_type", "unverified", "require a primary or secondary source"),
    ("relationships", 0, "target", "north", "invalid targets endpoints"),
    ("relationships", 0, "evidence_ids", ["north-theme"], "does not match"),
    ("relationships", 0, "evidence_ids", ["event-theme", "event-theme"], "duplicate evidence reference"),
    ("assessments", 0, "utility", {"low": 0.1, "center": True, "high": 1}, "valid number"),
    ("assessments", 0, "utility", {"low": 0.8, "center": 0.5, "high": 1}, "expected low"),
    ("assessments", 0, "utility", {"low": 0.1, "center": 0.5, "high": 2}, "less than or equal to 1"),
    ("assessments", 0, "status", "confirmed_negative", "zero utility anchor"),
    ("assessments", 0, "evidence_ids", ["event-theme"], "does not match"),
    ("outcomes", 0, "organization", "nowhere", "unknown organization or campaign"),
    ("outcomes", 0, "status", "won-probably", "status"),
    ("outcomes", 0, "recorded_on", "yesterday", "ISO calendar date"),
])
def test_invalid_values(source, table, index, field, value, message):
    source[table][index][field] = value
    with pytest.raises(ValueError, match=message):
        check(source)


def test_zero_weights_and_degenerate_unknowns_are_rejected(source):
    for policy in source["campaigns"][0]["criteria"].values():
        policy["weight"] = 0
    with pytest.raises(ValueError, match="one criterion weight"):
        check(source)
    source["campaigns"][0]["criteria"][Criterion.MISSION]["unknown"] = dict(low=0.5, center=0.5, high=0.5)
    with pytest.raises(ValueError, match="non-degenerate"):
        check(source)


def test_conflicting_claims_reject_assessment(source):
    item = deepcopy(next(row for row in source["evidence"] if row["id"] == "north-mission-alignment"))
    item["id"] = "counterclaim"
    item["claim"]["polarity"] = "negative"
    source["evidence"].append(item)
    with pytest.raises(ValueError, match="conflicting evidence"):
        check(source)


def test_unverified_evidence_can_be_kept_but_not_used_alone(source):
    item = next(row for row in source["evidence"] if row["id"] == "north-mission-alignment")
    item["source_type"] = "unverified"
    with pytest.raises(ValueError, match="require a primary or secondary source"):
        check(source)
    source["assessments"] = [row for row in source["assessments"] if item["id"] not in row["evidence_ids"]]
    data, _ = check(source)
    assert item["id"] in {row.id for row in data.evidence}


def test_csv_and_json_have_identical_normalized_results(source, source_file, tmp_path):
    manifest = {key: source[key] for key in ("schema_version", "kind")}
    (tmp_path / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    for name, columns in TABLES.items():
        with (tmp_path / f"{name}.csv").open("w", newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(file, fieldnames=sorted(columns))
            writer.writeheader()
            for row in source[name]:
                writer.writerow({key: json.dumps(value) if key in JSON_COLUMNS else value
                                 for key, value in row.items()})
    assert load_dataset(tmp_path) == load_dataset(source_file)

    with (tmp_path / "organizations.csv").open("a", encoding="utf-8") as file:
        file.write("malformed,too,few,extra\n")
    with pytest.raises(ValueError, match=r"organizations.csv:\d+: wrong column count"):
        load_dataset(tmp_path)


def test_duplicate_json_keys_rejected(tmp_path):
    path = tmp_path / "invalid.json"
    path.write_text('{"schema_version": 1, "schema_version": 2}', encoding="utf-8")
    with pytest.raises(ValueError, match="duplicate JSON key"):
        load_dataset(path)


def test_manifest_rejects_typo_in_csv_name(tmp_path):
    (tmp_path / "manifest.json").write_text('{"schema_version": 1, "kind": "synthetic"}')
    (tmp_path / "assesments.csv").touch()
    with pytest.raises(ValueError, match="unknown CSV tables"):
        load_dataset(tmp_path)
