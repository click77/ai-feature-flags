"""
Phase 1, Step 2: The evaluation SDK.

flag_client.evaluate(flag_name, user_context) -> variant config dict.

Handles:
  - consistent user assignment (stable hashing, same user always gets same variant)
  - percentage-based rollout
  - local caching of flag configs (TTL-based, refreshed from the flag service)
  - graceful degradation: if the flag service is unreachable, default to baseline
"""
import time
import threading
from typing import Any, Dict, Optional

import requests

from .hashing import stable_bucket


class FlagClient:
    def __init__(self, base_url: str, cache_ttl_seconds: int = 30, timeout_seconds: float = 1.5):
        self.base_url = base_url.rstrip("/")
        self.cache_ttl_seconds = cache_ttl_seconds
        self.timeout_seconds = timeout_seconds
        self._cache: Dict[str, Dict[str, Any]] = {}
        self._cache_timestamps: Dict[str, float] = {}
        self._lock = threading.Lock()

    def _fetch_flag(self, flag_name: str) -> Optional[Dict[str, Any]]:
        try:
            resp = requests.get(
                f"{self.base_url}/flags",
                timeout=self.timeout_seconds,
            )
            resp.raise_for_status()
            for flag in resp.json():
                if flag["name"] == flag_name:
                    return flag
            return None
        except requests.RequestException:
            return None  # service unreachable -> caller falls back to cache/baseline

    def _get_cached_flag(self, flag_name: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            cached = self._cache.get(flag_name)
            ts = self._cache_timestamps.get(flag_name, 0)
            is_fresh = (time.time() - ts) < self.cache_ttl_seconds

        if cached is not None and is_fresh:
            return cached

        fresh = self._fetch_flag(flag_name)
        if fresh is not None:
            with self._lock:
                self._cache[flag_name] = fresh
                self._cache_timestamps[flag_name] = time.time()
            return fresh

        # service unreachable / flag missing: fall back to stale cache if we have one
        return cached

    def evaluate(self, flag_name: str, user_context: Dict[str, Any]) -> Dict[str, Any]:
        """
        Returns: {"variant": "experimental"|"baseline", "config": {...}, "shadow_mode": bool}

        Graceful degradation: if the flag can't be resolved at all (service down
        AND no cache), default to an empty baseline so the calling app never crashes.
        """
        flag = self._get_cached_flag(flag_name)
        if flag is None:
            return {"variant": "baseline", "config": {}, "shadow_mode": False}

        user_id = str(user_context.get("user_id", "anonymous"))
        targeting_rules = flag.get("targeting_rules", {}) or {}

        # allow/block list short-circuit
        blocklist = targeting_rules.get("blocklist", [])
        allowlist = targeting_rules.get("allowlist", [])
        if user_id in blocklist:
            variant = "baseline"
        elif user_id in allowlist:
            variant = "experimental"
        else:
            bucket = stable_bucket(user_id, flag_name)
            variant = "experimental" if bucket < flag.get("rollout_percentage", 0) else "baseline"

        config = flag["experimental_config"] if variant == "experimental" else flag["baseline_config"]
        return {"variant": variant, "config": config, "shadow_mode": flag.get("shadow_mode", False)}
