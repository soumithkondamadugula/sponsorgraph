"""Exact additive-box rank bounds and finite joint perturbation diagnostics."""

from bisect import bisect_right
from dataclasses import dataclass
from itertools import combinations, product

from ranklab import score

from .decision import CRITERIA, TIE_TOLERANCE, _ranks

MAX_GROUP_SIZE = 8


@dataclass(frozen=True, order=True)
class Cell:
    organization: str
    criterion: str


class UtilityBox:
    """Independent cell intervals at fixed, nonnegative campaign weights."""

    def __init__(self, decision, top_k):
        if not 1 <= top_k <= len(decision.ids):
            raise ValueError("top_k must be between 1 and the number of prospects")
        self.ids = decision.ids
        self.top_k = top_k
        self.weights = decision.weights
        self.positions = {
            Cell(org, criterion.value): (i, j)
            for i, org in enumerate(self.ids) for j, criterion in enumerate(CRITERIA)
        }
        self.low = decision.matrix("low")
        self.center = decision.matrix()
        self.high = decision.matrix("high")
        self.score_low = score(self.low, self.weights).tolist()
        self.score_center = score(self.center, self.weights).tolist()
        self.score_high = score(self.high, self.weights).tolist()
        self._perturbed_rows = {}
        self.active = {
            target: (self.low[i][j], self.center[i][j], self.high[i][j])
            for target, (i, j) in self.positions.items()
            if self.weights[j] > 0 and self.low[i][j] < self.high[i][j]
        }

    def members(self, scores):
        return frozenset(org for org, rank in zip(self.ids, _ranks(scores)) if rank <= self.top_k)

    def rank_bounds(self, fixed=None):
        """Return attainable marginal score/rank bounds under optional fixed values."""
        low, high = self.score_low, self.score_high
        if fixed:
            lo_rows = {}
            hi_rows = {}
            for target, value in fixed.items():
                if target not in self.active or not self.active[target][0] <= value <= self.active[target][2]:
                    raise ValueError(f"resolution outside active utility range: {target}")
                i, j = self.positions[target]
                lo_rows.setdefault(i, self.low[i].copy())[j] = value
                hi_rows.setdefault(i, self.high[i].copy())[j] = value
            low, high = low.copy(), high.copy()
            for i, lo, hi in zip(lo_rows, score(list(lo_rows.values()), self.weights),
                                 score(list(hi_rows.values()), self.weights)):
                low[i], high[i] = float(lo), float(hi)

        ordered_low, ordered_high = sorted(low), sorted(high)
        size = len(self.ids)
        return {
            org: {
                "score": [lo, hi],
                "rank": [
                    1 + size - bisect_right(ordered_low, hi + TIE_TOLERANCE),
                    size - bisect_right(ordered_high, lo + TIE_TOLERANCE) + int(hi <= lo + TIE_TOLERANCE),
                ],
            }
            for org, lo, hi in zip(self.ids, low, high)
        }

    def membership_bounds(self, fixed=None):
        bounds = self.rank_bounds(fixed)
        possible = {org for org, row in bounds.items() if row["rank"][0] <= self.top_k}
        guaranteed = {org for org, row in bounds.items() if row["rank"][1] <= self.top_k}
        return possible, guaranteed

    def summary(self):
        possible, guaranteed = self.membership_bounds()
        nominal = self.members(self.score_center)
        return {
            "top_k": self.top_k,
            "tie_policy": "Competition rank; include all candidates at rank k, using the Phase 1 score tolerance.",
            "method": "Exact marginal bounds for independent utility intervals at fixed policy weights.",
            "nominal": sorted(nominal),
            "nominal_ranks": dict(zip(self.ids, _ranks(self.score_center))),
            "nominal_scores": dict(zip(self.ids, self.score_center)),
            "possible": sorted(possible),
            "guaranteed": sorted(guaranteed),
            "ambiguous": sorted(possible - guaranteed),
            "membership_invariant": possible == guaranteed,
            "max_symmetric_difference_upper_bound": len(possible - guaranteed),
            "bounds": self.rank_bounds(),
        }

    def _endpoint_members(self, settings):
        values = self.score_center.copy()
        by_row = {}
        for target, endpoint in settings:
            i, j = self.positions[target]
            by_row.setdefault(i, []).append((j, endpoint))
        for i, choices in by_row.items():
            key = i, tuple(sorted(choices))
            if key not in self._perturbed_rows:
                row = self.center[i].copy()
                for j, endpoint in choices:
                    row[j] = self.low[i][j] if endpoint == "low" else self.high[i][j]
                self._perturbed_rows[key] = float(score([row], self.weights)[0])
            values[i] = self._perturbed_rows[key]
        return self.members(values)


def perturbations(box, groups=(), *, pairs=False):
    """Enumerate center and endpoint settings; retain minimal membership witnesses."""
    groups = [tuple(sorted(group)) for group in groups]
    for group in groups:
        if not 2 <= len(group) <= MAX_GROUP_SIZE or len(set(group)) != len(group):
            raise ValueError(f"groups must have 2 to {MAX_GROUP_SIZE} distinct active cells")
        if any(target not in box.active for target in group):
            raise ValueError("perturbation group includes an unknown or inactive cell")
    selected = set(groups)
    candidates = selected | (set(combinations(sorted(box.active), 2)) if pairs else set())
    nominal = box.members(box.score_center)
    report = []
    counts = {"groups_tested": len(candidates), "material_groups": 0, "collective_only_groups": 0,
              "collective_with_all_singletons_silent": 0}
    max_difference = 0
    for group in sorted(candidates, key=lambda row: (len(row), row)):
        changed_by_mask = {}
        witnesses = {}
        for pattern in product(("center", "low", "high"), repeat=len(group)):
            settings = [(target, endpoint) for target, endpoint in zip(group, pattern) if endpoint != "center"]
            mask = sum(1 << i for i, setting in enumerate(pattern) if setting != "center")
            changed = nominal ^ box._endpoint_members(settings)
            changed_by_mask.setdefault(mask, set()).update(changed)
            max_difference = max(max_difference, len(changed))
            for org in sorted(changed):
                witnesses.setdefault((mask, org), pattern)
        full = (1 << len(group)) - 1
        ever_changed = set().union(*changed_by_mask.values())
        proper_changes = set().union(*(orgs for mask, orgs in changed_by_mask.items() if mask != full))
        collective = changed_by_mask[full] - proper_changes
        counts["material_groups"] += bool(ever_changed)
        counts["collective_only_groups"] += bool(collective)
        singletons_silent = not any(changed_by_mask[1 << j] for j in range(len(group)))
        counts["collective_with_all_singletons_silent"] += bool(collective and singletons_silent)
        if collective or group in selected:
            report.append({
                "targets": [vars(target) for target in group],
                "affected_membership": sorted(ever_changed),
                "collective_only": sorted(collective),
                "all_singletons_silent": singletons_silent,
                "witnesses": {org: list(witnesses[full, org]) for org in sorted(collective)},
            })
    return {**counts, "max_symmetric_difference_observed": max_difference, "groups": report}
