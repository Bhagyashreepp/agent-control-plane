import secrets
from decimal import Decimal
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, model_validator
from sqlalchemy import func, select

from api.agent_identity import hash_secret
from api.database import SessionLocal
from api.models import Agent, AgentCredential, AgentVersion, Budget, Environment, Tool, ToolVersion
from api.permissions import Identity, require_permission
from gateway.http_tools import validate_tool_endpoint

router = APIRouter(prefix="/registry", tags=["registry"])
AgentWriter = Annotated[Identity, Depends(require_permission("agent:write"))]
RegistryReader = Annotated[Identity, Depends(require_permission("registry:read"))]
RegistryWriter = Annotated[Identity, Depends(require_permission("registry:write"))]


class AgentCreate(BaseModel):
    name: str
    team_id: str | None = None


class ToolCreate(BaseModel):
    name: str


class VersionCreate(BaseModel):
    environment: Literal["dev", "staging"] = "dev"
    config: str = "{}"


class ToolVersionCreate(BaseModel):
    risk_tier: Literal["read", "write", "destructive", "external"]
    endpoint: str
    auth_type: Literal["none", "bearer", "api_key_header", "basic"] = "none"
    credential_name: str | None = None
    auth_header: str | None = None

    @model_validator(mode="after")
    def validate_auth(self):
        if self.auth_type in {"bearer", "api_key_header"} and not self.credential_name:
            raise ValueError("credential_name is required for configured authentication")
        if self.auth_type == "api_key_header" and not self.auth_header:
            raise ValueError("auth_header is required for API-key authentication")
        return self


class CredentialCreate(BaseModel):
    client_id: str


class BudgetCreate(BaseModel):
    call_limit: int = 100
    token_limit: int = 10_000
    cost_limit: Decimal = Decimal("10")


class RegistryItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    org_id: str
    name: str


def tenant_item(session, model, item_id: str, org_id: str):
    item = session.scalar(select(model).where(model.id == item_id, model.org_id == org_id))
    if item is None:
        raise HTTPException(status_code=404, detail="registry item not found")
    return item


@router.post("/agents", response_model=RegistryItem, status_code=status.HTTP_201_CREATED)
def create_agent(payload: AgentCreate, identity: AgentWriter):
    with SessionLocal.begin() as session:
        agent = Agent(
            org_id=identity.org_id,
            name=payload.name,
            owner_user_id=identity.user_id,
            team_id=payload.team_id,
        )
        session.add(agent)
        session.flush()
        return agent


@router.get("/agents/{agent_id}", response_model=RegistryItem)
def get_agent(agent_id: str, identity: RegistryReader):
    with SessionLocal() as session:
        return tenant_item(session, Agent, agent_id, identity.org_id)


@router.post("/agents/{agent_id}/versions", status_code=status.HTTP_201_CREATED)
def version_agent(
    payload: VersionCreate,
    agent_id: str,
    identity: AgentWriter,
) -> dict[str, object]:
    with SessionLocal.begin() as session:
        tenant_item(session, Agent, agent_id, identity.org_id)
        version = (
            session.scalar(
                select(func.max(AgentVersion.version)).where(AgentVersion.agent_id == agent_id)
            )
            or 0
        ) + 1
        row = AgentVersion(
            org_id=identity.org_id,
            agent_id=agent_id,
            version=version,
            environment=Environment(payload.environment),
            config=payload.config,
        )
        session.add(row)
        session.flush()
        return {"id": row.id, "version": row.version, "environment": row.environment.value}


@router.post("/agents/{agent_id}/credentials", status_code=status.HTTP_201_CREATED)
def create_credential(
    payload: CredentialCreate, agent_id: str, identity: AgentWriter
) -> dict[str, str]:
    secret = secrets.token_urlsafe(32)
    with SessionLocal.begin() as session:
        tenant_item(session, Agent, agent_id, identity.org_id)
        row = AgentCredential(
            org_id=identity.org_id,
            agent_id=agent_id,
            client_id=payload.client_id,
            secret_hash=hash_secret(secret),
        )
        session.add(row)
        session.flush()
        return {"id": row.id, "client_id": row.client_id, "client_secret": secret}


@router.post("/agents/{agent_id}/budget", status_code=status.HTTP_201_CREATED)
def create_budget(payload: BudgetCreate, agent_id: str, identity: AgentWriter) -> dict[str, str]:
    with SessionLocal.begin() as session:
        tenant_item(session, Agent, agent_id, identity.org_id)
        row = Budget(org_id=identity.org_id, agent_id=agent_id, **payload.model_dump())
        session.add(row)
        session.flush()
        return {"id": row.id, "status": "created"}


@router.post("/agents/{agent_id}/versions/{version}/promote")
def promote_agent(
    agent_id: str,
    version: int,
    identity: AgentWriter,
) -> dict[str, str]:
    if "approver" not in identity.roles and "org_admin" not in identity.roles:
        raise HTTPException(status_code=403, detail="production promotion requires approver")
    with SessionLocal.begin() as session:
        tenant_item(session, Agent, agent_id, identity.org_id)
        row = session.scalar(
            select(AgentVersion).where(
                AgentVersion.agent_id == agent_id,
                AgentVersion.version == version,
                AgentVersion.org_id == identity.org_id,
            )
        )
        if row is None:
            raise HTTPException(status_code=404, detail="agent version not found")
        row.environment = Environment.PROD
        return {"environment": "prod"}


@router.post("/tools", response_model=RegistryItem, status_code=status.HTTP_201_CREATED)
def create_tool(payload: ToolCreate, identity: RegistryWriter):
    with SessionLocal.begin() as session:
        tool = Tool(org_id=identity.org_id, name=payload.name)
        session.add(tool)
        session.flush()
        return tool


@router.get("/tools/{tool_id}", response_model=RegistryItem)
def get_tool(tool_id: str, identity: RegistryReader):
    with SessionLocal() as session:
        return tenant_item(session, Tool, tool_id, identity.org_id)


@router.post("/tools/{tool_id}/versions", status_code=status.HTTP_201_CREATED)
def version_tool(
    payload: ToolVersionCreate,
    tool_id: str,
    identity: RegistryWriter,
) -> dict[str, object]:
    try:
        validate_tool_endpoint(payload.endpoint)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    with SessionLocal.begin() as session:
        tenant_item(session, Tool, tool_id, identity.org_id)
        version = (
            session.scalar(
                select(func.max(ToolVersion.version)).where(ToolVersion.tool_id == tool_id)
            )
            or 0
        ) + 1
        row = ToolVersion(
            org_id=identity.org_id,
            tool_id=tool_id,
            version=version,
            risk_tier=payload.risk_tier,
            endpoint=payload.endpoint,
            auth_type=payload.auth_type,
            credential_name=payload.credential_name,
            auth_header=payload.auth_header,
        )
        session.add(row)
        session.flush()
        return {"id": row.id, "version": row.version}
