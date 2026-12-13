
import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from app.core.rate_limit import limiter
from app.routes.auth import router as auth_router
from app.routes.concerns import router as concerns_router
from app.routes.tickets import router as tickets_router
from app.routes.staff import router as staff_router
from app.routes.admin import router as admin_router

app = FastAPI(
    title="UniGuide API",
    description="Backend API for the UniGuide student support system",
    version="1.0.0"
)


origins = [
    origin.strip().rstrip("/")
    for origin in os.getenv("CORS_ALLOWED_ORIGINS", "http://localhost:3000").split(",")
    if origin.strip()
]
if os.getenv("APP_ENV", "development").strip().lower() in {"prod", "production"} and "*" in origins:
    raise RuntimeError("CORS_ALLOWED_ORIGINS must be an explicit origin allowlist in production.")
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "Idempotency-Key"],
    expose_headers=["X-RateLimit-Limit", "X-RateLimit-Remaining", "Retry-After"],
)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)


@app.get("/")
def home():
    return {
        "message": "Welcome to UniGuide API",
        "status": "running"
    }


@app.get("/health")
def health_check():
    return {"status": "healthy"}


@app.get("/health/ready")
def readiness_check():
    from app.database import engine

    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        return {"status": "ready", "database": "available", "ai": "loaded"}
    except Exception:
        from fastapi import HTTPException

        raise HTTPException(status_code=503, detail="Service dependencies are unavailable.") from None


app.include_router(auth_router)
app.include_router(concerns_router)
app.include_router(tickets_router)
app.include_router(staff_router)
app.include_router(admin_router)
