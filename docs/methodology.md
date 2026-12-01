# Research and design

## Problem

Volunteer teams have a short list of organizations, uneven evidence, and limited research time. They need a defensible order for reviewing those organizations against a specific campaign. Phase 1 takes a manually curated snapshot and campaign priorities as inputs. The outputs are an evidence trail, an interpretable ordering, and a list of unresolved facts that could change that ordering.

## Prior work

| Reference | Existing capability | SponsorGraph design choice |
| --- | --- | --- |
| [SponsorUnited](https://www.sponsorunited.com/platform) | Sponsorship intelligence, deal benchmarking, and prospect discovery for rights holders and brands. | Keep the input and decision policy portable for a small team working from its own evidence. |
| [SponsorPitch](https://sponsorpitch.com/) | Searchable brand and deal data, sponsorship prospecting, and decision-maker contacts. | Start from an explicit shortlist and focus on justifying order and additional research. |
| [Instrumentl](https://www.instrumentl.com/capability/discover) | Grant and funder matching against project needs, including discovery using funder filings. | Carry over the idea of campaign-specific fit, with reviewer-assigned utilities and visible assumptions for commercial or community sponsorship. |
| [W3C PROV overview](https://www.w3.org/TR/prov-overview/) and [NetworkX MultiDiGraph](https://networkx.org/documentation/stable/reference/classes/multidigraph.html) | Provenance models describe how data was produced. Property graphs support typed, attributed relationships and parallel edges. | Store source observations on claims and use a lightweight directed graph in memory. |
| [OECD and JRC composite indicator handbook](https://www.oecd.org/en/publications/handbook-on-constructing-composite-indicators_533411815016.html) | Weighted indicators, missing-data treatment, and sensitivity and uncertainty analysis for comparing rankings. | Use fixed criterion anchors with a transparent additive utility model and separate the assumptions tested in each experiment. |

These are comparisons of publicly documented capabilities. SponsorGraph's practical contribution is the combination of a local, open-source decision workflow, source-backed assessments, typed explanations, and reproducible stress tests for reviewer-curated sponsorship data.

## Architecture

```mermaid
flowchart TD
    A["JSON or CSV snapshot"] --> B["Schema validation and identity resolution"]
    B --> C["Evidence-backed relationship graph"]
    B --> D["Campaign utility matrix"]
    D --> E["RankLab scoring and robustness"]
    D --> F["Endpoint rank sensitivity"]
    C --> G["CLI JSON explanations"]
    E --> G
    F --> G
```

Pydantic validates the schema. Ingestion verifies identity and cross-references. NetworkX stores source-backed edges in a `MultiDiGraph` so multiple relationship types can link the same endpoints. RankLab supplies deterministic scoring and simulation. The CLI assembles reports. Python's standard library reads files and formats JSON. No network requests occur at runtime.

## Graph semantics

| Relationship | Source → target |
| --- | --- |
| `operates_in` | Organization → industry |
| `interested_in` | Organization → theme |
| `targets` | Campaign → theme |
| `industry_relevant_to` | Industry → theme |
| `partnered_with` | Organization → organization or campaign |
| `sponsored` or `participated_in` | Organization → campaign |
| `hosted_by` | Campaign → organization |

Connection queries use four typed motifs, each bounded to at most three edges. They return a direct documented link, a shared theme, an industry linked to a campaign theme, or an organizational partner with a direct campaign link. Each step shows its stored direction, traversal direction, and sources. Partner edges between organizations can be traversed in either direction. The path result preserves the original edges. A shared theme or partner connection supplies context. Only a directly cited sponsorship edge records sponsorship. Graph paths do not affect the numerical score or fill missing values.

## Decision model

The campaign sets five higher-is-better, externally anchored utility criteria:

| Criterion | Example evidence |
| --- | --- |
| Mission alignment | Program descriptions tied to student entrepreneurship or an adjacent mission. |
| Geographic relevance | Local program presence or explicitly documented eligible geography. |
| Documented sponsorship history | Acknowledgement, award, or official report about comparable sponsorship. |
| Estimated sponsorship capacity | Disclosed comparable contribution scale or a relevant documented proxy. |
| Organizational outreach accessibility | A public sponsorship intake process or an official organizational contact channel. |

A reviewer records a rationale and a low, center and high utility for each assessed cell. An unknown cell uses the explicit campaign range and center. The center is a decision convention and the report includes its evidence coverage. A confirmed negative has a source-backed zero. Use the rubric and avoid double-counting the same observation when assigning utilities for history and capacity. Capacity refers to the plausible contribution scale for the campaign and requires contextual judgment.

RankLab normalizes the declared weights to sum to one and evaluates the weighted sum at the center matrix. Equal-weight and mission-only baselines use the same matrix. Low and high matrices use each cell's lower or upper endpoint. Their scores are the minimum and maximum under nominal weights over the stated independent interval box. They are scenario bounds with no coverage percentage. Assessed weight share is the total normalized weight of accepted assessments, including confirmed negatives. Deterministic ties use competition ranking (1, 1, 3). Fractional simulation ranks follow RankLab's tie rules. A top-k cutoff includes ties.

The model separates four quantities:

| Quantity | Interpretation and implementation |
| --- | --- |
| Criterion weights | Decision-maker tradeoffs. RankLab samples a Dirichlet distribution centered on the normalized active weights. Higher concentration means tighter weight variation and zero-weight criteria stay inactive. |
| Utility uncertainty | Per-prospect assessment ranges. Reports test selected low, center or high matrices and one-cell endpoints. RankLab receives zero utility noise to preserve these reviewer-specified scenarios. No utility distribution is assumed. |
| Evidence quality | Source type and directness from reviewers. The validation rules use them for admissibility and the reports expose them for review. They do not automatically scale utilities, weights or simulation noise. |
| Monte Carlo sampling error | RankLab reports standard errors and pointwise Hoeffding intervals for the estimated shares, conditional on the specified scenario and weight model. These measure finite simulation error. |

A simulated top-rank share is the alternative's fractional share of first place across the simulated weights. Even a perfectly stable policy ranking supplies no estimate of an organization's likelihood of agreeing to sponsor.

## Research prioritization

For each positive-weight cell with nonzero width, hold the other centers and policy weights fixed. Replace that cell first with its low and then its high endpoint and rescore through RankLab. Report the candidate's ranks, maximum departure from its nominal rank, and top-k membership changes. Prioritize changes to the top-k cutoff first, then larger rank movement. Utility is monotonic in that single cell for the additive model, so its rank extremes occur at the endpoints. Tied candidates at the shortlist cutoff are included.

This measures one-variable rank sensitivity. Information costs, likelihoods of new findings, simultaneous changes, and expected research benefits are outside that measure. A low-impact cell can matter jointly with other cells. The all-high and all-low matrices are deliberately extreme, simultaneous stress scenarios and can reward the mere possibility of a strong outcome for very sparse prospects.
