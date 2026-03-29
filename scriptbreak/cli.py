"""CLI entry point for scriptbreak."""

from __future__ import annotations

import sys

import click
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TaskProgressColumn

from . import __version__
from .analyzer import analyze_script
from .fountain import parse_file
from .output import render_terminal, render_json, render_markdown, save_output

console = Console()


@click.group()
@click.version_option(__version__, prog_name="scriptbreak")
def main():
    """AI-powered screenplay breakdown using Ollama.

    Parse Fountain screenplays and extract production elements
    (cast, props, wardrobe, vehicles, SFX, VFX, etc.) per scene
    using local LLM analysis.
    """


@main.command()
@click.argument("script", type=click.Path(exists=True))
@click.option("-m", "--model", default="llama3.3:latest", help="Ollama model to use.")
@click.option("-h", "--host", "ollama_host", default="http://localhost:11434", help="Ollama API host.")
@click.option("-o", "--output", "output_path", default=None, help="Save to file (.json or .md).")
@click.option("-f", "--format", "fmt", type=click.Choice(["terminal", "json", "markdown"]), default="terminal", help="Output format.")
@click.option("--timeout", default=120.0, help="Per-scene timeout in seconds.")
def analyze(script: str, model: str, ollama_host: str, output_path: str | None, fmt: str, timeout: float):
    """Analyze a Fountain screenplay and generate breakdown sheets.

    SCRIPT is the path to a .fountain file.
    """
    # Use stderr for progress when outputting data to stdout
    stderr_console = Console(stderr=True)
    progress_console = stderr_console if fmt in ("json", "markdown") else console

    # Parse
    progress_console.print(f"[bold]Parsing[/bold] {script}...")
    try:
        scenes = parse_file(script)
    except (FileNotFoundError, ValueError) as e:
        progress_console.print(f"[red]Error:[/red] {e}")
        sys.exit(1)

    if not scenes:
        progress_console.print("[yellow]No scenes found in script.[/yellow]")
        sys.exit(0)

    progress_console.print(f"Found [bold]{len(scenes)}[/bold] scenes.\n")

    # Analyze with progress
    sheets = []
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TaskProgressColumn(),
        console=progress_console,
    ) as progress:
        task = progress.add_task("Analyzing scenes...", total=len(scenes))

        def on_progress(current: int, total: int, heading: str):
            progress.update(task, completed=current, description=f"Scene {current}/{total}: {heading[:50]}")

        try:
            sheets = analyze_script(
                scenes,
                model=model,
                host=ollama_host,
                timeout=timeout,
                on_progress=on_progress,
            )
        except Exception as e:
            progress_console.print(f"\n[red]Ollama error:[/red] {e}")
            progress_console.print("[dim]Is Ollama running? Try: ollama serve[/dim]")
            sys.exit(1)

    progress_console.print()

    # Output
    if output_path:
        save_output(sheets, output_path, fmt if fmt != "terminal" else "auto")
        progress_console.print(f"[green]Saved to[/green] {output_path}")
    elif fmt == "json":
        print(render_json(sheets))
    elif fmt == "markdown":
        print(render_markdown(sheets))
    else:
        render_terminal(sheets, console)


@main.command()
@click.argument("script", type=click.Path(exists=True))
def parse(script: str):
    """Parse a Fountain screenplay and show scene list (no AI needed)."""
    try:
        scenes = parse_file(script)
    except (FileNotFoundError, ValueError) as e:
        console.print(f"[red]Error:[/red] {e}")
        sys.exit(1)

    if not scenes:
        console.print("[yellow]No scenes found.[/yellow]")
        sys.exit(0)

    from rich.table import Table

    table = Table(title="Scene List", expand=True)
    table.add_column("#", justify="right", style="bold", width=4)
    table.add_column("Setting", width=10)
    table.add_column("Location")
    table.add_column("Time", width=12)
    table.add_column("Characters")
    table.add_column("Lines", justify="right", width=6)

    for scene in scenes:
        line_count = len(scene.action) + sum(1 for _ in scene.dialogue)
        table.add_row(
            str(scene.number),
            scene.setting,
            scene.location,
            scene.time or "—",
            ", ".join(scene.characters) or "—",
            str(line_count),
        )

    console.print(table)
    console.print(f"\n[bold]{len(scenes)}[/bold] scenes total")
