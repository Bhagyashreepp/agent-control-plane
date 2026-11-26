from api.database import SessionLocal
from api.models import Org, Role, User

ORG_ID = "00000000-0000-0000-0000-000000000001"
ROLES = ["org_admin", "platform_engineer", "agent_owner", "approver", "auditor", "viewer"]


def seed() -> None:
    with SessionLocal.begin() as session:
        if not session.get(Org, ORG_ID):
            session.add(Org(id=ORG_ID, org_id=ORG_ID, name="Demo Organization"))
        if not session.query(User).filter_by(org_id=ORG_ID, subject="demo-admin").first():
            session.add(User(org_id=ORG_ID, subject="demo-admin", email="admin@example.invalid"))
        existing = {role.name for role in session.query(Role).filter_by(org_id=ORG_ID)}
        session.add_all(Role(org_id=ORG_ID, name=name) for name in ROLES if name not in existing)


if __name__ == "__main__":
    seed()
    print("seed complete")
