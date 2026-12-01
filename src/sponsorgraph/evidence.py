"""Review-gated claim ingestion and reproducible, offline snapshots."""

from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
from typing import Literal
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from pydantic import Field, HttpUrl, field_validator, model_validator

from .ingest import _json, _require_unique, validate_dataset
from .models import (
    Assessment, Criterion, Dataset, Evidence, Identifier, ObservedDate, Record,
    Relation, Relationship, Text, UtilityRange,
)

Kind = Literal["criterion", "relationship", "program", "route", "requirement", "eligibility", "support"]
Mode = Literal["cash", "in_kind"]
Segment = Literal["technology", "financial_services", "entrepreneurship", "education",
                  "professional_services", "corporate_community_investment"]
TRACKERS = {"fbclid", "gclid", "msclkid"}


def canonical_url(value):
    """Remove known tracking parameters while preserving document locators."""
    url = urlsplit(str(value))
    query = [(key, val) for key, val in parse_qsl(url.query, keep_blank_values=True)
             if not key.lower().startswith("utm_") and key.lower() not in TRACKERS]
    return urlunsplit((url.scheme, url.netloc, url.path or "/", urlencode(sorted(query, key=lambda pair: pair[0])), url.fragment))


def document_url(value):
    """Identify the source document independently of a page or section locator."""
    return canonical_url(value).partition("#")[0]


def digest(value):
    payload = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(payload.encode()).hexdigest()


class Source(Record):
    id: Identifier
    url: HttpUrl
    publisher: Text
    source_type: Literal["primary", "secondary", "unverified"]

    @field_validator("url")
    @classmethod
    def reject_credentials(cls, value):
        return Evidence.public_url(value)


class Claim(Record):
    id: Identifier
    source_id: Identifier
    observed_on: ObservedDate
    origin: Literal["manual", "extracted"]
    kind: Kind
    organization: Identifier
    campaign: Identifier
    key: Identifier
    statement: Text
    polarity: Literal["support", "negative"] = "support"
    directness: Literal["direct", "indirect"] = "direct"
    criterion: Criterion | None = None
    edge_source: Identifier | None = None
    edge_target: Identifier | None = None
    relation: Relation | None = None
    mode: Mode | None = None
    applicant_scope_sha256: str | None = Field(default=None, pattern=r"^[a-f0-9]{64}$")

    @model_validator(mode="after")
    def typed_claim(self):
        if (self.criterion is not None) != (self.kind == "criterion"):
            raise ValueError("criterion claims require a criterion")
        edge = (self.edge_source, self.edge_target, self.relation)
        if self.kind == "relationship" and (not all(edge) or self.organization not in edge[:2]):
            raise ValueError("relationship claims require typed endpoints including the organization")
        if self.kind != "relationship" and any(edge):
            raise ValueError("only relationship claims may have edge fields")
        if (self.mode is not None) != (self.kind in {"requirement", "eligibility", "support"}):
            raise ValueError("support, requirement, and eligibility claims need a support mode")
        if (self.applicant_scope_sha256 is not None) != (self.kind == "eligibility"):
            raise ValueError("eligibility claims require an applicant scope fingerprint")
        return self


class Review(Record):
    id: Identifier
    claim_id: Identifier
    reviewed_on: ObservedDate
    reviewer: Identifier
    action: Literal["accept", "reject"]
    rationale: Text
    fingerprint: str = Field(pattern=r"^[a-f0-9]{64}$")


class Judgment(Record):
    organization: Identifier
    campaign: Identifier
    criterion: Criterion
    reviewer: Identifier
    reviewed_on: ObservedDate
    rationale: Text
    utility: UtilityRange
    claim_ids: list[Identifier] = Field(min_length=1)
    status: Literal["assessed", "confirmed_negative"] = "assessed"


class Ledger(Record):
    schema_version: Literal[2]
    as_of: ObservedDate
    sources: list[Source]
    claims: list[Claim]
    reviews: list[Review]
    judgments: list[Judgment]
    applicant_scope: Text
    prospect_segments: dict[Identifier, Segment] = Field(default_factory=dict)
    freshness_days: int = Field(default=365, strict=True, gt=0)

    def fingerprint(self, claim, source):
        return digest({"claim": claim.model_dump(mode="json"), "source": source.model_dump(mode="json")})


class Snapshot(Record):
    base: Dataset
    ledger: Ledger


def load_snapshot(path):
    data = _json(Path(path).read_text(encoding="utf-8"))
    return Snapshot.model_validate(data)


class ReviewedEvidence:
    """Project only the latest accepted, non-conflicting observation at a cutoff."""

    def __init__(self, ledger, aliases=None):
        self.ledger = ledger
        self.aliases = aliases or {}
        self.sources = {row.id: row for row in ledger.sources}
        self.claims = {row.id: row for row in ledger.claims}
        self.latest = {}
        self.sources_by_url = defaultdict(list)
        for source in ledger.sources:
            self.sources_by_url[canonical_url(source.url)].append(source.id)

        for rows in (ledger.sources, ledger.claims, ledger.reviews):
            _require_unique((row.id for row in rows), "ledger record ID")
        # Review dates have day precision. Two events on the same claim/date
        # are ambiguous, so retain at most one per day per observation.
        _require_unique(((r.claim_id, r.reviewed_on) for r in ledger.reviews), "claim review date")
        observations = set()
        for row in ledger.claims:
            if row.source_id not in self.sources or row.observed_on > ledger.as_of:
                raise ValueError(f"{row.id}: unknown source or observation after snapshot cutoff")
            source = self.sources[row.source_id]
            key = (self.scope(row), row.observed_on, canonical_url(source.url), row.polarity,
                   " ".join(row.statement.casefold().split()))
            if key in observations:
                raise ValueError(f"{row.id}: duplicate source observation")
            observations.add(key)
        for review in sorted(ledger.reviews, key=lambda row: (row.reviewed_on, row.id)):
            claim = self.claims.get(review.claim_id)
            if claim is None or not claim.observed_on <= review.reviewed_on <= ledger.as_of:
                raise ValueError(f"{review.id}: invalid claim or review chronology")
            source = self.sources[claim.source_id]
            if ledger.fingerprint(claim, source) != review.fingerprint:
                raise ValueError(f"{review.id}: source or claim changed after review")
            if review.action == "accept" and source.source_type == "unverified":
                raise ValueError(f"{review.id}: unverified source cannot be accepted")
            self.latest[claim.id] = review

        polarities = defaultdict(set)
        for claim in self.claims.values():
            if claim.id in self.latest and self.latest[claim.id].action == "accept":
                polarities[self.scope(claim)].add(claim.polarity)
        self.conflicted = {scope for scope, values in polarities.items() if len(values) > 1}

    def canonical(self, key):
        return self.aliases.get(key, key)

    def scope(self, row):
        if row.kind == "relationship":
            endpoints = (self.canonical(row.edge_source), self.canonical(row.edge_target))
            if row.relation == "partnered_with":
                endpoints = tuple(sorted(endpoints))
            return row.kind, endpoints, row.relation
        return (row.kind, self.canonical(row.organization), row.campaign,
                row.key if row.kind != "criterion" else None, row.criterion, row.mode, row.applicant_scope_sha256)

    def status(self, row):
        if row.id not in self.latest:
            return "unreviewed"
        if self.latest[row.id].action == "reject":
            return "rejected"
        return "conflicted" if self.scope(row) in self.conflicted else "accepted"

    def evidence_record(self, row, claim):
        source = self.sources[row.source_id]
        return Evidence(id=row.id, source_url=canonical_url(source.url), observed_on=row.observed_on,
                        statement=row.statement, source_type=source.source_type,
                        directness=row.directness, claim=claim)

    def describe(self, row):
        source = self.sources[row.source_id]
        age = (self.ledger.as_of - row.observed_on).days
        return {**row.model_dump(mode="json"), "source_url": canonical_url(source.url),
                "publisher": source.publisher, "source_type": source.source_type,
                "status": self.status(row), "age_days": age, "stale": age > self.ledger.freshness_days,
                "review": self.latest[row.id].model_dump(mode="json") if row.id in self.latest else None}

    def quality(self):
        rows = [self.describe(row) for row in self.claims.values()]
        return {
            "as_of": self.ledger.as_of.isoformat(),
            "freshness_days": self.ledger.freshness_days,
            "source_records": len(self.sources),
            "unique_source_urls": len(self.sources_by_url),
            "unique_source_documents": len({document_url(url) for url in self.sources_by_url}),
            "duplicate_source_aliases": [sorted(ids) for ids in self.sources_by_url.values() if len(ids) > 1],
            "claims_by_status": dict(Counter(row["status"] for row in rows)),
            "accepted_by_source_type": dict(Counter(row["source_type"] for row in rows if row["status"] == "accepted")),
            "accepted_by_directness": dict(Counter(row["directness"] for row in rows if row["status"] == "accepted")),
            "stale_claim_ids": sorted(row["id"] for row in rows if row["stale"]),
            "conflicting_claim_ids": sorted(row["id"] for row in rows if row["status"] == "conflicted"),
            "review_events": len(self.ledger.reviews),
        }


def materialize(snapshot):
    """Build a Phase 1-compatible dataset from the review ledger."""
    base, aliases = validate_dataset(snapshot.base)
    if base.assessments or base.evidence or base.relationships:
        raise ValueError("snapshot base must use the review ledger for evidence, assessments, and edges")
    evidence = ReviewedEvidence(snapshot.ledger, aliases)
    organizations = {org.id for org in base.organizations}
    campaigns = {campaign.id for campaign in base.campaigns}
    prospect_ids = {org for campaign in base.campaigns for org in campaign.prospect_ids}
    segments = [evidence.canonical(org) for org in snapshot.ledger.prospect_segments]
    _require_unique(segments, "canonical prospect segment")
    if not set(segments) <= prospect_ids:
        raise ValueError("segment references an organization outside the prospect list")
    for row in evidence.claims.values():
        if evidence.canonical(row.organization) not in organizations or row.campaign not in campaigns:
            raise ValueError(f"{row.id}: unknown organization or campaign")

    records = {}
    edge_evidence = defaultdict(list)
    for row in evidence.claims.values():
        if evidence.status(row) != "accepted":
            continue
        if row.kind == "criterion":
            claim = dict(kind="criterion", organization=evidence.canonical(row.organization), campaign=row.campaign,
                         criterion=row.criterion, polarity=row.polarity)
            records[row.id] = evidence.evidence_record(row, claim)
        if row.kind == "relationship" and row.polarity == "support":
            source = evidence.canonical(row.edge_source)
            target = evidence.canonical(row.edge_target)
            if row.relation == "partnered_with" and source in organizations and target in organizations:
                source, target = sorted((source, target))
            edge = (source, target, row.relation)
            claim = dict(kind="relationship", source=edge[0], target=edge[1], relation=edge[2])
            records[row.id] = evidence.evidence_record(row, claim)
            edge_evidence[edge].append(row.id)

    _require_unique(((evidence.canonical(j.organization), j.campaign, j.criterion, j.reviewed_on)
                     for j in snapshot.ledger.judgments), "judgment date")
    judgments = {}
    for item in sorted(snapshot.ledger.judgments, key=lambda row: row.reviewed_on):
        if item.reviewed_on > snapshot.ledger.as_of:
            raise ValueError(f"{item.organization}: judgment after snapshot cutoff")
        # A missing or revoked prerequisite makes the criterion unknown.
        for key in item.claim_ids:
            claim = evidence.claims.get(key)
            expected = "negative" if item.status == "confirmed_negative" else "support"
            if (claim is None or claim.kind != "criterion" or claim.campaign != item.campaign
                    or evidence.canonical(claim.organization) != evidence.canonical(item.organization)
                    or claim.criterion != item.criterion or claim.polarity != expected
                    or item.reviewed_on < claim.observed_on):
                raise ValueError(f"{key}: judgment citation does not match criterion or review chronology")
        assessment = Assessment(
            **item.model_dump(exclude={"claim_ids", "reviewer", "reviewed_on", "organization"}),
            organization=evidence.canonical(item.organization), evidence_ids=item.claim_ids,
        )
        if assessment.organization not in organizations or item.campaign not in campaigns:
            raise ValueError("judgment references an unknown organization or campaign")
        judgments[(assessment.organization, item.campaign, item.criterion)] = (assessment, item.reviewed_on)

    for assessment, reviewed_on in judgments.values():
        if not all(key in records for key in assessment.evidence_ids):
            continue
        if any(reviewed_on < evidence.latest[key].reviewed_on for key in assessment.evidence_ids):
            continue
        base.assessments.append(assessment)

    for (source, target, relation), ids in sorted(edge_evidence.items()):
        base.relationships.append(Relationship(id=min(ids), source=source, target=target,
                                               relation=relation, evidence_ids=sorted(ids)))
    base.evidence = sorted(records.values(), key=lambda row: row.id)
    validated, _ = validate_dataset(base)
    return validated, evidence


def snapshot_report(snapshot):
    dataset, evidence = materialize(snapshot)
    return {
        "snapshot_sha256": digest(snapshot.model_dump(mode="json")),
        "dataset_sha256": digest(dataset.model_dump(mode="json")),
        "organization_aliases": evidence.aliases,
        "quality": evidence.quality(),
        "dataset": dataset.model_dump(mode="json"),
    }


def append_review(snapshot, *, claim_id, review_id, reviewer, reviewed_on, action, rationale):
    """Return a new dated snapshot with an appended decision on an existing observation."""
    _, evidence = materialize(snapshot)
    claim = evidence.claims.get(claim_id)
    if claim is None:
        raise ValueError(f"unknown claim: {claim_id}")
    event = Review(id=review_id, claim_id=claim_id, reviewer=reviewer, reviewed_on=reviewed_on,
                   action=action, rationale=rationale,
                   fingerprint=snapshot.ledger.fingerprint(claim, evidence.sources[claim.source_id]))
    if claim_id in evidence.latest and event.reviewed_on <= evidence.latest[claim_id].reviewed_on:
        raise ValueError("appended review must be later than the latest review of this claim")
    result = snapshot.model_copy(deep=True)
    result.ledger.as_of = max(snapshot.ledger.as_of, event.reviewed_on)
    result.ledger.reviews.append(event)
    materialize(result)
    return result
