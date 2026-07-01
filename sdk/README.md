# flagsdk

Client SDK for the AI Feature Flag System (Phase 4, Step 3).

## Install

```bash
pip install -e ./sdk
```

## Minimal integration (3-5 lines)

```python
from flagsdk import FlagClient

flag_client = FlagClient(base_url="http://localhost:8000")

decision = flag_client.evaluate("my-ai-feature", {"user_id": "user-123", "segment": "beta"})
output = call_experimental_prompt() if decision["variant"] == "experimental" else call_baseline_prompt()
```

Quality monitoring happens automatically once you enqueue the result:

```python
from quality_eval.worker import enqueue_evaluation

enqueue_evaluation(
    flag_id=decision["flag_id"],
    variant=decision["variant"],
    task_description="Generate a product description",
    output=output,
    latency_ms=latency_ms,
)
```

## Common patterns

**AI vs. non-AI fallback**
```python
decision = flag_client.evaluate("ai-summary", {"user_id": uid})
summary = ai_generate_summary(text) if decision["variant"] == "experimental" else rule_based_summary(text)
```

**Prompt version A/B testing** — set `experimental_config={"prompt_version": "v3"}` and read
`decision["config"]["prompt_version"]` to select the prompt template at call time.

**Model swap testing** — set `experimental_config={"model": "claude-sonnet-4-6"}` vs.
`baseline_config={"model": "claude-haiku-4-5"}` and branch on `decision["config"]["model"]`.
