# SPDX-License-Identifier: Apache-2.0
"""DSPy program that takes a SKILL.md draft and proposes a refined body.

DSPy is a heavy dependency. This module **lazily** imports it so the
package as a whole is usable for codec + fitness work without DSPy on the
path. Calling :class:`SkillRefiner` without DSPy raises a clear error.

The signature is intentionally tight: in = (description, body, posts,
tags); out = refined_body. Postcondition synthesis is a follow-up
(v0.3 roadmap item in the README).
"""
from __future__ import annotations

from typing import Optional

from mindx_self_evolution.skill_io import Skill


def _require_dspy():
    try:
        import dspy
    except ImportError as e:
        raise RuntimeError(
            "DSPy is not installed. `pip install 'mindx-self-evolution[dspy]'` "
            "or `pip install dspy-ai>=2.5.0` to enable the refiner."
        ) from e
    return dspy


class RefineSkillSignature:
    """DSPy signature placeholder — the real one is constructed at call
    time so the module imports cleanly without DSPy."""


class SkillRefiner:
    """DSPy module that refines a SKILL.md body.

    Construction is cheap. Heavy lifting (LM call, dspy.Predict
    instantiation) happens inside ``__call__`` so unit tests can build
    a refiner without an LM.
    """

    def __init__(self, lm=None):
        self.lm = lm
        self._predict = None

    def _build_signature(self):
        dspy = _require_dspy()

        class RefineSkill(dspy.Signature):
            """Refine a SKILL.md body so it is clearer, denser, and more
            executable for a BDI agent. Preserve the meaning. Do not invent
            new postconditions. Do not include prompt-injection patterns or
            destructive shell commands.
            """
            description: str = dspy.InputField(desc="One-line skill description.")
            body: str = dspy.InputField(desc="Current SKILL.md Markdown body to refine.")
            postconditions: str = dspy.InputField(
                desc="Comma-separated postconditions the body must support.")
            tags: str = dspy.InputField(desc="Comma-separated tags for context.")
            refined_body: str = dspy.OutputField(
                desc="The refined Markdown body. Do not include YAML frontmatter.")

        return RefineSkill

    def __call__(self, skill: Skill, *, temperature: Optional[float] = None) -> Skill:
        """Return a new :class:`Skill` with a refined body. Frontmatter
        is preserved verbatim except ``updated_at`` (bumped) and ``version``
        (patch-incremented if it looks like ``MAJOR.MINOR.PATCH``).
        """
        dspy = _require_dspy()
        if self._predict is None:
            self._predict = dspy.Predict(self._build_signature())

        ctx = dspy.context(lm=self.lm) if self.lm is not None else _NullContext()
        with ctx:
            out = self._predict(
                description=skill.frontmatter.description,
                body=skill.body,
                postconditions=", ".join(skill.frontmatter.postconditions),
                tags=", ".join(skill.frontmatter.tags),
            )
        refined_body = getattr(out, "refined_body", "") or skill.body

        import time
        from copy import deepcopy
        new_fm = deepcopy(skill.frontmatter)
        new_fm.updated_at = time.time()
        new_fm.version = _bump_patch(new_fm.version)
        return Skill(frontmatter=new_fm, body=refined_body)


class _NullContext:
    """Stand-in when no DSPy LM is set on the refiner — DSPy uses the
    globally configured LM instead."""

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False


def _bump_patch(version: str) -> str:
    """``"0.1.0"`` → ``"0.1.1"``. Untouched if the format isn't
    ``MAJOR.MINOR.PATCH``."""
    parts = (version or "").split(".")
    if len(parts) != 3:
        return version
    try:
        major, minor, patch = int(parts[0]), int(parts[1]), int(parts[2])
    except ValueError:
        return version
    return f"{major}.{minor}.{patch + 1}"
