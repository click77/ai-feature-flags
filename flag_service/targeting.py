"""
Phase 1, Step 3: Targeting rules.

Supports, beyond a random percentage split:
  - segment targeting   (internal -> beta -> everyone)
  - geography targeting
  - request-metadata filters (e.g. only certain input types)
  - allowlist / blocklist for specific user IDs

Also holds the consistent-hashing function shared by the server and the SDK,
so both sides bucket users identically.
"""
import hashlib
from typing import Any, Dict


def stable_bucket(user_id: str, flag_name: str) -> float:
    """
    Deterministically map (user_id, flag_name) -> a float in [0, 100).
    Same user + same flag always produces the same bucket, so a user's
    variant assignment is stable across evaluations and across the
    server/SDK boundary.
    """
    key = f"{flag_name}:{user_id}".encode("utf-8")
    digest = hashlib.sha256(key).hexdigest()
    # Use the first 8 hex chars (32 bits) for a uniform int, then scale to [0, 100)
    bucket_int = int(digest[:8], 16)
    return (bucket_int / 0xFFFFFFFF) * 100.0


def matches_targeting_rules(user_context: Dict[str, Any], rules: Dict[str, Any]) -> bool:
    """
    Evaluate allow/block lists and segment/geo/metadata filters.
    Returns True if the user is eligible to be considered for rollout at all
    (percentage bucketing is applied on top of this, separately).
    """
    if not rules:
        return True

    user_id = str(user_context.get("user_id", ""))

    blocklist = rules.get("blocklist", [])
    if user_id in blocklist:
        return False

    allowlist = rules.get("allowlist", [])
    if allowlist and user_id in allowlist:
        return True  # explicit allowlist bypasses segment/geo checks

    allowed_segments = rules.get("segments")
    if allowed_segments and user_context.get("segment") not in allowed_segments:
        return False

    allowed_geos = rules.get("geographies")
    if allowed_geos and user_context.get("geo") not in allowed_geos:
        return False

    metadata_filters = rules.get("metadata_filters", {})
    for key, allowed_values in metadata_filters.items():
        if user_context.get(key) not in allowed_values:
            return False

    return True


def evaluate_variant(
    user_context: Dict[str, Any],
    flag_name: str,
    rollout_percentage: float,
    targeting_rules: Dict[str, Any],
) -> str:
    """
    Full decision: returns "experimental" or "baseline".
    1. If targeting rules exclude the user -> baseline.
    2. Otherwise, stable-hash the user into a bucket and compare to rollout_percentage.
    """
    user_id = str(user_context.get("user_id", "anonymous"))

    blocklist = (targeting_rules or {}).get("blocklist", [])
    if user_id in blocklist:
        return "baseline"

    allowlist = (targeting_rules or {}).get("allowlist", [])
    if user_id in allowlist:
        return "experimental"  # explicit allowlist bypasses percentage bucketing

    if not matches_targeting_rules(user_context, targeting_rules):
        return "baseline"

    bucket = stable_bucket(user_id, flag_name)
    return "experimental" if bucket < rollout_percentage else "baseline"
