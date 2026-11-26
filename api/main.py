import os

from fastapi import Depends, FastAPI
from starlette.middleware.sessions import SessionMiddleware

from api.agent_identity import router as agent_identity_router
from api.approvals import router as approvals_router
from api.auth import router as auth_router
from api.dashboard import router as dashboard_router
from api.governance import router as governance_router
from api.observability import configure_observability
from api.permissions import public_route
from api.registry import router as registry_router
from api.revocation import router as revocation_router

app = FastAPI(title="Agent Control Plane API", docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(
    SessionMiddleware,
    secret_key=os.getenv("SESSION_SECRET", "local-development-session-key-change-me"),
    https_only=False,
)
app.include_router(auth_router)
app.include_router(dashboard_router)
app.include_router(agent_identity_router)
app.include_router(governance_router)
app.include_router(approvals_router)
app.include_router(registry_router)
app.include_router(revocation_router)
configure_observability(app, "control-plane-api")


@app.get("/health", tags=["system"], dependencies=[Depends(public_route)])
def health() -> dict[str, str]:
    return {"status": "healthy", "service": "api"}
