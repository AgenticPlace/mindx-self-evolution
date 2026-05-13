# SPDX-License-Identifier: Apache-2.0
"""Self-contained SKILL.md codec.

Implements the Hermes/OpenClaw/mindX SKILL.md format without any mindX
import — a YAML frontmatter fenced by ``---`` lines, followed by a
Markdown body. This is the interop contract: if it round-trips through
this file it round-trips through the mindX SkillStore.

Why duplicate? Because the whole point of this repo is to never import
mindX. The mindX-side codec is authoritative; this file's only job is to
parse files mindX wrote, refine them, and write back something mindX can
re-ingest.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

import yaml

FRONTMATTER_DELIM = "---"


@dataclass
class SkillFrontmatter:
    """Minimal mirror of mindX's `agents/skills/skill_schema.py:SkillFrontmatter`.

    Only the fields a refiner reads or writes are modelled; unknown keys
    round-trip through ``extras`` so the codec never drops operator
    additions.
    """
    name: str
    description: str
    version: str = "0.1.0"
    author: str = "mindx-self-evolution"
    created_by: str = "agent"        # agent | human
    pinned: bool = False
    category: str = "uncategorised"
    postconditions: list[str] = field(default_factory=list)
    preconditions: list[str] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)
    created_at: float = field(default_factory=time.time)
    updated_at: float = field(default_factory=time.time)
    extras: dict = field(default_factory=dict)

    def to_yaml_dict(self) -> dict:
        """Dict form for YAML serialisation. Extras merge at the top level
        so the on-disk file looks the way mindX would have written it."""
        base = {
            "name": self.name,
            "description": self.description,
            "version": self.version,
            "author": self.author,
            "created_by": self.created_by,
            "pinned": self.pinned,
            "category": self.category,
            "postconditions": list(self.postconditions),
            "preconditions": list(self.preconditions),
            "tags": list(self.tags),
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }
        for k, v in self.extras.items():
            if k not in base:
                base[k] = v
        return base


@dataclass
class Skill:
    frontmatter: SkillFrontmatter
    body: str = ""


_KNOWN_KEYS = {
    "name", "description", "version", "author", "created_by", "pinned",
    "category", "postconditions", "preconditions", "tags",
    "created_at", "updated_at",
}


def parse_skill_md_text(text: str) -> Skill:
    """Parse SKILL.md text into a :class:`Skill`. Raises ``ValueError`` if
    the frontmatter is malformed."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != FRONTMATTER_DELIM:
        raise ValueError("SKILL.md must start with a '---' frontmatter fence")
    # find the closing fence
    end_idx: Optional[int] = None
    for i in range(1, len(lines)):
        if lines[i].strip() == FRONTMATTER_DELIM:
            end_idx = i
            break
    if end_idx is None:
        raise ValueError("SKILL.md frontmatter is unterminated (missing closing '---')")
    yaml_text = "\n".join(lines[1:end_idx])
    try:
        fm_data = yaml.safe_load(yaml_text) or {}
    except yaml.YAMLError as e:
        raise ValueError(f"SKILL.md frontmatter is not valid YAML: {e}") from e
    if not isinstance(fm_data, dict):
        raise ValueError("SKILL.md frontmatter must be a YAML mapping")

    name = fm_data.get("name")
    description = fm_data.get("description")
    if not name or not isinstance(name, str):
        raise ValueError("SKILL.md frontmatter is missing 'name'")
    if not description or not isinstance(description, str):
        raise ValueError("SKILL.md frontmatter is missing 'description'")

    extras = {k: v for k, v in fm_data.items() if k not in _KNOWN_KEYS}

    fm = SkillFrontmatter(
        name=name,
        description=description,
        version=str(fm_data.get("version") or "0.1.0"),
        author=str(fm_data.get("author") or "mindx-self-evolution"),
        created_by=str(fm_data.get("created_by") or "agent"),
        pinned=bool(fm_data.get("pinned", False)),
        category=str(fm_data.get("category") or "uncategorised"),
        postconditions=list(fm_data.get("postconditions") or []),
        preconditions=list(fm_data.get("preconditions") or []),
        tags=list(fm_data.get("tags") or []),
        created_at=float(fm_data.get("created_at") or time.time()),
        updated_at=float(fm_data.get("updated_at") or time.time()),
        extras=extras,
    )
    body = "\n".join(lines[end_idx + 1:]).lstrip("\n")
    return Skill(frontmatter=fm, body=body)


def parse_skill_md(path: Path | str) -> Skill:
    """Read a SKILL.md from disk and parse it."""
    text = Path(path).read_text(encoding="utf-8")
    return parse_skill_md_text(text)


def serialize_skill_md(skill: Skill) -> str:
    """Serialise a :class:`Skill` back to the SKILL.md format.

    Frontmatter keys are emitted in a stable order so the output is byte-
    comparable when the inputs are equivalent. Unknown keys (in
    ``extras``) come after the known ones.
    """
    fm_text = yaml.safe_dump(
        skill.frontmatter.to_yaml_dict(),
        sort_keys=False, default_flow_style=False, allow_unicode=True,
    ).rstrip()
    body = skill.body.rstrip()
    return f"{FRONTMATTER_DELIM}\n{fm_text}\n{FRONTMATTER_DELIM}\n\n{body}\n"


def write_skill_md(skill: Skill, dest: Path | str) -> Path:
    """Serialise + write to disk. Returns the path."""
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(serialize_skill_md(skill), encoding="utf-8")
    return dest
