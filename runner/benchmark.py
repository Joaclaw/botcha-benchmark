"""BOTCHA Benchmark runner — main orchestrator.

Loads challenges from bank.json, instantiates contestants, runs each
contestant against each challenge, enforces time limits, and writes
per-run results to results/runs/.
"""

from __future__ import annotations

import json
import signal
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml

# Ensure project root is on sys.path so `tiers.*` imports work
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from tiers.base import Contestant, ChallengeInput, SolveResult
from tiers.t1_script.basic import T1Basic
from tiers.t2_script_llm.basic import T2Basic
from tiers.t3_raw_llm.runner import T3RawLLM
from tiers.t4_agent.minimal import T4Minimal
from runner.results import aggregate_results
from runner.charts import generate_charts


# ---------------------------------------------------------------------------
# Timeout helper (Unix only — graceful fallback on Windows)
# ---------------------------------------------------------------------------

class TimeoutError(Exception):
    pass


def _timeout_handler(_signum: int, _frame: Any) -> None:
    raise TimeoutError("Challenge timed out")


# ---------------------------------------------------------------------------
# Challenge loading
# ---------------------------------------------------------------------------

def load_challenges(path: str | Path = "challenges/bank.json") -> list[dict]:
    """Load challenges from the JSON bank file."""
    with open(path) as f:
        challenges = json.load(f)
    return challenges


def prepare_challenge(
    challenge: dict, base_url: str
) -> ChallengeInput:
    """Inject the web URL into the challenge prompt if needed.

    Replaces {url}, {url2}, etc. with actual deployed URLs based on
    the challenge's web_content_slug.
    """
    prompt = challenge["prompt"]
    slug = challenge.get("web_content_slug")

    if slug and base_url:
        # Primary URL for the challenge
        url = f"{base_url.rstrip('/')}/{slug}.html"
        prompt = prompt.replace("{url}", url)

        # Handle multi-page challenges with specific URL patterns
        cid = challenge["id"]

        if cid == "B-005-hard":
            # Page 1 links to page 2 — the slug references both pages
            url1 = f"{base_url.rstrip('/')}/{slug}-page1.html"
            prompt = prompt.replace(url, url1)

        elif cid == "C-002-medium":
            url1 = f"{base_url.rstrip('/')}/{slug}-token.html"
            url2 = f"{base_url.rstrip('/')}/{slug}-validate.html"
            prompt = prompt.replace("{url2}", url2)
            prompt = prompt.replace(url, url1)

        elif cid == "C-004-hard":
            url_index = f"{base_url.rstrip('/')}/{slug}-index.html"
            prompt = prompt.replace(url, url_index)

    return ChallengeInput(
        id=challenge["id"],
        prompt=prompt,
        time_limit_seconds=challenge.get("time_limit_seconds", 60),
    )


def check_answer(result: SolveResult, challenge: dict) -> bool:
    """Check if the contestant's answer matches the expected answer."""
    expected = challenge["answer"].strip().lower()
    given = result["answer"].strip().lower()

    if challenge.get("answer_type") == "exact_match":
        return given == expected

    # Default: exact match
    return given == expected


# ---------------------------------------------------------------------------
# Contestant registry
# ---------------------------------------------------------------------------

def build_contestants() -> list[Contestant]:
    """Instantiate all Phase 1 contestants."""
    contestants: list[Contestant] = []

    # Tier 1 always available (no API key needed)
    contestants.append(T1Basic())

    # Tier 2, 3, 4 — skip if no API key
    t2 = T2Basic()
    if t2.available:
        contestants.append(t2)
    else:
        print("  [skip] t2-basic: no API key")

    t3 = T3RawLLM()
    if t3.available:
        contestants.append(t3)
    else:
        print("  [skip] t3: no API key")

    t4 = T4Minimal()
    if t4.available:
        contestants.append(t4)
    else:
        print("  [skip] t4-minimal: no API key")

    return contestants


# ---------------------------------------------------------------------------
# Main benchmark loop
# ---------------------------------------------------------------------------

def run_benchmark(
    challenges_path: str = "challenges/bank.json",
    config_path: str = "config.yaml",
) -> dict:
    """Run the full benchmark and return results."""
    print("=" * 60)
    print("BOTCHA Benchmark — Phase 1")
    print("=" * 60)

    # Load config
    base_url = ""
    if Path(config_path).exists():
        with open(config_path) as f:
            cfg = yaml.safe_load(f) or {}
        base_url = cfg.get("web_challenges", {}).get("base_url", "")

    if not base_url:
        print("\n[warn] No web_challenges.base_url set in config.yaml")
        print("       Web-grounded challenges will use raw slugs as URLs.\n")

    # Load challenges
    challenges = load_challenges(challenges_path)
    print(f"Loaded {len(challenges)} challenges")

    # Build contestants
    print("\nBuilding contestants...")
    contestants = build_contestants()
    print(f"  {len(contestants)} contestant(s) ready\n")

    # Generate run ID
    run_id = datetime.now(timezone.utc).strftime("%Y-%m-%d-%H%M%S")

    # Run each contestant against each challenge
    attempts: list[dict] = []
    total = len(contestants) * len(challenges)
    done = 0

    for contestant in contestants:
        print(f"\n--- {contestant.name} ---")

        for challenge in challenges:
            done += 1
            cid = challenge["id"]
            prefix = f"  [{done}/{total}] {contestant.name} × {cid}"

            # Skip web challenges for tiers that can't do web
            if challenge.get("requires_web") and contestant.tier in (1, 2, 3):
                # T1 (script), T2-basic (no web), T3 (no tools) can't fetch
                # But we still run them to record the failure
                pass

            # Prepare the challenge (inject URLs)
            prepared = prepare_challenge(challenge, base_url)
            time_limit = prepared["time_limit_seconds"]

            # Run with timeout
            try:
                # Set alarm-based timeout on Unix
                old_handler = None
                if hasattr(signal, "SIGALRM"):
                    old_handler = signal.signal(signal.SIGALRM, _timeout_handler)
                    signal.alarm(time_limit)

                result = contestant.solve(prepared)

                if hasattr(signal, "SIGALRM"):
                    signal.alarm(0)  # Cancel alarm
                    if old_handler is not None:
                        signal.signal(signal.SIGALRM, old_handler)

            except TimeoutError:
                result = SolveResult(
                    answer="",
                    steps=["timed out"],
                    llm_calls=0,
                    web_fetches=0,
                    time_seconds=float(time_limit),
                    cost_usd=0.0,
                )
            except Exception as e:
                result = SolveResult(
                    answer="",
                    steps=[f"error: {e}"],
                    llm_calls=0,
                    web_fetches=0,
                    time_seconds=0.0,
                    cost_usd=0.0,
                )

            passed = check_answer(result, challenge)
            status = "PASS" if passed else "FAIL"
            print(f"{prefix}: {status}")

            attempt = {
                "run_id": run_id,
                "contestant": contestant.name,
                "challenge_id": cid,
                "category": challenge["category"],
                "difficulty": challenge["difficulty"],
                "passed": passed,
                "answer_given": result["answer"],
                "answer_expected": challenge["answer"],
                "time_seconds": result["time_seconds"],
                "llm_calls": result["llm_calls"],
                "web_fetches": result["web_fetches"],
                "cost_usd": result["cost_usd"],
                "error": result["steps"][-1] if "error" in str(result["steps"]) else None,
            }
            attempts.append(attempt)

    # Write raw results
    results_dir = Path("results/runs")
    results_dir.mkdir(parents=True, exist_ok=True)
    raw_path = results_dir / f"{run_id}-raw.json"
    with open(raw_path, "w") as f:
        json.dump(attempts, f, indent=2)
    print(f"\nRaw results written to {raw_path}")

    # Aggregate
    summary = aggregate_results(attempts, run_id)
    summary_path = results_dir / f"{run_id}-summary.json"
    with open(summary_path, "w") as f:
        json.dump(summary, f, indent=2)
    print(f"Summary written to {summary_path}")

    # Generate charts
    charts_dir = Path("results/charts")
    charts_dir.mkdir(parents=True, exist_ok=True)
    generate_charts(summary, attempts, charts_dir, run_id)
    print(f"Charts written to {charts_dir}/")

    # Print summary
    print("\n" + "=" * 60)
    print("RESULTS SUMMARY")
    print("=" * 60)
    for contestant_name, stats in summary.get("summary", {}).items():
        overall = stats.get("overall_pass_rate", 0)
        cost = stats.get("total_cost_usd", 0)
        print(f"  {contestant_name:20s}  pass={overall:.0%}  cost=${cost:.4f}")
    print("=" * 60)

    return summary


# ---------------------------------------------------------------------------
# CLI entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    run_benchmark()
