"""Format current weather values for the desktop app."""

from __future__ import annotations

from .weather import CurrentWeather

WEATHER_DESCRIPTIONS = {
    0: "Clear sky",
    1: "Mainly clear",
    2: "Partly cloudy",
    3: "Overcast",
    45: "Fog",
    48: "Depositing rime fog",
    51: "Light drizzle",
    53: "Moderate drizzle",
    55: "Dense drizzle",
    56: "Light freezing drizzle",
    57: "Dense freezing drizzle",
    61: "Slight rain",
    63: "Moderate rain",
    65: "Heavy rain",
    66: "Light freezing rain",
    67: "Heavy freezing rain",
    71: "Slight snow",
    73: "Moderate snow",
    75: "Heavy snow",
    77: "Snow grains",
    80: "Slight rain showers",
    81: "Moderate rain showers",
    82: "Violent rain showers",
    85: "Slight snow showers",
    86: "Heavy snow showers",
    95: "Thunderstorm",
    96: "Thunderstorm with slight hail",
    99: "Thunderstorm with heavy hail",
}


def format_weather_details(weather: CurrentWeather) -> str:
    """Format the current conditions and both provider and retrieval times."""
    description = WEATHER_DESCRIPTIONS.get(weather.weather_code, "Unknown conditions")
    retrieved_at = weather.fetched_at.astimezone().strftime("%Y-%m-%d %H:%M %Z")
    return (
        f"Temperature: {weather.temperature_c:.1f} °C\n"
        f"Feels like: {weather.apparent_temperature_c:.1f} °C\n"
        f"Humidity: {weather.relative_humidity_percent:.0f}%\n"
        f"Conditions: {description}\n"
        f"Wind: {weather.wind_speed_kmh:.1f} km/h\n\n"
        f"Model data time: {weather.observed_at} ({weather.timezone})\n"
        f"Retrieved: {retrieved_at}"
    )
