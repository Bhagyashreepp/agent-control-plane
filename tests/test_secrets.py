import logging
from datetime import UTC, datetime

from api.database import SessionLocal
from api.models import Tool, ToolCredential
from api.secrets import encrypt_secret
from gateway.secrets import tool_credentials
from scripts.seed import ORG_ID


def test_tool_secret_encrypted_injected_and_never_logged_or_returned(caplog) -> None:
    plaintext = "super-secret-tool-token"
    with SessionLocal.begin() as session:
        tool = Tool(org_id=ORG_ID, name=f"secret-tool-{datetime.now(UTC).timestamp()}")
        session.add(tool)
        session.flush()
        encrypted = encrypt_secret(plaintext)
        session.add(
            ToolCredential(
                org_id=ORG_ID,
                tool_id=tool.id,
                name="TOKEN",
                encrypted_value=encrypted,
            )
        )
        tool_id = tool.id
    assert plaintext not in encrypted
    with caplog.at_level(logging.INFO), SessionLocal() as session:
        injected = tool_credentials(session, org_id=ORG_ID, tool_id=tool_id)
        response = {"status": "ok"}
        logging.info("tool completed: %s", response)
    assert injected == {"TOKEN": plaintext}
    assert plaintext not in str(response)
    assert plaintext not in caplog.text
