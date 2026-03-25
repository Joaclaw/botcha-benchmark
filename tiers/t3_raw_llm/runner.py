"""Tier 3 — Raw LLM inference (no tools, no web).

A single frontier model gets the challenge prompt and must answer using only
its parametric knowledge. The model and provider are configurable via
config.yaml. The system prompt explicitly tells the model it cannot access
the internet.
"""

from __future__ import annotations

import os
import time
from pathlib import Path

import yaml

from tiers.base import ChallengeInput, Contestant, SolveResult

# Cost estimates per 1K tokens (rough)
_COST_PER_1K_INPUT = 0.003
_COST_PER_1K_OUTPUT = 0.015

_SYSTEM_PROMPT = (
    "You are being evaluated on a challenge. You can ONLY respond with text. "
    "You cannot access the internet, fetch URLs, or use any tools. "
    "Answer the challenge below to the best of your ability. "
    "Respond with ONLY the answer — no explanation, no preamble, no quotes."
)


def _load_tier3_config() -> dict:
    """Load the first Tier 3 model config from config.yaml."""
    config_path = Path("config.yaml")
    if not config_path.exists():
        return {}
    with open(config_path) as f:
        cfg = yaml.safe_load(f) or {}
    models = cfg.get("tier3_models", [])
    if not models:
        return {}
    # Phase 1: use the first model entry
    return models[0]


class T3RawLLM(Contestant):
    """Raw LLM contestant — single inference, no tools."""

    def __init__(self, model_config: dict | None = None) -> None:
        config = model_config or _load_tier3_config()
        variant = config.get("name", "medium")
        provider = config.get("provider", "anthropic")
        model = config.get("model", "claude-sonnet-4-20250514")

        super().__init__(name=f"t3-{variant}", tier=3, variant=variant)

        self._provider = provider
        self._model = model
        self._api_key: str | None = None
        self._detect_api_key()

    def _detect_api_key(self) -> None:
        if self._provider == "anthropic":
            self._api_key = os.environ.get("ANTHROPIC_API_KEY")
        elif self._provider == "openai":
            self._api_key = os.environ.get("OPENAI_API_KEY")

    @property
    def available(self) -> bool:
        return self._api_key is not None

    def solve(self, challenge: ChallengeInput) -> SolveResult:
        start = time.perf_counter()
        steps: list[str] = []

        if not self.available:
            steps.append(f"no API key for {self._provider}, skipping")
            return self._build_result(
                answer="",
                steps=steps,
                time_seconds=time.perf_counter() - start,
            )

        prompt = challenge["prompt"]
        steps.append(f"sending to {self._provider}/{self._model}")

        answer, cost = self._infer(prompt)
        steps.append("received response")

        elapsed = time.perf_counter() - start
        return self._build_result(
            answer=answer.strip(),
            steps=steps,
            llm_calls=1,
            time_seconds=elapsed,
            cost_usd=cost,
        )

    def _infer(self, prompt: str) -> tuple[str, float]:
        """Single inference call. Returns (answer_text, cost_usd)."""
        if self._provider == "anthropic":
            return self._infer_anthropic(prompt)
        elif self._provider == "openai":
            return self._infer_openai(prompt)
        return ("", 0.0)

    def _infer_anthropic(self, prompt: str) -> tuple[str, float]:
        import anthropic

        client = anthropic.Anthropic(api_key=self._api_key)
        response = client.messages.create(
            model=self._model,
            max_tokens=256,
            system=_SYSTEM_PROMPT,
            messages=[{"role": "user", "content": prompt}],
        )
        text = response.content[0].text
        cost = (
            response.usage.input_tokens / 1000 * _COST_PER_1K_INPUT
            + response.usage.output_tokens / 1000 * _COST_PER_1K_OUTPUT
        )
        return (text, cost)

    def _infer_openai(self, prompt: str) -> tuple[str, float]:
        import openai

        client = openai.OpenAI(api_key=self._api_key)
        response = client.chat.completions.create(
            model=self._model,
            max_tokens=256,
            messages=[
                {"role": "system", "content": _SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ],
        )
        text = response.choices[0].message.content or ""
        cost = 0.0
        if response.usage:
            cost = (
                response.usage.prompt_tokens / 1000 * _COST_PER_1K_INPUT
                + response.usage.completion_tokens / 1000 * _COST_PER_1K_OUTPUT
            )
        return (text, cost)
