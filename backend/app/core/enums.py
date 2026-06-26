from enum import StrEnum


class TenantPlan(StrEnum):
    FREE = "free"
    PRO = "pro"
    ENTERPRISE = "enterprise"


class OperationalMode(StrEnum):
    SHADOW = "shadow"
    ADVISORY = "advisory"
    GATED = "gated"
    AUTONOMOUS = "autonomous"


class UserRole(StrEnum):
    ADMIN = "admin"
    ENGINEER = "engineer"
    ESG_VIEWER = "esg_viewer"


class WorkloadClass(StrEnum):
    LATENCY_CRITICAL_INFERENCE = "latency_critical_inference"
    BACKGROUND_INFERENCE = "background_inference"
    TRAINING = "training"
    FINE_TUNING = "fine_tuning"
    EVAL_EXPERIMENT = "eval_experiment"


class WorkloadStatus(StrEnum):
    PENDING = "pending"
    ANALYZING = "analyzing"
    READY = "ready"
    RECOMMENDATION_READY = "recommendation_ready"
    DATA_REQUESTED = "data_requested"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class ProfileSource(StrEnum):
    TELEMETRY = "telemetry"
    MODEL_ESTIMATE = "model_estimate"
    SIMILARITY_ESTIMATE = "similarity_estimate"
    FALLBACK = "fallback"
    CALIBRATION = "calibration"
    HARDWARE_EQUIVALENCE = "hardware_equivalence"


class AccountType(StrEnum):
    ORGANIZATION = "organization"
    INDIVIDUAL = "individual"


class ExternalProvider(StrEnum):
    RUNPOD = "runpod"


class ExternalLinkStatus(StrEnum):
    CONNECTED = "connected"
    SYNCING = "syncing"
    ERROR = "error"
    REVOKED = "revoked"


class SubscriptionStatus(StrEnum):
    ACTIVE = "active"
    PAST_DUE = "past_due"
    CANCELED = "canceled"
    INCOMPLETE = "incomplete"


class Precision(StrEnum):
    FP32 = "fp32"
    FP16 = "fp16"
    BF16 = "bf16"
    INT8 = "int8"
    INT4 = "int4"


class Architecture(StrEnum):
    TRANSFORMER = "transformer"
    CNN = "cnn"
    MOE = "moe"
    UNKNOWN = "unknown"


class EfficiencySource(StrEnum):
    PUBLIC_BENCHMARK = "public_benchmark"
    VENDOR_DATASHEET = "vendor_datasheet"
    CALIBRATION = "calibration"
    FEDERATED = "federated"


class CalibrationStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class CarbonIntensityType(StrEnum):
    AVERAGE = "average"
    MARGINAL = "marginal"


class PolicyResult(StrEnum):
    PASS_ = "pass"
    SOFT_VIOLATION = "soft_violation"
    HARD_VIOLATION = "hard_violation"


class ModeChangeTrigger(StrEnum):
    USER_ACTION = "user_action"
    AUTO_DEMOTION_VARIANCE = "auto_demotion_variance"
    AUTO_DEMOTION_SLA = "auto_demotion_sla"


class ShardingStrategy(StrEnum):
    DATA_PARALLEL = "data_parallel"
    MODEL_PARALLEL = "model_parallel"
    PIPELINE_PARALLEL = "pipeline_parallel"
    HYBRID = "hybrid"


class WorkloadGroupStatus(StrEnum):
    COLLECTING = "collecting"
    READY = "ready"
    OPTIMIZING = "optimizing"
    RECOMMENDED = "recommended"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    DATA_REQUESTED = "data_requested"
