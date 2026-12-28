"""Upload checks for candidate CSV imports."""

from fastapi import UploadFile

from app.exceptions import UploadValidationError

ALLOWED_CONTENT_TYPES: frozenset[str] = frozenset(
    {
        "text/csv",
        "application/csv",
        "text/plain",
        "application/vnd.ms-excel",
        "application/octet-stream",
    }
)


async def read_validated_csv_upload(file: UploadFile, max_upload_bytes: int) -> bytes:
    """Validate CSV upload metadata and size, then return the raw file bytes."""
    _validate_filename(file.filename)
    _validate_content_type(file.content_type)

    content = await file.read(max_upload_bytes + 1)
    if len(content) > max_upload_bytes:
        raise UploadValidationError(
            f"Uploaded file exceeds the {max_upload_bytes} byte limit",
            status_code=413,
        )
    if len(content) == 0:
        raise UploadValidationError("Uploaded CSV is empty", status_code=400)
    return content


def _validate_filename(filename: str | None) -> None:
    """Require a .csv filename."""
    if filename is None or filename.strip() == "":
        raise UploadValidationError("Uploaded file must include a filename", status_code=400)
    if not filename.lower().endswith(".csv"):
        raise UploadValidationError("Uploaded file must be a .csv file", status_code=415)


def _validate_content_type(content_type: str | None) -> None:
    """Reject content types that are not accepted for CSV uploads."""
    if content_type is None or content_type.strip() == "":
        return
    media_type = content_type.split(";", maxsplit=1)[0].strip().lower()
    if media_type not in ALLOWED_CONTENT_TYPES:
        raise UploadValidationError(
            "Uploaded file content type must be a CSV type",
            status_code=415,
        )
