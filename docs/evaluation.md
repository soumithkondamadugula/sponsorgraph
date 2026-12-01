# Phase 1 evaluation

## Acceptance criteria

| Objective | Check |
| --- | --- |
| Evidence integrity | Every accepted assessment and every graph edge references a matching claim. Tests reject wrong entities, incompatible edge types, mismatched claim polarity, conflicting assessment evidence and insufficient source quality. |
| Ingestion and identity | JSON and CSV normalize to the same synthetic snapshot. Reordering input preserves canonical IDs and aliases, including rewritten references. |
| Score mechanics | Adding an irrelevant candidate leaves existing utilities unchanged, rescaling the weights preserves scores, zero-weight criteria stay inactive, and outcome records leave ranking unchanged. Unknown cells remain visibly distinct from documented negatives. |
| Explainability | Each accepted score exposes its rationale and source. Each unknown exposes the campaign fallback policy. Every graph step exposes its evidence and direction. |
| Baseline and robustness comparison | Compute policy, equal-weight and mission-only ranks on identical utility inputs. Change the weight concentration and utility scenario separately. Compare Monte Carlo estimates across draw counts and seeds. |
| Reproducibility | Run the same seeded experiment twice in the same environment and compare JSON output. Compare the integration result to a direct call to the pinned RankLab revision. |

## Synthetic results

The fixture contains six canonical prospects, 23 accepted criterion assessments, seven missing assessments, seven documented-in-fixture relationships, and one fictional outcome. The campaign puts 35% weight on mission, 25% on geography, 20% on history, 12% on capacity, and 8% on accessibility.

| Method | First place | Mean absolute rank shift from policy |
| --- | --- | ---: |
| Campaign policy | River Market Group | 0 |
| Equal weights | Forge Supply Guild | 1.00 |
| Mission only | Skyline Idea Lab | 1.00 |

River's nominal utility was 0.7385 and its assessed weight share was 92%. Moving only River's history to its lower endpoint moved it from rank 1 to rank 4. Resolving only Forge's missing capacity at the upper endpoint would move Forge from rank 3 to rank 1. These are deliberately constructed checks of the behavior under incomplete information. They supply no evidence of predictive effectiveness.

| Fixed utility scenario | Nominal leader | First-rank share with concentration 12 | First-rank share with concentration 60 |
| --- | --- | ---: | ---: |
| All low | North Workshop Cooperative | 29.62% | 62.54% |
| Center | River Market Group | 53.34% | 75.68% |
| All high | Unmapped Paper Studio | 100% | 100% |

Each cell uses seed 23 and 5,000 draws. All-high gives Unmapped the maximum for every unknown, which illustrates how a hypothetical envelope can favor a candidate with zero assessed weight.

At the center matrix and concentration 30, River's observed top-rank share across seeds 7, 23 and 101 ranged from 62.60% to 67.60% at 500 draws and from 64.36% to 64.85% at 10,000 draws. Estimated sampling standard error fell from about 2.1–2.2 percentage points to about 0.48 percentage points. A narrower Monte Carlo error band still leaves the much larger differences across utility scenarios and weighting assumptions.

The full seeded results include pointwise intervals and expected ranks. They were generated with Python 3.12.14 and NumPy 2.5.5. Use the same versions for exact replay. Other environments can differ slightly.

```sh
python -m pip install '.[dev]' 'numpy==2.5.5'
python examples/experiment.py > experiment-results.json
```

## InnovateATL example

[The pilot snapshot](../examples/innovateatl-pilot.json) encodes six illustrative judgments from public organizational sources for Delta Air Lines and Georgia Power, as well as a documented host relation and a thematic path. Both capacity estimates remain unknown. The dataset records zero outreach outcomes. It demonstrates the workflow with real documentation and reviewer-specified policy choices. The pilot lacks independent reviewer agreement, a complete prospect universe and observed results.

## Limitations and Phase 2

- Real inputs require manual verification and maintenance. Source type and directness are reviewer judgments. Links can go stale. Snapshot version 1 has no structured effective-date ranges, archival copies, or adjudication history.
- The weighted sum allows strong criteria to compensate for weak ones. Treat verified eligibility and conflicts as shortlist review decisions in Phase 1. Capacity estimates require comparable contribution evidence and may stay unknown.
- The bounded graph covers only its documented relationships. Matrices and pairwise diagnostics target small shortlists. RankLab computes pairwise diagnostics for each draw, so the simulation grows quadratically in prospect count.
- Pilot Phase 2 with 15–25 Atlanta-area organizations. Have two reviewers independently score a subset, record disagreements and source gaps, and revise the rubric. Compare static rules on shortlist agreement and reviewer time. Keep eligibility checks and separate treatment of cash and in-kind capacity explicit.
- Record dated outcomes prospectively with clear denominators and consistent status definitions. Review top-k agreement, time spent researching, evidence coverage and whether prioritized checks actually changed a decision. Treat response and sponsorship rates as descriptive and report outreach selection. Revisit predictive modeling only after enough comparable, well-labeled observations exist to justify out-of-sample evaluation.
