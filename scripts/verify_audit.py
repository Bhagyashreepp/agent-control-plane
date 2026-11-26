from sqlalchemy import select

from api.audit import verify_rows
from api.database import SessionLocal
from api.models import AuditLog, Org


def verify() -> bool:
    with SessionLocal() as session:
        for org_id in session.scalars(select(Org.id)):
            rows = list(
                session.scalars(
                    select(AuditLog)
                    .where(AuditLog.org_id == org_id)
                    .order_by(AuditLog.created_at, AuditLog.id)
                )
            )
            if not verify_rows(rows):
                return False
    return True


if __name__ == "__main__":
    if not verify():
        raise SystemExit("audit verification failed")
    print("audit verification passed")
