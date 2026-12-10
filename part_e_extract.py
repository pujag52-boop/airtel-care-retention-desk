# Part E — E1 Task 2 and Task 3: Validated Extraction with Prompt Tracking

import sys
from pathlib import Path

PROJECT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT))

from contract import build_prompt, parse, check
from mock_llm import mock_extract


def extract(ticket_id, text, max_attempts=2):
    feedback = ""
    last_failure = "validation"
    prompt_chars = 0

    for attempt in range(1, max_attempts + 1):
        prompt = build_prompt(text, feedback)
        prompt_chars += len(prompt)

        raw = mock_extract(prompt, ticket_id, attempt)

        try:
            result = parse(raw)
        except ValueError:
            last_failure = "parse"
            feedback = (
                "Your previous response was invalid: "
                "the response was not a valid JSON object. "
                "Return only valid JSON following the contract."
            )
            continue

        problems = check(result)

        if not problems:
            return {
                "ticket_id": ticket_id,
                "status": "accepted",
                "attempts": attempt,
                "failure_reason": "",
                "issue_type": result["issue_type"],
                "urgency": result["urgency"],
                "prompt_chars": prompt_chars
            }

        last_failure = "validation"
        feedback = (
            "Your previous response was invalid: "
            + "; ".join(problems)
            + ". Correct these problems and return only valid JSON."
        )

    return {
        "ticket_id": ticket_id,
        "status": "rejected",
        "attempts": max_attempts,
        "failure_reason": last_failure,
        "issue_type": "",
        "urgency": "",
        "prompt_chars": prompt_chars
    }


print("EXTRACTION MODULE UPDATED WITH PROMPT TRACKING")
