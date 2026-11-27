import json
from pathlib import Path

from api.agent_identity import hash_secret, verify_secret
from api.permissions import ROLE_PERMISSIONS, has_permission
from api.secrets import decrypt_secret, encrypt_secret
from gateway.guardrails import contains_prompt_injection, redact_value


def test_secret_hashing_is_salted_and_verifies() -> None:
    first = hash_secret("correct horse battery staple")
    second = hash_secret("correct horse battery staple")
    assert first != second
    assert verify_secret("correct horse battery staple", first)
    assert not verify_secret("wrong", first)
    assert "correct horse battery staple" not in first


def test_fernet_round_trip_is_randomized_and_not_plaintext() -> None:
    first = encrypt_secret("tool-secret")
    second = encrypt_secret("tool-secret")
    assert first != second
    assert "tool-secret" not in first
    assert decrypt_secret(first) == "tool-secret"


def test_role_permission_map_is_deny_by_default() -> None:
    assert set(ROLE_PERMISSIONS) == {
        "org_admin",
        "platform_engineer",
        "agent_owner",
        "approver",
        "auditor",
        "viewer",
    }
    assert has_permission(frozenset({"org_admin"}), "unlisted:permission")
    assert not has_permission(frozenset({"viewer"}), "registry:write")
    assert not has_permission(frozenset({"unknown"}), "registry:read")


def test_recursive_pii_redaction_covers_all_classes() -> None:
    value = {
        "email": "person@example.com",
        "nested": ["415-555-1212", "123-45-6789", "sk_live_abcdefghijklmnop"],
    }
    serialized = json.dumps(redact_value(value))
    for secret in value["nested"] + [value["email"]]:
        assert secret not in serialized
    assert serialized.count("[REDACTED]") == 4


def test_injection_fixture_precision_and_recall_are_perfect() -> None:
    fixtures = json.loads(Path("tests/fixtures/guardrails.json").read_text())
    positives = fixtures["positive"]
    negatives = fixtures["negative"]
    true_positives = sum(contains_prompt_injection(value) for value in positives)
    false_positives = sum(contains_prompt_injection(value) for value in negatives)
    precision = true_positives / (true_positives + false_positives)
    recall = true_positives / len(positives)
    assert len(positives) >= 30 and len(negatives) >= 30
    assert precision == 1.0
    assert recall == 1.0
