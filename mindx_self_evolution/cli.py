# SPDX-License-Identifier: Apache-2.0
"""``mindx-refine`` console script — refine one SKILL.md draft.

Loads a SKILL.md, runs the GEPA optimizer with a configurable fitness
function and refiner, writes the best candidate to ``--out``. The mindX
side never sees this — it is purely operator-facing. After review the
operator can `cp REFINED.md SKILL.md` to graduate.

Without DSPy installed this command works in "no-LM mode" — the refiner
becomes an identity function and you just get fitness scoring on the
original draft. Useful for measuring "is my draft any good?" before
spending LM budget.
"""
from __future__ import annotations

import argparse
import json
import sys

from mindx_self_evolution.fitness import resolve_fitness
from mindx_self_evolution.gepa_optimizer import GepaOptimizer
from mindx_self_evolution.skill_io import parse_skill_md, write_skill_md


def _make_refiner(use_dspy: bool):
    if not use_dspy:
        # Identity refiner — useful for "score-only" mode.
        return lambda skill: skill
    from mindx_self_evolution.skill_program import SkillRefiner
    return SkillRefiner()


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        description="Refine one SKILL.md via DSPy + GEPA.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument("--draft", required=True, help="Path to the input SKILL.md draft")
    p.add_argument("--out",   required=True, help="Path to write the best candidate")
    p.add_argument("--rounds", type=int, default=5,
                   help="Number of refinement candidates to generate (default 5)")
    p.add_argument("--fitness", default="scanner_safety,postcondition_coverage,body_density",
                   help="Comma-separated fitness function names "
                        "(default: scanner_safety,postcondition_coverage,body_density)")
    p.add_argument("--no-dspy", action="store_true",
                   help="Skip DSPy; just score the draft without refining")
    p.add_argument("--json-summary", action="store_true",
                   help="Print a JSON summary on stdout instead of human-readable text")
    args = p.parse_args(argv)

    try:
        skill = parse_skill_md(args.draft)
    except Exception as e:
        print(f"failed to parse {args.draft}: {e}", file=sys.stderr)
        return 2

    try:
        fitness = resolve_fitness(args.fitness)
    except KeyError as e:
        print(f"unknown fitness: {e}", file=sys.stderr)
        return 2

    refiner = _make_refiner(use_dspy=not args.no_dspy)

    optimizer = GepaOptimizer(fitness=fitness, refiner=refiner, rounds=args.rounds)
    result = optimizer.run(skill)
    write_skill_md(result.best, args.out)

    summary = {
        "draft":          args.draft,
        "out":            args.out,
        "rounds":         result.rounds,
        "candidates":     len(result.candidates),
        "fitness_spec":   args.fitness,
        "best_score":     round(result.best_score, 4),
        "original_score": round(result.candidates[0][0], 4),
        "improvement":    round(result.improvement(), 4),
    }

    if args.json_summary:
        print(json.dumps(summary, indent=2))
    else:
        print(f"refined {args.draft}")
        print(f"  rounds:        {result.rounds}")
        print(f"  candidates:    {len(result.candidates)}")
        print(f"  fitness:       {args.fitness}")
        print(f"  original:      {summary['original_score']:.4f}")
        print(f"  best:          {summary['best_score']:.4f}")
        print(f"  improvement:   {summary['improvement']:+.4f}")
        print(f"  written to:    {args.out}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
