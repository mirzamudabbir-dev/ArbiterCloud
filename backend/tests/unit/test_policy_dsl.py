"""Unit tests for the policy DSL parser (app/services/policy/dsl.py)."""
import pytest
from pydantic import ValidationError

from app.services.policy.dsl import parse_rules, parse_soft_expression


def _valid_rules() -> dict[str, object]:
    return {
        "rules": [
            {
                "name": "max_carbon",
                "hard_limit": {
                    "metric": "gco2e_kg",
                    "operator": "<=",
                    "value": 0.5,
                },
            },
            {
                "name": "prefer_renewables",
                "soft_preference": {
                    "weight": 0.3,
                    "expression": "grid_intensity_gco2_per_kwh < 200",
                },
            },
        ]
    }


def test_parse_rules_valid() -> None:
    rules = parse_rules(_valid_rules())
    assert len(rules) == 2
    assert rules[0].name == "max_carbon"
    assert rules[0].hard_limit is not None
    assert rules[0].hard_limit.metric == "gco2e_kg"
    assert rules[0].hard_limit.operator == "<="
    assert rules[0].hard_limit.value == 0.5
    assert rules[1].name == "prefer_renewables"
    assert rules[1].soft_preference is not None
    assert rules[1].soft_preference.weight == 0.3


def test_parse_rules_missing_name() -> None:
    bad = {"rules": [{"hard_limit": {"metric": "gco2e_kg", "operator": "<=", "value": 0.5}}]}
    with pytest.raises(ValidationError):
        parse_rules(bad)


def test_parse_rules_invalid_operator() -> None:
    bad = {
        "rules": [
            {
                "name": "x",
                "hard_limit": {"metric": "gco2e_kg", "operator": "~=", "value": 0.5},
            }
        ]
    }
    with pytest.raises(ValidationError):
        parse_rules(bad)


def test_parse_rules_in_operator() -> None:
    rules = parse_rules(
        {
            "rules": [
                {
                    "name": "eu_residency",
                    "hard_limit": {
                        "metric": "region",
                        "operator": "IN",
                        "value": ["de-west-3", "eu-west-1"],
                    },
                }
            ]
        }
    )
    assert rules[0].hard_limit is not None
    assert rules[0].hard_limit.operator == "IN"
    assert rules[0].hard_limit.value == ["de-west-3", "eu-west-1"]


def test_parse_rules_empty_list() -> None:
    rules = parse_rules({"rules": []})
    assert rules == []


def test_parse_rules_scoped() -> None:
    rules = parse_rules(
        {
            "rules": [
                {
                    "name": "training_only",
                    "scope": "training",
                    "hard_limit": {"metric": "gco2e_kg", "operator": "<=", "value": 1.0},
                }
            ]
        }
    )
    assert rules[0].scope == "training"


def test_parse_soft_expression_valid() -> None:
    metric, op, value = parse_soft_expression("grid_intensity_gco2_per_kwh < 200")
    assert metric == "grid_intensity_gco2_per_kwh"
    assert op == "<"
    assert value == pytest.approx(200.0)


def test_parse_soft_expression_malformed_too_few_tokens() -> None:
    with pytest.raises(ValueError, match="exactly 3 tokens"):
        parse_soft_expression("gco2e_kg 0.5")


def test_parse_soft_expression_malformed_too_many_tokens() -> None:
    with pytest.raises(ValueError, match="exactly 3 tokens"):
        parse_soft_expression("a < b < c")


def test_parse_soft_expression_non_numeric_value() -> None:
    with pytest.raises(ValueError):
        parse_soft_expression("region < notanumber")
