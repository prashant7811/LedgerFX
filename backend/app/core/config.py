"""
Application configuration using pydantic-settings.
Supports environment variables and .env files.
"""

from enum import Enum
from typing import Optional
from pydantic import Field
from pydantic_settings import BaseSettings


class ExchangeRateDatePolicy(str, Enum):
    """Policy for which date to use when fetching exchange rates."""
    INVOICE_DATE = "invoice_date"       # Use the invoice date (default)
    PROCESSING_DATE = "processing_date"  # Use today's date
    PO_DATE = "po_date"                  # Use the purchase order date
    CUSTOM = "custom"                    # Use a custom date provided per request


class RoundingMode(str, Enum):
    """Rounding modes for currency conversion."""
    HALF_UP = "ROUND_HALF_UP"
    HALF_DOWN = "ROUND_HALF_DOWN"
    HALF_EVEN = "ROUND_HALF_EVEN"  # Banker's rounding
    CEILING = "ROUND_CEILING"
    FLOOR = "ROUND_FLOOR"


class ExchangeRateProvider(str, Enum):
    """Supported exchange rate providers."""
    OPEN_EXCHANGE_RATES = "open_exchange_rates"
    EXCHANGE_RATE_API = "exchangerate_api"
    ECB = "ecb"


class Settings(BaseSettings):
    """Application settings with sensible defaults."""

    # --- Application ---
    APP_NAME: str = "Multi-Currency Invoice Processor"
    DEBUG: bool = False
    API_PREFIX: str = "/api/v1"
    ALLOWED_ORIGINS: str = "http://localhost:3000,http://localhost:5173"

    # --- Database ---
    DATABASE_URL: str = "postgresql://postgres:postgres@localhost:5432/invoice_processor"

    # --- Gemini ---
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-3.6-flash"
    GEMINI_FALLBACK_MODELS: list[str] = [
        "gemini-3.5-flash",
        "gemini-3.1-flash-lite",
        "gemini-3.5-flash-lite",
        "gemini-2.5-flash-lite",
        "gemini-flash-latest",
        "gemini-flash-lite-latest",
        "gemini-3.8-flash",
    ]

    # --- Exchange Rate Provider ---
    EXCHANGE_RATE_PROVIDER: ExchangeRateProvider = ExchangeRateProvider.OPEN_EXCHANGE_RATES
    OPEN_EXCHANGE_RATES_APP_ID: str = ""
    EXCHANGE_RATE_API_KEY: str = ""
    EXCHANGE_RATE_CACHE_TTL_SECONDS: int = 3600  # 1 hour

    # --- Currency Conversion Policy ---
    EXCHANGE_RATE_DATE_POLICY: ExchangeRateDatePolicy = ExchangeRateDatePolicy.INVOICE_DATE
    DEFAULT_ROUNDING_MODE: RoundingMode = RoundingMode.HALF_EVEN
    CONVERT_TAX_AMOUNTS: bool = True  # Whether to convert GST/tax using the same rate

    # --- Matching & Tolerance ---
    PO_AMOUNT_TOLERANCE_PERCENT: float = 2.0  # e.g., 2% tolerance
    PO_AMOUNT_TOLERANCE_ABSOLUTE: Optional[float] = None  # Optional absolute tolerance
    AUTO_APPROVE_ON_MATCH: bool = False  # Req: Do NOT auto-approve solely on tolerance match

    # --- File Upload ---
    MAX_UPLOAD_SIZE_MB: int = 20
    ALLOWED_FILE_TYPES: list[str] = ["application/pdf", "image/png", "image/jpeg", "image/tiff"]

    # --- Currency Decimal Precision Overrides ---
    # ISO 4217 defines standard minor units; override here if needed.
    # Format: {"JPY": 0, "BHD": 3, "KWD": 3}
    CURRENCY_DECIMAL_OVERRIDES: dict[str, int] = {}

    model_config = {
        "env_file": ".env",
        "env_file_encoding": "utf-8",
        "case_sensitive": True,
    }


settings = Settings()
