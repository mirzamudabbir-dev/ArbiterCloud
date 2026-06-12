class CarbonPlatformError(Exception):
    """Base exception for all platform errors."""


class NotFoundError(CarbonPlatformError):
    """Resource not found."""


class AuthenticationError(CarbonPlatformError):
    """Authentication failed."""


class AccountDeactivatedError(CarbonPlatformError):
    """Account has been deactivated by an administrator."""


class AuthorizationError(CarbonPlatformError):
    """Caller is not permitted to perform this action."""


class LowConfidenceError(CarbonPlatformError):
    """Confidence is below the tenant threshold; a DataRequest is issued instead."""


class TenantIsolationError(CarbonPlatformError):
    """Cross-tenant access attempt detected."""


class ModeViolationError(CarbonPlatformError):
    """Action is not permitted in the tenant's current operational mode."""


class PolicyViolationError(CarbonPlatformError):
    """All optimizer candidates were eliminated by a policy hard limit."""


class ExternalCredentialInvalidError(CarbonPlatformError):
    """A provided external-provider credential failed validation."""


class BillingWebhookError(CarbonPlatformError):
    """A billing webhook payload failed signature verification or parsing."""
