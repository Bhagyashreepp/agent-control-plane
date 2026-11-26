import json
import os
import sys
from base64 import b64encode

from itsdangerous import TimestampSigner
from sqlalchemy import select

from api.database import SessionLocal
from api.models import Role, User, UserRole
from scripts.seed import ORG_ID


def session_cookie(user_id: str, subject: str, secret: str) -> str:
    identity = {"user_id": user_id, "org_id": ORG_ID, "subject": subject}
    payload = b64encode(json.dumps({"identity": identity}).encode())
    return TimestampSigner(secret).sign(payload).decode()


def main() -> None:
    if os.getenv("ENV") != "local":
        raise SystemExit("refusing to create a session unless ENV=local")
    secret = os.getenv("SESSION_SECRET")
    if not secret:
        raise SystemExit("SESSION_SECRET is required")
    with SessionLocal() as session:
        user = session.scalar(
            select(User)
            .join(UserRole, UserRole.user_id == User.id)
            .join(Role, Role.id == UserRole.role_id)
            .where(User.org_id == ORG_ID, Role.name == "org_admin")
        )
        if user is None:
            raise SystemExit("seeded org-admin user not found; run scripts.seed")
        print(session_cookie(user.id, user.subject, secret))


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(130)
