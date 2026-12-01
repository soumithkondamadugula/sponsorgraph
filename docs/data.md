# Campaign snapshots

Run `sponsorgraph validate PATH` before ranking. Pass a UTF-8 JSON file or a directory of UTF-8 CSV tables. Version 1 uses one snapshot at a time. Curate and version sources upstream.

## Records

| Record | Fields and constraints |
| --- | --- |
| Organization | `id`, `name`, optional HTTP(S) `website`. Represents a named organizational entity. |
| Campaign | `id`, `name`, `description`, `geography`, `prospect_ids`, `criteria`. An empty prospect list is valid for graph-only use. |
| Topic | `id`, `name`, `kind` of `industry` or `theme`. A theme can represent a campaign objective or a stated organizational interest. |
| Evidence | `id`, HTTP(S) `source_url`, ISO `observed_on`, concise `statement`, `source_type`, `directness`, and precisely scoped `claim`. |
| Relationship | `id`, `source`, `target`, `relation`, `evidence_ids`. Requires a matching claim about the exact edge. |
| Assessment | `organization`, `campaign`, `criterion`, `status`, `utility`, `rationale`, `evidence_ids`. One accepted assessment per campaign, organization and criterion. |
| Outcome | `id`, `organization`, `campaign`, ISO `recorded_on`, `status`, optional `note`. Entries are observations and have no ranking effect. |

Use lowercase IDs that start with a letter and contain up to 80 letters, digits, underscores or hyphens. Organizations, campaigns and topics share a node ID namespace. Evidence, relationships and outcomes each have their own record ID namespace. Dates use `YYYY-MM-DD`. `observed_on` records when a reviewer observed the source. Use the evidence statement to preserve the source's temporal and geographic scope when material. Use public organizational sources and omit personal contact details. Outcome values are `contacted`, `no_response`, `declined`, `interested` and `committed`.

## Evidence and assessment

```json
{
  "id": "river-criteria-brief",
  "source_url": "https://river.example.org/programs",
  "observed_on": "2026-11-30",
  "statement": "Fictional annual report describes a comparable student event sponsorship.",
  "source_type": "primary",
  "directness": "direct",
  "claim": {
    "kind": "criterion",
    "organization": "river",
    "campaign": "demo",
    "criterion": "sponsorship_history",
    "polarity": "support"
  }
}
```

- `source_type` is `primary`, `secondary`, or `unverified`. `directness` is `direct` or `indirect`. These are reviewer-assigned metadata. A valid citation proves the claim was referenced consistently in the dataset. A human reviews the actual source and its applicability.
- A criterion claim has `organization`, `campaign`, `criterion`, and `polarity` of `support` or `negative`. Here, `negative` means the source explicitly supports the applicable zero anchor. A missing website mention or an unanswered email supplies no such evidence.
- A relationship claim has `kind: "relationship"` and the relationship's exact `source`, `target`, and `relation`. The edge types and their directions are listed in the [methodology](methodology.md).
- An accepted claim must cite at least one primary or secondary source. An accepted edge or confirmed negative must have at least one direct primary or secondary citation. Claims of both polarities for the same assessment scope must be resolved before accepting an assessment. A snapshot can retain unadjudicated claims without an accepted assessment.
- An assessment uses `status: "assessed"` for an evidence-supported utility with its reasoning and explicit bounds. Use `status: "confirmed_negative"` with `{"low":0,"center":0,"high":0}` for an explicitly supported zero anchor. An omitted assessment becomes unknown. Rank output reports any unadjudicated claims alongside the unknown state.
- A campaign defines all five criteria in a map. Each criterion has a `weight` in [0, 1], a `rubric` that explains its utility anchors, and an `unknown` utility range. Utility ranges satisfy `0 <= low <= center <= high <= 1`. Unknown ranges must have positive width. At least one policy weight must be positive.

## JSON and CSV ingestion

JSON uses `{"schema_version":1,"kind":"synthetic" | "real","organizations":[...],"campaigns":[...]}` with optional arrays `topics`, `evidence`, `relationships`, `assessments`, and `outcomes`. The pipe above denotes the two possible values.

CSV uses a `manifest.json` containing only `schema_version` and `kind`. Add `organizations.csv` and `campaigns.csv`, plus the remaining tables above as needed. Use the field names as headers. Encode lists and nested objects as JSON in the corresponding CSV cell (`prospect_ids`, `criteria`, `claim`, `evidence_ids`, and `utility`). Spreadsheet exports or a CSV writer handle the required quote escaping. An empty optional scalar cell is absent. See the minimal [CSV snapshot](../examples/csv) and the fully populated [fictional JSON snapshot](../examples/synthetic.json).

## Duplicate handling

Organization records with different IDs share an identity when both their normalized exact name and exact website host match, after case and whitespace normalization, Unicode NFKC, and removal of one leading `www.` from the host. The lexicographically first ID is canonical. The ingestion result returns the alias map and rewrites references in campaign shortlists, claims, relationships, assessments, and outcomes. Duplicate literal IDs, repeated assessment keys and repeated relationships fail with validation errors, including when consolidation exposes a conflict. Organizations with no website require manual identity review. This rule deliberately leaves abbreviations, brands, subsidiaries and ambiguous name or domain matches for a human to resolve.
