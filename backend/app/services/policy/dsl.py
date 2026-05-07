"""Policy DSL: parse JSONB rule definitions into validated internal types (§5.7)."""
from typing import Annotated, Literal

from pydantic import BaseModel, Field


class HardLimit(BaseModel):
    metric: str
    operator: Literal["<=", ">=", "<", ">", "==", "IN", "NOT_IN"]
    value: float | str | list[str]


class SoftPreference(BaseModel):
    weight: Annotated[float, Field(ge=0.0, le=1.0)]
    expression: str  # "METRIC OP VALUE" — no eval()


class PolicyRule(BaseModel):
    name: str
    scope: str | None = None  # None = all workload classes
    hard_limit: HardLimit | None = None
    soft_preference: SoftPreference | None = None


def parse_rules(raw: dict[str, object]) -> list[PolicyRule]:
    """Parse JSONB policy.rules → validated list[PolicyRule].
    Raises ValidationError on bad input."""
    rules_list = raw.get("rules", [])
    if not isinstance(rules_list, list):
        return []
    return [PolicyRule.model_validate(r) for r in rules_list]


def parse_soft_expression(expr: str) -> tuple[str, str, float]:
    """Parse 'METRIC OP VALUE' → (metric, operator, threshold). No eval() — tokenize only."""
    tokens = expr.split()
    if len(tokens) != 3:
        raise ValueError(
            f"Soft expression must have exactly 3 tokens, got {len(tokens)!r}: {expr!r}"
        )
    metric, op, raw_value = tokens
    try:
        value = float(raw_value)
    except ValueError:
        raise ValueError(f"Soft expression value must be numeric, got {raw_value!r}")
    return metric, op, value
