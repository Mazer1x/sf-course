"""Custom exception hierarchy for the application.

Follows error-handling-patterns skill:
- ApplicationError base with code + details
- Specific exceptions for each failure mode
- Proper HTTP status code mapping
"""

from datetime import datetime, timezone


class ApplicationError(Exception):
    """Base exception for all application errors."""

    def __init__(
        self,
        message: str,
        code: str = "INTERNAL_ERROR",
        status_code: int = 500,
        details: dict | None = None,
    ):
        super().__init__(message)
        self.code = code
        self.status_code = status_code
        self.details = details or {}
        self.timestamp = datetime.now(timezone.utc)


class ValidationError(ApplicationError):
    """Raised when input validation fails."""

    def __init__(self, message: str, details: dict | None = None):
        super().__init__(
            message=message,
            code="VALIDATION_ERROR",
            status_code=400,
            details=details,
        )


class NotFoundError(ApplicationError):
    """Raised when a resource is not found."""

    def __init__(self, resource: str, resource_id: str):
        super().__init__(
            message=f"{resource} not found",
            code="NOT_FOUND",
            status_code=404,
            details={"resource": resource, "id": resource_id},
        )


class InvalidTransitionError(ApplicationError):
    """Raised when an invalid state transition is attempted."""

    def __init__(
        self,
        current_state: str,
        attempted_target: str,
        reason: str = "Invalid state transition",
    ):
        super().__init__(
            message=reason,
            code="INVALID_TRANSITION",
            status_code=409,
            details={
                "current_state": current_state,
                "attempted_target": attempted_target,
            },
        )
