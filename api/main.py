from fastapi import FastAPI
from starlette.middleware.sessions import SessionMiddleware

from api.auth import router as auth_router

app = FastAPI(title="Agent Control Plane API")
app.add_middleware(
    SessionMiddleware, secret_key="local-development-session-key-change-me", https_only=False
)
app.include_router(auth_router)


@app.get("/health", tags=["system"])
def health() -> dict[str, str]:
    return {"status": "healthy", "service": "api"}
