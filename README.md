# scriptbreak

AI-powered screenplay breakdown using Ollama. Parse Fountain scripts and extract production elements per scene — cast, props, wardrobe, vehicles, SFX, VFX, and more.

Built for filmmakers who need breakdown sheets without $100/month SaaS tools. 100% local, no API keys.

## Install

```bash
git clone https://github.com/YOUR_USER/scriptbreak.git
cd scriptbreak
python -m venv .venv
source .venv/bin/activate
pip install -e .
```

Requires [Ollama](https://ollama.com) running locally.

## Usage

### Full breakdown (AI-powered)

```bash
# Analyze a screenplay — prints breakdown sheets to terminal
scriptbreak analyze script.fountain

# Use a specific model
scriptbreak analyze script.fountain -m qwen3.5:27b

# Save as markdown
scriptbreak analyze script.fountain -o breakdown.md

# Save as JSON
scriptbreak analyze script.fountain -o breakdown.json

# JSON to stdout
scriptbreak analyze script.fountain -f json
```

### Parse only (no AI needed)

```bash
# Quick scene list — no Ollama required
scriptbreak parse script.fountain
```

### Options

| Flag | Description | Default |
|------|-------------|---------|
| `-m, --model` | Ollama model | `llama3.3:latest` |
| `-h, --host` | Ollama API URL | `http://localhost:11434` |
| `-o, --output` | Save to file (.json or .md) | — |
| `-f, --format` | Output format (terminal/json/markdown) | `terminal` |
| `--timeout` | Per-scene timeout (seconds) | `120` |

## What it extracts

Per scene, scriptbreak identifies:

| Category | Examples |
|----------|----------|
| **Cast (Speaking)** | Characters with dialogue |
| **Cast (Silent)** | Characters present without lines |
| **Extras** | Background actors (e.g. "bar patrons") |
| **Props** | Objects characters interact with |
| **Wardrobe** | Costume/clothing notes |
| **Vehicles** | Cars, boats, aircraft |
| **SFX** | Practical effects (rain, explosions) |
| **VFX** | Post-production effects (CGI, composites) |
| **Makeup/Hair** | Special requirements |
| **Animals** | Any animals in the scene |
| **Stunts** | Stunt work needed |
| **Music/Sound** | Specific audio requirements |
| **Notes** | Other production considerations |

Plus: scene-by-scene page estimates, full cast list with scene appearances, and a script summary.

## Fountain format

scriptbreak parses [Fountain](https://fountain.io) — the plain-text screenplay format. If you write in Final Draft, Highland, or any other tool, export to `.fountain` first.

## Example

```bash
scriptbreak analyze examples/short_film.fountain -m qwen3.5:27b
```

## Part of the toolkit

scriptbreak joins a suite of local-first film production tools:

- [filmkit](https://github.com/braisrevalderia/filmkit) — Press kit generator
- [shotgen](https://github.com/braisrevalderia/shotgen) — Shot list to animatic pipeline
- [scenesnap](https://github.com/braisrevalderia/scenesnap) — Visual frame analysis
- [cliplog](https://github.com/braisrevalderia/cliplog) — Automatic shot log generator

## License

MIT
