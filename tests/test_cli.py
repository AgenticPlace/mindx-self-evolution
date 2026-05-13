# SPDX-License-Identifier: Apache-2.0
"""End-to-end CLI smoke test.

The whole repo's promise is the round-trip: draft in, refined draft out.
This test runs the `mindx-refine` shim in-process against the fixture
and verifies a refined SKILL.md lands at ``--out``.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from mindx_self_evolution.cli import main
from mindx_self_evolution.skill_io import parse_skill_md


FIXTURE = Path(__file__).resolve().parent.parent / "examples" / "fixtures" / "sample.SKILL.md"


def test_cli_refines_to_output_path(tmp_path, capsys):
    out = tmp_path / "REFINED.md"
    rc = main([
        "--draft", str(FIXTURE),
        "--out", str(out),
        "--rounds", "3",
        "--no-dspy",
        "--fitness", "scanner_safety,postcondition_coverage,body_density",
    ])
    assert rc == 0
    assert out.exists()
    sk = parse_skill_md(out)
    assert sk.frontmatter.name == "summarise-web-page"
    captured = capsys.readouterr().out
    assert "refined" in captured
    assert "improvement" in captured


def test_cli_json_summary(tmp_path, capsys):
    out = tmp_path / "REFINED.md"
    rc = main([
        "--draft", str(FIXTURE),
        "--out", str(out),
        "--rounds", "2",
        "--no-dspy",
        "--json-summary",
    ])
    assert rc == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["rounds"] == 2
    assert payload["candidates"] == 3   # original + 2 (identity) rounds
    assert payload["best_score"] >= payload["original_score"]
    assert payload["fitness_spec"].startswith("scanner_safety")


def test_cli_rejects_bad_draft(tmp_path, capsys):
    bad = tmp_path / "bad.md"
    bad.write_text("not yaml\n")
    rc = main(["--draft", str(bad), "--out", str(tmp_path / "out.md"), "--no-dspy"])
    assert rc == 2
    err = capsys.readouterr().err
    assert "failed to parse" in err


def test_cli_rejects_unknown_fitness(tmp_path, capsys):
    rc = main([
        "--draft", str(FIXTURE),
        "--out", str(tmp_path / "out.md"),
        "--no-dspy",
        "--fitness", "what_is_this",
    ])
    assert rc == 2
    err = capsys.readouterr().err
    assert "unknown fitness" in err
