from api.database import SessionLocal
from api.models import Org, Role, User, UserRole

ORG_ID = "00000000-0000-0000-0000-000000000001"
ROLES = ["org_admin", "platform_engineer", "agent_owner", "approver", "auditor", "viewer"]
SEEDED_USERS = {
    "org_admin": ("demo-admin", "admin@example.invalid"),
    "platform_engineer": ("demo-platform-engineer", "platform-engineer@example.invalid"),
    "agent_owner": ("demo-agent-owner", "agent-owner@example.invalid"),
    "approver": ("demo-approver", "approver@example.invalid"),
    "auditor": ("demo-auditor", "auditor@example.invalid"),
    "viewer": ("demo-viewer", "viewer@example.invalid"),
}


def seed() -> None:
    with SessionLocal.begin() as session:
        if not session.get(Org, ORG_ID):
            session.add(Org(id=ORG_ID, org_id=ORG_ID, name="Demo Organization"))
        existing = {role.name for role in session.query(Role).filter_by(org_id=ORG_ID)}
        session.add_all(Role(org_id=ORG_ID, name=name) for name in ROLES if name not in existing)
        session.flush()
        for role_name, (subject, email) in SEEDED_USERS.items():
            user = session.query(User).filter_by(org_id=ORG_ID, subject=subject).first()
            if user is None:
                user = User(org_id=ORG_ID, subject=subject, email=email)
                session.add(user)
                session.flush()
            role = session.query(Role).filter_by(org_id=ORG_ID, name=role_name).one()
            if (
                not session.query(UserRole)
                .filter_by(org_id=ORG_ID, user_id=user.id, role_id=role.id)
                .first()
            ):
                session.add(UserRole(org_id=ORG_ID, user_id=user.id, role_id=role.id))


if __name__ == "__main__":
    seed()
    print("seed complete")
