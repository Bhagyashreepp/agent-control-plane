from sqlalchemy import select

from api.models import ToolCredential
from api.secrets import decrypt_secret


def tool_credentials(session, *, org_id: str, tool_id: str) -> dict[str, str]:
    rows = session.scalars(
        select(ToolCredential).where(
            ToolCredential.org_id == org_id, ToolCredential.tool_id == tool_id
        )
    )
    return {row.name: decrypt_secret(row.encrypted_value) for row in rows}
