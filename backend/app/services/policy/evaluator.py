"""Pure policy evaluation — no DB, no I/O (§5.7)."""
from dataclasses import dataclass, field

from app.core.enums import PolicyResult
from app.models.policy import Policy
from app.services.policy.dsl import PolicyRule, parse_rules, parse_soft_expression

MetricsDict = dict[str, float | str]


def _scope_matches(rule: PolicyRule, workload_class: str) -> bool:
    return rule.scope is None or rule.scope == workload_class


def _eval_numeric(metric_value: float, operator: str, threshold: float) -> bool:
    """Return True when the constraint is SATISFIED (no violation)."""
    if operator == "<=":
        return metric_value <= threshold
    if operator == ">=":
        return metric_value >= threshold
    if operator == "<":
        return metric_value < threshold
    if operator == ">":
        return metric_value > threshold
    if operator == "==":
        return metric_value == threshold
    raise ValueError(f"Unknown numeric operator: {operator!r}")


def check_hard_limits(
    rules: list[PolicyRule],
    metrics: MetricsDict,
    workload_class: str,
) -> list[dict[str, object]]:
    """Return a violation dict for each hard_limit rule the metrics fail."""
    violations: list[dict[str, object]] = []
    for rule in rules:
        if rule.hard_limit is None:
            continue
        if not _scope_matches(rule, workload_class):
            continue
        hl = rule.hard_limit
        raw = metrics.get(hl.metric)
        passed: bool
        if hl.operator in ("IN", "NOT_IN"):
            assert isinstance(hl.value, list)
            str_val = str(raw) if raw is not None else ""
            if hl.operator == "IN":
                passed = str_val in hl.value
            else:
                passed = str_val not in hl.value
        else:
            num_val = float(raw) if raw is not None else 0.0
            assert isinstance(hl.value, (int, float))
            passed = _eval_numeric(num_val, hl.operator, float(hl.value))

        if not passed:
            violations.append(
                {
                    "rule_name": rule.name,
                    "metric": hl.metric,
                    "operator": hl.operator,
                    "threshold": hl.value,
                    "actual": raw,
                }
            )
    return violations


def compute_soft_penalty(
    rules: list[PolicyRule],
    metrics: MetricsDict,
    workload_class: str,
) -> float:
    """Sum weight for each soft_preference whose expression evaluates False. Clamped to [0, 1]."""
    total = 0.0
    for rule in rules:
        if rule.soft_preference is None:
            continue
        if not _scope_matches(rule, workload_class):
            continue
        sp = rule.soft_preference
        try:
            metric, op, threshold = parse_soft_expression(sp.expression)
        except ValueError:
            continue
        raw = metrics.get(metric)
        num_val = float(raw) if raw is not None else 0.0
        satisfied = _eval_numeric(num_val, op, threshold)
        if not satisfied:
            total += sp.weight
    return min(total, 1.0)


@dataclass
class PolicyCheckResult:
    result: PolicyResult
    hard_violations: list[dict[str, object]] = field(default_factory=list)
    soft_score_penalty: float = 0.0
    rule_name_hits: list[str] = field(default_factory=list)


def evaluate_policy_against_metrics(
    policy: Policy,
    metrics: MetricsDict,
    workload_class: str,
) -> PolicyCheckResult:
    """Parse rules, run hard limits first, then soft preferences."""
    rules = parse_rules(policy.rules)

    hard_violations = check_hard_limits(rules, metrics, workload_class)
    soft_penalty = compute_soft_penalty(rules, metrics, workload_class)

    hits: list[str] = [str(v["rule_name"]) for v in hard_violations]
    if soft_penalty > 0.0:
        for rule in rules:
            if rule.soft_preference is not None and _scope_matches(rule, workload_class):
                try:
                    metric, op, threshold = parse_soft_expression(rule.soft_preference.expression)
                    raw = metrics.get(metric)
                    num_val = float(raw) if raw is not None else 0.0
                    if not _eval_numeric(num_val, op, threshold):
                        hits.append(rule.name)
                except ValueError:
                    pass

    if hard_violations:
        return PolicyCheckResult(
            result=PolicyResult.HARD_VIOLATION,
            hard_violations=hard_violations,
            soft_score_penalty=soft_penalty,
            rule_name_hits=hits,
        )
    if soft_penalty > 0.0:
        return PolicyCheckResult(
            result=PolicyResult.SOFT_VIOLATION,
            hard_violations=[],
            soft_score_penalty=soft_penalty,
            rule_name_hits=hits,
        )
    return PolicyCheckResult(
        result=PolicyResult.PASS_,
        hard_violations=[],
        soft_score_penalty=0.0,
        rule_name_hits=[],
    )
