"""Shared Contestant interface for the BOTCHA benchmark.

Every tier variant (t1-basic through t4-full) subclasses `Contestant` and
implements `solve()`.  The runner only depends on this interface, so adding a
new contestant is as simple as dropping in another subclass.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TypedDict


# ---------------------------------------------------------------------------
# Typed dictionaries that pin down the challenge / result shapes
# ---------------------------------------------------------------------------

class ChallengeInput(TypedDict):
    """Shape of the dict handed to every contestant."""

    id: str                    # e.g. "B-002-medium"
    prompt: str                # human-readable challenge description
    time_limit_seconds: int    # wall-clock budget for this attempt


class SolveResult(TypedDict):
    """Shape of the dict every contestant must return from solve()."""

    answer: str                # the contestant's answer
    steps: list[str]           # free-form trace of what it did
    llm_calls: int             # number of LLM API calls made
    web_fetches: int           # number of HTTP requests made
    time_seconds: float        # wall-clock time for the attempt
    cost_usd: float            # estimated API cost in USD


# ---------------------------------------------------------------------------
# Valid tier / variant values (for validation in __init__)
# ---------------------------------------------------------------------------

VALID_TIERS: set[int] = {1, 2, 3, 4}

VALID_VARIANTS: set[str] = {
    # Tiers 1, 2, 4 use these labels
    "basic",
    "intermediate",
    "advanced",
    # Tier 4 extras
    "minimal",
    "full",
    # Tier 3 uses model-size labels
    "small",
    "medium",
    "large",
}


# ---------------------------------------------------------------------------
# Base class
# ---------------------------------------------------------------------------

class Contestant(ABC):
    """Abstract base class that every benchmark contestant implements.

    Subclasses **must** override ``solve()``.  Everything else -- the name,
    tier number, variant tag, and the ``_build_result`` helper -- is provided
    by this base class.

    Example subclass::

        class BasicScript(Contestant):
            def __init__(self) -> None:
                super().__init__(name="t1-basic", tier=1, variant="basic")

            def solve(self, challenge: ChallengeInput) -> SolveResult:
                start = time.perf_counter()
                answer = self._try_regex(challenge["prompt"])
                return self._build_result(
                    answer=answer,
                    steps=["applied regex"],
                    time_seconds=time.perf_counter() - start,
                )
    """

    # Declared here so static analysers and dataclass-style introspection
    # know the attributes exist, even though they are set in __init__.
    name: str
    tier: int
    variant: str

    def __init__(self, *, name: str, tier: int, variant: str) -> None:
        if tier not in VALID_TIERS:
            raise ValueError(
                f"tier must be one of {sorted(VALID_TIERS)}, got {tier!r}"
            )
        if variant not in VALID_VARIANTS:
            raise ValueError(
                f"variant must be one of {sorted(VALID_VARIANTS)}, "
                f"got {variant!r}"
            )

        self.name = name
        self.tier = tier
        self.variant = variant

    # ------------------------------------------------------------------
    # Abstract method -- the only thing subclasses must implement
    # ------------------------------------------------------------------

    @abstractmethod
    def solve(self, challenge: ChallengeInput) -> SolveResult:
        """Run a single challenge and return a structured result.

        Parameters
        ----------
        challenge:
            A ``ChallengeInput`` dict with at least ``id``, ``prompt``, and
            ``time_limit_seconds``.

        Returns
        -------
        SolveResult
            Must contain ``answer``, ``steps``, ``llm_calls``,
            ``web_fetches``, ``time_seconds``, and ``cost_usd``.
        """
        ...

    # ------------------------------------------------------------------
    # Helper -- builds a conformant result dict with sensible defaults
    # ------------------------------------------------------------------

    def _build_result(
        self,
        *,
        answer: str,
        steps: list[str] | None = None,
        llm_calls: int = 0,
        web_fetches: int = 0,
        time_seconds: float = 0.0,
        cost_usd: float = 0.0,
    ) -> SolveResult:
        """Construct a ``SolveResult`` with defaults for bookkeeping fields.

        Subclasses should call this instead of hand-building the dict so
        that any future fields added to ``SolveResult`` get a safe default
        in one place.

        Parameters
        ----------
        answer:
            The contestant's answer string.
        steps:
            Optional trace of what the contestant did.  Defaults to an
            empty list.
        llm_calls:
            Number of LLM API calls made (default ``0``).
        web_fetches:
            Number of HTTP requests made (default ``0``).
        time_seconds:
            Wall-clock seconds for the attempt (default ``0.0``).
        cost_usd:
            Estimated API spend in USD (default ``0.0``).
        """
        return SolveResult(
            answer=answer,
            steps=steps if steps is not None else [],
            llm_calls=llm_calls,
            web_fetches=web_fetches,
            time_seconds=time_seconds,
            cost_usd=cost_usd,
        )

    # ------------------------------------------------------------------
    # Dunder helpers
    # ------------------------------------------------------------------

    def __repr__(self) -> str:
        return (
            f"{self.__class__.__name__}("
            f"name={self.name!r}, "
            f"tier={self.tier}, "
            f"variant={self.variant!r})"
        )
