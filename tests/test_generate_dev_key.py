import os
import stat

from scripts import generate_dev_key


def test_generated_development_key_modes(tmp_path, monkeypatch) -> None:
    destination = tmp_path / "keys" / "agent-jwt.pem"
    monkeypatch.setattr(generate_dev_key, "DESTINATION", destination)

    previous_umask = os.umask(0o077)
    try:
        generate_dev_key.main()
    finally:
        os.umask(previous_umask)

    assert stat.S_IMODE(destination.parent.stat().st_mode) == 0o755
    assert stat.S_IMODE(destination.stat().st_mode) == 0o644
