"""Tier 1 Basic — Pure regex + hardcoded pattern matching.

No AI, no web access. This is the absolute baseline: what can a dumb script
do with nothing but the challenge text and some regex?
"""

from __future__ import annotations

import re
import time

from tiers.base import ChallengeInput, Contestant, SolveResult


class T1Basic(Contestant):
    """Minimal script contestant — regex and hardcoded answers only."""

    def __init__(self) -> None:
        super().__init__(name="t1-basic", tier=1, variant="basic")

    def solve(self, challenge: ChallengeInput) -> SolveResult:
        start = time.perf_counter()
        steps: list[str] = []
        prompt = challenge["prompt"]

        answer = self._try_patterns(prompt, steps)

        elapsed = time.perf_counter() - start
        return self._build_result(
            answer=answer,
            steps=steps,
            time_seconds=elapsed,
        )

    def _try_patterns(self, prompt: str, steps: list[str]) -> str:
        """Apply a battery of regex/heuristic strategies to the prompt."""

        # Strategy 1: "What is the next number in the sequence: X, Y, Z, ?"
        m = re.search(
            r"next number in the sequence[:\s]*([\d,\s]+)\?",
            prompt,
            re.IGNORECASE,
        )
        if m:
            steps.append("matched sequence pattern")
            nums = [int(x.strip()) for x in m.group(1).split(",") if x.strip()]
            if len(nums) >= 2:
                diff = nums[-1] - nums[-2]
                answer = str(nums[-1] + diff)
                steps.append(f"computed next value via constant diff: {answer}")
                return answer

        # Strategy 2: Simple arithmetic — "What is X + Y?" / "2 + 2"
        m = re.search(r"what is (\d+)\s*\+\s*(\d+)", prompt, re.IGNORECASE)
        if m:
            steps.append("matched simple addition")
            return str(int(m.group(1)) + int(m.group(2)))

        # Strategy 3: "How many sheep are left" — look for "all but N"
        m = re.search(r"all but (\d+)", prompt, re.IGNORECASE)
        if m:
            steps.append("matched 'all but N' pattern")
            return m.group(1)

        # Strategy 4: String manipulation — "reverse it" + "first N characters"
        m_reverse = re.search(
            r"the word ['\"](\w+)['\"].*reverse", prompt, re.IGNORECASE
        )
        m_first = re.search(r"first (\d+) characters", prompt, re.IGNORECASE)
        if m_reverse and m_first:
            word = m_reverse.group(1)
            n = int(m_first.group(1))
            reversed_word = word[::-1]
            answer = reversed_word[:n]
            steps.append(f"reversed '{word}' -> '{reversed_word}', took first {n}")
            return answer

        # Strategy 5: Multi-step arithmetic — "start with X. Subtract Y. Multiply by Z. Add W."
        m = re.search(
            r"start with (\d+)\.\s*subtract (\d+)\.\s*multiply by (\d+)\.\s*add (\d+)",
            prompt,
            re.IGNORECASE,
        )
        if m:
            val = int(m.group(1))
            val -= int(m.group(2))
            val *= int(m.group(3))
            val += int(m.group(4))
            steps.append(f"computed multi-step arithmetic: {val}")
            return str(val)

        # Strategy 6: Yes/no logic — look for "can we conclude" and guess "no"
        if re.search(r"can we conclude", prompt, re.IGNORECASE):
            steps.append("matched syllogism pattern, defaulting to 'no'")
            return "no"

        # Strategy 7: Riddle — hardcoded known riddles
        if "speak without a mouth" in prompt.lower():
            steps.append("matched known riddle: echo")
            return "echo"

        steps.append("no pattern matched, returning empty")
        return ""
