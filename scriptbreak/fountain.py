"""Fountain screenplay format parser.

Parses .fountain files into structured scene data.
Reference: https://fountain.io/syntax

We only extract what's needed for breakdown:
- Scene headings (INT./EXT.)
- Action lines
- Character names
- Dialogue
- Parentheticals
- Transitions
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class DialogueBlock:
    character: str
    parenthetical: str | None = None
    text: str = ""


@dataclass
class Scene:
    number: int
    heading: str
    setting: str  # INT / EXT / INT./EXT.
    location: str
    time: str  # DAY / NIGHT / etc.
    action: list[str] = field(default_factory=list)
    dialogue: list[DialogueBlock] = field(default_factory=list)

    @property
    def full_text(self) -> str:
        """Reconstruct scene text for LLM analysis."""
        parts = [self.heading]
        for line in self.action:
            parts.append(line)
        for d in self.dialogue:
            parts.append(f"{d.character}")
            if d.parenthetical:
                parts.append(f"({d.parenthetical})")
            parts.append(d.text)
        return "\n".join(parts)

    @property
    def characters(self) -> list[str]:
        return sorted(set(d.character for d in self.dialogue))


# Scene heading pattern: INT. or EXT. or INT./EXT. followed by location
_SCENE_HEADING = re.compile(
    r"^(\.)?(?P<setting>INT\.?/EXT\.?|EXT\.?/INT\.?|INT\.?|EXT\.?|I/E\.?)"
    r"\s+(?P<location>.+?)(?:\s*[-–—]\s*(?P<time>\w[\w\s]*))?$",
    re.IGNORECASE,
)

# Forced scene heading (starts with .)
_FORCED_HEADING = re.compile(r"^\.")

# Character cue: all caps, possibly with (V.O.) or (O.S.) or (CONT'D)
_CHARACTER = re.compile(
    r"^(?P<name>[A-Z][A-Z0-9 .\'-]+?)(?:\s*\((?:V\.O\.|O\.S\.|O\.C\.|CONT\'?D)\))?\s*$"
)

# Parenthetical
_PAREN = re.compile(r"^\(.*\)$")

# Transition: ends with TO: or is FADE IN/OUT
_TRANSITION = re.compile(
    r"(?:FADE (?:IN|OUT|TO)|CUT TO|SMASH CUT|DISSOLVE TO|FADE OUT\.?):?\s*$",
    re.IGNORECASE,
)

# Title page key
_TITLE_KEY = re.compile(r"^(Title|Credit|Author|Source|Draft date|Contact|Copyright)\s*:", re.IGNORECASE)

# Boneyard (comments)
_BONEYARD_OPEN = re.compile(r"/\*")
_BONEYARD_CLOSE = re.compile(r"\*/")

# Notes
_NOTE = re.compile(r"\[\[.*?\]\]")

# Synopsis
_SYNOPSIS = re.compile(r"^=\s")

# Section
_SECTION = re.compile(r"^#+\s")


def _clean_line(line: str) -> str:
    """Remove Fountain formatting markers."""
    # Remove notes
    line = _NOTE.sub("", line)
    # Remove bold/italic/underline markers
    line = re.sub(r"\*{1,3}|_", "", line)
    return line.strip()


def _parse_heading(line: str) -> tuple[str, str, str] | None:
    """Parse a scene heading into (setting, location, time)."""
    m = _SCENE_HEADING.match(line)
    if m:
        setting = m.group("setting").upper().rstrip(".")
        location = m.group("location").strip()
        time = (m.group("time") or "").strip().upper()
        return setting, location, time
    return None


def parse(text: str) -> list[Scene]:
    """Parse Fountain text into a list of Scene objects."""
    lines = text.replace("\r\n", "\n").split("\n")
    scenes: list[Scene] = []
    current_scene: Scene | None = None
    scene_num = 0
    in_title_page = True
    in_boneyard = False
    i = 0

    while i < len(lines):
        raw = lines[i]

        # Handle boneyard (block comments)
        if in_boneyard:
            if _BONEYARD_CLOSE.search(raw):
                in_boneyard = False
            i += 1
            continue
        if _BONEYARD_OPEN.search(raw):
            if not _BONEYARD_CLOSE.search(raw):
                in_boneyard = True
            i += 1
            continue

        line = _clean_line(raw)

        # Skip title page
        if in_title_page:
            if _TITLE_KEY.match(line) or (line and line[0] in " \t"):
                i += 1
                continue
            if not line:
                i += 1
                continue
            in_title_page = False

        # Skip synopses and sections
        if _SYNOPSIS.match(line) or _SECTION.match(line):
            i += 1
            continue

        # Skip empty lines
        if not line:
            i += 1
            continue

        # Skip transitions
        if _TRANSITION.match(line):
            i += 1
            continue

        # Try scene heading
        heading_parts = _parse_heading(line)
        if heading_parts:
            scene_num += 1
            setting, location, time = heading_parts
            current_scene = Scene(
                number=scene_num,
                heading=line,
                setting=setting,
                location=location,
                time=time,
            )
            scenes.append(current_scene)
            i += 1
            continue

        if current_scene is None:
            i += 1
            continue

        # Try character cue (must be preceded by empty line in strict Fountain,
        # but we're lenient for breakdown purposes)
        char_match = _CHARACTER.match(line)
        if char_match and not line.startswith("("):
            # Peek ahead for parenthetical and dialogue
            char_name = char_match.group("name").strip()
            paren = None
            dial_lines = []
            i += 1
            while i < len(lines):
                next_line = _clean_line(lines[i])
                if not next_line:
                    break
                if _PAREN.match(next_line):
                    paren = next_line.strip("()")
                else:
                    dial_lines.append(next_line)
                i += 1
            current_scene.dialogue.append(
                DialogueBlock(
                    character=char_name,
                    parenthetical=paren,
                    text=" ".join(dial_lines),
                )
            )
            continue

        # Otherwise it's action
        current_scene.action.append(line)
        i += 1

    return scenes


def parse_file(path: str | Path) -> list[Scene]:
    """Parse a Fountain file from disk."""
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"Script not found: {p}")
    if p.suffix.lower() not in (".fountain", ".txt", ".spmd"):
        raise ValueError(f"Expected .fountain file, got: {p.suffix}")
    return parse(p.read_text(encoding="utf-8"))
