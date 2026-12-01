import enum
import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import Boolean, DateTime, Enum, ForeignKey, Index, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql import func

from api.database import Base


class RiskTier(enum.StrEnum):
    READ = "read"
    WRITE = "write"
    DESTRUCTIVE = "destructive"
    EXTERNAL = "external"


class Environment(enum.StrEnum):
    DEV = "dev"
    STAGING = "staging"
    PROD = "prod"


def uid() -> str:
    return str(uuid.uuid4())


class TenantModel(Base):
    __abstract__ = True
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    org_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Org(TenantModel):
    __tablename__ = "orgs"
    name: Mapped[str] = mapped_column(String(255), unique=True)


class User(TenantModel):
    __tablename__ = "users"
    subject: Mapped[str] = mapped_column(String(255))
    email: Mapped[str] = mapped_column(String(320))
    __table_args__ = (Index("uq_users_org_subject", "org_id", "subject", unique=True),)


class Role(TenantModel):
    __tablename__ = "roles"
    name: Mapped[str] = mapped_column(String(64))
    __table_args__ = (Index("uq_roles_org_name", "org_id", "name", unique=True),)


class UserRole(TenantModel):
    __tablename__ = "user_roles"
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    role_id: Mapped[str] = mapped_column(ForeignKey("roles.id", ondelete="CASCADE"), index=True)
    __table_args__ = (Index("uq_user_roles_org_pair", "org_id", "user_id", "role_id", unique=True),)


class Team(TenantModel):
    __tablename__ = "teams"
    name: Mapped[str] = mapped_column(String(255))


class Agent(TenantModel):
    __tablename__ = "agents"
    name: Mapped[str] = mapped_column(String(255))
    owner_user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    team_id: Mapped[str | None] = mapped_column(ForeignKey("teams.id"), index=True)
    revoked: Mapped[bool] = mapped_column(Boolean, default=False)


class AgentVersion(TenantModel):
    __tablename__ = "agent_versions"
    agent_id: Mapped[str] = mapped_column(ForeignKey("agents.id", ondelete="CASCADE"), index=True)
    version: Mapped[int] = mapped_column(Integer)
    environment: Mapped[Environment] = mapped_column(Enum(Environment, native_enum=False))
    config: Mapped[str] = mapped_column(Text, default="{}")
    __table_args__ = (
        Index("uq_agent_versions_org_version", "org_id", "agent_id", "version", unique=True),
    )


class AgentCredential(TenantModel):
    __tablename__ = "agent_credentials"
    agent_id: Mapped[str] = mapped_column(ForeignKey("agents.id", ondelete="CASCADE"), index=True)
    client_id: Mapped[str] = mapped_column(String(128), unique=True)
    secret_hash: Mapped[str] = mapped_column(String(256))
    active: Mapped[bool] = mapped_column(Boolean, default=True)


class Tool(TenantModel):
    __tablename__ = "tools"
    name: Mapped[str] = mapped_column(String(255))
    __table_args__ = (Index("uq_tools_org_name", "org_id", "name", unique=True),)


class ToolVersion(TenantModel):
    __tablename__ = "tool_versions"
    tool_id: Mapped[str] = mapped_column(ForeignKey("tools.id", ondelete="CASCADE"), index=True)
    version: Mapped[int] = mapped_column(Integer)
    risk_tier: Mapped[RiskTier] = mapped_column(Enum(RiskTier, native_enum=False))
    endpoint: Mapped[str] = mapped_column(String(2048))
    auth_type: Mapped[str] = mapped_column(String(32), default="none")
    credential_name: Mapped[str | None] = mapped_column(String(128))
    auth_header: Mapped[str | None] = mapped_column(String(128))
    __table_args__ = (
        Index("uq_tool_versions_org_version", "org_id", "tool_id", "version", unique=True),
    )


class ToolCredential(TenantModel):
    __tablename__ = "tool_credentials"
    tool_id: Mapped[str] = mapped_column(ForeignKey("tools.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(128))
    encrypted_value: Mapped[str] = mapped_column(Text)
    __table_args__ = (
        Index("uq_tool_credentials_org_name", "org_id", "tool_id", "name", unique=True),
    )


class Grant(TenantModel):
    __tablename__ = "grants"
    agent_id: Mapped[str] = mapped_column(ForeignKey("agents.id", ondelete="CASCADE"), index=True)
    tool_id: Mapped[str] = mapped_column(ForeignKey("tools.id", ondelete="CASCADE"), index=True)
    environment: Mapped[Environment] = mapped_column(Enum(Environment, native_enum=False))


class Policy(TenantModel):
    __tablename__ = "policies"
    name: Mapped[str] = mapped_column(String(255))
    version: Mapped[int] = mapped_column(Integer)
    rego: Mapped[str] = mapped_column(Text)
    active: Mapped[bool] = mapped_column(Boolean, default=False)


class Approval(TenantModel):
    __tablename__ = "approvals"
    agent_id: Mapped[str] = mapped_column(ForeignKey("agents.id"), index=True)
    tool_id: Mapped[str] = mapped_column(ForeignKey("tools.id"), index=True)
    requester_user_id: Mapped[str | None] = mapped_column(ForeignKey("users.id"), index=True)
    approver_user_id: Mapped[str | None] = mapped_column(ForeignKey("users.id"), index=True)
    status: Mapped[str] = mapped_column(String(32), default="pending")
    request_payload: Mapped[str] = mapped_column(Text, default="{}")
    request_hash: Mapped[str | None] = mapped_column(String(64))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AuditLog(TenantModel):
    __tablename__ = "audit_log"
    agent_id: Mapped[str | None] = mapped_column(ForeignKey("agents.id"), index=True)
    tool_id: Mapped[str | None] = mapped_column(ForeignKey("tools.id"), index=True)
    decision: Mapped[str] = mapped_column(String(32))
    details: Mapped[str] = mapped_column(Text, default="{}")
    prev_hash: Mapped[str] = mapped_column(String(64))
    hash: Mapped[str] = mapped_column(String(64), unique=True)


class Budget(TenantModel):
    __tablename__ = "budgets"
    agent_id: Mapped[str] = mapped_column(ForeignKey("agents.id", ondelete="CASCADE"), index=True)
    call_limit: Mapped[int] = mapped_column(Integer)
    token_limit: Mapped[int] = mapped_column(Integer)
    cost_limit: Mapped[Decimal] = mapped_column(Numeric(12, 4))
