
from __future__ import annotations

import math


def _validate_probability(name: str, value: float) -> float:
    """Validate that a value is a finite probability between 0 and 1."""
    if isinstance(value, bool):
        raise ValueError(f"{name} must be a number")
    try:
        value = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{name} must be a number")

    if not math.isfinite(value) or not 0 <= value <= 1:
        raise ValueError(f"{name} must be between 0 and 1")

    return value


def bkt_update(
    p_knowledge: float,
    response: int,
    p_t: float,
    p_g: float,
    p_s: float,
    weight: float = 1.0,
) -> float:
    """
    Update the probability that a student knows a skill.

    Steps:
    1. Update knowledge belief using Bayes' rule.
    2. Apply the learning transition.
    """

    p_knowledge = _validate_probability("p_knowledge", p_knowledge)
    p_t = _validate_probability("p_t", p_t)
    p_g = _validate_probability("p_g", p_g)
    p_s = _validate_probability("p_s", p_s)
    weight = _validate_probability("weight", weight)

    if type(response) is not int or response not in (0, 1):
        raise ValueError("response must be integer 0 or 1")

    if response == 1:
        likelihood = (
            p_knowledge * (1 - p_s)
            + (1 - p_knowledge) * p_g
        )

        numerator = p_knowledge * (1 - p_s)

    else:
        likelihood = (
            p_knowledge * p_s
            + (1 - p_knowledge) * (1 - p_g)
        )

        numerator = p_knowledge * p_s

    if likelihood == 0:
        raise ValueError(
            "Observed response has zero probability under BKT parameters"
        )

    p_after_observation = numerator / likelihood

    p_after_learning = (
        p_after_observation
        + (1 - p_after_observation) * p_t
    )

    p_after_learning = _validate_probability("updated mastery", p_after_learning)
    if response == 1:
        p_after_learning = p_knowledge + weight * (p_after_learning - p_knowledge)

    return _validate_probability("updated mastery", p_after_learning)


def predict_correct(
    p_knowledge: float,
    p_g: float,
    p_s: float,
) -> float:
    """Predict the probability of answering the next question correctly."""

    p_knowledge = _validate_probability("p_knowledge", p_knowledge)
    p_g = _validate_probability("p_g", p_g)
    p_s = _validate_probability("p_s", p_s)

    result = (
        p_knowledge * (1 - p_s)
        + (1 - p_knowledge) * p_g
    )

    return _validate_probability("predicted probability", result)
