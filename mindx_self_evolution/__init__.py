# SPDX-License-Identifier: Apache-2.0
"""mindx-self-evolution — DSPy + GEPA evolutionary refinement of SKILL.md drafts.

Externalized from mindX core on purpose: experimental optimizers, heavy
dependency surface, slow LM-driven runtime. The contract with mindX is
one-way:

    mindX BDI loop  →  .drafts/<...>/SKILL.md  →  THIS REPO  →  REFINED.md
                                                              →  operator review
                                                              →  mindX SkillStore

This package never imports anything from `mindX/`. It reads SKILL.md as
files; it writes SKILL.md as files; the human-in-the-loop graduation step
stays where the policy lives — in mindX.

Public surface:

  * ``parse_skill_md`` / ``serialize_skill_md`` — self-contained codec
  * ``Skill``, ``SkillFrontmatter`` — minimal dataclasses (no Pydantic)
  * ``FitnessFunction`` — base class; ``WeightedFitness`` for composition
  * built-in fitness: ``scanner_safety``, ``postcondition_coverage``,
    ``body_density``, ``description_clarity``
  * ``SkillRefiner`` — DSPy module skeleton (lazy DSPy import — package
    imports cleanly without DSPy on the box; the module raises at call
    time if DSPy is missing)
  * ``GepaOptimizer`` — wrapper around DSPy's GEPA teleprompter
"""
from mindx_self_evolution.skill_io import (
    Skill,
    SkillFrontmatter,
    parse_skill_md,
    parse_skill_md_text,
    serialize_skill_md,
)
from mindx_self_evolution.fitness import (
    FitnessFunction,
    WeightedFitness,
    body_density,
    description_clarity,
    postcondition_coverage,
    scanner_safety,
)

# DSPy-dependent surfaces are imported lazily — see __getattr__ below.
__all__ = [
    "Skill",
    "SkillFrontmatter",
    "parse_skill_md",
    "parse_skill_md_text",
    "serialize_skill_md",
    "FitnessFunction",
    "WeightedFitness",
    "body_density",
    "description_clarity",
    "postcondition_coverage",
    "scanner_safety",
    "SkillRefiner",
    "GepaOptimizer",
]

__version__ = "0.1.0"


def __getattr__(name):
    if name == "SkillRefiner":
        from mindx_self_evolution.skill_program import SkillRefiner
        return SkillRefiner
    if name == "GepaOptimizer":
        from mindx_self_evolution.gepa_optimizer import GepaOptimizer
        return GepaOptimizer
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
