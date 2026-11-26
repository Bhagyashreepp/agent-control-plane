import os
from decimal import Decimal

from redis import Redis
from sqlalchemy import select

from api.database import SessionLocal
from api.models import Agent, AgentVersion, Budget, Environment, Grant, Tool, ToolVersion, User
from scripts.seed import ORG_ID, seed


def reset_demo() -> None:
    seed()
    with SessionLocal.begin() as session:
        user = session.scalar(
            select(User).where(User.org_id == ORG_ID, User.subject == "demo-admin")
        )
        agent = session.scalar(
            select(Agent).where(Agent.org_id == ORG_ID, Agent.name == "public-demo")
        )
        if agent is None:
            agent = Agent(org_id=ORG_ID, name="public-demo", owner_user_id=user.id)
            session.add(agent)
            session.flush()
            session.add(
                AgentVersion(
                    org_id=ORG_ID,
                    agent_id=agent.id,
                    version=1,
                    environment=Environment.DEV,
                    config="{}",
                )
            )
        agent.revoked = False
        tool = session.scalar(
            select(Tool).where(Tool.org_id == ORG_ID, Tool.name == "github.read_issue")
        )
        if tool is None:
            tool = Tool(org_id=ORG_ID, name="github.read_issue")
            session.add(tool)
            session.flush()
            session.add(
                ToolVersion(
                    org_id=ORG_ID,
                    tool_id=tool.id,
                    version=1,
                    risk_tier="read",
                    endpoint="mock://github.read_issue",
                )
            )
        session.query(Grant).filter_by(org_id=ORG_ID, agent_id=agent.id).delete()
        session.add(
            Grant(org_id=ORG_ID, agent_id=agent.id, tool_id=tool.id, environment=Environment.DEV)
        )
        budget = session.scalar(
            select(Budget).where(Budget.org_id == ORG_ID, Budget.agent_id == agent.id)
        )
        if budget is None:
            budget = Budget(
                org_id=ORG_ID,
                agent_id=agent.id,
                call_limit=100,
                token_limit=10_000,
                cost_limit=Decimal("10"),
            )
            session.add(budget)
        else:
            budget.call_limit, budget.token_limit, budget.cost_limit = 100, 10_000, Decimal("10")
        agent_id = agent.id
    redis = Redis.from_url(os.getenv("REDIS_URL", "redis://127.0.0.1:6379/0"))
    keys = list(redis.scan_iter(match=f"budget:{agent_id}:*"))
    redis.delete(f"revoked:{agent_id}", *keys)
    print("demo tenant reset with call_limit=100 token_limit=10000 cost_limit=10")


if __name__ == "__main__":
    reset_demo()
