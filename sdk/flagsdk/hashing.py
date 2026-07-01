"""Same consistent-hashing algorithm as flag_service/targeting.py, duplicated
here (rather than imported) so the SDK has zero dependency on the server's
codebase -- it's meant to be a standalone pip-installable package."""
import hashlib


def stable_bucket(user_id: str, flag_name: str) -> float:
    key = f"{flag_name}:{user_id}".encode("utf-8")
    digest = hashlib.sha256(key).hexdigest()
    bucket_int = int(digest[:8], 16)
    return (bucket_int / 0xFFFFFFFF) * 100.0
