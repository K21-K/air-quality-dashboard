"""Current weather lookup through the Open-Meteo geocoding and forecast APIs."""

from __future__ import annotations

import json
import math
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from urllib.parse import urlencode
from urllib.request import urlopen

_GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"
_FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
_CURRENT_FIELDS = (
    "temperature_2m,apparent_temperature,relative_humidity_2m,weather_code,wind_speed_10m"
)
_COUNTRY_ALIASES = {
    "czech republic": "czechia",
    "iran (islamic republic of)": "iran",
    "moldova, republic of": "moldova",
    "russian federation": "russia",
    "syrian arab republic": "syria",
    "tanzania, united republic of": "tanzania",
    "united states of america": "united states",
    "venezuela (bolivarian republic of)": "venezuela",
    "viet nam": "vietnam",
}


class WeatherUnavailableError(RuntimeError):
    """Raised when current weather cannot be resolved or retrieved."""


@dataclass(frozen=True)
class CurrentWeather:
    """A small set of current model conditions for one resolved city."""

    city_name: str
    country_name: str
    temperature_c: float
    apparent_temperature_c: float
    relative_humidity_percent: float
    weather_code: int
    wind_speed_kmh: float
    observed_at: str
    timezone: str
    fetched_at: datetime


JsonRequest = Callable[[str], Mapping[str, object]]
Clock = Callable[[], datetime]


def _request_json(url: str) -> Mapping[str, object]:
    """Read a JSON object from an Open-Meteo endpoint."""
    try:
        with urlopen(url, timeout=8) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except (TimeoutError, OSError, ValueError) as error:
        raise WeatherUnavailableError("The weather service could not be reached.") from error
    if not isinstance(payload, dict):
        raise WeatherUnavailableError("The weather service returned an invalid response.")
    return payload


def _normalized_country(value: str) -> str:
    country = " ".join(value.casefold().split())
    return _COUNTRY_ALIASES.get(country, country)


def _matches_country(result: Mapping[str, object], requested_country: str) -> bool:
    canonical_request = _normalized_country(requested_country)
    country = result.get("country")
    country_code = result.get("country_code")
    return any(
        candidate is not None
        and (
            _normalized_country(str(candidate)) == canonical_request
            or str(candidate).strip().casefold() == requested_country.strip().casefold()
        )
        for candidate in (country, country_code)
    )


def _number(value: object, field: str) -> float:
    if isinstance(value, bool) or not isinstance(value, int | float) or not math.isfinite(value):
        raise WeatherUnavailableError(f"The weather response has an invalid {field} value.")
    return float(value)


class OpenMeteoWeatherService:
    """Resolve a city and return cached current weather from Open-Meteo."""

    def __init__(
        self,
        request_json: JsonRequest | None = None,
        clock: Clock | None = None,
        cache_ttl: timedelta = timedelta(minutes=10),
    ) -> None:
        self._request_json = request_json or _request_json
        self._clock = clock or (lambda: datetime.now(UTC))
        self._cache_ttl = cache_ttl
        self._cache: dict[tuple[str, str], CurrentWeather] = {}

    def get_current(self, city_name: str, country_name: str) -> CurrentWeather:
        """Return current conditions, using a unique exact city and country match."""
        city = city_name.strip()
        country = country_name.strip()
        if not city or not country:
            raise WeatherUnavailableError("A city and country are required for weather lookup.")

        key = (city.casefold(), _normalized_country(country))
        now = self._clock()
        cached = self._cache.get(key)
        if cached is not None and now - cached.fetched_at < self._cache_ttl:
            return cached
        if cached is not None:
            del self._cache[key]

        location = self._resolve_location(city, country)
        weather = self._fetch_current(city, country, location)
        self._cache[key] = weather
        return weather

    def _resolve_location(self, city: str, country: str) -> Mapping[str, object]:
        query = urlencode({"name": f"{city}, {country}", "count": 10, "language": "en"})
        payload = self._request(f"{_GEOCODING_URL}?{query}")
        results = payload.get("results", [])
        if not isinstance(results, list):
            raise WeatherUnavailableError("The location service returned invalid results.")

        exact_matches = [
            result
            for result in results
            if isinstance(result, dict)
            and str(result.get("name", "")).strip().casefold() == city.casefold()
            and _matches_country(result, country)
            and self._valid_coordinates(result)
        ]
        if len(exact_matches) != 1:
            if exact_matches:
                raise WeatherUnavailableError(
                    "The city and country match more than one location, so weather was not guessed."
                )
            raise WeatherUnavailableError(
                "No exact city and country match was found for current weather."
            )
        return exact_matches[0]

    def _fetch_current(
        self,
        city: str,
        country: str,
        location: Mapping[str, object],
    ) -> CurrentWeather:
        params = urlencode(
            {
                "latitude": location["latitude"],
                "longitude": location["longitude"],
                "current": _CURRENT_FIELDS,
                "timezone": "auto",
                "temperature_unit": "celsius",
                "wind_speed_unit": "kmh",
            }
        )
        payload = self._request(f"{_FORECAST_URL}?{params}")
        current = payload.get("current")
        timezone_name = payload.get("timezone")
        if not isinstance(current, dict) or not isinstance(timezone_name, str) or not timezone_name:
            raise WeatherUnavailableError("The weather service omitted current conditions.")
        observed_at = current.get("time")
        weather_code = current.get("weather_code")
        if not isinstance(observed_at, str) or not observed_at:
            raise WeatherUnavailableError("The weather service omitted its data time.")
        temperature = _number(current.get("temperature_2m"), "temperature")
        apparent_temperature = _number(current.get("apparent_temperature"), "apparent temperature")
        relative_humidity = _number(current.get("relative_humidity_2m"), "relative humidity")
        wind_speed = _number(current.get("wind_speed_10m"), "wind speed")
        if isinstance(weather_code, bool) or not isinstance(weather_code, int):
            raise WeatherUnavailableError("The weather response has an invalid weather code.")
        fetched_at = self._clock()

        return CurrentWeather(
            city_name=city,
            country_name=country,
            temperature_c=temperature,
            apparent_temperature_c=apparent_temperature,
            relative_humidity_percent=relative_humidity,
            weather_code=weather_code,
            wind_speed_kmh=wind_speed,
            observed_at=observed_at,
            timezone=timezone_name,
            fetched_at=fetched_at,
        )

    @staticmethod
    def _valid_coordinates(result: Mapping[str, object]) -> bool:
        try:
            latitude = _number(result.get("latitude"), "latitude")
            longitude = _number(result.get("longitude"), "longitude")
        except WeatherUnavailableError:
            return False
        return -90 <= latitude <= 90 and -180 <= longitude <= 180

    def _request(self, url: str) -> Mapping[str, object]:
        try:
            payload = self._request_json(url)
        except WeatherUnavailableError:
            raise
        except (TimeoutError, OSError, ValueError) as error:
            raise WeatherUnavailableError("The weather service could not be reached.") from error
        if not isinstance(payload, Mapping):
            raise WeatherUnavailableError("The weather service returned an invalid response.")
        if payload.get("error"):
            raise WeatherUnavailableError("The weather service rejected the request. Please retry.")
        return payload
