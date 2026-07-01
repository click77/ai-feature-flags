"""
Phase 2, Step 2: Async quality evaluator.

After every AI-flag-gated response, the calling application enqueues a job
here rather than scoring inline -- this keeps quality evaluation off the
user-facing request path entirely. Uses Redis + RQ as the queue/worker.

Run with:  rq worker quality_eval --url redis://localhost:6379
Enqueue from app code with: queue.enqueue(evaluate_and_store, flag_id, variant, task, output, latency_ms)
"""
import os
import uuid
from redis import Redis
from rq import Queue

from flag_service.database import SessionLocal
from flag_service.models import QualityScore
from .judge import llm_judge_score, latency_penalty

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379")
redis_conn = Redis.from_url(REDIS_URL)
queue = Queue("quality_eval", connection=redis_conn)


def evaluate_and_store(
    flag_id: str,
    variant: str,
    task_description: str,
    output: str,
    latency_ms: float,
    error: bool = False,
):
    """The actual background job. Scores the output and writes it to Postgres."""
    if error:
        score = 1.0
    else:
        base_score = llm_judge_score(task_description, output)
        score = base_score * latency_penalty(latency_ms)

    db = SessionLocal()
    try:
        row = QualityScore(
            id=uuid.uuid4(),
            flag_id=flag_id,
            variant=variant,
            score=round(score, 2),
            latency_ms=latency_ms,
            error=error,
            raw_output=output[:2000],  # cap stored size
        )
        db.add(row)
        db.commit()
    finally:
        db.close()

    return score


def enqueue_evaluation(flag_id: str, variant: str, task_description: str, output: str,
                        latency_ms: float, error: bool = False):
    """Public helper the flag-gated application calls. Non-blocking."""
    return queue.enqueue(
        evaluate_and_store, flag_id, variant, task_description, output, latency_ms, error
    )
