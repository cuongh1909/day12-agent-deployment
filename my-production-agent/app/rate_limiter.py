import redis
from fastapi import Depends, HTTPException
from .config import settings
from .auth import verify_api_key

r = redis.from_url(settings.REDIS_URL)

def check_rate_limit(user_id: str = Depends(verify_api_key)):
    key = f"rate:{user_id}"
    current = r.incr(key)
    if current == 1:
        r.expire(key, 60)
    if current > settings.RATE_LIMIT_PER_MINUTE:
        raise HTTPException(status_code=429, detail="Rate limit exceeded")