# SPDX-License-Identifier: Apache-2.0
"""GepaOptimizer behaviour without DSPy.

The seed iteration uses a tiny in-test refiner — no LM, fully deterministic.
This pins the optimizer's contract:

  * candidate 0 is always the original
  * ``best`` is always >= ``original_score`` along the fitness axis
  * a failing refiner is silently dropped, not raised
  * temperature schedule is consumed in order
"""
from __future__ import annotations

import pytest

from mindx_self_evolution.fitness import postcondition_coverage
from mindx_self_evolution.gepa_optimizer import GepaOptimizer, RefinementResult
from mindx_self_evolution.skill_io import Skill, SkillFrontmatter


def _skill(body, posts=("belief.done=true",)):
    return Skill(
        frontmatter=SkillFrontmatter(
            name="x", description="d", postconditions=list(posts),
        ),
        body=body,
    )


def test_original_is_candidate_zero():
    """A refiner that always returns garbage still leaves the original at index 0."""
    original = _skill("done")   # postcondition_coverage = 1.0

    def bad_refiner(s, **_):
        return _skill("nope")   # postcondition_coverage = 0.0

    opt = GepaOptimizer(fitness=postcondition_coverage, refiner=bad_refiner, rounds=3)
    result = opt.run(original)
    assert isinstance(result, RefinementResult)
    assert result.candidates[0][1].body == "done"
    assert result.candidates[0][0] == 1.0
    # The best stays the original
    assert result.best.body == "done"
    assert result.best_score == 1.0


def test_better_refinement_wins():
    original = _skill("empty body")   # postcondition_coverage = 0
    target = _skill("done flag set")  # postcondition_coverage = 1

    def good_refiner(s, **_):
        return target

    opt = GepaOptimizer(fitness=postcondition_coverage, refiner=good_refiner, rounds=2)
    result = opt.run(original)
    assert result.best.body == "done flag set"
    assert result.best_score == 1.0
    assert result.improvement() > 0.0


def test_failing_refiner_does_not_raise():
    original = _skill("done")

    def broken_refiner(s, **_):
        raise RuntimeError("LM down")

    opt = GepaOptimizer(fitness=postcondition_coverage, refiner=broken_refiner, rounds=4)
    result = opt.run(original)
    assert result.best.body == "done"  # fell back to original
    assert len(result.candidates) == 1   # only the original made it


def test_rejects_zero_rounds():
    def nothing(s, **_): return s
    with pytest.raises(ValueError):
        GepaOptimizer(fitness=postcondition_coverage, refiner=nothing, rounds=0)


def test_temperature_schedule_is_threaded_to_refiner():
    seen = []

    def recording_refiner(s, temperature=None):
        seen.append(temperature)
        return s

    opt = GepaOptimizer(
        fitness=postcondition_coverage,
        refiner=recording_refiner,
        rounds=5,
        temperature_schedule=[0.1, 0.5, 0.9],
    )
    opt.run(_skill("done"))
    # First three from the schedule, then the last value repeats.
    assert seen == [0.1, 0.5, 0.9, 0.9, 0.9]


def test_refiner_without_temperature_kwarg_still_works():
    seen = []

    def no_temp_refiner(s):
        seen.append("called")
        return s

    opt = GepaOptimizer(fitness=postcondition_coverage, refiner=no_temp_refiner, rounds=3)
    opt.run(_skill("done"))
    assert seen == ["called", "called", "called"]


def test_tie_break_prefers_later_candidate():
    """When fitness ties, the refined candidate wins (later index)."""
    original = _skill("done")          # score 1.0
    refined = _skill("done refined")   # score 1.0 too

    def ident_then_refine(s, **_):
        return refined

    opt = GepaOptimizer(fitness=postcondition_coverage, refiner=ident_then_refine, rounds=1)
    result = opt.run(original)
    # Tie at 1.0 — but the refined candidate wins because i > 0
    assert result.best.body == "done refined"


def test_skill_refiner_raises_without_dspy_installed():
    """SkillRefiner without DSPy on the path must fail with a clear error,
    not an opaque ModuleNotFoundError. We can't easily simulate "DSPy
    missing" if it's actually installed, so we just check the error path."""
    pytest.importorskip("yaml")
    try:
        import dspy  # noqa: F401
        pytest.skip("DSPy is installed — can't test the missing-DSPy path here")
    except ImportError:
        from mindx_self_evolution.skill_program import SkillRefiner
        refiner = SkillRefiner()
        with pytest.raises(RuntimeError, match="DSPy is not installed"):
            refiner(_skill("done"))
