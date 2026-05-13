# SPDX-License-Identifier: Apache-2.0
"""Codec round-trip tests for SKILL.md.

If you can't parse what mindX writes, and write what mindX can parse, the
whole repo's contract is broken. These tests pin that surface.
"""
from __future__ import annotations

import textwrap

import pytest

from mindx_self_evolution.skill_io import (
    Skill,
    SkillFrontmatter,
    parse_skill_md,
    parse_skill_md_text,
    serialize_skill_md,
    write_skill_md,
)


SAMPLE_MD = textwrap.dedent("""\
    ---
    name: example
    description: One-line desc.
    version: 0.1.0
    author: mindx
    created_by: agent
    pinned: false
    category: tutorial
    postconditions:
    - belief.done=true
    preconditions: []
    tags:
    - demo
    created_at: 1700000000.0
    updated_at: 1700000000.0
    ---

    Body of the skill goes here.
    Multiple lines OK.
    """)


def test_parse_minimal():
    sk = parse_skill_md_text(SAMPLE_MD)
    assert sk.frontmatter.name == "example"
    assert sk.frontmatter.description == "One-line desc."
    assert sk.frontmatter.postconditions == ["belief.done=true"]
    assert sk.frontmatter.tags == ["demo"]
    assert "Body of the skill" in sk.body


def test_serialize_roundtrips():
    sk1 = parse_skill_md_text(SAMPLE_MD)
    text = serialize_skill_md(sk1)
    sk2 = parse_skill_md_text(text)
    assert sk1.frontmatter.name == sk2.frontmatter.name
    assert sk1.frontmatter.description == sk2.frontmatter.description
    assert sk1.frontmatter.postconditions == sk2.frontmatter.postconditions
    assert sk1.frontmatter.tags == sk2.frontmatter.tags
    assert sk1.body.rstrip() == sk2.body.rstrip()


def test_parse_missing_opening_fence_raises():
    bad = "name: x\n---\nbody\n"
    with pytest.raises(ValueError, match="frontmatter fence"):
        parse_skill_md_text(bad)


def test_parse_unterminated_frontmatter_raises():
    bad = "---\nname: x\ndescription: y\nbody never reached\n"
    with pytest.raises(ValueError, match="unterminated"):
        parse_skill_md_text(bad)


def test_parse_invalid_yaml_raises():
    bad = "---\nname: [unclosed\n---\nbody\n"
    with pytest.raises(ValueError, match="valid YAML"):
        parse_skill_md_text(bad)


def test_parse_missing_name_raises():
    bad = "---\ndescription: x\n---\nbody\n"
    with pytest.raises(ValueError, match="'name'"):
        parse_skill_md_text(bad)


def test_parse_missing_description_raises():
    bad = "---\nname: x\n---\nbody\n"
    with pytest.raises(ValueError, match="'description'"):
        parse_skill_md_text(bad)


def test_unknown_keys_roundtrip_via_extras():
    """Operator-added keys must survive parse → serialise → parse."""
    src = textwrap.dedent("""\
        ---
        name: x
        description: desc
        custom_field: hello
        another_one: 42
        ---

        body
        """)
    sk = parse_skill_md_text(src)
    assert sk.frontmatter.extras == {"custom_field": "hello", "another_one": 42}
    text = serialize_skill_md(sk)
    sk2 = parse_skill_md_text(text)
    assert sk2.frontmatter.extras == {"custom_field": "hello", "another_one": 42}


def test_write_skill_md_creates_parent_dirs(tmp_path):
    sk = parse_skill_md_text(SAMPLE_MD)
    dest = tmp_path / "deep" / "nested" / "dir" / "SKILL.md"
    written = write_skill_md(sk, dest)
    assert written == dest
    assert dest.exists()
    sk2 = parse_skill_md(dest)
    assert sk2.frontmatter.name == sk.frontmatter.name


def test_empty_body_serialises_cleanly():
    sk = Skill(frontmatter=SkillFrontmatter(name="x", description="y"), body="")
    text = serialize_skill_md(sk)
    sk2 = parse_skill_md_text(text)
    assert sk2.body == ""
