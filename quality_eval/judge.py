"""
Phase 2, Step 1: Quality metrics.

Built-in scoring options:
  - LLM-as-judge (1-5 rating)
  - user feedback signals (thumbs up/down -> mapped to 1/5)
  - latency threshold check
  - error-rate flag

This is the piece that was prototyped in notebooks/01_llm_as_judge_prototyping.ipynb
before being hardened here.
"""
import os
import re
from anthropic import Anthropic

client = Anthropic(api_key=os.environ.get("ANTHROPIC_API_KEY"))

JUDGE_PROMPT = """You are grading the quality of an AI system's output on a 1-5 scale.

Task the AI was asked to do:
{task_description}

AI output to grade:
{output}

Score criteria:
5 = excellent, exactly what was asked, no issues
4 = good, minor stylistic issues only
3 = acceptable but noticeably flawed
2 = poor, misses the task's intent or has factual/formatting errors
1 = unusable, broken, empty, or nonsensical

Respond with ONLY a single integer 1-5, nothing else."""


def llm_judge_score(task_description: str, output: str) -> float:
    """Send an output to a judge model, return a 1-5 float score.
    Falls back to a neutral score of 3.0 if the judge call fails or returns
    something unparseable, so a judge outage never masquerades as a quality drop."""
    try:
        resp = client.messages.create(
            model="claude-sonnet-4-6",
            max_tokens=10,
            messages=[{
                "role": "user",
                "content": JUDGE_PROMPT.format(task_description=task_description, output=output),
            }],
        )
        text = "".join(block.text for block in resp.content if block.type == "text")
        match = re.search(r"[1-5]", text)
        return float(match.group()) if match else 3.0
    except Exception:
        return 3.0


def feedback_score(thumbs_up: bool) -> float:
    """Map an explicit user feedback signal to the same 1-5 scale as the judge."""
    return 5.0 if thumbs_up else 1.0


def latency_penalty(latency_ms: float, threshold_ms: float = 3000) -> float:
    """A feature that's too slow degrades UX even with a good output.
    Returns a multiplicative penalty in [0, 1] applied on top of the quality score."""
    if latency_ms <= threshold_ms:
        return 1.0
    overage_ratio = latency_ms / threshold_ms
    return max(0.5, 1.0 - (overage_ratio - 1.0) * 0.25)
