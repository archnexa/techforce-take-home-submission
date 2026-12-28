"""Application-level exceptions."""


class CsvParseError(ValueError):
    """Raised when the uploaded CSV cannot be parsed as a candidate import file."""


class RecruiterAccessError(PermissionError):
    """Raised when the caller is not a known recruiter."""


class UploadValidationError(ValueError):
    """Raised when an uploaded file fails type, size, or emptiness checks."""

    def __init__(self, message: str, status_code: int) -> None:
        """Store the client-facing message and HTTP status code."""
        super().__init__(message)
        self.status_code = status_code
