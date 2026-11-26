from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, HTTPException, Request
from sqlalchemy import select

from api.database import SessionLocal
from api.models import Role, UserRole

ROLE_PERMISSIONS: dict[str, frozenset[str]] = {
    "org_admin": frozenset({"*"}),
    "platform_engineer": frozenset(
        {"registry:read", "registry:write", "grant:write", "audit:read"}
    ),
    "agent_owner": frozenset({"registry:read", "agent:write", "call:execute"}),
    "approver": frozenset({"registry:read", "approval:read", "approval:decide"}),
    "auditor": frozenset({"registry:read", "audit:read", "approval:read"}),
    "viewer": frozenset({"registry:read", "audit:read"}),
}


@dataclass(frozen=True)
class Identity:
    user_id: str
    org_id: str
    roles: frozenset[str]


def has_permission(roles: frozenset[str], permission: str) -> bool:
    return any(
        "*" in ROLE_PERMISSIONS.get(role, ()) or permission in ROLE_PERMISSIONS.get(role, ())
        for role in roles
    )


def current_identity(request: Request) -> Identity:
    raw = request.session.get("identity")
    if not isinstance(raw, dict) or not raw.get("user_id") or not raw.get("org_id"):
        raise HTTPException(status_code=401, detail="authentication required")
    with SessionLocal() as session:
        roles = frozenset(
            session.scalars(
                select(Role.name)
                .join(UserRole, UserRole.role_id == Role.id)
                .where(UserRole.user_id == raw["user_id"], UserRole.org_id == raw["org_id"])
            )
        )
    return Identity(user_id=raw["user_id"], org_id=raw["org_id"], roles=roles)


CurrentIdentity = Annotated[Identity, Depends(current_identity)]


def require_permission(permission: str):
    def dependency(identity: CurrentIdentity) -> Identity:
        if not has_permission(identity.roles, permission):
            raise HTTPException(status_code=403, detail=f"permission denied: {permission}")
        return identity

    return dependency


def public_route() -> None:
    return None
