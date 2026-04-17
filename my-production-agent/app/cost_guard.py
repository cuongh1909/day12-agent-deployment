from datetime import datetime
import redis
from fastapi import Depends, HTTPException

from .config import settings
from .auth import verify_api_key

r = redis.from_url(settings.REDIS_URL, decode_responses=True)


def check_budget(user_id: str = Depends(verify_api_key)):
    month = datetime.utcnow().strftime("%Y-%m")
    key = f"budget:{user_id}:{month}"
    spent = float(r.get(key) or 0)

    estimated_cost = 0.02
    if spent + estimated_cost > settings.MONTHLY_BUDGET_USD:
        raise HTTPException(status_code=402, detail="Monthly budget exceeded")

    r.incrbyfloat(key, estimated_cost)
    r.expire(key, 32 * 24 * 3600)