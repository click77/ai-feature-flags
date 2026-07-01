"""
Phase 5, Step 1: Demo application.

An AI-powered email subject line generator that integrates the flag SDK in
just a few lines. Demonstrates the full lifecycle:
  1. flag starts at 0% (everyone gets the baseline templated subject line)
  2. gradual rollout of an LLM-generated subject line, quality-monitored
  3. a deliberately bad prompt variant gets detected and auto-rolled back
  4. a good variant reaches 100%

Run: python demo_app/main.py --scenario good
     python demo_app/main.py --scenario bad
"""
import argparse
import os
import time
import random

from flagsdk import FlagClient
from anthropic import Anthropic
from quality_eval.worker import enqueue_evaluation

FLAG_SERVICE_URL = os.getenv("FLAG_SERVICE_URL", "http://localhost:8000")
flag_client = FlagClient(base_url=FLAG_SERVICE_URL)
anthropic_client = Anthropic(api_key=os.environ.get("ANTHROPIC_API_KEY"))

FLAG_NAME = "ai-email-subject-line"

SAMPLE_EMAILS = [
    "Reminder: your invoice #4821 is due Friday.",
    "We shipped the new dashboard you asked about last week.",
    "Quick question about the Q3 budget numbers.",
]


def baseline_subject(email_body: str) -> str:
    """Non-AI fallback: a simple templated subject line."""
    return f"Update: {email_body[:40]}..."


def ai_subject(email_body: str, prompt_version: str) -> str:
    """The AI-generated subject line. `prompt_version="bad"` deliberately
    produces poor output, to exercise the auto-rollback path in the demo."""
    if prompt_version == "bad":
        instruction = "Write the worst, most confusing possible email subject line. Be unhelpful."
    else:
        instruction = "Write a concise, clear, professional email subject line (under 8 words)."

    resp = anthropic_client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=30,
        messages=[{"role": "user", "content": f"{instruction}\n\nEmail body:\n{email_body}"}],
    )
    return "".join(b.text for b in resp.content if b.type == "text").strip()


def handle_request(user_id: str, email_body: str, prompt_version: str):
    # --- This is the entire SDK integration surface: 3 lines ---
    decision = flag_client.evaluate(FLAG_NAME, {"user_id": user_id, "segment": "beta"})
    start = time.time()
    if decision["variant"] == "experimental":
        subject = ai_subject(email_body, prompt_version)
    else:
        subject = baseline_subject(email_body)
    latency_ms = (time.time() - start) * 1000
    # --- end SDK integration surface ---

    enqueue_evaluation(
        flag_id=decision.get("flag_id", ""),  # in a real setup, look up the flag's id
        variant=decision["variant"],
        task_description="Generate a concise, professional email subject line.",
        output=subject,
        latency_ms=latency_ms,
    )
    return subject, decision["variant"]


def run_scenario(scenario: str):
    prompt_version = "bad" if scenario == "bad" else "good"
    print(f"Running demo scenario: {scenario} (prompt_version={prompt_version})")
    for i in range(20):
        user_id = f"user-{i}"
        email = random.choice(SAMPLE_EMAILS)
        subject, variant = handle_request(user_id, email, prompt_version)
        print(f"[{variant:12s}] {user_id}: {subject}")
        time.sleep(0.2)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--scenario", choices=["good", "bad"], default="good")
    args = parser.parse_args()
    run_scenario(args.scenario)
