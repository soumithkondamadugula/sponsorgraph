"""Load JSON or a directory of CSV tables and validate cross-record integrity."""

import csv
import json
import unicodedata
from pathlib import Path

from .models import CriterionClaim, Dataset, RelationshipClaim

TABLES = {
    "organizations": {"id", "name", "website"},
    "campaigns": {"id", "name", "description", "geography", "prospect_ids", "criteria"},
    "topics": {"id", "name", "kind"},
    "evidence": {"id", "source_url", "observed_on", "statement", "source_type", "directness", "claim"},
    "relationships": {"id", "source", "target", "relation", "evidence_ids"},
    "assessments": {"organization", "campaign", "criterion", "status", "utility", "rationale", "evidence_ids"},
    "outcomes": {"id", "organization", "campaign", "recorded_on", "status", "note"},
}
OPTIONAL_COLUMNS = {"website", "note"}
JSON_COLUMNS = {"prospect_ids", "criteria", "claim", "evidence_ids", "utility"}

EDGE_TYPES = {
    "operates_in": {("organization", "industry")},
    "interested_in": {("organization", "theme")},
    "targets": {("campaign", "theme")},
    "industry_relevant_to": {("industry", "theme")},
    "partnered_with": {("organization", "organization"), ("organization", "campaign")},
    "sponsored": {("organization", "campaign")},
    "hosted_by": {("campaign", "organization")},
    "participated_in": {("organization", "campaign")},
}


def _unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def _json(text):
    return json.loads(text, object_pairs_hook=_unique_keys)


def _csv(path, allowed):
    with path.open(encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file, strict=True)
        headers = reader.fieldnames or []
        if len(headers) != len(set(headers)) or not allowed - OPTIONAL_COLUMNS <= set(headers) <= allowed:
            raise ValueError(f"{path}: invalid columns, expected {sorted(allowed)}")
        rows = []
        for row in reader:
            if None in row or None in row.values():
                raise ValueError(f"{path}:{reader.line_num}: wrong column count")
            try:
                rows.append({
                    key: _json(value) if key in JSON_COLUMNS else value
                    for key, value in row.items()
                    if value or key not in OPTIONAL_COLUMNS
                })
            except ValueError as exc:
                raise ValueError(f"{path}:{reader.line_num}: {exc}") from exc
        return rows


def load_dataset(path):
    """Return a validated snapshot and a duplicate organization ID -> canonical ID map."""
    path = Path(path)
    if path.is_dir():
        data = _json((path / "manifest.json").read_text(encoding="utf-8"))
        if not isinstance(data, dict) or set(data) != {"schema_version", "kind"}:
            raise ValueError("manifest.json must contain schema_version and kind")
        unknown_tables = {entry.name for entry in path.glob("*.csv")} - {f"{table}.csv" for table in TABLES}
        if unknown_tables:
            raise ValueError(f"unknown CSV tables: {sorted(unknown_tables)}")
        for table, columns in TABLES.items():
            table_path = path / f"{table}.csv"
            if table in {"organizations", "campaigns"} or table_path.exists():
                data[table] = _csv(table_path, columns)
    else:
        data = _json(path.read_text(encoding="utf-8"))
    return validate_dataset(Dataset.model_validate(data))


def _require_unique(values, label):
    seen = set()
    for value in values:
        if value in seen:
            raise ValueError(f"duplicate {label}: {value}")
        seen.add(value)


def _identity(organization):
    name = unicodedata.normalize("NFKC", organization.name).casefold()
    host = organization.website.host.lower().removeprefix("www.")
    return " ".join(name.split()), host


def _deduplicate(dataset):
    identities = {}
    aliases = {}
    for organization in sorted(dataset.organizations, key=lambda record: record.id):
        if organization.website is None:
            continue
        canonical = identities.setdefault(_identity(organization), organization.id)
        if canonical != organization.id:
            aliases[organization.id] = canonical

    dataset.organizations = [org for org in dataset.organizations if org.id not in aliases]
    for campaign in dataset.campaigns:
        campaign.prospect_ids = list(dict.fromkeys(aliases.get(org, org) for org in campaign.prospect_ids))
    for record in [*dataset.assessments, *dataset.outcomes]:
        record.organization = aliases.get(record.organization, record.organization)
    for record in [*dataset.relationships, *(item.claim for item in dataset.evidence)]:
        if isinstance(record, CriterionClaim):
            record.organization = aliases.get(record.organization, record.organization)
        else:
            record.source = aliases.get(record.source, record.source)
            record.target = aliases.get(record.target, record.target)
    return aliases


def _require_edge(record, node_types):
    signature = (node_types.get(record.source), node_types.get(record.target))
    if record.source == record.target or signature not in EDGE_TYPES[record.relation]:
        raise ValueError(f"invalid {record.relation} endpoints: {record.source} -> {record.target}")


def _matching_evidence(record, expected_claim, evidence):
    _require_unique(record.evidence_ids, "evidence reference")
    for key in record.evidence_ids:
        if key not in evidence or evidence[key].claim != expected_claim:
            raise ValueError(f"evidence {key!r} does not match its referenced claim")
    sources = [evidence[key] for key in record.evidence_ids if evidence[key].source_type != "unverified"]
    if not sources:
        raise ValueError("accepted claims require a primary or secondary source")
    requires_direct = isinstance(expected_claim, RelationshipClaim) or expected_claim.polarity == "negative"
    if requires_direct and not any(item.directness == "direct" for item in sources):
        raise ValueError("relationships and confirmed negatives require direct primary or secondary evidence")


def _relationship_key(record):
    endpoints = (record.source, record.target)
    if record.relation == "partnered_with":
        endpoints = tuple(sorted(endpoints))
    return record.relation, endpoints


def validate_dataset(dataset):
    """Validate without mutating the provided Dataset."""
    dataset = dataset.model_copy(deep=True)
    node_ids = [node.id for node in [*dataset.organizations, *dataset.campaigns, *dataset.topics]]
    _require_unique(node_ids, "node ID")
    for table in (dataset.evidence, dataset.relationships, dataset.outcomes):
        _require_unique((row.id for row in table), "record ID within table")

    aliases = _deduplicate(dataset)
    organizations = {org.id for org in dataset.organizations}
    campaigns = {campaign.id: set(campaign.prospect_ids) for campaign in dataset.campaigns}
    node_types = dict.fromkeys(organizations, "organization")
    node_types.update(dict.fromkeys(campaigns, "campaign"))
    node_types.update({topic.id: topic.kind for topic in dataset.topics})
    for campaign, prospects in campaigns.items():
        if not prospects <= organizations:
            raise ValueError(f"{campaign}: unknown prospect IDs {sorted(prospects - organizations)}")

    evidence = {item.id: item for item in dataset.evidence}
    polarities = {}
    for item in evidence.values():
        if isinstance(item.claim, RelationshipClaim):
            _require_edge(item.claim, node_types)
        elif item.claim.organization not in organizations or item.claim.campaign not in campaigns:
            raise ValueError(f"{item.id}: unknown organization or campaign in claim")
        else:
            claim = item.claim
            key = (claim.campaign, claim.organization, claim.criterion)
            polarities.setdefault(key, set()).add(claim.polarity)

    _require_unique((_relationship_key(row) for row in dataset.relationships), "relationship")
    for row in dataset.relationships:
        _require_edge(row, node_types)
        claim = RelationshipClaim(kind="relationship", source=row.source, target=row.target, relation=row.relation)
        _matching_evidence(row, claim, evidence)

    _require_unique(((row.campaign, row.organization, row.criterion) for row in dataset.assessments), "assessment")
    for row in dataset.assessments:
        if row.organization not in campaigns.get(row.campaign, ()):
            raise ValueError(f"{row.organization} is not on prospect list for {row.campaign}")
        polarity = "negative" if row.status == "confirmed_negative" else "support"
        claim = CriterionClaim(kind="criterion", organization=row.organization, campaign=row.campaign,
                               criterion=row.criterion, polarity=polarity)
        _matching_evidence(row, claim, evidence)
        if len(polarities[(row.campaign, row.organization, row.criterion)]) > 1:
            raise ValueError(f"conflicting evidence for {row.organization}/{row.campaign}/{row.criterion.value}: resolve before scoring")

    for row in dataset.outcomes:
        if row.organization not in organizations or row.campaign not in campaigns:
            raise ValueError(f"{row.id}: unknown organization or campaign in outcome")

    return dataset, aliases
