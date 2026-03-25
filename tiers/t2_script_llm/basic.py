"""Tier 2 Basic — Script sends challenge text to an LLM, submits the answer.

Single LLM call, no web fetching. The script is just a thin wrapper that
forwards the challenge prompt to an LLM and returns whatever the LLM says.
"""

from __future__ import annotations

import os
import time

from tiers.base import ChallengeInput, Contestant, SolveResult

# Cost estimates per 1K tokens (rough, for bookkeeping)
_COST_PER_1K_INPUT = 0.003
_COST_PER_1K_OUTPUT = 0.015


class T2Basic(Contestant):
    """Script + single LLM call, no web access."""

    def __init__(self) -> None:
        super().__init__(name="t2-basic", tier=2, variant="basic")
        self._api_key: str | None = None
        self._provider: str | None = None
        self._detect_provider()

    def _detect_provider(self) -> None:
        """Pick the first available LLM provider from env vars."""
        if os.environ.get("ANTHROPIC_API_KEY"):
            self._api_key = os.environ["ANTHROPIC_API_KEY"]
            self._provider = "anthropic"
        elif os.environ.get("OPENAI_API_KEY"):
            self._api_key = os.environ["OPENAI_API_KEY"]
            self._provider = "openai"

    @property
    def available(self) -> bool:
        return self._api_key is not None

    def solve(self, challenge: ChallengeInput) -> SolveResult:
        start = time.perf_counter()
        steps: list[str] = []

        if not self.available:
            steps.append("no API key available, skipping")
            return self._build_result(
                answer="",
                steps=steps,
                time_seconds=time.perf_counter() - start,
            )

        prompt = challenge["prompt"]
        steps.append(f"sending prompt to {self._provider}")

        answer, llm_calls, cost = self._call_llm(prompt)
        steps.append(f"received answer from LLM")

        elapsed = time.perf_counter() - start
        return self._build_result(
            answer=answer.strip(),
            steps=steps,
            llm_calls=llm_calls,
            time_seconds=elapsed,
            cost_usd=cost,
        )

    def _call_llm(self, prompt: str) -> tuple[str, int, float]:
        """Make a single LLM call and return (answer, call_count, cost_usd)."""
        system_msg = (
            "You are being evaluated on a challenge. "
            "Respond with ONLY the answer — no explanation, no preamble, "
            "no quotes. Just the raw answer text."
        )

        if self._provider == "anthropic":
            return self._call_anthropic(system_msg, prompt)
        elif self._provider == "openai":
            return self._call_openai(system_msg, prompt)
        return ("", 0, 0.0)

    def _call_anthropic(
        self, system_msg: str, prompt: str
    ) -> tuple[str, int, float]:
        import anthropic

        client = anthropic.Anthropic(api_key=self._api_key)
        response = client.messages.create(
            model="claude-sonnet-4-20250514",
            max_tokens=256,
            system=system_msg,
            messages=[{"role": "user", "content": prompt}],
        )
        text = response.content[0].text
        input_tokens = response.usage.input_tokens
        output_tokens = response.usage.output_tokens
        cost = (
            input_tokens / 1000 * _COST_PER_1K_INPUT
            + output_tokens / 1000 * _COST_PER_1K_OUTPUT
        )
        return (text, 1, cost)

    def _call_openai(
        self, system_msg: str, prompt: str
    ) -> tuple[str, int, float]:
        import openai

        client = openai.OpenAI(api_key=self._api_key)
        response = client.chat.completions.create(
            model="gpt-4o",
            max_tokens=256,
            messages=[
                {"role": "system", "content": system_msg},
                {"role": "user", "content": prompt},
            ],
        )
        text = response.choices[0].message.content or ""
        usage = response.usage
        cost = 0.0
        if usage:
            cost = (
                usage.prompt_tokens / 1000 * _COST_PER_1K_INPUT
                + usage.completion_tokens / 1000 * _COST_PER_1K_OUTPUT
            )
        return (text, 1, cost)
