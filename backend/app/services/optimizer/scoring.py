"""Objective function scoring for the MVP brute-force optimizer (§5.5)."""
from dataclasses import dataclass


@dataclass
class ObjectiveWeights:
    """Weights for the four-term objective function. Configurable per tenant."""

    cost: float = 0.4
    carbon: float = 0.3
    egress: float = 0.2
    locality: float = 0.1


def normalize_metric(values: list[float]) -> list[float]:
    """Min-max normalization. All-same values → all zero (avoids division by zero)."""
    lo = min(values)
    hi = max(values)
    if hi == lo:
        return [0.0] * len(values)
    span = hi - lo
    return [(v - lo) / span for v in values]


def score_candidates(
    costs: list[float],
    co2es: list[float],
    egress_costs: list[float],
    locality_penalties: list[float],
    weights: ObjectiveWeights,
) -> list[float]:
    """Return objective scores (lower = better) for each candidate.

    Implements §5.5: minimize w_cost*norm_cost + w_carbon*norm_co2e
                                + w_egress*norm_egress + w_locality*locality_penalty
    locality_penalty is already binary [0,1] — no normalization needed.
    """
    norm_c = normalize_metric(costs)
    norm_co = normalize_metric(co2es)
    norm_e = normalize_metric(egress_costs)
    return [
        weights.cost * c + weights.carbon * co + weights.egress * e + weights.locality * lp
        for c, co, e, lp in zip(norm_c, norm_co, norm_e, locality_penalties)
    ]
