# SPDX-License-Identifier: Apache-2.0
"""GEPA wrapper for SKILL.md refinement.

GEPA (Genetic-Pareto / "Generic Evolutionary Prompt Algorithm") is a
DSPy teleprompter that runs evolutionary optimization over LM programs.
It generates candidate refinements, evaluates them against a metric, and
retains the Pareto-optimal frontier.

In this seed iteration the GEPA call is a **simple loop**: generate N
candidates, score each, return the best. The real DSPy GEPA teleprompter
is plugged in v0.2 once the harness is wired with a metric DSPy can
consume. The point of v0.1 is to prove the round-trip end-to-end:

    SKILL.md draft → N candidates via SkillRefiner → fitness → best → SKILL.md

Lazy DSPy import — package loads without DSPy.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Optional

from mindx_self_evolution.fitness import FitnessFunction
from mindx_self_evolution.skill_io import Skill


@dataclass
class RefinementResult:
    """The outcome of a GEPA run."""
    original: Skill
    best: Skill
    best_score: float
    candidates: list[tuple[float, Skill]] = field(default_factory=list)
    rounds: int = 0
    fitness_name: str = ""

    def improvement(self) -> float:
        """Positive when ``best`` beats ``original`` along the fitness axis."""
        if not self.candidates:
            return 0.0
        # Find the original's score in the candidate list — by convention,
        # candidate 0 is always the unmodified original (see GepaOptimizer.run).
        return self.best_score - self.candidates[0][0]


class GepaOptimizer:
    """Evolutionary refinement driver.

    Construction parameters:

    * ``fitness``   — a :class:`FitnessFunction` (skill → float in [0,1]).
    * ``refiner``   — a callable that turns a Skill into a refined Skill
                      (typically a :class:`SkillRefiner`). Receives a
                      ``temperature`` kwarg if the refiner accepts one.
    * ``rounds``    — how many candidates to generate beyond the original.
    * ``temperature_schedule`` — list of float temperatures, one per round.
                      If shorter than ``rounds`` the last value is reused.
    """

    def __init__(
        self,
        *,
        fitness: FitnessFunction,
        refiner: Callable[[Skill], Skill],
        rounds: int = 5,
        temperature_schedule: Optional[list[float]] = None,
    ):
        if rounds < 1:
            raise ValueError("rounds must be >= 1")
        self.fitness = fitness
        self.refiner = refiner
        self.rounds = rounds
        self.temperature_schedule = temperature_schedule or [0.4, 0.6, 0.8, 1.0]

    def _temperature_for(self, round_idx: int) -> float:
        if round_idx < len(self.temperature_schedule):
            return self.temperature_schedule[round_idx]
        return self.temperature_schedule[-1]

    def run(self, skill: Skill) -> RefinementResult:
        """Run the optimization loop and return the best candidate.

        Guarantees: ``result.best`` is always at least as good as the
        original along the fitness axis (the original is candidate 0 and
        only loses on a tie-break to a strictly better refinement).
        """
        candidates: list[tuple[float, Skill]] = []
        original_score = self.fitness(skill)
        candidates.append((original_score, skill))

        for i in range(self.rounds):
            t = self._temperature_for(i)
            try:
                cand = self._refine(skill, temperature=t)
            except Exception:
                # Refinement failure is normal in evolutionary search —
                # the candidate just doesn't make it onto the frontier.
                continue
            score = self.fitness(cand)
            candidates.append((score, cand))

        # Pick the best by score; ties broken by preferring later
        # candidates (so refinements win over the original at equal score
        # — operators can re-run if they want a stable choice).
        best_idx = max(range(len(candidates)), key=lambda i: (candidates[i][0], i))
        best_score, best_skill = candidates[best_idx]

        return RefinementResult(
            original=skill,
            best=best_skill,
            best_score=best_score,
            candidates=candidates,
            rounds=self.rounds,
            fitness_name=getattr(self.fitness, "__name__",
                                 type(self.fitness).__name__),
        )

    # ── internal helpers ─────────────────────────────────────────
    def _refine(self, skill: Skill, *, temperature: float) -> Skill:
        """Call the underlying refiner. Falls back to passing without
        temperature if the refiner doesn't accept it."""
        try:
            return self.refiner(skill, temperature=temperature)
        except TypeError:
            return self.refiner(skill)
