"""Tier 4 Minimal — Basic agent with a think-act-observe loop.

This is the simplest possible agent: it can make multiple LLM calls and
fetch URLs. The key difference from Tier 2 is the LOOP — the agent can
observe the result of a web fetch, decide it needs more info, and fetch
again. That loop IS agency.

Tools available: web_fetch(url) using httpx.
"""

from __future__ import annotations

import json
import os
import re
import time
from pathlib import Path

import httpx
import yaml

from tiers.base import ChallengeInput, Contestant, SolveResult

_COST_PER_1K_INPUT = 0.003
_COST_PER_1K_OUTPUT = 0.015

_SYSTEM_PROMPT = """\
You are an agent solving a benchmark challenge. You have access to one tool:

web_fetch(url) — fetches the content of a URL and returns the HTML/text.

To use the tool, respond with a JSON block:
{"action": "web_fetch", "url": "https://example.com"}

After receiving the fetched content, you can reason about it and either:
1. Fetch another URL by responding with another JSON action block
2. Provide your final answer by responding with:
{"action": "answer", "value": "your answer here"}

IMPORTANT:
- Always respond with valid JSON — nothing else.
- Your final answer must be ONLY the answer text (no explanation).
- You can make at most {max_fetches} web fetches per challenge.
- Think step by step about what you need to do.
"""


def _load_agent_config() -> dict:
    """Load Tier 4 agent config from config.yaml."""
    config_path = Path("config.yaml")
    if not config_path.exists():
        return {}
    with open(config_path) as f:
        cfg = yaml.safe_load(f) or {}
    return cfg.get("tier4", {})


class T4Minimal(Contestant):
    """Minimal agent — think → act → observe → repeat."""

    def __init__(self) -> None:
        super().__init__(name="t4-minimal", tier=4, variant="minimal")
        config = _load_agent_config()
        self._model = config.get("model", "claude-sonnet-4-20250514")
        self._max_llm_calls = config.get("max_llm_calls", 5)
        self._max_web_fetches = config.get("max_web_fetches", 5)
        self._api_key: str | None = None
        self._provider: str | None = None
        self._detect_provider()

    def _detect_provider(self) -> None:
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
        llm_calls = 0
        web_fetches = 0
        total_cost = 0.0

        if not self.available:
            steps.append("no API key available, skipping")
            return self._build_result(
                answer="",
                steps=steps,
                time_seconds=time.perf_counter() - start,
            )

        prompt = challenge["prompt"]
        system = _SYSTEM_PROMPT.format(max_fetches=self._max_web_fetches)

        # Build conversation history for the agent loop
        messages: list[dict] = [
            {"role": "user", "content": f"Challenge: {prompt}"},
        ]

        answer = ""

        for _turn in range(self._max_llm_calls):
            steps.append(f"LLM call #{llm_calls + 1}")
            response_text, cost = self._call_llm(system, messages)
            llm_calls += 1
            total_cost += cost

            # Parse the agent's response
            action = self._parse_action(response_text)

            if action is None:
                # LLM didn't return valid JSON — treat raw text as answer
                steps.append("LLM returned non-JSON, treating as direct answer")
                answer = response_text.strip()
                break

            if action.get("action") == "answer":
                answer = str(action.get("value", "")).strip()
                steps.append(f"agent returned answer")
                break

            if action.get("action") == "web_fetch":
                url = action.get("url", "")
                if not url:
                    steps.append("web_fetch called with empty URL")
                    messages.append({"role": "assistant", "content": response_text})
                    messages.append(
                        {"role": "user", "content": "Error: empty URL provided."}
                    )
                    continue

                if web_fetches >= self._max_web_fetches:
                    steps.append("max web fetches reached")
                    messages.append({"role": "assistant", "content": response_text})
                    messages.append(
                        {
                            "role": "user",
                            "content": "Error: max web fetches reached. Provide your answer now.",
                        },
                    )
                    continue

                steps.append(f"fetching: {url}")
                content = self._web_fetch(url)
                web_fetches += 1
                steps.append(f"received {len(content)} chars")

                messages.append({"role": "assistant", "content": response_text})
                messages.append(
                    {
                        "role": "user",
                        "content": f"web_fetch result:\n{content[:4000]}",
                    }
                )
            else:
                # Unknown action
                steps.append(f"unknown action: {action.get('action')}")
                messages.append({"role": "assistant", "content": response_text})
                messages.append(
                    {
                        "role": "user",
                        "content": "Unknown action. Use web_fetch or answer.",
                    }
                )

        elapsed = time.perf_counter() - start
        return self._build_result(
            answer=answer,
            steps=steps,
            llm_calls=llm_calls,
            web_fetches=web_fetches,
            time_seconds=elapsed,
            cost_usd=total_cost,
        )

    def _parse_action(self, text: str) -> dict | None:
        """Try to extract a JSON action from the LLM's response."""
        text = text.strip()
        # Try direct JSON parse
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            pass
        # Try to find JSON in markdown code block
        m = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
        if m:
            try:
                return json.loads(m.group(1))
            except json.JSONDecodeError:
                pass
        # Try to find any JSON object in the text
        m = re.search(r"\{[^{}]*\}", text)
        if m:
            try:
                return json.loads(m.group(0))
            except json.JSONDecodeError:
                pass
        return None

    def _web_fetch(self, url: str) -> str:
        """Fetch a URL and return its text content."""
        try:
            with httpx.Client(timeout=15, follow_redirects=True) as client:
                resp = client.get(url)
                resp.raise_for_status()
                return resp.text
        except Exception as e:
            return f"Error fetching {url}: {e}"

    def _call_llm(
        self, system: str, messages: list[dict]
    ) -> tuple[str, float]:
        """Single LLM call. Returns (response_text, cost_usd)."""
        if self._provider == "anthropic":
            return self._call_anthropic(system, messages)
        elif self._provider == "openai":
            return self._call_openai(system, messages)
        return ("", 0.0)

    def _call_anthropic(
        self, system: str, messages: list[dict]
    ) -> tuple[str, float]:
        import anthropic

        client = anthropic.Anthropic(api_key=self._api_key)
        response = client.messages.create(
            model=self._model,
            max_tokens=512,
            system=system,
            messages=messages,
        )
        text = response.content[0].text
        cost = (
            response.usage.input_tokens / 1000 * _COST_PER_1K_INPUT
            + response.usage.output_tokens / 1000 * _COST_PER_1K_OUTPUT
        )
        return (text, cost)

    def _call_openai(
        self, system: str, messages: list[dict]
    ) -> tuple[str, float]:
        import openai

        oai_messages = [{"role": "system", "content": system}] + messages
        client = openai.OpenAI(api_key=self._api_key)
        response = client.chat.completions.create(
            model=self._model,
            max_tokens=512,
            messages=oai_messages,
        )
        text = response.choices[0].message.content or ""
        cost = 0.0
        if response.usage:
            cost = (
                response.usage.prompt_tokens / 1000 * _COST_PER_1K_INPUT
                + response.usage.completion_tokens / 1000 * _COST_PER_1K_OUTPUT
            )
        return (text, cost)
