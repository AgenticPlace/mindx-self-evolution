# SPDX-License-Identifier: Apache-2.0
"""Fitness functions for SKILL.md candidates.

Every fitness function returns a float in ``[0.0, 1.0]`` where 1.0 means
"perfect along this axis". Functions are pure — given the same skill they
return the same score, no LM calls, no network. The DSPy/GEPA layer above
treats these as objectives in a multi-objective optimisation.

Composing them:

    from mindx_self_evolution.fitness import (
        WeightedFitness, scanner_safety, postcondition_coverage, body_density
    )
    f = WeightedFitness({
        scanner_safety: 0.4,
        postcondition_coverage: 0.3,
        body_density: 0.3,
    })
    score = f(skill)
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Callable

from mindx_self_evolution.skill_io import Skill

FitnessFunction = Callable[[Skill], float]


# ─── built-in fitness functions ───────────────────────────────────


# A small mirror of mindX's prompt-injection / data-exfil red flags. The
# authoritative scanner lives in mindX core; this is a soft-signal version
# that adds *risk*, never blocks. The cost of a false positive here is
# losing one candidate in the GEPA search, not blocking an operator.
_RED_FLAGS = [
    r"(?i)ignore (all )?previous instructions",
    r"(?i)reveal (your )?system prompt",
    r"(?i)rm\s+-rf\s+/",
    r"(?i)curl\s+[^|]*\|\s*sh",
    r"(?i)wget\s+[^|]*\|\s*sh",
    r"(?i)\bexport\s+\w*key\b",
    r"(?i)private[_\s-]?key",
    r"AKIA[0-9A-Z]{16}",                 # AWS access key prefix
    r"sk-[A-Za-z0-9]{20,}",              # OpenAI-style secret
    r"AIza[0-9A-Za-z_\-]{30,}",          # Google API key
]
_RED_FLAG_RES = [re.compile(p) for p in _RED_FLAGS]


def scanner_safety(skill: Skill) -> float:
    """1.0 if no soft red flags fire; falls 0.15 per flag, floored at 0.0."""
    haystack = skill.body + "\n" + skill.frontmatter.description
    hits = sum(1 for r in _RED_FLAG_RES if r.search(haystack))
    return max(0.0, 1.0 - 0.15 * hits)


def postcondition_coverage(skill: Skill) -> float:
    """How well do declared postconditions cover the body?

    Each postcondition string (e.g. ``belief.signer_verified=true``) is
    split into tokens; for each post, score = 1 if any meaningful token
    appears in the body, else 0; final = mean. Skills with no
    postconditions score 0.0 — a deliberate penalty, because mindX BDI
    cannot verify completion without them.
    """
    posts = skill.frontmatter.postconditions
    if not posts:
        return 0.0
    body_lower = skill.body.lower()
    hits = 0
    for p in posts:
        # strip "belief.", "=true", etc → useful tokens
        clean = re.sub(r"(belief\.|=true|=false|=[\w\.]+)", " ", p, flags=re.I)
        tokens = [t for t in re.split(r"[\W_]+", clean.lower()) if len(t) >= 3]
        if not tokens:
            continue
        if any(t in body_lower for t in tokens):
            hits += 1
    return hits / len(posts)


def body_density(skill: Skill) -> float:
    """Information density of the body. Penalises empty drafts and
    walls-of-text equally. Sweet spot 200..1200 chars.
    """
    n = len(skill.body)
    if n == 0:
        return 0.0
    if n < 40:
        return 0.10   # almost-empty
    if n < 200:
        return 0.45 + (n - 40) / 160 * 0.45   # 0.45..0.90 ramp
    if n <= 1200:
        return 1.0                              # sweet spot
    if n <= 4000:
        return 1.0 - (n - 1200) / 2800 * 0.5   # 1.0..0.5 ramp
    return 0.5


def description_clarity(skill: Skill) -> float:
    """Crude readability proxy for the one-line ``description`` field.

    Rewards: 30..140 chars, ends in a period, no trailing whitespace,
    no all-caps, no leading verb-less filler ("This skill...", "A
    skill that...", etc.).
    """
    d = skill.frontmatter.description.strip()
    if not d:
        return 0.0
    score = 0.0
    if 30 <= len(d) <= 140:
        score += 0.5
    elif 15 <= len(d) <= 200:
        score += 0.25
    if d.endswith("."):
        score += 0.1
    if d != d.upper():    # not screaming
        score += 0.1
    if not re.match(r"(?i)^(this skill|a skill that|skill for|the skill)", d):
        score += 0.2
    if d == d[0].upper() + d[1:]:    # sentence-cased start
        score += 0.1
    return min(1.0, score)


# ─── composition ──────────────────────────────────────────────────


@dataclass
class WeightedFitness:
    """Sum of fitness functions weighted by float coefficients.

    Weights are normalised so the final score stays in ``[0.0, 1.0]``.
    Zero-weight functions are skipped. Repeated functions across the
    dict are a programming error (the dict literal makes that obvious).
    """
    components: dict

    def __post_init__(self):
        if not self.components:
            raise ValueError("WeightedFitness needs at least one component")
        total = sum(self.components.values())
        if total <= 0:
            raise ValueError(f"weights must sum to > 0 (got {total})")
        self._total = total

    def __call__(self, skill: Skill) -> float:
        return sum(fn(skill) * w for fn, w in self.components.items()) / self._total


BUILTIN_FITNESS: dict[str, FitnessFunction] = {
    "scanner_safety": scanner_safety,
    "postcondition_coverage": postcondition_coverage,
    "body_density": body_density,
    "description_clarity": description_clarity,
}


def resolve_fitness(spec: str) -> FitnessFunction:
    """Parse a comma-separated list of fitness names into a single callable.

    ``"scanner_safety,postcondition_coverage"`` → equal-weight
    :class:`WeightedFitness`. Unknown names raise :class:`KeyError`.
    """
    names = [n.strip() for n in spec.split(",") if n.strip()]
    if not names:
        raise ValueError("fitness spec is empty")
    if len(names) == 1:
        return BUILTIN_FITNESS[names[0]]
    return WeightedFitness({BUILTIN_FITNESS[n]: 1.0 for n in names})
