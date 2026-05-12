"""Data locality helpers: egress cost, locality penalty, region compliance (§5.5 principle #5)."""

_DEFAULT_EGRESS_COST_PER_GB = 0.09


def compute_egress_cost(
    data_location: str,
    candidate_region_code: str,
    data_size_gb: float,
    source_egress_rates: dict[str, float],
) -> float:
    """Estimate egress cost from data_location to candidate region.

    Uses the source region's JSONB egress_cost_per_gb table keyed by destination code.
    Falls back to _DEFAULT_EGRESS_COST_PER_GB when destination not in table.
    Same-region transfers have zero egress cost.
    """
    if data_location == candidate_region_code:
        return 0.0
    rate = source_egress_rates.get(candidate_region_code, _DEFAULT_EGRESS_COST_PER_GB)
    return data_size_gb * rate


def compute_locality_penalty(data_location: str, candidate_region_code: str) -> float:
    """Binary locality penalty: 0 = same region, 1 = different region."""
    return 0.0 if data_location == candidate_region_code else 1.0


def is_region_compliant(region_code: str, allowed_regions: list[str]) -> bool:
    """Hard constraint: region must be in allowed_regions.

    Empty allowed_regions list means any region is permitted (no residency constraint).
    """
    if not allowed_regions:
        return True
    return region_code in allowed_regions


def compute_edge_locality_bonus(data_location: str, node_region_code: str) -> float:
    """Return a negative locality penalty (0.0 to -0.5) when edge node is co-located with data.

    Subtracting 0.5 from the locality term makes same-region edge nodes
    attractive to the optimizer beyond the standard zero-egress benefit.
    """
    return -0.5 if data_location == node_region_code else 0.0
