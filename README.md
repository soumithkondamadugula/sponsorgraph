# SponsorGraph

SponsorGraph helps small teams decide which sponsorship prospects to research first. It ranks a curated shortlist against a campaign policy, cites the evidence behind each assessment, and shows where missing information or different priorities could change the order.

## Interactive workspace

[Open the live SponsorGraph workspace](https://sponsorgraph-workspace.vercel.app/) to explore the InnovateATL evidence, compare rank bounds, and plan fit and eligibility research.

[Desktop screenshot](docs/workspace-desktop.webp) · [Mobile screenshot](docs/workspace-mobile.webp) · [Architecture and testing](docs/workspace.md)

[![SponsorGraph research planner on desktop](docs/workspace-desktop.webp)](https://sponsorgraph-workspace.vercel.app/)

## Install

Python 3.10+ and Git are required. The install fetches a pinned revision of [RankLab](https://github.com/soumithkondamadugula/ranklab).

```sh
git clone https://github.com/soumithkondamadugula/sponsorgraph.git
cd sponsorgraph
python -m venv .venv
source .venv/bin/activate
python -m pip install '.[dev]'
python -m pytest
```

## Run

```sh
sponsorgraph validate examples/synthetic.json
sponsorgraph validate examples/csv
sponsorgraph connect examples/synthetic.json demo forge
sponsorgraph rank examples/synthetic.json demo --draws 5000 --seed 23
sponsorgraph research examples/synthetic.json demo --top-k 2
python examples/experiment.py
```

The CLI writes JSON to stdout. Redirect output to a file if you want to archive a decision. The rank output includes criteria, rationales, sources, known-evidence coverage, score bounds, graph paths, two baselines, and simulated rank shares. Scores are decision utilities on a 0–1 scale. Simulated shares describe rankings under specified assumptions.

## Phase 3 research planning

Use `joint` for exact fixed-weight rank bounds, `plan` for separate fit and eligibility research budgets, and `applicant` for read-only scenario inspection.

- [Mathematics, algorithms, and CLI examples](docs/phase3-methods.md)
- [Experimental findings and figures](docs/phase3-evaluation.md)

## InnovateATL Phase 2

The [reviewed pilot snapshot](examples/innovateatl-phase2.json) covers 25 Atlanta-area prospects. It includes a public evidence ledger, dated review events, campaign-fit assessments, and separate cash and in-kind eligibility decisions.

```sh
sponsorgraph snapshot examples/innovateatl-phase2.json
sponsorgraph pilot examples/innovateatl-phase2.json innovateatl --mode cash
sponsorgraph pilot examples/innovateatl-phase2.json innovateatl --mode in_kind
python examples/evaluate_phase2.py
```

- [Ledger format and CLI workflow](docs/phase2-ledger.md)
- [Phase 2 findings and source coverage](docs/phase2-evaluation.md)
- [Independent review protocol and templates](docs/review-protocol.md)

## Phase 1 pilot

```sh
sponsorgraph rank examples/innovateatl-pilot.json innovateatl --draws 5000 --seed 23
sponsorgraph connect examples/innovateatl-pilot.json innovateatl delta
sponsorgraph research examples/innovateatl-pilot.json innovateatl
```

The small pilot snapshot contains public organizational evidence for two illustrative prospects and zero outreach outcomes. The policy weights, utility estimates, and shortlist reflect an exploratory review. Verify applicant eligibility and the current organizational route before acting. The separate synthetic snapshot uses fictional entities, reserved example domains, and one fictional outcome to exercise the full pipeline.

- [Data format and validation](docs/data.md)
- [Architecture, research and methodology](docs/methodology.md)
- [Evaluation, limitations and Phase 2](docs/evaluation.md)
- [Machine-readable experiment results](docs/experiment-results.json)

Licensed under [MIT](LICENSE).
