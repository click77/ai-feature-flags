#!/usr/bin/env bash
# Phase 0, Step 1: GitHub repo bootstrap.
#
# Creates the repo, sets the default branch, creates six milestones (one per
# build phase), creates a GitHub Project (v2) board with a "Phase" field for
# visual tracking, and files one issue per numbered step from the plan
# (20 issues total), each assigned to its phase's milestone and added to the
# project board.
#
# Requires: GitHub CLI (`gh`), authenticated (`gh auth login`).
#
# Usage:
#   ./scripts/setup_github.sh <github-username-or-org> <repo-name>
#
# Example:
#   ./scripts/setup_github.sh myusername ai-feature-flags

set -euo pipefail

OWNER="${1:?Usage: setup_github.sh <owner> <repo-name>}"
REPO="${2:?Usage: setup_github.sh <owner> <repo-name>}"
FULL_REPO="${OWNER}/${REPO}"

echo "==> Creating repo ${FULL_REPO} (skips if it already exists)..."
gh repo create "${FULL_REPO}" --public \
  --description "AI feature flag system with gradual rollout and quality monitoring" \
  || echo "    (repo already exists, continuing)"

echo "==> Setting default branch to main..."
gh repo edit "${FULL_REPO}" --default-branch main

echo "==> Creating milestones (one per phase)..."
declare -a PHASES=(
  "Phase 1: Evaluation Engine|Flag schema, SDK, targeting rules, management API"
  "Phase 2: Quality Monitoring|LLM-as-judge, async evaluator, rolling windows, auto-rollback"
  "Phase 3: Rollout Automation|Staged rollout, canary analysis, rollout dashboard, shadow mode"
  "Phase 4: Dashboard|Flag management UI, analytics view, SDK docs"
  "Phase 5: Integration & Demo|Demo app, integration tests, containerization"
  "Phase 6: Polish|Demo recording, portfolio narrative"
)

for phase in "${PHASES[@]}"; do
  IFS="|" read -r title description <<< "$phase"
  gh api "repos/${FULL_REPO}/milestones" \
    -f title="${title}" \
    -f description="${description}" \
    --silent || echo "    (milestone '${title}' already exists, skipping)"
done

echo "==> Creating the GitHub Project (v2) board..."
PROJECT_JSON=$(gh project create --owner "${OWNER}" \
  --title "AI Feature Flag System Build" --format json)
PROJECT_NUMBER=$(echo "$PROJECT_JSON" | python3 -c "import json,sys; print(json.load(sys.stdin)['number'])")
echo "    Project number: ${PROJECT_NUMBER}"

echo "==> Adding a 'Phase' single-select field with six options..."
PHASE_OPTIONS=$(printf '%s,' "${PHASES[@]}" | sed 's/|[^,]*//g' | sed 's/,$//')
gh project field-create "${PROJECT_NUMBER}" --owner "${OWNER}" \
  --name "Phase" --data-type SINGLE_SELECT \
  --single-select-options "${PHASE_OPTIONS}"

echo "==> Filing one issue per numbered step (20 issues total)..."
# Format: "Phase title|Issue title|Issue body"
declare -a ISSUES=(
  "Phase 1: Evaluation Engine|Design the AI feature flag schema|Define rollout percentage, quality threshold, rollback trigger, baseline config, and experimental config fields."
  "Phase 1: Evaluation Engine|Build the evaluation SDK|Implement flag_client.evaluate(flag_name, user_context) with consistent hashing, local caching, and graceful degradation to baseline."
  "Phase 1: Evaluation Engine|Implement targeting rules|Support segment, geography, request-metadata, and allow/blocklist targeting."
  "Phase 1: Evaluation Engine|Build the flag management API|CRUD endpoints plus /rollout, /pause, /rollback, all logged with actor and reason."
  "Phase 2: Quality Monitoring|Define quality metrics per flag|LLM-as-judge scoring, user feedback signals, latency thresholds, error rate."
  "Phase 2: Quality Monitoring|Build the async quality evaluator|Background worker + message queue so scoring never adds request latency."
  "Phase 2: Quality Monitoring|Implement rolling quality windows|Mean, stddev, P10, and trend over last-100/1h/24h windows, experimental vs baseline."
  "Phase 2: Quality Monitoring|Build the automatic rollback trigger|Sustained threshold breach -> set rollout to 0%, Slack alert, logged rollback event, cooldown."
  "Phase 3: Rollout Automation|Implement staged rollout schedules|Stage plan (1% -> 5% -> 25% -> 50% -> 100%) with auto-advance on healthy quality checks."
  "Phase 3: Rollout Automation|Add canary analysis|Statistical test comparing experimental vs baseline at each stage boundary."
  "Phase 3: Rollout Automation|Build the rollout dashboard|Current stage, quality comparison over time, upcoming transitions, pause/rollback history."
  "Phase 3: Rollout Automation|Support dark mode (shadow) testing|Run experimental variant on all traffic without showing results; evaluate offline."
  "Phase 4: Dashboard|Create the flag management UI|All flags with status, real-time quality, rollout progress, one-click rollback with confirmation."
  "Phase 4: Dashboard|Build the analytics view|Historical quality, business-metric impact, rollback summary, time-to-full-rollout."
  "Phase 4: Dashboard|Write the client SDK documentation|3-5 line integration examples: AI/non-AI fallback, prompt A/B testing, model swap testing."
  "Phase 5: Integration & Demo|Build a demo application|AI email subject line generator exercising the full flag lifecycle including a deliberate bad-variant rollback."
  "Phase 5: Integration & Demo|Write integration tests|Consistent assignment, auto-rollback triggers, staged rollout advancement, SDK outage handling."
  "Phase 5: Integration & Demo|Containerize everything|docker-compose: Postgres, Redis, flag service, quality evaluator, dashboard, demo app; end-to-end demo script."
  "Phase 6: Polish|Record the demo|Full lifecycle under 4 minutes: create, rollout, bad-variant rollback, good-variant to 100%."
  "Phase 6: Polish|Write the narrative|Frame the project around AI features failing on a gradient, not a binary."
)

for entry in "${ISSUES[@]}"; do
  IFS="|" read -r phase title body <<< "$entry"
  echo "    -> [$phase] $title"
  issue_url=$(gh issue create --repo "${FULL_REPO}" \
    --title "$title" \
    --body "$body" \
    --milestone "$phase")
  issue_number="${issue_url##*/}"

  gh project item-add "${PROJECT_NUMBER}" --owner "${OWNER}" \
    --url "$issue_url" --format json > /tmp/item.json
  item_id=$(python3 -c "import json; print(json.load(open('/tmp/item.json'))['id'])")

  field_id=$(gh project field-list "${PROJECT_NUMBER}" --owner "${OWNER}" --format json \
    | python3 -c "import json,sys; [print(f['id']) for f in json.load(sys.stdin)['fields'] if f['name']=='Phase']")
  option_id=$(gh project field-list "${PROJECT_NUMBER}" --owner "${OWNER}" --format json \
    | python3 -c "import json,sys; [print(o['id']) for f in json.load(sys.stdin)['fields'] if f['name']=='Phase' for o in f.get('options',[]) if o['name']=='$phase']")

  gh project item-edit --id "$item_id" --field-id "$field_id" \
    --project-id "${PROJECT_NUMBER}" --single-select-option-id "$option_id" \
    --silent || true
done

echo "==> Done. Repo, milestones, project board, and 20 issues are set up."
echo "    View the board: gh project view ${PROJECT_NUMBER} --owner ${OWNER} --web"
