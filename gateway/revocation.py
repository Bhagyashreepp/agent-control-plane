from redis.exceptions import RedisError

from gateway.budgets import redis_client


def revoke_agent(agent_id: str) -> None:
    redis_client.set(f"revoked:{agent_id}", "1")


def is_revoked(agent_id: str) -> bool:
    try:
        return redis_client.get(f"revoked:{agent_id}") == "1"
    except RedisError:
        return True


def authenticate_token_state(agent_id: str, jti: str | None, ttl_seconds: int) -> str | None:
    """Check revocation on every call, failing closed when Redis is unavailable.

    Agent JWTs are ordinary short-lived bearer tokens and may be reused until expiry.
    The jti and ttl arguments remain part of the call contract for audit correlation and
    compatibility with callers; replay resistance must not redefine valid token reuse.
    """
    try:
        revoked = redis_client.get(f"revoked:{agent_id}")
    except RedisError:
        return "unavailable"
    if revoked == "1":
        return "revoked"
    return None
