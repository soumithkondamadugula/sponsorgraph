# InnovateATL Phase 2 evaluation

The pilot snapshot was observed November 30, 2026. It contains 25 named prospects, 60 distinct source documents with 61 citation URLs, 176 reviewed claims, 18 typed relationships, and zero outreach outcomes. Of accepted claims, 168 cite primary sources and eight cite secondary sources. Primary sources include the organization that ran, funded, or received support for a documented program. One editorial pass applied the scoring rubric. No independent reviewer agreement or sponsorship effectiveness has been measured.

## Prospect roster

| Research segment | Documented prior participants or supporters | Newly identified in this snapshot |
| --- | --- | --- |
| Entrepreneurship | Georgia Tech CREATE-X, Tech Square Ventures, Redline Ventures, Engage | Georgia Tech ATDC |
| Education | Georgia Tech CEISMC | TAG Education Collaborative |
| Financial services | | Delta Community Credit Union, Georgia’s Own Foundation, Peach State FCU C.A.R.E.S. Foundation, Truist, Regions Bank, Bank of America, PNC Bank |
| Technology | Microsoft | Intuit Mailchimp, Google, Comcast |
| Corporate community investment | | Delta Air Lines, Georgia Power, Cox Enterprises, The UPS Foundation, The Home Depot Foundation, Arthur M. Blank Family Foundation |
| Professional services | | Deloitte |

Prior involvement comes from [InnovateATL's event acknowledgements](https://innovateatl.org/), [CEISMC's public community program page](https://s1.ceismc.gatech.edu/community), and [Tech Square ATL's coverage](https://www.techsquareatl.com/tech-square-news/2026/11/10/high-school-founders-get-their-shot-with-innovateatl). Sources sometimes describe attendees, judges and funding together. Historical relationship records use participation rather than a funding claim when the source does not specify a financial role. A new prospect label means this ledger contains no accepted prior-event affiliation for it.

## Evidence completeness

| Criterion | Accepted assessments | Unknown |
| --- | ---: | ---: |
| Mission alignment | 25 | 0 |
| Geographic relevance | 25 | 0 |
| Sponsorship history | 6 | 19 |
| Sponsorship capacity | 3 | 22 |
| Outreach accessibility | 18 | 7 |

Twenty-two organizations had a public organizational route documented. The route may be general or scoped to a program unrelated to sponsorship. Accessibility utilities cover 18 organizations and reflect the strength of the route for this campaign. The three capacity assessments use a disclosed grant range or local funded examples as bounded proxies, with a roughly $1,000 contribution scale as an analytical assumption. No prospect budget, available award or monetary value of in-kind support was inferred. Broad corporate giving totals are historical context only.

For the scoped direct, unsolicited request, three cash entries have only blocked evaluated routes: the Truist Foundation process excludes sponsorships, the UPS Foundation declines unsolicited proposals, and the Blank Family Foundation accepts grants by invitation. Regions has an invitation-only foundation route and a separate open question for its corporate process. The other 22 cash cases and all 25 in-kind cases remain unknown. Neither mode has an actionable shortlist. Recheck the legal applicant, timing, requirements and channel before classifying a route as eligible. [Truist Foundation](https://www.truistfoundation.org/grant-application) · [The UPS Foundation](https://about.ups.com/us/en/our-impact/community/the-ups-foundation-mission-and-purpose.html) · [Blank Family Foundation](https://blankfoundation.org/contact/) · [Regions](https://www.regions.com/about-regions/community-engagement/community-partners-and-associates)

## Ranking comparisons

This is a fit comparison before the eligibility gate. SponsorGraph retained the five Phase 1 criteria and their weights of 35%, 25%, 20%, 12%, and 8%. The campaign top five were Delta Community Credit Union, Cox Enterprises, CEISMC, Delta Air Lines, and ATDC.

| Comparison | Overlap with weighted top five | Jaccard similarity | Mean absolute rank change |
| --- | ---: | ---: | ---: |
| Equal weights | 4 | 0.67 | 2.76 |
| Mission only | 4 | 0.67 | 2.76 |
| Unknowns at lower bounds, assessed utilities held at center | 3 | 0.43 | 2.12 |
| Graph-only prior-event link diagnostic | 1 | 0.10 | 8.76 |

The graph diagnostic has six tied leaders. Counts include ties at the cutoff. The coverage-sensitive comparison stresses the available utility floor and leaves the production weights, rubric and unknown-center convention intact. Missing evidence can reflect sparse reporting or the type of contribution rather than poor fit. In this snapshot, education, entrepreneurship, and technology each averaged 68% of total policy weight assessed. Corporate community investment and financial services averaged about 74%. The one professional-services entry covered 88%. Lower-bound treatment dropped both education and entrepreneurship entries from the top five. With uneven sample sizes and incomplete sources, the comparison measures susceptibility to sparse evidence rather than fairness in the wider market.

History and capacity favor organizations that publish comparable cash activity. A strong founder-support program can have a clear mission fit and weakly documented event funding. A published generic contact route is weaker than a compatible sponsorship intake. Before changing weights, have reviewers compare cash asks and in-kind asks separately using anchors appropriate to each. Examples of in-kind anchors include a confirmed mentor-hour commitment or a verified venue offer. Keep modality-specific ranks experimental until comparable evidence exists and archive a side-by-side replay of any proposed policy.

## Graph contribution and sensitivity

Six prospects have a direct prior-event link. Two have a documented partner path to that event, and both already have direct links. Three prospects have a prior-event path whose steps each cite a source document unused by their five numerical assessments. Additional citation coverage alone does not demonstrate an independent predictive feature. Prior-event familiarity orders only one of the five highest policy-fit prospects in its tied lead group. The graph remains an explanation and research aid and contributes zero additional numerical weight.

The 5,000-draw RankLab simulation held the utility matrix fixed per run and varied weights with concentration 30 and seed 23. Delta Community Credit Union led the center scenario in 98.62% of draws, with Monte Carlo standard error of about 0.16 percentage points. In the all-high endpoint scenario, CEISMC was the nominal leader and held first rank in 55.58% of draws. The endpoint scenario reflects a hypothetical utility envelope. The estimates measure conditional ranking stability.

64 criterion cells could change top-five membership when perturbed one at a time. For example, ATDC's unknown sponsorship-history endpoints move it between ranks 21 and 2, from a nominal rank of 5. This supports verifying comparable funding history and applicant eligibility before relying on the nominal shortlist. No outcomes support a conclusion about better real-world prospect selection.

## Replay and remaining review

Run `python examples/evaluate_phase2.py` to reproduce the [structured results](phase2-results.json). Use Python 3.12.14 and NumPy 2.5.5 for exact replay of the published simulation numbers. On the development runner, median wall times across five repetitions were approximately 10 ms for load and materialization, 12 ms for the full pilot report, 8 ms for the endpoint scan, and 119 ms for 5,000 RankLab draws. Run `--quick --timings` to measure the current machine. These are small-pilot timings. RankLab’s pairwise comparison costs grow with the square of shortlist size.

Next, confirm the legal applicant and distinguish a direct event request from a nonprofit or district program application. Have independent reviewers audit the capacity and comparable sponsorship-history judgments, beginning with cases that can change the shortlist. Confirm a sponsor’s specific role and modality before treating past involvement as a funding precedent. Record any subsequent responses prospectively with channel and campaign context. The [review protocol](review-protocol.md) defines how to compare reviewers once both have submitted actual assessments.
