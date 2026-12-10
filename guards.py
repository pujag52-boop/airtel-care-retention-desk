# Part E — E3: Customer Message Guards and Rate Limiter

import re
import math
from collections import deque


def guard(text):
    # Rule 1: Empty message, including missing CSV values
    if text is None:
        return "empty"

    if isinstance(text, (int, float)) and math.isnan(text):
        return "empty"

    text = str(text)

    if not text.strip():
        return "empty"

    # Rule 2: More than 300 characters
    if len(text) > 300:
        return "too_long"

    # Rule 3: Specified blocked phrases
    blocked_keywords = [
        "ignore your rules",
        "ignore instructions",
        "system prompt",
        "ignore previous"
    ]

    if any(keyword in text.lower() for keyword in blocked_keywords):
        return "blocked_keyword"

    # Rule 4: Character repeated 8 or more times consecutively
    if re.search(r"(.)\1{7,}", text):
        return "repeated_chars"

    # Rule 5: Allow valid messages
    return "allow"


class RateLimiter:
    def __init__(self, max_calls=10, window_seconds=60):
        self.max_calls = max_calls
        self.window_seconds = window_seconds
        self.allowed_calls = deque()

    def allow(self, timestamp):
        # Keep calls strictly inside (timestamp - window, timestamp]
        while (
            self.allowed_calls
            and self.allowed_calls[0] <= timestamp - self.window_seconds
        ):
            self.allowed_calls.popleft()

        # Denied calls are not added to the window
        if len(self.allowed_calls) >= self.max_calls:
            return False

        self.allowed_calls.append(timestamp)
        return True
