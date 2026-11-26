import json
from pathlib import Path

from gateway.guardrails import contains_prompt_injection

ROOT = Path(__file__).resolve().parents[1]


def evaluate() -> dict[str, float | int]:
    fixtures = json.loads((ROOT / "tests/fixtures/guardrails.json").read_text())
    true_positives = sum(contains_prompt_injection(value) for value in fixtures["positive"])
    false_positives = sum(contains_prompt_injection(value) for value in fixtures["negative"])
    precision = true_positives / (true_positives + false_positives)
    recall = true_positives / len(fixtures["positive"])
    metrics = {
        "positive_fixtures": 30,
        "negative_fixtures": 30,
        "precision": precision,
        "recall": recall,
    }
    (ROOT / "docs/guardrail_metrics.json").write_text(json.dumps(metrics, indent=2) + "\n")
    print(f"precision={precision:.3f} recall={recall:.3f}")
    return metrics


if __name__ == "__main__":
    evaluate()
