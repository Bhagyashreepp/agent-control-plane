import os
import time
from decimal import Decimal

from redis import Redis

REDIS_URL = os.getenv("REDIS_URL", "redis://127.0.0.1:6379/0")
redis_client = Redis.from_url(REDIS_URL, decode_responses=True)

LUA = """
local calls = redis.call('HINCRBY', KEYS[1], 'calls', 1)
local tokens = redis.call('HINCRBY', KEYS[1], 'tokens', ARGV[1])
local cost = redis.call('HINCRBYFLOAT', KEYS[1], 'cost', ARGV[2])
redis.call('EXPIRE', KEYS[1], 3700)
if calls > tonumber(ARGV[3]) then return 1 end
if tokens > tonumber(ARGV[4]) then return 2 end
if tonumber(cost) > tonumber(ARGV[5]) then return 3 end
return 0
"""


def enforce_budget(
    agent_id: str,
    *,
    tokens: int,
    cost: Decimal,
    call_limit: int,
    token_limit: int,
    cost_limit: Decimal,
) -> str | None:
    window = int(time.time()) // 3600
    key = f"budget:{agent_id}:{window}"
    result = redis_client.eval(
        LUA,
        1,
        key,
        tokens,
        str(cost),
        call_limit,
        token_limit,
        str(cost_limit),
    )
    return {1: "call budget exceeded", 2: "token budget exceeded", 3: "cost budget exceeded"}.get(
        result
    )
