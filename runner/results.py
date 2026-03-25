"""Results aggregation for the BOTCHA benchmark.

Takes a list of per-attempt records and produces a summary JSON with
pass rates by contestant, category, and difficulty.
"""

from __future__ import annotations

from collections import defaultdict


def aggregate_results(attempts: list[dict], run_id: str) -> dict:
    """Aggregate per-attempt records into a summary.

    Returns a dict matching the spec in Section 6.2:
    {
        "run_id": "...",
        "summary": {
            "t1-basic": {
                "overall_pass_rate": 0.15,
                "by_category": {"reasoning": 0.40, ...},
                "by_difficulty": {"easy": 0.50, ...},
                "total_cost_usd": 0.00,
                "avg_time_seconds": 0.5,
                "total_attempts": 20,
                "total_passed": 3
            }
        }
    }
    """
    # Group attempts by contestant
    by_contestant: dict[str, list[dict]] = defaultdict(list)
    for attempt in attempts:
        by_contestant[attempt["contestant"]].append(attempt)

    summary: dict[str, dict] = {}

    for contestant_name, contestant_attempts in by_contestant.items():
        total = len(contestant_attempts)
        passed = sum(1 for a in contestant_attempts if a["passed"])

        # By category
        cat_totals: dict[str, int] = defaultdict(int)
        cat_passed: dict[str, int] = defaultdict(int)
        for a in contestant_attempts:
            cat = a["category"]
            cat_totals[cat] += 1
            if a["passed"]:
                cat_passed[cat] += 1

        by_category = {
            cat: cat_passed[cat] / cat_totals[cat] if cat_totals[cat] > 0 else 0.0
            for cat in sorted(cat_totals.keys())
        }

        # By difficulty
        diff_totals: dict[str, int] = defaultdict(int)
        diff_passed: dict[str, int] = defaultdict(int)
        for a in contestant_attempts:
            diff = a["difficulty"]
            diff_totals[diff] += 1
            if a["passed"]:
                diff_passed[diff] += 1

        by_difficulty = {
            diff: diff_passed[diff] / diff_totals[diff] if diff_totals[diff] > 0 else 0.0
            for diff in sorted(diff_totals.keys())
        }

        total_cost = sum(a.get("cost_usd", 0) for a in contestant_attempts)
        avg_time = (
            sum(a.get("time_seconds", 0) for a in contestant_attempts) / total
            if total > 0
            else 0.0
        )

        summary[contestant_name] = {
            "overall_pass_rate": passed / total if total > 0 else 0.0,
            "by_category": by_category,
            "by_difficulty": by_difficulty,
            "total_cost_usd": round(total_cost, 6),
            "avg_time_seconds": round(avg_time, 3),
            "total_attempts": total,
            "total_passed": passed,
        }

    return {
        "run_id": run_id,
        "summary": summary,
    }
