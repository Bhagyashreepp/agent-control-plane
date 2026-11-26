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
