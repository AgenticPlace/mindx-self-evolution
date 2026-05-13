#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""End-to-end example: load a SKILL.md draft, score it, write a refined copy.

This is the smallest demonstration that the round-trip works. Runs without
DSPy (the refiner is the identity function), so the output ``REFINED.md``
will be identical to the input. Once DSPy is installed and an LM is
configured, swap ``--no-dspy`` off and the refiner produces real
candidates.

Usage::

    python examples/refine_one.py \\
        --draft examples/fixtures/sample.SKILL.md \\
        --out   /tmp/REFINED.md \\
        --no-dspy
"""
from __future__ import annotations

import sys

from mindx_self_evolution.cli import main

if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
