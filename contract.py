# Part E — E1 Task 1: One Contract, Two Uses

import json

# Single source of truth for all extraction fields and validation rules
CONTRACT = {
    "reasoning": {"type": "string", "description": "one sentence"},
    "customer_name": {"type": ["string", "null"]},
    "product": {"type": ["string", "null"]},
    "issue_type": {
        "type": "string",
        "allowed": ["billing", "technical", "cancellation", "other"]
    },
    "urgency": {
        "type": "string",
        "allowed": ["urgent", "normal", "low"]
    },
    "refund_requested": {"type": "boolean"},
    "amount_inr": {"type": ["number", "null"]}
}


def clean_for_prompt(text):
    return " ".join(text.replace("!", "").split())


def build_prompt(text, feedback=""):
    contract_text = json.dumps(CONTRACT, indent=2)

    prompt = (
        "Write only valid JSON following this contract.\n"
        "CONTRACT:\n"
        f"{contract_text}\n"
    )

    if feedback:
        prompt += feedback.strip() + "\n"

    prompt += "MESSAGE: " + clean_for_prompt(text)
    return prompt


def parse(raw):
    try:
        result = json.loads(raw)
    except (json.JSONDecodeError, TypeError) as exc:
        raise ValueError("parse") from exc

    if not isinstance(result, dict):
        raise ValueError("parse: response must be a JSON object")

    return result


def check(result):
    problems = []

    for key, rule in CONTRACT.items():
        if key not in result:
            problems.append(f"missing key: {key}")
            continue

        value = result[key]
        allowed_types = rule["type"]

        if not isinstance(allowed_types, list):
            allowed_types = [allowed_types]

        valid_type = False

        for expected_type in allowed_types:
            if expected_type == "null" and value is None:
                valid_type = True
            elif expected_type == "string" and isinstance(value, str):
                valid_type = True
            elif expected_type == "boolean" and type(value) is bool:
                valid_type = True
            elif expected_type == "number" and (
                isinstance(value, (int, float)) and type(value) is not bool
            ):
                valid_type = True

        if not valid_type:
            problems.append(f"wrong type: {key}")
            continue

        if "allowed" in rule and value not in rule["allowed"]:
            problems.append(f"invalid value: {key}")

    return problems
