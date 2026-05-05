"""Maps WorkloadClass to optimizer constraint dimensions (§5.2)."""
from dataclasses import dataclass

from app.core.enums import WorkloadClass


@dataclass(frozen=True)
class ClassConstraints:
    temporal_flexibility: str
    region_flexibility: str
    hardware_flexibility: str


_CLASSIFIER_MAP: dict[WorkloadClass, ClassConstraints] = {
    WorkloadClass.LATENCY_CRITICAL_INFERENCE: ClassConstraints(
        temporal_flexibility="none",
        region_flexibility="within_latency_budget",
        hardware_flexibility="within_latency_budget",
    ),
    WorkloadClass.BACKGROUND_INFERENCE: ClassConstraints(
        temporal_flexibility="high",
        region_flexibility="full",
        hardware_flexibility="high",
    ),
    WorkloadClass.TRAINING: ClassConstraints(
        temporal_flexibility="high",
        region_flexibility="limited_data_gravity",
        hardware_flexibility="high",
    ),
    WorkloadClass.FINE_TUNING: ClassConstraints(
        temporal_flexibility="medium",
        region_flexibility="limited_data_gravity",
        hardware_flexibility="high",
    ),
    WorkloadClass.EVAL_EXPERIMENT: ClassConstraints(
        temporal_flexibility="very_high",
        region_flexibility="full",
        hardware_flexibility="full",
    ),
}


def classify(workload_class: WorkloadClass) -> ClassConstraints:
    return _CLASSIFIER_MAP[workload_class]
