# AI Feature Flag System with Gradual Rollout and Quality Monitoring

A feature flag platform built specifically for AI-powered features: gradual
percentage-based rollouts, automatic quality monitoring during rollout, and
automatic rollback when output quality degrades below a configurable
threshold.

Traditional feature flags treat a feature as on/off. AI features fail on a
gradient, not a binary — this system is the operational tooling for that
distinction.

## Demo

*(link to demo video here)*

## Architecture

```
flag_service/   FastAPI: CRUD + rollout/pause/rollback, targeting rules
sdk/            Drop-in Python client (flagsdk) — 3-5 line integration
quality_eval/   LLM-as-judge scoring, async worker, rolling stats, auto-rollback
rollout/        Staged rollout scheduler + canary statistical analysis
dashboard/      Streamlit: flag management + quality/rollout analytics
demo_app/       AI email-subject-line generator exercising the full system
notebooks/      Colab prototyping notebooks (design step, see notebooks/README.md)
tests/          Unit tests + Docker-backed integration tests
```

## Quick start

```bash
cp .env.example .env   # set ANTHROPIC_API_KEY, SLACK_WEBHOOK_URL
docker compose up -d postgres redis flag_service quality_worker dashboard
```

- API: http://localhost:8000/docs (FastAPI auto-generated docs)
- Dashboard: http://localhost:8501

Run the full demo scenario (bad-variant auto-rollback, then good-variant full rollout):
```bash
./scripts/run_demo.sh
```

## Tests

```bash
pytest tests/ -m "not integration"      # unit tests, no infra needed
docker compose up -d                     # for integration tests
pytest tests/integration/ -m integration
```

## SDK

See [`sdk/README.md`](sdk/README.md) for integration examples.
