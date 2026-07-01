"""Unit tests: consistent user assignment, targeting rules (Phase 1)."""
from flag_service.targeting import stable_bucket, matches_targeting_rules, evaluate_variant


def test_stable_bucket_is_deterministic():
    b1 = stable_bucket("user-123", "my-flag")
    b2 = stable_bucket("user-123", "my-flag")
    assert b1 == b2


def test_stable_bucket_in_range():
    for uid in ["a", "b", "user-999", "anon"]:
        b = stable_bucket(uid, "flag")
        assert 0 <= b < 100


def test_consistent_assignment_across_evaluations():
    # Same user should get the same variant repeatedly at a fixed percentage
    results = {evaluate_variant({"user_id": "u1"}, "f", 50, {}) for _ in range(10)}
    assert len(results) == 1


def test_blocklist_forces_baseline():
    rules = {"blocklist": ["blocked-user"]}
    assert matches_targeting_rules({"user_id": "blocked-user"}, rules) is False


def test_allowlist_bypasses_percentage():
    variant = evaluate_variant({"user_id": "vip-user"}, "flag", 0, {"allowlist": ["vip-user"]})
    assert variant == "experimental"


def test_segment_targeting():
    rules = {"segments": ["internal"]}
    assert matches_targeting_rules({"user_id": "u", "segment": "internal"}, rules) is True
    assert matches_targeting_rules({"user_id": "u", "segment": "external"}, rules) is False
