"""Output formatters for breakdown sheets.

Supports terminal (rich), markdown, and JSON output.
"""

from __future__ import annotations

import json
from pathlib import Path

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from .analyzer import BREAKDOWN_CATEGORIES, BreakdownSheet

# Category display config: (label, color)
CATEGORY_DISPLAY = {
    "cast_speaking": ("Cast (Speaking)", "bold yellow"),
    "cast_nonspeaking": ("Cast (Silent)", "yellow"),
    "extras": ("Extras", "dark_orange"),
    "props": ("Props", "cyan"),
    "wardrobe": ("Wardrobe", "magenta"),
    "vehicles": ("Vehicles", "blue"),
    "sfx": ("SFX", "red"),
    "vfx": ("VFX", "bright_red"),
    "makeup_hair": ("Makeup/Hair", "green"),
    "animals": ("Animals", "bright_green"),
    "stunts": ("Stunts", "bold red"),
    "music_sound": ("Music/Sound", "bright_magenta"),
    "notes": ("Notes", "dim"),
}


def render_terminal(sheets: list[BreakdownSheet], console: Console | None = None) -> None:
    """Print breakdown sheets to terminal using rich."""
    console = console or Console()

    for sheet in sheets:
        # Scene header
        time_str = f" — {sheet.time}" if sheet.time else ""
        header = f"Scene {sheet.scene_number}: {sheet.setting}. {sheet.location}{time_str}"
        pages_str = f"{sheet.pages:.1f} pages" if sheet.pages else ""

        table = Table(
            title=header,
            title_style="bold white",
            caption=pages_str,
            caption_style="dim",
            show_header=False,
            box=None,
            padding=(0, 2),
            expand=True,
        )
        table.add_column("Category", style="bold", width=18)
        table.add_column("Elements")

        has_content = False
        for cat in BREAKDOWN_CATEGORIES:
            items = getattr(sheet, cat)
            if items:
                label, color = CATEGORY_DISPLAY[cat]
                table.add_row(
                    Text(label, style=color),
                    Text(", ".join(items)),
                )
                has_content = True

        if has_content:
            console.print(Panel(table, border_style="bright_black"))
        else:
            console.print(Panel(f"[dim]Scene {sheet.scene_number}: No elements extracted[/dim]"))
        console.print()

    # Summary
    _print_summary(sheets, console)


def _print_summary(sheets: list[BreakdownSheet], console: Console) -> None:
    """Print an aggregate summary across all scenes."""
    all_cast = set()
    all_locations = set()
    total_pages = 0.0
    category_counts: dict[str, set[str]] = {cat: set() for cat in BREAKDOWN_CATEGORIES}

    for sheet in sheets:
        all_cast.update(sheet.cast_speaking)
        all_cast.update(sheet.cast_nonspeaking)
        all_locations.add(sheet.location)
        total_pages += sheet.pages
        for cat in BREAKDOWN_CATEGORIES:
            category_counts[cat].update(getattr(sheet, cat))

    summary = Table(title="Script Summary", title_style="bold white", expand=True)
    summary.add_column("Metric", style="bold")
    summary.add_column("Value", justify="right")

    summary.add_row("Scenes", str(len(sheets)))
    summary.add_row("Est. Pages", f"{total_pages:.1f}")
    summary.add_row("Unique Locations", str(len(all_locations)))
    summary.add_row("Cast Members", str(len(all_cast)))

    for cat in BREAKDOWN_CATEGORIES:
        if category_counts[cat] and cat not in ("cast_speaking", "cast_nonspeaking", "notes"):
            label, _ = CATEGORY_DISPLAY[cat]
            summary.add_row(f"Unique {label}", str(len(category_counts[cat])))

    console.print(Panel(summary, border_style="bright_blue"))

    # Cast list
    if all_cast:
        cast_table = Table(title="Full Cast List", title_style="bold yellow")
        cast_table.add_column("#", justify="right", style="dim")
        cast_table.add_column("Character")
        cast_table.add_column("Scenes", justify="right")

        cast_scenes: dict[str, list[int]] = {}
        for sheet in sheets:
            for c in sheet.cast_speaking:
                cast_scenes.setdefault(c, []).append(sheet.scene_number)
            for c in sheet.cast_nonspeaking:
                cast_scenes.setdefault(c, []).append(sheet.scene_number)

        for i, (char, scene_nums) in enumerate(
            sorted(cast_scenes.items(), key=lambda x: -len(x[1])), 1
        ):
            scenes_str = ", ".join(str(s) for s in sorted(set(scene_nums)))
            cast_table.add_row(str(i), char, scenes_str)

        console.print(cast_table)


def render_markdown(sheets: list[BreakdownSheet]) -> str:
    """Render breakdown sheets as markdown text."""
    lines = ["# Script Breakdown\n"]

    for sheet in sheets:
        time_str = f" — {sheet.time}" if sheet.time else ""
        lines.append(f"## Scene {sheet.scene_number}: {sheet.setting}. {sheet.location}{time_str}\n")
        if sheet.pages:
            lines.append(f"*Estimated: {sheet.pages:.1f} pages*\n")

        for cat in BREAKDOWN_CATEGORIES:
            items = getattr(sheet, cat)
            if items:
                label, _ = CATEGORY_DISPLAY[cat]
                lines.append(f"### {label}")
                for item in items:
                    lines.append(f"- {item}")
                lines.append("")

        lines.append("---\n")

    # Summary section
    all_cast = set()
    all_locations = set()
    total_pages = sum(s.pages for s in sheets)
    for s in sheets:
        all_cast.update(s.cast_speaking)
        all_cast.update(s.cast_nonspeaking)
        all_locations.add(s.location)

    lines.append("## Summary\n")
    lines.append(f"- **Scenes**: {len(sheets)}")
    lines.append(f"- **Est. Pages**: {total_pages:.1f}")
    lines.append(f"- **Unique Locations**: {len(all_locations)}")
    lines.append(f"- **Cast Members**: {len(all_cast)}")
    lines.append("")

    return "\n".join(lines)


def render_json(sheets: list[BreakdownSheet]) -> str:
    """Render breakdown sheets as JSON."""
    return json.dumps(
        {"scenes": [s.to_dict() for s in sheets]},
        indent=2,
    )


def save_output(
    sheets: list[BreakdownSheet],
    output_path: str | Path,
    fmt: str = "auto",
) -> None:
    """Save breakdown to a file. Format is auto-detected from extension if fmt='auto'."""
    path = Path(output_path)

    if fmt == "auto":
        ext = path.suffix.lower()
        if ext == ".json":
            fmt = "json"
        elif ext in (".md", ".markdown"):
            fmt = "markdown"
        else:
            fmt = "markdown"

    if fmt == "json":
        content = render_json(sheets)
    else:
        content = render_markdown(sheets)

    path.write_text(content, encoding="utf-8")
