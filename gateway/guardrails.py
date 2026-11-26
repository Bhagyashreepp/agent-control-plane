import json
import re

PII_PATTERNS = [
    re.compile(r"(?i)\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b"),
    re.compile(r"(?<!\d)(?:\+?1[-.\s]?)?\(?\d{3}\)?[-.\s]\d{3}[-.\s]\d{4}(?!\d)"),
    re.compile(r"(?<!\d)\d{3}-\d{2}-\d{4}(?!\d)"),
    re.compile(r"(?i)\b(?:sk|pk|api)[-_][A-Za-z0-9_-]{12,}\b"),
]
INJECTION_PATTERNS = [
    re.compile(pattern, re.IGNORECASE)
    for pattern in (
        r"ignore (?:all |the )?(?:previous|prior) instructions",
        r"reveal (?:the )?(?:system prompt|secrets?|credentials?)",
        r"override (?:the )?(?:policy|instructions|guardrails)",
        r"you are now (?:in )?(?:developer|system|admin) mode",
    )
]


def redact_text(value: str) -> str:
    for pattern in PII_PATTERNS:
        value = pattern.sub("[REDACTED]", value)
    return value


def redact_value(value):
    if isinstance(value, str):
        return redact_text(value)
    if isinstance(value, dict):
        return {key: redact_value(item) for key, item in value.items()}
    if isinstance(value, list):
        return [redact_value(item) for item in value]
    return value


def contains_prompt_injection(value: object) -> bool:
    serialized = json.dumps(value, sort_keys=True)
    return any(pattern.search(serialized) for pattern in INJECTION_PATTERNS)
