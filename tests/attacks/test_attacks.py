from tests.attacks.run_attacks import attack_results


def test_all_malicious_agent_attacks_are_blocked() -> None:
    results = attack_results()
    assert results
    assert all(blocked for _, blocked in results), results
