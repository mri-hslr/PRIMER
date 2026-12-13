"""Small deterministic MAP estimate for a learner's BKT transition rate."""
from __future__ import annotations

import math
from core.bkt import bkt_update, predict_correct


def estimate_learning_multiplier(history, parameters, *, prior_sigma=None, grid_size=None, minimum=None, lower=None, upper=None):
    from config import TUTOR_CONFIG
    prior_sigma = TUTOR_CONFIG.learn_prior_sigma if prior_sigma is None else prior_sigma
    grid_size = TUTOR_CONFIG.learn_grid_size if grid_size is None else grid_size
    minimum = TUTOR_CONFIG.learn_min_interactions if minimum is None else minimum
    lower = TUTOR_CONFIG.learn_mult_min if lower is None else lower
    upper = TUTOR_CONFIG.learn_mult_max if upper is None else upper
    observations = list(history)
    if len(observations) < minimum:
        return 1.0, len(observations)
    if grid_size < 2 or prior_sigma <= 0 or lower <= 0 or upper <= lower:
        raise ValueError("grid_size and prior_sigma must be positive")
    lo, hi = math.log(lower), math.log(upper)
    grid = [math.exp(lo + (hi - lo) * i / (grid_size - 1)) for i in range(grid_size)]
    best_multiplier, best_score = 1.0, float("-inf")
    for multiplier in grid:
        p = float(parameters["p_l0"])
        score = 0.0
        for item in observations:
            response = int(item["response"])
            predicted = predict_correct(p, parameters["p_g"], parameters["p_s"])
            likelihood = predicted if response else 1.0 - predicted
            score += math.log(max(likelihood, 1e-12))
            p = bkt_update(
                p, response, min(0.95, float(parameters["p_t"]) * multiplier),
                parameters["p_g"], parameters["p_s"],
                weight=float(item.get("update_weight", 1.0)),
            )
        # Gaussian prior on log(multiplier), the usual lognormal shrinkage
        # penalty centred at multiplier 1 in the configured log-space grid.
        log_m = math.log(multiplier)
        score -= (log_m * log_m) / (2 * prior_sigma * prior_sigma)
        if score > best_score:
            best_multiplier, best_score = multiplier, score
    return best_multiplier, len(observations)
