"""
Integration tests: run against a live flag_service instance backed by a real
Postgres/Redis (i.e. `docker compose up -d` first). These exercise the
FastAPI app end-to-end via HTTP, not in-process mocks.
"""
import os
import time
import requests
import pytest

API_URL = os.getenv("FLAG_SERVICE_URL", "http://localhost:8000")


def _create_flag(name):
    resp = requests.post(f"{API_URL}/flags", json={
        "name": name,
        "baseline_config": {"prompt_version": "v1"},
        "experimental_config": {"prompt_version": "v2"},
        "quality_threshold": 3.0,
    })
    resp.raise_for_status()
    return resp.json()


@pytest.mark.integration
def test_create_and_fetch_flag():
    flag = _create_flag(f"test-flag-{int(time.time())}")
    resp = requests.get(f"{API_URL}/flags/{flag['id']}")
    assert resp.status_code == 200
    assert resp.json()["status"] == "off"


@pytest.mark.integration
def test_rollout_then_rollback():
    flag = _create_flag(f"test-rollback-{int(time.time())}")

    resp = requests.post(f"{API_URL}/flags/{flag['id']}/rollout", json={"percentage": 50})
    assert resp.json()["rollout_percentage"] == 50
    assert resp.json()["status"] == "rolling_out"

    resp = requests.post(f"{API_URL}/flags/{flag['id']}/rollback",
                          json={"actor": "test", "reason": "integration test"})
    assert resp.json()["rollout_percentage"] == 0
    assert resp.json()["status"] == "rolled_back"


@pytest.mark.integration
def test_consistent_assignment_via_evaluate_endpoint():
    flag = _create_flag(f"test-consistency-{int(time.time())}")
    requests.post(f"{API_URL}/flags/{flag['id']}/rollout", json={"percentage": 100})

    results = set()
    for _ in range(5):
        resp = requests.get(f"{API_URL}/flags/{flag['id']}/evaluate", params={"user_id": "same-user"})
        results.add(resp.json()["variant"])
    assert len(results) == 1  # same user always gets the same variant


@pytest.mark.integration
def test_sdk_falls_back_to_baseline_when_service_unreachable():
    from flagsdk import FlagClient
    client = FlagClient(base_url="http://localhost:9999", timeout_seconds=0.2)  # nothing listening here
    decision = client.evaluate("nonexistent-flag", {"user_id": "u1"})
    assert decision["variant"] == "baseline"
