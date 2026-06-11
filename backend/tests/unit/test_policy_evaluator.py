"""Unit tests for the pure policy evaluator (app/services/policy/evaluator.py)."""
import uuid
from unittest.mock import MagicMock

import pytest

from app.core.enums import PolicyResult
from app.models.policy import Policy
from app.services.policy.dsl import HardLimit, PolicyRule, SoftPreference
from app.services.policy.evaluator import (
    check_hard_limits,
    compute_soft_penalty,
    evaluate_policy_against_metrics,
)


def _policy(rules_dict: dict[str, object]) -> Policy:
    p = MagicMock(spec=Policy)
    p.id = uuid.uuid4()
    p.rules = rules_dict
    p.workload_class_scope = None
    return p


def _hl_rule(
    name: str,
    metric: str,
    operator: str,
    value: float | str | list[str],
    scope: str | None = None,
) -> PolicyRule:
    return PolicyRule(
        name=name,
        scope=scope,
        hard_limit=HardLimit(metric=metric, operator=operator, value=value),
    )


def _sp_rule(name: str, weight: float, expression: str) -> PolicyRule:
    return PolicyRule(
        name=name,
        soft_preference=SoftPreference(weight=weight, expression=expression),
    )


# ── hard limit tests ──────────────────────────────────────────────────────────

def test_hard_limit_pass_lte() -> None:
    rules = [_hl_rule("max_carbon", "gco2e_kg", "<=", 0.5)]
    violations = check_hard_limits(rules, {"gco2e_kg": 0.3}, "training")
    assert violations == []


def test_hard_limit_fail_lte() -> None:
    rules = [_hl_rule("max_carbon", "gco2e_kg", "<=", 0.5)]
    violations = check_hard_limits(rules, {"gco2e_kg": 0.6}, "training")
    assert len(violations) == 1
    assert violations[0]["rule_name"] == "max_carbon"


def test_hard_limit_pass_gte() -> None:
    rules = [_hl_rule("min_conf", "confidence", ">=", 0.7)]
    violations = check_hard_limits(rules, {"confidence": 0.8}, "training")
    assert violations == []


def test_hard_limit_fail_gte() -> None:
    rules = [_hl_rule("min_conf", "confidence", ">=", 0.7)]
    violations = check_hard_limits(rules, {"confidence": 0.5}, "training")
    assert len(violations) == 1


def test_hard_limit_in_pass() -> None:
    rules = [_hl_rule("eu_only", "region", "IN", ["DE", "de-west-3"])]
    violations = check_hard_limits(rules, {"region": "de-west-3"}, "training")
    assert violations == []


def test_hard_limit_in_fail() -> None:
    rules = [_hl_rule("eu_only", "region", "IN", ["DE", "FR"])]
    violations = check_hard_limits(rules, {"region": "us-east-1"}, "training")
    assert len(violations) == 1


def test_hard_limit_not_in_pass() -> None:
    rules = [_hl_rule("no_us", "region", "NOT_IN", ["us-east-1", "us-west-2"])]
    violations = check_hard_limits(rules, {"region": "eu-west-1"}, "training")
    assert violations == []


def test_hard_limit_not_in_fail() -> None:
    rules = [_hl_rule("no_us", "region", "NOT_IN", ["us-east-1"])]
    violations = check_hard_limits(rules, {"region": "us-east-1"}, "training")
    assert len(violations) == 1


def test_hard_limit_scope_skip() -> None:
    rules = [_hl_rule("training_only", "gco2e_kg", "<=", 0.1, scope="training")]
    violations = check_hard_limits(rules, {"gco2e_kg": 0.9}, "background_inference")
    assert violations == []


def test_hard_limit_scope_applies() -> None:
    rules = [_hl_rule("training_only", "gco2e_kg", "<=", 0.1, scope="training")]
    violations = check_hard_limits(rules, {"gco2e_kg": 0.9}, "training")
    assert len(violations) == 1


def test_hard_limit_strict_lt() -> None:
    rules = [_hl_rule("x", "cost_usd", "<", 5.0)]
    assert check_hard_limits(rules, {"cost_usd": 5.0}, "training") != []
    assert check_hard_limits(rules, {"cost_usd": 4.99}, "training") == []


def test_hard_limit_strict_gt() -> None:
    rules = [_hl_rule("x", "cost_usd", ">", 5.0)]
    assert check_hard_limits(rules, {"cost_usd": 5.0}, "training") != []
    assert check_hard_limits(rules, {"cost_usd": 5.01}, "training") == []


def test_hard_limit_eq_pass() -> None:
    rules = [_hl_rule("exact", "cost_usd", "==", 5.0)]
    assert check_hard_limits(rules, {"cost_usd": 5.0}, "training") == []


def test_hard_limit_eq_fail() -> None:
    rules = [_hl_rule("exact", "cost_usd", "==", 5.0)]
    assert check_hard_limits(rules, {"cost_usd": 4.0}, "training") != []


# ── soft preference tests ─────────────────────────────────────────────────────

def test_soft_penalty_expression_false() -> None:
    rules = [_sp_rule("prefer_green", 0.3, "grid_intensity_gco2_per_kwh < 200")]
    penalty = compute_soft_penalty(rules, {"grid_intensity_gco2_per_kwh": 350.0}, "training")
    assert penalty == pytest.approx(0.3)


def test_soft_penalty_expression_true() -> None:
    rules = [_sp_rule("prefer_green", 0.3, "grid_intensity_gco2_per_kwh < 200")]
    penalty = compute_soft_penalty(rules, {"grid_intensity_gco2_per_kwh": 150.0}, "training")
    assert penalty == pytest.approx(0.0)


def test_soft_penalty_clamped() -> None:
    rules = [
        _sp_rule("a", 0.7, "grid_intensity_gco2_per_kwh < 200"),
        _sp_rule("b", 0.6, "gco2e_kg < 0.1"),
    ]
    penalty = compute_soft_penalty(
        rules,
        {"grid_intensity_gco2_per_kwh": 999.0, "gco2e_kg": 0.9},
        "training",
    )
    assert penalty == pytest.approx(1.0)


def test_soft_penalty_scope_skip() -> None:
    rule = PolicyRule(
        name="train_pref",
        scope="training",
        soft_preference=SoftPreference(weight=0.5, expression="gco2e_kg < 0.1"),
    )
    penalty = compute_soft_penalty([rule], {"gco2e_kg": 0.9}, "background_inference")
    assert penalty == pytest.approx(0.0)


# ── evaluate_policy_against_metrics ──────────────────────────────────────────

def test_evaluate_hard_violation_wins() -> None:
    p = _policy(
        {
            "rules": [
                {
                    "name": "max_c",
                    "hard_limit": {"metric": "gco2e_kg", "operator": "<=", "value": 0.1},
                },
                {
                    "name": "pref",
                    "soft_preference": {"weight": 0.5, "expression": "gco2e_kg < 0.1"},
                },
            ]
        }
    )
    result = evaluate_policy_against_metrics(p, {"gco2e_kg": 0.9}, "training")
    assert result.result == PolicyResult.HARD_VIOLATION
    assert len(result.hard_violations) == 1


def test_evaluate_soft_violation() -> None:
    p = _policy(
        {
            "rules": [
                {
                    "name": "pref",
                    "soft_preference": {
                        "weight": 0.3,
                        "expression": "grid_intensity_gco2_per_kwh < 200",
                    },
                },
            ]
        }
    )
    result = evaluate_policy_against_metrics(p, {"grid_intensity_gco2_per_kwh": 350.0}, "training")
    assert result.result == PolicyResult.SOFT_VIOLATION
    assert result.soft_score_penalty == pytest.approx(0.3)
    assert result.hard_violations == []


def test_evaluate_pass() -> None:
    p = _policy(
        {
            "rules": [
                {
                    "name": "max_c",
                    "hard_limit": {"metric": "gco2e_kg", "operator": "<=", "value": 1.0},
                },
                {
                    "name": "pref",
                    "soft_preference": {"weight": 0.3, "expression": "gco2e_kg < 1.0"},
                },
            ]
        }
    )
    result = evaluate_policy_against_metrics(p, {"gco2e_kg": 0.5}, "training")
    assert result.result == PolicyResult.PASS_
    assert result.hard_violations == []
    assert result.soft_score_penalty == pytest.approx(0.0)


def test_evaluate_rule_name_hits() -> None:
    p = _policy(
        {
            "rules": [
                {
                    "name": "cap",
                    "hard_limit": {"metric": "gco2e_kg", "operator": "<=", "value": 0.1},
                },
            ]
        }
    )
    result = evaluate_policy_against_metrics(p, {"gco2e_kg": 0.9}, "training")
    assert "cap" in result.rule_name_hits
