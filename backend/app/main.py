"""
FastAPI Application Entry Point.
"""

import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.models.database import Base, engine
from app.api.routes import router

# Configure logging
logging.basicConfig(
    level=logging.DEBUG if settings.DEBUG else logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)

# Create tables (use Alembic in production)
Base.metadata.create_all(bind=engine)

app = FastAPI(
    title=settings.APP_NAME,
    description="Multi-currency invoice processing with Gemini extraction, "
                "configurable exchange-rate providers, and PO matching.",
    version="1.0.0",
)

# CORS
cors_origins = [
    origin.strip()
    for origin in settings.ALLOWED_ORIGINS.split(",")
    if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register routes
app.include_router(router, prefix=settings.API_PREFIX)


@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "app": settings.APP_NAME,
        "exchange_rate_provider": settings.EXCHANGE_RATE_PROVIDER.value,
        "rate_date_policy": settings.EXCHANGE_RATE_DATE_POLICY.value,
        "rounding_mode": settings.DEFAULT_ROUNDING_MODE.value,
    }
