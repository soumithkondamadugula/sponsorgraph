"""Budgeted weighted coverage of research targets with shared setup costs."""

from dataclasses import dataclass
from random import Random
from typing import Annotated

from pydantic import Field, model_validator

from .decision import TIE_TOLERANCE
from .models import Criterion, Identifier, Record, Text
from .uncertainty import Cell

EXACT_TASK_LIMIT = 18
Minutes = Annotated[int, Field(strict=True, gt=0)]
POINT_SCALE = 10_000


class FitTarget(Record):
    organization: Identifier
    criterion: Criterion

    def cell(self):
        return Cell(self.organization, self.criterion.value)


class Task(Record):
    id: Identifier
    description: Text
    minutes: Minutes
    dependencies: list[Identifier] = Field(default_factory=list)
    fit: list[FitTarget] = Field(default_factory=list)
    eligibility: list[Identifier] = Field(default_factory=list)

    @model_validator(mode="after")
    def one_research_kind(self):
        if bool(self.fit) == bool(self.eligibility):
            raise ValueError("task needs fit targets or eligibility targets")
        for values in (self.dependencies, self.eligibility, [item.cell() for item in self.fit]):
            if len(values) != len(set(values)):
                raise ValueError("repeated target or dependency in task")
        return self


class Catalog(Record):
    cost_basis: Text
    setup_minutes: dict[Identifier, Minutes] = Field(default_factory=dict)
    tasks: list[Task]

    @model_validator(mode="after")
    def validate_catalog(self):
        if len({task.id for task in self.tasks}) != len(self.tasks):
            raise ValueError("duplicate task ID")
        if any(set(task.dependencies) - self.setup_minutes.keys() for task in self.tasks):
            raise ValueError("task references unknown setup dependency")
        return self



def fit_importance(box):
    """Prioritize width that could contribute to boundary-relevant score comparisons."""
    possible, guaranteed = box.membership_bounds()
    bounds = box.rank_bounds()
    rivals = {}
    for org in possible:
        lo, hi = bounds[org]["score"]
        rivals[org] = sorted(other for other in possible - {org}
                             if (org not in guaranteed or other not in guaranteed)
                             and hi + TIE_TOLERANCE >= bounds[other]["score"][0]
                             and bounds[other]["score"][1] + TIE_TOLERANCE >= lo)
    total = sum(box.weights)
    info = {}
    for cell, (lo, center, hi) in box.active.items():
        _, column = box.positions[cell]
        width = (hi - lo) * box.weights[column] / total
        others = rivals.get(cell.organization, [])
        info[cell] = {
            "utility_range": [lo, center, hi],
            "weighted_width": width,
            "potential_boundary_rivals": others,
            "points": max(1, round(width * len(others) * POINT_SCALE)) if others else 0,
        }
    return info


@dataclass(frozen=True)
class Choice:
    id: str
    minutes: int
    dependencies: frozenset
    targets: frozenset


@dataclass(frozen=True)
class State:
    ids: tuple = ()
    minutes: int = 0
    dependencies: frozenset = frozenset()
    targets: frozenset = frozenset()
    points: int = 0

    def add(self, choice, points, setups):
        minutes = self.minutes + choice.minutes + sum(setups[key] for key in choice.dependencies - self.dependencies)
        gain = sum(points[target] for target in choice.targets - self.targets)
        return State(tuple(sorted((*self.ids, choice.id))), minutes, self.dependencies | choice.dependencies,
                     self.targets | choice.targets, self.points + gain)

    def order(self):
        return -self.points, self.minutes, self.ids


def choices_from_catalog(catalog, target_points, *, eligibility=False):
    return [
        Choice(task.id, task.minutes, frozenset(task.dependencies), frozenset(targets))
        for task in sorted(catalog.tasks, key=lambda row: row.id)
        for targets in [[target for target in (task.eligibility if eligibility else [fit.cell() for fit in task.fit])
                          if target in target_points and target_points[target] > 0]]
        if targets
    ]


def optimize(choices, points, setups, budget, *, strategy="auto", priority=None, seed=0):
    """Optimize exactly on small catalogs or use cost-aware marginal coverage."""
    if type(budget) is not int or budget < 0:
        raise ValueError("budget must be a nonnegative integer number of minutes")
    if strategy == "auto":
        strategy = "exact" if len(choices) <= EXACT_TASK_LIMIT else "density"
    choices = sorted(choices, key=lambda task: task.id)
    empty = State()
    if strategy == "exact":
        if len(choices) > EXACT_TASK_LIMIT:
            raise ValueError(f"exact search supports at most {EXACT_TASK_LIMIT} positive-value tasks")
        best = empty
        suffix_targets = [frozenset()] * (len(choices) + 1)
        for i in range(len(choices) - 1, -1, -1):
            suffix_targets[i] = suffix_targets[i + 1] | choices[i].targets

        def visit(index, state):
            nonlocal best
            if state.order() < best.order():
                best = state
            if index == len(choices):
                return
            ceiling = state.points + sum(points[t] for t in suffix_targets[index] - state.targets)
            if ceiling < best.points:
                return
            nxt = state.add(choices[index], points, setups)
            if nxt.minutes <= budget and nxt.points > state.points:
                visit(index + 1, nxt)
            visit(index + 1, state)

        visit(0, empty)
        return strategy, best

    if strategy in {"density", "greedy"}:
        state = empty
        remaining = choices.copy()
        while remaining:
            candidates = [(choice, state.add(choice, points, setups)) for choice in remaining]
            candidates = [(choice, nxt) for choice, nxt in candidates
                          if nxt.minutes <= budget and nxt.points > state.points]
            if not candidates:
                break

            def priority_key(pair):
                choice, nxt = pair
                gain = nxt.points - state.points
                marginal_cost = nxt.minutes - state.minutes
                value = gain / marginal_cost if strategy == "density" else gain
                return -value, -gain, marginal_cost, choice.id

            winning, state = min(candidates, key=priority_key)
            remaining.remove(winning)
        if strategy == "density":
            candidates = [empty.add(choice, points, setups) for choice in choices]
            state = min([state, *(nxt for nxt in candidates if nxt.minutes <= budget)], key=State.order)
        return strategy, state

    if strategy == "random":
        Random(seed).shuffle(choices)
    elif strategy in {"range", "endpoint"} and priority is not None:
        choices.sort(key=lambda choice: (-priority[choice.id], choice.id))
    else:
        raise ValueError(f"unknown or missing priority for strategy: {strategy}")
    state = empty
    for choice in choices:
        nxt = state.add(choice, points, setups)
        if nxt.minutes <= budget and nxt.points > state.points:
            state = nxt
    return strategy, state


def plan_summary(strategy, state, budget):
    return {
        "strategy": strategy,
        "optimal_for_declared_objective": strategy == "exact",
        "budget_minutes": budget,
        "used_minutes": state.minutes,
        "unused_minutes": budget - state.minutes,
        "coverage_points": state.points,
        "tasks": list(state.ids),
        "setup_dependencies": sorted(state.dependencies),
        "covered_targets": [vars(target) if isinstance(target, Cell) else target for target in sorted(state.targets)],
    }
