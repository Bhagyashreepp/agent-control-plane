from api.database import Base
from api.models import RiskTier


def test_every_table_is_tenant_scoped() -> None:
    assert Base.metadata.tables
    assert all("org_id" in table.c for table in Base.metadata.tables.values())
    assert len(Base.metadata.tables) == 16


def test_risk_tiers_are_exact() -> None:
    assert {tier.value for tier in RiskTier} == {"read", "write", "destructive", "external"}
