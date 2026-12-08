SCHEMA = {
    "subscriber_id": {"type": "str", "required": True},
    "plan_id": {
        "type": "str", "required": True,
        "allowed": ["P01", "P02", "P03", "P04", "P05", "P06", "P07", "P08"]
    },
    "contract": {
        "type": "str", "required": True,
        "allowed": ["month-to-month", "one-year", "two-year"]
    },
    "tenure_months": {
        "type": "int", "required": True, "min": 1, "max": 72
    },
    "monthly_charges_inr": {
        "type": "float", "required": True, "min": 1, "max": 3000
    },
    "support_calls_30d": {
        "type": "int", "required": True, "min": 0, "max": 20
    },
    "autopay": {
        "type": "str", "required": True,
        "allowed": ["Yes", "No"]
    },
}


def safe_int(value):
    try:
        return int(value)
    except (ValueError, TypeError):
        return None


def safe_float(value):
    try:
        return float(value)
    except (ValueError, TypeError):
        return None


def validate_record(record, schema):
    violations = []

    for field, rules in schema.items():
        value = str(record.get(field, ""))
        missing_check = value.strip()

        if rules.get("required") and missing_check in ("", "NA", "null", "None"):
            violations.append((field, "required"))
            continue

        expected_type = rules.get("type")
        converted = value

        if expected_type == "int":
            converted = safe_int(value)
        elif expected_type == "float":
            converted = safe_float(value)

        if converted is None:
            violations.append((field, "type"))
            continue

        if "min" in rules and converted < rules["min"]:
            violations.append((field, "min"))

        if "max" in rules and converted > rules["max"]:
            violations.append((field, "max"))

        if "allowed" in rules and value not in rules["allowed"]:
            violations.append((field, "allowed"))

    return violations
