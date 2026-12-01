# SponsorGraph

SponsorGraph helps small teams decide which sponsorship prospects to research first. It ranks a curated shortlist against a campaign policy, cites the evidence behind each assessment, and shows where missing information or different priorities could change the order.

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

## InnovateATL pilot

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
