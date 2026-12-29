"""DoE-lite: minimal design helpers for the "next experiment" step (stdlib only).

- two-sample sample size from an effect and a noise SD (normal approximation)
- full factorial tables for 2-4 factors
- a screening plan text for a leaf

Usage (CLI):
    exptree doe --effect 1000 --sd 800
    exptree doe --factorial "NaCl=0.5,1.5; pH=7.5,8.5"
"""
from __future__ import annotations

import itertools
import math
from statistics import NormalDist
from typing import Any

__all__ = ["n_per_arm", "power_for_n", "full_factorial", "format_plan"]

_ND = NormalDist()


def n_per_arm(effect: float, sd: float, alpha: float = 0.05, power: float = 0.8) -> int:
    """Sample size per arm for a two-sample comparison (normal approximation, two-sided)."""
    if effect <= 0 or sd <= 0:
        raise ValueError("effect and sd must be > 0")
    z_a = _ND.inv_cdf(1 - alpha / 2)
    z_b = _ND.inv_cdf(power)
    n = 2 * (z_a + z_b) ** 2 * (sd / effect) ** 2
    return max(2, math.ceil(n))


def power_for_n(effect: float, sd: float, n: int, alpha: float = 0.05) -> float:
    """Power of a two-sample comparison with n per arm."""
    z = abs(effect) * math.sqrt(n / 2) / sd - _ND.inv_cdf(1 - alpha / 2)
    return _ND.cdf(z)


def full_factorial(levels: dict[str, list[Any]]) -> list[dict[str, Any]]:
    """Full factorial runs from {factor: [levels]}."""
    keys = list(levels)
    return [dict(zip(keys, combo)) for combo in itertools.product(*(levels[k] for k in keys))]


def format_plan(effect: float, sd: float, alpha: float = 0.05, power: float = 0.8) -> str:
    n = n_per_arm(effect, sd, alpha, power)
    return (f"effect={effect:g} / sd={sd:g} (d={effect / sd:.2f}) -> n={n} per arm, total {2 * n} runs "
            f"(power={power:.0%}, alpha={alpha:g}); power at n={n}: {power_for_n(effect, sd, n, alpha):.2f}")
