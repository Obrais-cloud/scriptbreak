"""Ollama-powered scene analyzer for production breakdown.

Sends each scene to a local Ollama model and extracts production elements:
- Cast members (with speaking/non-speaking distinction)
- Locations / set pieces
- Props
- Wardrobe / costume notes
- Vehicles
- Special effects (SFX)
- Visual effects (VFX)
- Makeup / hair
- Animals
- Stunts
- Music / sound
- Notes
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field

import httpx

from .fountain import Scene

BREAKDOWN_CATEGORIES = [
    "cast_speaking",
    "cast_nonspeaking",
    "extras",
    "props",
    "wardrobe",
    "vehicles",
    "sfx",
    "vfx",
    "makeup_hair",
    "animals",
    "stunts",
    "music_sound",
    "notes",
]


@dataclass
class BreakdownSheet:
    scene_number: int
    heading: str
    setting: str
    location: str
    time: str
    pages: float = 0.0  # estimated eighth-pages
    cast_speaking: list[str] = field(default_factory=list)
    cast_nonspeaking: list[str] = field(default_factory=list)
    extras: list[str] = field(default_factory=list)
    props: list[str] = field(default_factory=list)
    wardrobe: list[str] = field(default_factory=list)
    vehicles: list[str] = field(default_factory=list)
    sfx: list[str] = field(default_factory=list)
    vfx: list[str] = field(default_factory=list)
    makeup_hair: list[str] = field(default_factory=list)
    animals: list[str] = field(default_factory=list)
    stunts: list[str] = field(default_factory=list)
    music_sound: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "scene_number": self.scene_number,
            "heading": self.heading,
            "setting": self.setting,
            "location": self.location,
            "time": self.time,
            "pages": self.pages,
            "cast_speaking": self.cast_speaking,
            "cast_nonspeaking": self.cast_nonspeaking,
            "extras": self.extras,
            "props": self.props,
            "wardrobe": self.wardrobe,
            "vehicles": self.vehicles,
            "sfx": self.sfx,
            "vfx": self.vfx,
            "makeup_hair": self.makeup_hair,
            "animals": self.animals,
            "stunts": self.stunts,
            "music_sound": self.music_sound,
            "notes": self.notes,
        }


SYSTEM_PROMPT = """You are a professional script supervisor performing a production breakdown.

Given a scene from a screenplay, extract ALL production elements into these categories:
- cast_speaking: Characters with dialogue in this scene
- cast_nonspeaking: Characters mentioned/present but without dialogue
- extras: Background actors needed (describe groups, e.g. "bar patrons", "pedestrians")
- props: Physical objects characters interact with
- wardrobe: Notable costume/clothing items mentioned or implied
- vehicles: Any vehicles mentioned or needed
- sfx: Practical/on-set special effects (explosions, rain, fire, etc.)
- vfx: Visual effects needed in post (green screen, CGI, etc.)
- makeup_hair: Special makeup or hair requirements
- animals: Any animals in the scene
- stunts: Stunt work required
- music_sound: Specific music or sound design mentioned
- notes: Any other production considerations

Respond with ONLY valid JSON. No markdown, no explanation. Use this exact structure:
{
  "cast_speaking": [],
  "cast_nonspeaking": [],
  "extras": [],
  "props": [],
  "wardrobe": [],
  "vehicles": [],
  "sfx": [],
  "vfx": [],
  "makeup_hair": [],
  "animals": [],
  "stunts": [],
  "music_sound": [],
  "notes": []
}

Be thorough. Include implied elements (e.g., if a character is at a desk, "desk" and "chair" are props).
Keep items concise — short phrases, not sentences."""


def _estimate_pages(scene: Scene) -> float:
    """Rough page estimate: ~56 lines per page, report in eighths."""
    total_lines = 1  # heading
    total_lines += len(scene.action)
    for d in scene.dialogue:
        total_lines += 1  # character name
        if d.parenthetical:
            total_lines += 1
        total_lines += max(1, len(d.text) // 60)
    pages = total_lines / 56
    # Round to nearest eighth
    return round(pages * 8) / 8


def _extract_json(text: str) -> dict | None:
    """Try to extract JSON from LLM response, handling markdown fences."""
    # Strip markdown code fences if present
    text = re.sub(r"^```(?:json)?\s*\n?", "", text.strip())
    text = re.sub(r"\n?```\s*$", "", text.strip())
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        # Try to find JSON object in the text
        match = re.search(r"\{[\s\S]*\}", text)
        if match:
            try:
                return json.loads(match.group())
            except json.JSONDecodeError:
                return None
    return None


def analyze_scene(
    scene: Scene,
    model: str = "llama3.3:latest",
    host: str = "http://localhost:11434",
    timeout: float = 120.0,
) -> BreakdownSheet:
    """Analyze a single scene using Ollama and return a BreakdownSheet."""
    prompt = f"Analyze this scene for a production breakdown:\n\n{scene.full_text}"

    resp = httpx.post(
        f"{host}/api/chat",
        json={
            "model": model,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ],
            "stream": False,
            "options": {"temperature": 0.1},
        },
        timeout=timeout,
    )
    resp.raise_for_status()

    content = resp.json()["message"]["content"]
    data = _extract_json(content)

    sheet = BreakdownSheet(
        scene_number=scene.number,
        heading=scene.heading,
        setting=scene.setting,
        location=scene.location,
        time=scene.time,
        pages=_estimate_pages(scene),
    )

    if data:
        for cat in BREAKDOWN_CATEGORIES:
            val = data.get(cat, [])
            if isinstance(val, list):
                setattr(sheet, cat, [str(v) for v in val])
            elif isinstance(val, str):
                setattr(sheet, cat, [val])

    # Normalize cast names: uppercase and deduplicate
    for cat in ("cast_speaking", "cast_nonspeaking"):
        seen = set()
        normalized = []
        for name in getattr(sheet, cat):
            upper = name.strip().upper()
            if upper and upper not in seen:
                seen.add(upper)
                normalized.append(upper)
        setattr(sheet, cat, normalized)

    # Ensure speaking characters from dialogue are always included
    existing = {c.upper() for c in sheet.cast_speaking}
    for char in scene.characters:
        if char.upper() not in existing:
            sheet.cast_speaking.append(char.upper())
            existing.add(char.upper())

    return sheet


def analyze_script(
    scenes: list[Scene],
    model: str = "llama3.3:latest",
    host: str = "http://localhost:11434",
    timeout: float = 120.0,
    on_progress: callable | None = None,
) -> list[BreakdownSheet]:
    """Analyze all scenes in a script. Returns list of BreakdownSheets."""
    sheets = []
    for i, scene in enumerate(scenes):
        if on_progress:
            on_progress(i + 1, len(scenes), scene.heading)
        sheet = analyze_scene(scene, model=model, host=host, timeout=timeout)
        sheets.append(sheet)
    return sheets
