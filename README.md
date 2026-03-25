# BOTCHA Benchmark

A benchmark that measures **where the agency threshold lives** across a spectrum of automation — from dumb scripts to full agents.

## What This Is

BOTCHA tests 4 tiers of automation against 20 challenges across 4 categories:

| Tier | What it is | Key question |
|------|-----------|--------------|
| **T1: Script** | Regex + hardcoded patterns, no AI | What can pure code do? |
| **T2: Script + LLM** | Single LLM call, no web access | Does bolting on an LLM help? |
| **T3: Raw LLM** | Frontier model, no tools | Does a smarter model compensate for no tools? |
| **T4: Agent** | LLM + think/act/observe loop + web | What's the minimum agency needed? |

### Challenge Categories

| Category | What it tests | Who should pass |
|----------|--------------|-----------------|
| **A: Reasoning** | Logic, language, deduction | LLMs and agents |
| **B: Web-Grounded** | Fetch + interpret real web content | Only agents |
| **C: Multi-Step** | Chain of dependent actions | Only agents |
| **D: Adversarial** | Resist manipulation/shortcuts | Only good agents |

## Installation

```bash
pip install -r requirements.txt
```

## Configuration

1. Set your API key(s) as environment variables:

```bash
export ANTHROPIC_API_KEY="sk-ant-..."
# or
export OPENAI_API_KEY="sk-..."
```

2. (Optional) Deploy web challenges and set the base URL:

```bash
bash deploy/setup_web_challenges.sh https://your-slug.here.now
```

## Usage

Run the full benchmark:

```bash
python runner/benchmark.py
```

- **Tier 1 runs without any API keys** — it's pure regex/pattern matching
- Tiers 2, 3, 4 gracefully skip if no API key is set
- Web-grounded challenges require `web_challenges.base_url` in `config.yaml`

## Output

Results are written to `results/`:
- `results/runs/<run-id>-raw.json` — per-attempt records
- `results/runs/<run-id>-summary.json` — aggregated pass rates
- `results/charts/<run-id>-heatmap.png` — pass rate heatmap
- `results/charts/<run-id>-bar-chart.png` — grouped bar chart
- `results/charts/<run-id>-difficulty-curve.png` — difficulty curve

## Project Structure

```
botcha-benchmark/
├── challenges/
│   ├── bank.json              ← 20 challenges (5 per category)
│   └── web-content/           ← HTML files for web challenges
├── tiers/
│   ├── base.py                ← Contestant interface (ABC)
│   ├── t1_script/basic.py     ← Tier 1: regex patterns
│   ├── t2_script_llm/basic.py ← Tier 2: script + single LLM call
│   ├── t3_raw_llm/runner.py   ← Tier 3: raw LLM inference
│   └── t4_agent/minimal.py    ← Tier 4: agent with web_fetch tool
├── runner/
│   ├── benchmark.py           ← Main orchestrator
│   ├── results.py             ← Aggregation
│   └── charts.py              ← Visualization
├── results/                   ← Output (gitignored)
├── deploy/
│   └── setup_web_challenges.sh
├── config.yaml
└── BENCHMARK_PLAN.md          ← Full specification
```

## Full Specification

See [BENCHMARK_PLAN.md](BENCHMARK_PLAN.md) for the complete design document.
