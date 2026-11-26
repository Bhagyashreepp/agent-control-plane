import pytest

from api.main import app
from api.permissions import ROLE_PERMISSIONS, has_permission

MATRIX = {
    "org_admin": {"registry:read": True, "registry:write": True, "approval:decide": True},
    "platform_engineer": {"registry:read": True, "registry:write": True, "approval:decide": False},
    "agent_owner": {"registry:read": True, "registry:write": False, "call:execute": True},
    "approver": {"registry:read": True, "approval:decide": True, "registry:write": False},
    "auditor": {"registry:read": True, "audit:read": True, "registry:write": False},
    "viewer": {"registry:read": True, "audit:read": True, "registry:write": False},
}


@pytest.mark.parametrize(
    ("role", "permission", "allowed"),
    [
        (role, permission, allowed)
        for role, checks in MATRIX.items()
        for permission, allowed in checks.items()
    ],
)
def test_role_permission_matrix(role: str, permission: str, allowed: bool) -> None:
    assert has_permission(frozenset({role}), permission) is allowed


def test_all_roles_are_defined() -> None:
    assert set(ROLE_PERMISSIONS) == {
        "org_admin",
        "platform_engineer",
        "agent_owner",
        "approver",
        "auditor",
        "viewer",
    }


def test_every_route_has_an_authorization_dependency() -> None:
    for route in app.routes:
        if not getattr(route, "methods", None):
            continue
        assert route.dependencies, f"{route.path} is missing require_permission/public dependency"
