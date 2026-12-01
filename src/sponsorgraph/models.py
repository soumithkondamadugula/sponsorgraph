"""Schema for reviewer-curated campaign snapshots."""

from datetime import date
from enum import Enum
from typing import Annotated, Literal

from pydantic import (
    BaseModel, BeforeValidator, ConfigDict, Field, HttpUrl, StrictFloat, StringConstraints,
    field_validator, model_validator,
)

Identifier = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_-]{0,79}$")]
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
Utility = Annotated[StrictFloat, Field(ge=0, le=1)]
EvidenceIDs = Annotated[list[Identifier], Field(min_length=1)]


def _iso_date(value):
    if type(value) is date:
        return value
    if isinstance(value, str) and len(value) == 10:
        parsed = date.fromisoformat(value)
        if parsed.isoformat() == value:
            return parsed
    raise ValueError("expected an ISO calendar date (YYYY-MM-DD)")


ObservedDate = Annotated[date, BeforeValidator(_iso_date)]


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Criterion(str, Enum):
    MISSION = "mission_alignment"
    GEOGRAPHY = "geographic_relevance"
    HISTORY = "sponsorship_history"
    CAPACITY = "sponsorship_capacity"
    ACCESS = "outreach_accessibility"


class UtilityRange(Record):
    low: Utility
    center: Utility
    high: Utility

    @model_validator(mode="after")
    def ordered(self):
        if not self.low <= self.center <= self.high:
            raise ValueError("expected low <= center <= high")
        return self


class CriterionPolicy(Record):
    weight: Utility
    rubric: Text
    unknown: UtilityRange

    @field_validator("unknown")
    @classmethod
    def unknown_has_range(cls, value):
        if value.low == value.high:
            raise ValueError("missing evidence requires a non-degenerate utility range")
        return value


class Organization(Record):
    id: Identifier
    name: Text
    website: HttpUrl | None = None


class Campaign(Record):
    id: Identifier
    name: Text
    description: Text
    geography: Text
    prospect_ids: list[Identifier]
    criteria: dict[Criterion, CriterionPolicy]

    @model_validator(mode="after")
    def complete_policy(self):
        if set(self.criteria) != set(Criterion):
            raise ValueError("campaign must configure all five criteria")
        if not any(policy.weight > 0 for policy in self.criteria.values()):
            raise ValueError("at least one criterion weight must be positive")
        if len(set(self.prospect_ids)) != len(self.prospect_ids):
            raise ValueError("duplicate prospect ID")
        return self


class Topic(Record):
    id: Identifier
    name: Text
    kind: Literal["industry", "theme"]


class CriterionClaim(Record):
    kind: Literal["criterion"]
    organization: Identifier
    campaign: Identifier
    criterion: Criterion
    polarity: Literal["support", "negative"]


Relation = Literal[
    "operates_in", "interested_in", "targets", "industry_relevant_to",
    "partnered_with", "sponsored", "hosted_by", "participated_in",
]


class RelationshipClaim(Record):
    kind: Literal["relationship"]
    source: Identifier
    target: Identifier
    relation: Relation


class Evidence(Record):
    id: Identifier
    source_url: HttpUrl
    observed_on: ObservedDate
    statement: Text
    source_type: Literal["primary", "secondary", "unverified"]
    directness: Literal["direct", "indirect"]
    claim: Annotated[CriterionClaim | RelationshipClaim, Field(discriminator="kind")]

    @field_validator("source_url")
    @classmethod
    def public_url(cls, value):
        if value.username is not None or value.password is not None:
            raise ValueError("source URL must not contain credentials")
        return value



class Relationship(Record):
    id: Identifier
    source: Identifier
    target: Identifier
    relation: Relation
    evidence_ids: EvidenceIDs


class Assessment(Record):
    organization: Identifier
    campaign: Identifier
    criterion: Criterion
    status: Literal["assessed", "confirmed_negative"]
    utility: UtilityRange
    rationale: Text
    evidence_ids: EvidenceIDs

    @model_validator(mode="after")
    def negative_anchor(self):
        if self.status == "confirmed_negative" and self.utility.high != 0:
            raise ValueError("confirmed_negative requires the zero utility anchor")
        if self.status == "assessed" and self.utility.high == 0:
            raise ValueError("use confirmed_negative for a confirmed zero")
        return self


class Outcome(Record):
    id: Identifier
    organization: Identifier
    campaign: Identifier
    recorded_on: ObservedDate
    status: Literal["contacted", "no_response", "declined", "interested", "committed"]
    note: Text | None = None


class Dataset(Record):
    schema_version: Literal[1]
    kind: Literal["synthetic", "real"]
    organizations: list[Organization]
    campaigns: Annotated[list[Campaign], Field(min_length=1)]
    topics: list[Topic] = Field(default_factory=list)
    evidence: list[Evidence] = Field(default_factory=list)
    relationships: list[Relationship] = Field(default_factory=list)
    assessments: list[Assessment] = Field(default_factory=list)
    outcomes: list[Outcome] = Field(default_factory=list)

    @field_validator("schema_version", mode="before")
    @classmethod
    def integer_version(cls, value):
        if type(value) is not int:
            raise ValueError("schema_version must be an integer")
        return value
