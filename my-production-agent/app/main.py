import json
import logging
import time
from contextlib import asynccontextmanager
from datetime import datetime, timezone

import redis
from fastapi import Depends, FastAPI, HTTPException, Request
from .config import settings
from .auth import verify_api_key
from .rate_limiter import check_rate_limit
from .cost_guard import check_budget


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        if hasattr(record, "extra_fields"):
            payload.update(record.extra_fields)
        return json.dumps(payload, ensure_ascii=True)


def setup_logging() -> None:
    root_logger = logging.getLogger()
    root_logger.setLevel(settings.LOG_LEVEL.upper())

    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())
    root_logger.handlers = [handler]


setup_logging()
logger = logging.getLogger("tro-giang-ai")

r = redis.from_url(settings.REDIS_URL, decode_responses=True)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    logger.info("Application startup")
    try:
        yield
    finally:
        logger.info("Application shutdown: closing redis connection")
        r.close()


app = FastAPI(title="Tro giang AI", version="1.0.0", lifespan=lifespan)


@app.middleware("http")
async def request_logging_middleware(request: Request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    duration_ms = round((time.perf_counter() - start) * 1000, 2)
    logger.info(
        "HTTP request",
        extra={
            "extra_fields": {
                "method": request.method,
                "path": request.url.path,
                "status_code": response.status_code,
                "duration_ms": duration_ms,
                "client_ip": request.client.host if request.client else "unknown",
            }
        },
    )
    return response

@app.get("/health")
def health():
    return {"status": "ok", "service": "tro-giang-ai"}

@app.get("/ready")
def ready():
    try:
        r.ping()
    except Exception:
        raise HTTPException(status_code=503, detail="Redis not ready")
    return {"ready": True}

@app.post("/ask")
def ask(
    question: str,
    user_id: str = Depends(verify_api_key),
    _rate_limit: None = Depends(check_rate_limit),
    _budget: None = Depends(check_budget)
):
    history_key = f"history:{user_id}"
    history = r.lrange(history_key, -5, -1)

    answer = (
        "Tro giang AI goi y: "
        f"Ban hoi '{question}'. Hay chia bai toan thanh tung buoc nho, "
        "xem lai ly thuyet va lam it nhat 2 vi du tuong tu."
    )

    timestamp = datetime.now(timezone.utc).isoformat()
    r.rpush(history_key, f"{timestamp}|Q:{question}")
    r.rpush(history_key, f"{timestamp}|A:{answer}")
    r.expire(history_key, 7 * 24 * 3600)

    return {
        "user_id": user_id,
        "question": question,
        "answer": answer,
        "recent_history": history,
    }