"""Scores workload complexity from 0.0 (simple) to 1.0 (complex) (Feature 2)."""
from __future__ import annotations

import math

import structlog

from app.core.enums import WorkloadClass
from app.schemas.routing import IntentScore

log = structlog.get_logger(__name__)

_CLASS_WEIGHTS: dict[str, float] = {
    WorkloadClass.EVAL_EXPERIMENT: 0.2,
    WorkloadClass.BACKGROUND_INFERENCE: 0.3,
    WorkloadClass.FINE_TUNING: 0.6,
    WorkloadClass.TRAINING: 0.8,
    WorkloadClass.LATENCY_CRITICAL_INFERENCE: 0.9,
}

_SIGNAL_WEIGHTS: dict[str, float] = {
    "token_estimate_signal": 0.20,
    "workload_class_weight": 0.65,
    "sla_tightness": 0.15,
}

_MAX_DATA_GB = 10_000.0
_SLA_MAX_LATENCY_BASELINE_MS = 60_000.0


def _token_estimate_signal(workload_class: str, data_size_gb: float) -> float:
    """Normalised signal derived from data size and workload class."""
    class_scale = _CLASS_WEIGHTS.get(workload_class, 0.5)
    # log-scale normalisation: 1 GB → 0, 10 TB → 1
    if data_size_gb <= 0:
        gb_signal = 0.0
    else:
        gb_signal = min(1.0, math.log1p(data_size_gb) / math.log1p(_MAX_DATA_GB))
    return min(1.0, gb_signal * 0.4 + class_scale * 0.6)


def _sla_tightness(sla: dict[str, object]) -> float:
    """Normalised tightness from SLA accuracy + latency constraints."""
    accuracy_signal = float(sla.get("min_accuracy", 0.0))  # type: ignore[arg-type]

    max_latency = sla.get("max_latency_ms")
    if max_latency is not None:
        latency_ms = float(max_latency)  # type: ignore[arg-type]
        if latency_ms <= 0:
            latency_signal = 1.0
        else:
            latency_signal = min(1.0, _SLA_MAX_LATENCY_BASELINE_MS / latency_ms)
            latency_signal = latency_signal**0.5
    else:
        latency_signal = 0.0

    return min(1.0, (accuracy_signal + latency_signal) / 2.0)


class IntentScorer:
    """Scores workload complexity using a weighted signal sum."""

    def score(self, workload: object) -> IntentScore:
        wc = str(getattr(workload, "workload_class", ""))
        data_gb = float(getattr(workload, "data_size_gb", 0.0))
        sla: dict[str, object] = getattr(workload, "sla", {}) or {}

        token_sig = _token_estimate_signal(wc, data_gb)
        class_sig = _CLASS_WEIGHTS.get(wc, 0.5)
        sla_sig = _sla_tightness(sla)

        value = (
            _SIGNAL_WEIGHTS["token_estimate_signal"] * token_sig
            + _SIGNAL_WEIGHTS["workload_class_weight"] * class_sig
            + _SIGNAL_WEIGHTS["sla_tightness"] * sla_sig
        )
        value = max(0.0, min(1.0, value))

        signals = {
            "token_estimate_signal": token_sig,
            "workload_class_weight": class_sig,
            "sla_tightness": sla_sig,
        }

        log.debug(
            "intent_scored",
            workload_class=wc,
            data_size_gb=data_gb,
            score=value,
            signals=signals,
        )
        return IntentScore(value=value, signals=signals, method="weighted_sum")
