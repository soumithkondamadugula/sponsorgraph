# Phase 2 evidence ledger

Install from the repository with `python -m pip install '.[dev]'`. The existing Phase 1 inputs and commands remain usable. Phase 2 stores its claim ledger in a separate JSON snapshot.

```sh
sponsorgraph snapshot examples/innovateatl-phase2.json > /tmp/innovateatl-snapshot-report.json
sponsorgraph pilot examples/innovateatl-phase2.json innovateatl --mode cash > /tmp/innovateatl-cash.json
sponsorgraph pilot examples/innovateatl-phase2.json innovateatl --mode in_kind > /tmp/innovateatl-in-kind.json
python examples/evaluate_phase2.py
python examples/evaluate_phase2.py --quick --timings
```

`snapshot` validates the ledger and emits a normalized Phase 1-compatible `dataset`, the canonical organization alias map, quality metrics, and SHA-256 digests for the full input and projected dataset. To run an original Phase 1 command on the projection, extract the `dataset` object into its own JSON file. Its scores and graph describe fit without the separate route gate. Use `pilot` for eligibility decisions. Both support modes use the existing campaign fit utilities, since the available data cannot justify a second calibrated ranking.

## Snapshot format

| Entry | Content |
| --- | --- |
| `base` | Phase 1 dataset header, organizations, campaigns and prospect lists, topics and optional outcome records. Phase 2 evidence, edges, and assessments are supplied by the ledger. |
| `ledger.as_of` | ISO date that fixes the evaluation cutoff. Claims and review events must be dated on or before it. |
| `ledger.applicant_scope` | Short description of the applicant, request and assumptions. Treat a changed applicant or request as a new policy review. |
| `ledger.prospect_segments` | Optional prospect ID mapping to one of the stated comparison groups. |
| `ledger.sources` | Source ID, HTTP(S) URL, publisher, and quality category. Only known tracking parameters are stripped and query parameters are normalized. Page and fragment locators are preserved in citations. Document counts collapse fragments separately. |
| `ledger.claims` | Claim ID, source ID, observation date, `origin` (manual or extracted), claim kind, organization, campaign, stable proposition or route `key`, statement, polarity, and directness. Criterion, typed edge endpoints, and support mode are required for their applicable claim kinds. |
| `ledger.reviews` | Immutable claim decision history with date, reviewer ID, rationale, and SHA-256 fingerprint of the reviewed source and claim fields. |
| `ledger.judgments` | Dated reviewer utilities, criterion, organization, campaign, rationale and IDs of reviewed claims. Dates and citations govern which judgment can enter the scoring matrix. |

Claim kinds are `criterion`, `relationship`, `program`, `route`, `requirement`, `eligibility`, and `support`. Use stable keys across citations about a specific proposition. Eligibility claims and actionable route requirements use the same key and support mode. Each eligibility claim carries the applicant-scope SHA-256 from the pilot report. Changing the applicant scope invalidates prior determinations for the new evaluation. Use `prior-campaign` for a sourced positive edge to a historical campaign node with the present campaign in the claim's campaign field. This records historical involvement, including participation when financial details are unavailable.

## Maintenance workflow

1. Add public source and claim records to a working copy. Keep extracted content labeled `extracted` and without a review decision. The pipeline runs offline. It validates URL syntax, provenance fields, chronology, types, and references. It does not fetch pages, check robots directives, or decide that a sentence supports a claim. During source research, use publicly accessible endpoints and respect restrictions and authentication boundaries.
2. Review a claim against the source. Append a dated decision into a new file. Claims and source records already reviewed are immutable by convention and fingerprints enforce exact match. Add a new observation when content changes. A later rejection withdraws the earlier record while preserving its review trail.
3. Add or renew criterion judgments only after verifying the cited claims. Each criterion judgment has a reviewer, date, numeric utility interval, reason and matching citations. A changed latest review requires reconsidering the judgment if its date predates that review.
4. Validate and archive the new snapshot and its digest in version control. Run the evaluation script to check the effect on the shortlist and note the version and scope used.

```sh
# Example review using a copy of the ledger. Supply the actual reviewer ID and date.
sponsorgraph review draft.json claim-to-review accept --review-id review-001 \
  --reviewer reviewer-id --date YYYY-MM-DD --rationale 'Summarize what the source establishes.' \
  > reviewed.json
sponsorgraph snapshot reviewed.json
```

The ledger preserves one decision per claim per calendar day. A later acceptance or rejection can supersede a decision. Two independent reviewers work on separate copies until adjudication. A citation with no accepted decision is quarantined. Conflicting accepted polarity quarantines both sides of a scope. Criterion scope is the campaign, organization, and criterion. Relationship scope uses canonical endpoints and edge type, and treats organization-to-organization partnerships as symmetric. Other claim kinds use kind, organization, campaign, key and modality. Structured scope catches direct opposition. Reviewers still need to flag semantic conflicts, inconsistent dates, revised programs and unclear role descriptions.

Identity resolution follows Phase 1's exact normalized name plus website-host rule. Duplicate source observation keys are rejected. Source aliases remain visible in the history and are grouped by canonical citation URL in the quality report. URL grouping cannot detect mirrored documents. Every claim age compares `as_of` with its observation date. Historical events can be old even when recently observed. The 365-day freshness window is a pilot setting. Stale positive eligibility loses shortlist access until verified again. Stale negative determinations maintain a block for that route until reviewed. Other stale evidence is flagged and remains available for retrospective comparisons.

## Eligibility gate

A route needs a reviewed direct requirement plus a matching direct determination. Eligibility means the scoped applicant satisfies the stated route requirements. It does not imply sponsorship. A support observation describes a potential modality or historical example and has no effect on eligibility. Multiple routes stay separate. Any verified eligible route allows that support mode into the actionable shortlist. All reviewed routes must be blocked for the mode to be classified ineligible. An open question or lack of a verified route leaves the mode unknown. Reuse neither a cash requirement for in-kind support nor a foundation exclusion for a distinct corporate route.
