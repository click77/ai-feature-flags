#!/usr/bin/env bash
# Phase 5, Step 3 + Phase 6, Step 1
# Runs the full rollout demo scenario end to end:
#   1. bring the stack up
#   2. create the demo flag at 0%
#   3. run the "bad" prompt scenario -> watch it get auto-rolled-back
#   4. run the "good" prompt scenario -> gradual rollout to 100%
set -euo pipefail

API_URL="${FLAG_SERVICE_URL:-http://localhost:8000}"

echo "==> Starting stack (postgres, redis, flag_service, quality_worker, dashboard)..."
docker compose up -d postgres redis flag_service quality_worker dashboard

echo "==> Waiting for flag_service to be healthy..."
until curl -sf "${API_URL}/flags" > /dev/null; do sleep 1; done

echo "==> Creating demo flag at 0%..."
curl -s -X POST "${API_URL}/flags" -H "Content-Type: application/json" -d '{
  "name": "ai-email-subject-line",
  "baseline_config": {"prompt_version": "v1"},
  "experimental_config": {"prompt_version": "v2"},
  "quality_threshold": 3.0
}' | tee /tmp/flag.json

FLAG_ID=$(python3 -c "import json;print(json.load(open('/tmp/flag.json'))['id'])")

echo "==> Rolling out to 50% and running the BAD variant to trigger auto-rollback..."
curl -s -X POST "${API_URL}/flags/${FLAG_ID}/rollout" -d '{"percentage": 50}' -H "Content-Type: application/json"
docker compose run --rm demo_app python demo_app/main.py --scenario bad

echo "==> Check the dashboard at http://localhost:8501 for the rollback event."
echo "==> Now creating a second flag and running the GOOD variant to 100%..."
curl -s -X POST "${API_URL}/flags" -H "Content-Type: application/json" -d '{
  "name": "ai-email-subject-line-v2",
  "baseline_config": {"prompt_version": "v1"},
  "experimental_config": {"prompt_version": "v2-good"},
  "quality_threshold": 3.0
}' > /tmp/flag2.json
FLAG2_ID=$(python3 -c "import json;print(json.load(open('/tmp/flag2.json'))['id'])")
curl -s -X POST "${API_URL}/flags/${FLAG2_ID}/rollout" -d '{"percentage": 100}' -H "Content-Type: application/json"
docker compose run --rm demo_app python demo_app/main.py --scenario good

echo "==> Demo complete. Visit http://localhost:8501 for the full dashboard view."
