"""Pure server-side timing and learning-weight calculations."""

from __future__ import annotations

from datetime import datetime
from statistics import median
from typing import Iterable


def response_time_ms(
    first_served_at: datetime | None,
    answered_at: datetime,
    max_valid_response_ms: int,
) -> int | None:
    if first_served_at is None:
        return None
    elapsed = max(0, int((answered_at - first_served_at).total_seconds() * 1000))
    return elapsed if elapsed <= max_valid_response_ms else None


def effective_mastery(stored_p: float | None, updated_at, now, decay_per_day: float) -> float | None:
    """Compute decayed mastery without writing it back to persistent state."""
    if stored_p is None:
        return None
    days = max(0.0, (now - updated_at).total_seconds() / 86400) if updated_at else 0.0
    return float(stored_p) * (1.0 - decay_per_day) ** days


def calculate_update_weight(
    hints_used: int,
    response_ms: int | None,
    recent_response_times: Iterable[int],
    *,
    hint_weights: tuple[float, ...],
    use_time_signals: bool,
    fallback_median_ms: int,
    fast_floor_ms: int,
    fast_median_fraction: float,
    fast_correct_weight: float,
    slow_floor_ms: int,
    slow_median_multiple: float,
    slow_correct_weight: float,
    correct: bool,
) -> tuple[float, bool]:
    index = min(max(0, hints_used), len(hint_weights) - 1)
    weight = hint_weights[index]
    if not use_time_signals or response_ms is None:
        return weight, False

    valid_times = [value for value in recent_response_times if value >= 0]
    typical_ms = median(valid_times) if valid_times else fallback_median_ms
    is_fast = response_ms < max(fast_floor_ms, fast_median_fraction * typical_ms)
    is_slow = response_ms > max(slow_floor_ms, slow_median_multiple * typical_ms)
    low_confidence = bool(is_slow)
    if correct and is_fast:
        weight *= fast_correct_weight
    if correct and is_slow:
        weight *= slow_correct_weight
    return weight, low_confidence
