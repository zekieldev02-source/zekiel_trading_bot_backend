import json

from app.core.redis import get_redis

_SIGNAL_TTL = 600
_COOLDOWN_TTL = 30
_LOCK_TTL = 10
_TRADES_WINDOW = 3600


class RedisService:

    @staticmethod
    def set_pending_signal(signal_id: str, payload: dict, ttl: int = _SIGNAL_TTL) -> None:
        get_redis().setex(f"signal:{signal_id}", ttl, json.dumps(payload))

    @staticmethod
    def get_pending_signal(signal_id: str) -> dict | None:
        raw = get_redis().get(f"signal:{signal_id}")
        return json.loads(raw) if raw else None

    @staticmethod
    def delete_pending_signal(signal_id: str) -> None:
        get_redis().delete(f"signal:{signal_id}")

    @staticmethod
    def set_cooldown(user_id: str, token_address: str, ttl: int = _COOLDOWN_TTL) -> None:
        get_redis().setex(f"cooldown:{user_id}:{token_address}", ttl, "1")

    @staticmethod
    def has_cooldown(user_id: str, token_address: str) -> bool:
        return get_redis().exists(f"cooldown:{user_id}:{token_address}") > 0

    @staticmethod
    def acquire_trade_lock(user_id: str, ttl: int = _LOCK_TTL) -> bool:
        return get_redis().set(f"lock:trade:{user_id}", "1", nx=True, ex=ttl) is not None

    @staticmethod
    def release_trade_lock(user_id: str) -> None:
        get_redis().delete(f"lock:trade:{user_id}")

    @staticmethod
    def increment_trade_count(user_id: str, window_seconds: int = _TRADES_WINDOW) -> int:
        key = f"trades:count:{user_id}"
        pipe = get_redis().pipeline()
        pipe.incr(key)
        pipe.expire(key, window_seconds)
        result = pipe.execute()
        return result[0]
