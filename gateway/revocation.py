from redis.exceptions import RedisError

from gateway.budgets import redis_client


def revoke_agent(agent_id: str) -> None:
    redis_client.set(f"revoked:{agent_id}", "1")


def is_revoked(agent_id: str) -> bool:
    try:
        return redis_client.get(f"revoked:{agent_id}") == "1"
    except RedisError:
        return True


def claim_token_once(jti: str, ttl_seconds: int) -> bool:
    try:
        return bool(redis_client.set(f"token-used:{jti}", "1", ex=max(ttl_seconds, 1), nx=True))
    except RedisError:
        return False


def authenticate_token_state(agent_id: str, jti: str | None, ttl_seconds: int) -> str | None:
    """Check revocation and claim a token in one Redis round trip, failing closed."""
    try:
        with redis_client.pipeline(transaction=True) as pipeline:
            pipeline.get(f"revoked:{agent_id}")
            if jti:
                pipeline.set(f"token-used:{jti}", "1", ex=max(ttl_seconds, 1), nx=True)
            results = pipeline.execute()
    except RedisError:
        return "unavailable"
    if results[0] == "1":
        return "revoked"
    if jti and not results[1]:
        return "replay"
    return None
