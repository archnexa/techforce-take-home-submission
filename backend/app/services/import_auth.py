"""Import-admin credential verification."""

import hashlib
import hmac


def import_admin_credential_matches(provided: str, expected: str) -> bool:
    """Return True when the provided credential matches the configured secret.

    Both values are hashed before ``hmac.compare_digest`` so the comparison
    stays constant-time even when the inputs have different lengths.
    """
    provided_digest = hashlib.sha256(provided.encode("utf-8")).digest()
    expected_digest = hashlib.sha256(expected.encode("utf-8")).digest()
    return hmac.compare_digest(provided_digest, expected_digest)
