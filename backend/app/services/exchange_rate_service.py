"""
Exchange Rate Service — Provider abstraction with pluggable backends.

Requirement #5: Reliable, configurable exchange-rate provider. No hardcoded rates.
Requirement #10: If rate unavailable/invalid → NEEDS_REVIEW, never guess.
"""

import abc
import logging
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Optional

import httpx
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

from app.core.config import settings, ExchangeRateProvider

logger = logging.getLogger(__name__)


class ExchangeRateError(Exception):
    """Raised when exchange rate cannot be fetched or is invalid."""
    pass


class ExchangeRateResult:
    """Result from an exchange rate lookup."""
    def __init__(
        self,
        rate: Decimal,
        source_currency: str,
        target_currency: str,
        rate_date: date,
        provider: str,
        fetched_at: datetime,
    ):
        self.rate = rate
        self.source_currency = source_currency.upper()
        self.target_currency = target_currency.upper()
        self.rate_date = rate_date
        self.provider = provider
        self.fetched_at = fetched_at

    def validate(self) -> bool:
        """Verify the rate is positive, finite, and reasonable."""
        if self.rate is None or self.rate <= 0:
            return False
        if self.rate > Decimal("1000000"):  # Sanity check
            return False
        return True

    def __repr__(self) -> str:
        return (
            f"<Rate {self.source_currency}/{self.target_currency} = {self.rate} "
            f"on {self.rate_date} via {self.provider}>"
        )


class BaseExchangeRateProvider(abc.ABC):
    """Abstract base for exchange rate providers."""

    @abc.abstractmethod
    async def get_rate(
        self,
        source_currency: str,
        target_currency: str,
        rate_date: date,
    ) -> ExchangeRateResult:
        """
        Fetch the exchange rate for source→target on the given date.
        Must raise ExchangeRateError if rate is unavailable.
        """
        ...

    @abc.abstractmethod
    def provider_name(self) -> str:
        ...


class OpenExchangeRatesProvider(BaseExchangeRateProvider):
    """
    Open Exchange Rates (openexchangerates.org).
    Free tier: latest rates with USD base. Historical requires paid plan.
    """

    BASE_URL = "https://openexchangerates.org/api"

    def __init__(self, app_id: str):
        if not app_id:
            raise ExchangeRateError("OPEN_EXCHANGE_RATES_APP_ID is not configured")
        self.app_id = app_id
        self._client = httpx.AsyncClient(timeout=30.0)

    def provider_name(self) -> str:
        return "open_exchange_rates"

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=10),
        retry=retry_if_exception_type(httpx.HTTPError),
    )
    async def get_rate(
        self,
        source_currency: str,
        target_currency: str,
        rate_date: date,
    ) -> ExchangeRateResult:
        source = source_currency.upper()
        target = target_currency.upper()

        # Use historical endpoint for past dates, latest for today
        today = date.today()
        if rate_date < today:
            url = f"{self.BASE_URL}/historical/{rate_date.isoformat()}.json"
        else:
            url = f"{self.BASE_URL}/latest.json"

        try:
            response = await self._client.get(
                url,
                params={"app_id": self.app_id, "symbols": f"{source},{target}"},
            )
            response.raise_for_status()
            data = response.json()
        except httpx.HTTPStatusError as e:
            logger.error(f"Exchange rate API error: {e.response.status_code}")
            raise ExchangeRateError(
                f"Exchange rate API returned {e.response.status_code}: {e.response.text}"
            )
        except httpx.HTTPError as e:
            logger.error(f"Exchange rate API connection error: {e}")
            raise ExchangeRateError(f"Cannot connect to exchange rate provider: {e}")

        rates = data.get("rates", {})
        if source not in rates and source != "USD":
            raise ExchangeRateError(f"Rate not available for source currency: {source}")
        if target not in rates and target != "USD":
            raise ExchangeRateError(f"Rate not available for target currency: {target}")

        try:
            # OXR uses USD as base. Cross-rate: source→USD→target
            source_to_usd = Decimal("1") / Decimal(str(rates.get(source, 1))) if source != "USD" else Decimal("1")
            usd_to_target = Decimal(str(rates.get(target, 1))) if target != "USD" else Decimal("1")
            rate = source_to_usd * usd_to_target
        except (InvalidOperation, ZeroDivisionError) as e:
            raise ExchangeRateError(f"Invalid rate data from provider: {e}")

        result = ExchangeRateResult(
            rate=rate,
            source_currency=source,
            target_currency=target,
            rate_date=rate_date,
            provider=self.provider_name(),
            fetched_at=datetime.utcnow(),
        )

        if not result.validate():
            raise ExchangeRateError(
                f"Rate validation failed: {source}/{target} = {rate} on {rate_date}"
            )

        return result


class ExchangeRateAPIProvider(BaseExchangeRateProvider):
    """ExchangeRate-API (exchangerate-api.com) provider."""

    BASE_URL = "https://v6.exchangerate-api.com/v6"

    def __init__(self, api_key: str):
        if not api_key:
            raise ExchangeRateError("EXCHANGE_RATE_API_KEY is not configured")
        self.api_key = api_key
        self._client = httpx.AsyncClient(timeout=30.0)

    def provider_name(self) -> str:
        return "exchangerate_api"

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=10),
        retry=retry_if_exception_type(httpx.HTTPError),
    )
    async def get_rate(
        self,
        source_currency: str,
        target_currency: str,
        rate_date: date,
    ) -> ExchangeRateResult:
        source = source_currency.upper()
        target = target_currency.upper()

        url = f"{self.BASE_URL}/{self.api_key}/pair/{source}/{target}"

        try:
            response = await self._client.get(url)
            response.raise_for_status()
            data = response.json()
        except httpx.HTTPError as e:
            raise ExchangeRateError(f"ExchangeRate-API error: {e}")

        if data.get("result") != "success":
            raise ExchangeRateError(
                f"ExchangeRate-API error: {data.get('error-type', 'unknown')}"
            )

        try:
            rate = Decimal(str(data["conversion_rate"]))
        except (KeyError, InvalidOperation) as e:
            raise ExchangeRateError(f"Invalid rate from ExchangeRate-API: {e}")

        result = ExchangeRateResult(
            rate=rate,
            source_currency=source,
            target_currency=target,
            rate_date=rate_date,
            provider=self.provider_name(),
            fetched_at=datetime.utcnow(),
        )

        if not result.validate():
            raise ExchangeRateError(
                f"Rate validation failed: {source}/{target} = {rate}"
            )

        return result


class ECBProvider(BaseExchangeRateProvider):
    """European Central Bank free XML feed (EUR-based only)."""

    LATEST_URL = "https://www.ecb.europa.eu/stats/eurofxref/eurofxref-daily.xml"
    HISTORY_URL = "https://www.ecb.europa.eu/stats/eurofxref/eurofxref-hist-90d.xml"

    def __init__(self):
        self._client = httpx.AsyncClient(timeout=30.0)

    def provider_name(self) -> str:
        return "ecb"

    async def get_rate(
        self,
        source_currency: str,
        target_currency: str,
        rate_date: date,
    ) -> ExchangeRateResult:
        source = source_currency.upper()
        target = target_currency.upper()

        try:
            response = await self._client.get(self.LATEST_URL)
            response.raise_for_status()
        except httpx.HTTPError as e:
            raise ExchangeRateError(f"ECB feed error: {e}")

        # Parse the ECB XML
        import xml.etree.ElementTree as ET
        try:
            root = ET.fromstring(response.text)
            ns = {"gesmes": "http://www.gesmes.org/xml/2002-08-01",
                  "eurofxref": "http://www.ecb.int/vocabulary/2002-08-01/eurofxref"}
            cube = root.find(".//eurofxref:Cube/eurofxref:Cube", ns)
            rates = {"EUR": Decimal("1")}
            if cube is not None:
                for item in cube.findall("eurofxref:Cube", ns):
                    currency = item.get("currency")
                    r = item.get("rate")
                    if currency and r:
                        rates[currency] = Decimal(r)
        except Exception as e:
            raise ExchangeRateError(f"Failed to parse ECB data: {e}")

        if source not in rates:
            raise ExchangeRateError(f"ECB does not provide rate for {source}")
        if target not in rates:
            raise ExchangeRateError(f"ECB does not provide rate for {target}")

        # Cross-rate through EUR
        rate = rates[target] / rates[source]

        result = ExchangeRateResult(
            rate=rate,
            source_currency=source,
            target_currency=target,
            rate_date=rate_date,
            provider=self.provider_name(),
            fetched_at=datetime.utcnow(),
        )

        if not result.validate():
            raise ExchangeRateError(f"ECB rate validation failed: {rate}")

        return result


# --- Simple in-memory cache ---
_rate_cache: dict[str, tuple[ExchangeRateResult, datetime]] = {}


def _cache_key(source: str, target: str, rate_date: date) -> str:
    return f"{source}:{target}:{rate_date.isoformat()}"


async def get_cached_rate(
    provider: BaseExchangeRateProvider,
    source_currency: str,
    target_currency: str,
    rate_date: date,
) -> ExchangeRateResult:
    """Fetch rate with simple TTL cache."""
    key = _cache_key(source_currency, target_currency, rate_date)
    now = datetime.utcnow()

    if key in _rate_cache:
        cached_result, cached_at = _rate_cache[key]
        age = (now - cached_at).total_seconds()
        if age < settings.EXCHANGE_RATE_CACHE_TTL_SECONDS:
            logger.debug(f"Cache hit for {key} (age={age:.0f}s)")
            return cached_result

    result = await provider.get_rate(source_currency, target_currency, rate_date)
    _rate_cache[key] = (result, now)
    return result


def get_exchange_rate_provider() -> BaseExchangeRateProvider:
    """Factory: return the configured exchange rate provider."""
    provider_type = settings.EXCHANGE_RATE_PROVIDER

    if provider_type == ExchangeRateProvider.OPEN_EXCHANGE_RATES:
        return OpenExchangeRatesProvider(settings.OPEN_EXCHANGE_RATES_APP_ID)
    elif provider_type == ExchangeRateProvider.EXCHANGE_RATE_API:
        return ExchangeRateAPIProvider(settings.EXCHANGE_RATE_API_KEY)
    elif provider_type == ExchangeRateProvider.ECB:
        return ECBProvider()
    else:
        raise ExchangeRateError(f"Unknown exchange rate provider: {provider_type}")
