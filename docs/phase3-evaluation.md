# Phase 3 results

## What was evaluated

The study uses the unmodified 25-prospect InnovateATL snapshot, a known three-variable threshold fixture, and seeded synthetic pools of 6, 30, and 120 prospects. The pilot budget replay uses the 22 prospects without a confirmed cash-route exclusion, while the full joint analysis covers all 25 fit profiles. Each strategy receives the same catalog and hypothetical 30, 60, or 120-minute budget. One-time setup costs and overlapping targets apply equally to every strategy.

The ranking results reproduce the Phase 2 campaign weights. For the budget replay, assume a completed task reveals every covered utility exactly. Twelve predeclared worlds supply those values: all low, all center, all high, and nine seeded mixed endpoint stresses. These worlds have no calibrated probabilities. Their descriptive means compare the strategies under the same conditions. The random baseline additionally averages ten task-order seeds. No observation measures real-world resolution rate or time saved.

## Exact rank bounds and collective effects

**All 25 pilot prospects are individually possible top-five members. None is guaranteed.** All witnesses are conditional on the independent intervals and fixed campaign weights. The 25 membership statements do not imply that all 25 can be shortlisted in the same realization.

The all-pairs scan plus two additional selected triples tested **7,752 distinct groups**. Of those, 5,952 affected some top-five membership and 682 changed at least one member only collectively. In 30 groups, every individual variable was silent for the entire shortlist. A concrete case lowers Cox Enterprises' mission and geography utilities together. Either adjustment alone leaves the shortlist unchanged. Together, Comcast enters and Cox exits. Another case lowers ATDC and CEISMC sponsorship history together with Comcast capacity. CREATE-X enters only when all three are lowered in this selected group. The largest observed symmetric difference was four memberships across the tested perturbation grids.

![Exact fit rank ranges for the InnovateATL pilot](figures/phase3-rank-ranges.svg)

The known fixture has a fixed leader at 0.65 and a challenger at 0.40. Each of three cells can add 0.10 to the challenger’s score. Every pair leaves the leader in place. All three can raise the challenger to 0.70 and flip the leader. The automated suite also verifies score and rank extrema against exhaustive box vertices in 24 seeded fixtures, including fixed resolutions, and verifies the budget solver against independently enumerated subsets in 20 fixtures.

## Pilot budget replay

At 60 minutes, the cost-aware plan used 60 minutes and reduced summed rank spans by a mean of **7.00 rank positions**, with no top-five membership resolved. At 120 minutes, it used **114 minutes**, included seven tasks covering 18 cells, and reduced rank spans by a mean of **19.83**, resolving a mean of **0.67** candidate memberships. In the least favorable tested world, the 120-minute plan resolved zero memberships and reduced rank spans by zero. The objective measures useful coverage even when exact bounds remain broad.

| 120-minute strategy | Minutes used | Mean reduction in summed rank spans | Mean resolved top-five memberships |
| --- | ---: | ---: | ---: |
| Marginal gain per minute | 114 | 19.83 | 0.67 |
| Simple greedy gain | 111 | 15.67 | 0.50 |
| One-at-a-time endpoints | 117 | 10.33 | 0.17 |
| Largest utility range | 116 | 8.00 | 0.25 |
| Random, ten-seed mean | 118.4 | 1.88 | 0.00 |

![Research budget versus reductions in rank uncertainty](figures/phase3-budget-performance.svg)

An independent 60-minute eligibility budget schedules three applicant-route checks in the sample catalog. It leaves all verified states unchanged. The example applicant scenario shows how hypothetical route findings affect a conditional shortlist while preserving the verified snapshot. Use the scenario for analysis while gathering the applicant-specific facts needed for a real eligibility decision.

## Synthetic comparisons and scaling

On 12 tractable synthetic catalogs at 45 minutes, cost-aware greedy matched the exact weighted-coverage optimum **8 times**. Its mean objective ratio was **96.17%**, with a minimum of **83.01%**. These figures characterize the named synthetic catalogs. On the 120-prospect case at 60 minutes, largest-range selection yielded a greater mean rank-span reduction than the cost-aware plan (29.00 versus 24.17), even though it obtained fewer coverage points. The coverage objective is a surrogate for research relevance and heuristic agreement with exact coverage does not imply optimal post-research ranking.

| Case | Prospects / positive tasks | Exact rank bounds, median ms | All strategy comparisons, median ms | Strategy comparison peak Python allocation |
| --- | ---: | ---: | ---: | ---: |
| Small synthetic | 6 / 12 | 0.10 | 2.96 | 46 KiB |
| Pilot fit pool | 22 / 46 | 0.20 | 10.47 | 255 KiB |
| Medium synthetic | 30 / 68 | 0.25 | 16.63 | 338 KiB |
| Large synthetic | 120 / 270 | 0.88 | 132.45 | 1,602 KiB |

Timings are medians of five development-runner repetitions. Exact bounds include constructing the utility box. Strategy timing includes a 120-minute sweep across the methods and building the endpoint priority baseline. Peak Python allocations were measured separately via `tracemalloc`. They exclude untracked native memory and are not process RSS. [Machine-readable performance sample](phase3-performance.json)

## Replay

```sh
python -m pip install '.[dev]'
python examples/evaluate_phase3.py > phase3-replay.json
python examples/evaluate_phase3.py --profile > phase3-profile.json
python -m pip install 'matplotlib==3.10.8'
python examples/plot_phase3.py
```

The [committed deterministic results](phase3-results.json) use Python 3.12.14 and NumPy 2.5.5. Profile values vary by machine and run. The plotting dependency is optional for recreating the SVG files. The evidence ledger, applicant gate, original experiments, and RankLab dependency stay at the Phase 2 baseline.

The main limitations are broad interval inputs, unmeasured task cost and success, and the independent utility box. Research that constrains several values together may materially tighten the real feasible set. A shared setup currently affects cost only. The simulator assumes exact resolution and uses one-shot plans, with no assignment of probabilities to outcomes or learning from intermediate results. Measure human research durations, which cells each completed investigation actually resolves, and whether a documented eligibility decision becomes possible before assessing operational impact. [Mathematics and limitations](phase3-methods.md)
