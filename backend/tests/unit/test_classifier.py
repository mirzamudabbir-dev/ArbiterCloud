"""Unit tests for workload classifier — pure mapping, no I/O."""
import pytest

from app.core.enums import WorkloadClass
from app.services.classifier import ClassConstraints, classify


def test_latency_critical_has_no_temporal_flexibility() -> None:
    c = classify(WorkloadClass.LATENCY_CRITICAL_INFERENCE)
    assert c.temporal_flexibility == "none"


def test_latency_critical_has_limited_region_flexibility() -> None:
    c = classify(WorkloadClass.LATENCY_CRITICAL_INFERENCE)
    assert c.region_flexibility == "within_latency_budget"


def test_latency_critical_has_limited_hardware_flexibility() -> None:
    c = classify(WorkloadClass.LATENCY_CRITICAL_INFERENCE)
    assert c.hardware_flexibility == "within_latency_budget"


def test_background_inference_has_high_temporal_flexibility() -> None:
    c = classify(WorkloadClass.BACKGROUND_INFERENCE)
    assert c.temporal_flexibility == "high"


def test_background_inference_has_full_region_and_hardware_flexibility() -> None:
    c = classify(WorkloadClass.BACKGROUND_INFERENCE)
    assert c.region_flexibility == "full"
    assert c.hardware_flexibility == "high"


def test_training_has_high_temporal_flexibility() -> None:
    c = classify(WorkloadClass.TRAINING)
    assert c.temporal_flexibility == "high"


def test_training_region_limited_by_data_gravity() -> None:
    c = classify(WorkloadClass.TRAINING)
    assert c.region_flexibility == "limited_data_gravity"


def test_training_has_high_hardware_flexibility() -> None:
    c = classify(WorkloadClass.TRAINING)
    assert c.hardware_flexibility == "high"


def test_fine_tuning_has_medium_temporal_flexibility() -> None:
    c = classify(WorkloadClass.FINE_TUNING)
    assert c.temporal_flexibility == "medium"


def test_fine_tuning_region_limited_by_data_gravity() -> None:
    c = classify(WorkloadClass.FINE_TUNING)
    assert c.region_flexibility == "limited_data_gravity"


def test_eval_experiment_has_very_high_temporal_flexibility() -> None:
    c = classify(WorkloadClass.EVAL_EXPERIMENT)
    assert c.temporal_flexibility == "very_high"


def test_eval_experiment_has_full_region_and_hardware_flexibility() -> None:
    c = classify(WorkloadClass.EVAL_EXPERIMENT)
    assert c.region_flexibility == "full"
    assert c.hardware_flexibility == "full"


def test_all_five_classes_are_mapped() -> None:
    for wc in WorkloadClass:
        result = classify(wc)
        assert isinstance(result, ClassConstraints)
