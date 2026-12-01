"""Prepare evidence-grounded utility matrices and delegate scoring to RankLab."""

from bisect import bisect_right
from dataclasses import dataclass

from ranklab import evaluate, score

from .models import Criterion, CriterionClaim

CRITERIA = tuple(Criterion)
TIE_TOLERANCE = 1e-12


def _ranks(scores):
    """Competition ranks for deterministic reports, with the RankLab tie tolerance."""
    ascending = sorted(scores)
    return [1 + len(scores) - bisect_right(ascending, value + TIE_TOLERANCE) for value in scores]


def _leaders(ids, scores):
    return [org for org, rank in zip(ids, _ranks(scores)) if rank == 1]


@dataclass(frozen=True)
class Decision:
    campaign: str
    policy: dict
    ids: list[str]
    cells: list[list[dict]]

    @property
    def weights(self):
        return [self.policy[key]["weight"] for key in CRITERIA]

    def matrix(self, bound="center"):
        return [[cell["utility"][bound] for cell in row] for row in self.cells]

    def explain(self):
        center = score(self.matrix(), self.weights).tolist()
        low = score(self.matrix("low"), self.weights).tolist()
        high = score(self.matrix("high"), self.weights).tolist()
        ranks = _ranks(center)
        total = sum(self.weights)
        records = []
        for i, org in enumerate(self.ids):
            details = dict(zip((key.value for key in CRITERIA), self.cells[i]))
            coverage = sum(weight for weight, cell in zip(self.weights, self.cells[i]) if cell["status"] != "unknown")
            records.append({
                "organization": org,
                "rank": ranks[i],
                "priority_score": center[i],
                "nominal_weight_utility_bounds": [low[i], high[i]],
                "assessed_weight_share": coverage / total,
                "criteria": details,
            })
        return sorted(records, key=lambda row: (row["rank"], -row["priority_score"], row["organization"]))

    def robustness(self, *, draws=5000, seed=0, concentration=30.0, scenario="center"):
        """Sample policy weights for a fixed utility scenario."""
        return evaluate(self.matrix(scenario), self.weights, names=self.ids,
                        draws=draws, seed=seed, concentration=concentration, noise=0.0)

    def research_priorities(self, *, top_k=1):
        if not 1 <= top_k <= len(self.ids):
            raise ValueError("top_k must be between 1 and the number of prospects")
        matrix = self.matrix()
        weights = self.weights
        nominal = _ranks(score(matrix, weights).tolist())
        results = []
        for i, row in enumerate(self.cells):
            for j, cell in enumerate(row):
                bounds = cell["utility"]
                if weights[j] == 0 or bounds["low"] == bounds["high"]:
                    continue

                end_ranks = {}
                top_k_changes = {}
                for bound in ("low", "high"):
                    scenario = [values.copy() for values in matrix]
                    scenario[i][j] = bounds[bound]
                    endpoint = _ranks(score(scenario, weights).tolist())
                    end_ranks[bound] = endpoint[i]
                    top_k_changes[bound] = [
                        org for org, before, after in zip(self.ids, nominal, endpoint)
                        if (before <= top_k) != (after <= top_k)
                    ]

                movement = max(abs(rank - nominal[i]) for rank in end_ranks.values())
                if movement or any(top_k_changes.values()):
                    results.append({
                        "organization": self.ids[i],
                        "criterion": CRITERIA[j].value,
                        "status": cell["status"],
                        "utility": bounds,
                        "nominal_rank": nominal[i],
                        "endpoint_ranks": end_ranks,
                        "changed_top_k_members": top_k_changes,
                        "max_rank_movement": movement,
                    })

        return sorted(results, key=lambda item: (
            not any(item["changed_top_k_members"].values()),
            -item["max_rank_movement"], item["organization"], item["criterion"],
        ))

    def baselines(self):
        matrix = self.matrix()
        methods = {
            "equal_weight": [1] * len(CRITERIA),
            "mission_only": [int(key == Criterion.MISSION) for key in CRITERIA],
        }
        results = {}
        nominal_ranks = _ranks(score(matrix, self.weights).tolist())
        for name, weights in methods.items():
            scores = score(matrix, weights).tolist()
            ranks = _ranks(scores)
            results[name] = {
                "leaders": _leaders(self.ids, scores),
                "ranks": dict(zip(self.ids, ranks)),
                "mean_absolute_rank_shift_from_policy": sum(
                    abs(policy_rank - rank) for policy_rank, rank in zip(nominal_ranks, ranks)
                ) / len(self.ids),
            }
        return results


def prepare_decision(dataset, campaign_id):
    campaign = next((item for item in dataset.campaigns if item.id == campaign_id), None)
    if campaign is None:
        raise ValueError(f"unknown campaign: {campaign_id}")
    if not campaign.prospect_ids:
        raise ValueError(f"{campaign_id}: no reviewed prospects on the campaign list")

    policy = {key: val.model_dump(mode="json") for key, val in campaign.criteria.items()}
    evidence = {item.id: item.model_dump(mode="json") for item in dataset.evidence}
    assessments = {
        (item.organization, item.criterion): item for item in dataset.assessments
        if item.campaign == campaign_id
    }
    pending_evidence = {}
    for item in dataset.evidence:
        claim = item.claim
        if isinstance(claim, CriterionClaim) and claim.campaign == campaign_id:
            pending_evidence.setdefault((claim.organization, claim.criterion), []).append(evidence[item.id])
    ids = sorted(campaign.prospect_ids)
    cells = []
    for org in ids:
        row = []
        for key in CRITERIA:
            item = assessments.get((org, key))
            if item is None:
                row.append({
                    "status": "unknown",
                    "utility": policy[key]["unknown"],
                    "rationale": "No accepted assessment. Utility range and center come from campaign policy.",
                    "evidence": [],
                    "unadjudicated_evidence": pending_evidence.get((org, key), []),
                })
            else:
                row.append({
                    "status": item.status,
                    "utility": item.utility.model_dump(mode="json"),
                    "rationale": item.rationale,
                    "evidence": [evidence[evidence_id] for evidence_id in item.evidence_ids],
                })
        cells.append(row)
    return Decision(campaign_id, policy, ids, cells)
