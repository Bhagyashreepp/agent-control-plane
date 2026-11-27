import os
import secrets
from typing import Any
from urllib.parse import urlencode

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse, RedirectResponse
from sqlalchemy import select

from api.database import SessionLocal
from api.models import Org, User
from api.permissions import public_route, require_permission

router = APIRouter(prefix="/auth", tags=["auth"])
KEYCLOAK_URL = os.getenv("KEYCLOAK_URL", "http://keycloak:8080")
KEYCLOAK_PUBLIC_URL = os.getenv("KEYCLOAK_PUBLIC_URL", "http://localhost:8080")
REALM = os.getenv("KEYCLOAK_REALM", "agent-control-plane")
CLIENT_ID = os.getenv("OIDC_CLIENT_ID", "control-plane-web")
CLIENT_SECRET = os.getenv("OIDC_CLIENT_SECRET", "local-development-only")
CALLBACK_URL = os.getenv("OIDC_CALLBACK_URL", "http://localhost:8000/auth/callback")
POST_LOGIN_URL = os.getenv("POST_LOGIN_URL", "http://localhost:3000")
POST_LOGOUT_URL = os.getenv("POST_LOGOUT_URL", "http://localhost:3000/?signed_out=1")


def oidc_endpoint(path: str) -> str:
    return f"{KEYCLOAK_URL}/realms/{REALM}/protocol/openid-connect/{path}"


def public_oidc_endpoint(path: str) -> str:
    return f"{KEYCLOAK_PUBLIC_URL}/realms/{REALM}/protocol/openid-connect/{path}"


@router.get("/login", dependencies=[Depends(public_route)])
def login(request: Request) -> RedirectResponse:
    state = secrets.token_urlsafe(32)
    request.session["oidc_state"] = state
    query = urlencode(
        {
            "client_id": CLIENT_ID,
            "redirect_uri": CALLBACK_URL,
            "response_type": "code",
            "scope": "openid email profile",
            "state": state,
        }
    )
    return RedirectResponse(f"{public_oidc_endpoint('auth')}?{query}")


async def exchange_code(code: str) -> dict[str, Any]:
    async with httpx.AsyncClient(timeout=10) as client:
        token_response = await client.post(
            oidc_endpoint("token"),
            data={
                "grant_type": "authorization_code",
                "client_id": CLIENT_ID,
                "client_secret": CLIENT_SECRET,
                "redirect_uri": CALLBACK_URL,
                "code": code,
            },
        )
        token_response.raise_for_status()
        tokens = token_response.json()
        user_response = await client.get(
            oidc_endpoint("userinfo"),
            headers={"Authorization": f"Bearer {tokens['access_token']}"},
        )
        user_response.raise_for_status()
        claims = user_response.json()
        claims["id_token"] = tokens["id_token"]
        return claims


@router.get("/callback", dependencies=[Depends(public_route)])
async def callback(request: Request, code: str, state: str) -> RedirectResponse:
    expected_state = request.session.pop("oidc_state", None)
    if not expected_state or not secrets.compare_digest(expected_state, state):
        raise HTTPException(status_code=400, detail="invalid OIDC state")
    claims = await exchange_code(code)
    subject, email, org_id = claims.get("sub"), claims.get("email"), claims.get("org_id")
    if not all(isinstance(value, str) and value for value in (subject, email, org_id)):
        raise HTTPException(status_code=403, detail="required identity claims missing")
    with SessionLocal.begin() as session:
        if session.get(Org, org_id) is None:
            raise HTTPException(status_code=403, detail="organization is not registered")
        user = session.scalar(select(User).where(User.org_id == org_id, User.subject == subject))
        if user is None:
            user = User(org_id=org_id, subject=subject, email=email)
            session.add(user)
            session.flush()
        else:
            user.email = email
        request.session["identity"] = {
            "user_id": user.id,
            "org_id": org_id,
            "subject": subject,
            "id_token": claims.get("id_token"),
        }
    return RedirectResponse(POST_LOGIN_URL)


@router.post("/logout", dependencies=[Depends(require_permission("registry:read"))])
def logout(request: Request) -> JSONResponse:
    identity = request.session.get("identity", {})
    id_token = identity.get("id_token") if isinstance(identity, dict) else None
    request.session.clear()
    query = {"client_id": CLIENT_ID, "post_logout_redirect_uri": POST_LOGOUT_URL}
    if isinstance(id_token, str) and id_token:
        query["id_token_hint"] = id_token
    response = JSONResponse(
        {
            "status": "logged_out",
            "logout_url": f"{public_oidc_endpoint('logout')}?{urlencode(query)}",
        }
    )
    response.delete_cookie("session", path="/")
    return response
