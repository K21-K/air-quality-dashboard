from datetime import UTC, datetime, timedelta
from urllib.error import URLError
from urllib.parse import parse_qs, urlparse

import pytest

from air_quality_index.weather import (
    CurrentWeather,
    OpenMeteoWeatherService,
    WeatherUnavailableError,
)
from air_quality_index.weather_display import format_weather_details


def _location(name="Example City", country="Exampleland", country_code="EX", **overrides):
    result = {
        "name": name,
        "country": country,
        "country_code": country_code,
        "latitude": 12.5,
        "longitude": -45.25,
    }
    result.update(overrides)
    return result


def _forecast():
    return {
        "timezone": "Etc/GMT+3",
        "current": {
            "time": "2025-02-03T12:15",
            "temperature_2m": 23.4,
            "apparent_temperature": 25.1,
            "relative_humidity_2m": 61,
            "weather_code": 2,
            "wind_speed_10m": 13.7,
        },
    }


def _service_for(responses, clock=None):
    requested_urls = []

    def request_json(url):
        requested_urls.append(url)
        result = responses.pop(0)
        if isinstance(result, Exception):
            raise result
        return result

    service = OpenMeteoWeatherService(request_json=request_json, clock=clock)
    return service, requested_urls


def test_get_current_parses_conditions_and_uses_auto_timezone_units():
    service, urls = _service_for(
        [{"results": [_location()]}, _forecast()],
        clock=lambda: datetime(2025, 2, 3, 12, 20, tzinfo=UTC),
    )

    weather = service.get_current("Example City", "Exampleland")
    forecast_query = parse_qs(urlparse(urls[1]).query)

    assert weather.temperature_c == 23.4
    assert weather.apparent_temperature_c == 25.1
    assert weather.relative_humidity_percent == 61.0
    assert weather.weather_code == 2
    assert weather.wind_speed_kmh == 13.7
    assert weather.observed_at == "2025-02-03T12:15"
    assert weather.timezone == "Etc/GMT+3"
    assert weather.fetched_at == datetime(2025, 2, 3, 12, 20, tzinfo=UTC)
    assert parse_qs(urlparse(urls[0]).query)["name"] == ["Example City, Exampleland"]
    assert forecast_query["timezone"] == ["auto"]
    assert forecast_query["temperature_unit"] == ["celsius"]
    assert forecast_query["wind_speed_unit"] == ["kmh"]
    assert forecast_query["current"] == [
        "temperature_2m,apparent_temperature,relative_humidity_2m,weather_code,wind_speed_10m"
    ]


def test_location_match_is_case_insensitive_and_supports_country_aliases():
    service, _urls = _service_for(
        [
            {
                "results": [
                    _location(
                        name="Praskoveya",
                        country="Russia",
                        country_code="RU",
                    )
                ]
            },
            _forecast(),
        ]
    )

    result = service.get_current(" praskoveya ", "Russian Federation")

    assert result.city_name == "praskoveya"
    assert result.country_name == "Russian Federation"


@pytest.mark.parametrize(
    "results",
    [
        [],
        [_location(name="Example City", country="Otherland", country_code="OT")],
        [_location(name="Example City, Exampleland")],
    ],
)
def test_get_current_rejects_missing_exact_location(results):
    service, _urls = _service_for([{"results": results}])

    with pytest.raises(WeatherUnavailableError, match="No exact city and country"):
        service.get_current("Example City", "Exampleland")


def test_get_current_rejects_ambiguous_exact_location():
    service, _urls = _service_for(
        [
            {
                "results": [
                    _location(),
                    _location(latitude=12.6, longitude=-45.3),
                ]
            }
        ]
    )

    with pytest.raises(WeatherUnavailableError, match="more than one location"):
        service.get_current("Example City", "Exampleland")


@pytest.mark.parametrize("error", [TimeoutError("timed out"), URLError("offline")])
def test_get_current_reports_network_errors(error):
    service, _urls = _service_for([error])

    with pytest.raises(WeatherUnavailableError, match="could not be reached"):
        service.get_current("Example City", "Exampleland")


def test_get_current_reports_malformed_forecast_values():
    malformed = _forecast()
    malformed["current"]["temperature_2m"] = "not a number"
    service, _urls = _service_for([{"results": [_location()]}, malformed])

    with pytest.raises(WeatherUnavailableError, match="invalid temperature"):
        service.get_current("Example City", "Exampleland")


def test_get_current_reports_missing_forecast_fields():
    service, _urls = _service_for(
        [{"results": [_location()]}, {"timezone": "Etc/GMT+3", "current": {"time": "now"}}]
    )

    with pytest.raises(WeatherUnavailableError, match="invalid temperature"):
        service.get_current("Example City", "Exampleland")


def test_retrieved_time_is_captured_after_forecast_response():
    times = [datetime(2025, 2, 3, 12, 0, tzinfo=UTC)]

    def request_json(url):
        if "geocoding-api" in url:
            return {"results": [_location()]}
        times[0] = datetime(2025, 2, 3, 12, 4, tzinfo=UTC)
        return _forecast()

    service = OpenMeteoWeatherService(request_json=request_json, clock=lambda: times[0])

    weather = service.get_current("Example City", "Exampleland")

    assert weather.fetched_at == datetime(2025, 2, 3, 12, 4, tzinfo=UTC)


def test_provider_rejection_does_not_expose_raw_error_text():
    service, _urls = _service_for(
        [{"error": True, "reason": "internal detail that should not be displayed"}]
    )

    with pytest.raises(WeatherUnavailableError, match="rejected the request") as error:
        service.get_current("Example City", "Exampleland")

    assert "internal detail" not in str(error.value)


def test_success_is_cached_for_ten_minutes_and_refreshed_after_expiry():
    times = [datetime(2025, 2, 3, 12, 0, tzinfo=UTC)]

    def clock():
        return times[0]

    responses = [
        {"results": [_location()]},
        _forecast(),
        {"results": [_location()]},
        _forecast(),
    ]
    service, urls = _service_for(responses, clock=clock)

    first = service.get_current("Example City", "Exampleland")
    times[0] += timedelta(minutes=9, seconds=59)
    cached = service.get_current("Example City", "Exampleland")
    times[0] += timedelta(seconds=1)
    refreshed = service.get_current("Example City", "Exampleland")

    assert cached is first
    assert refreshed is not first
    assert len(urls) == 4


def test_failed_request_is_not_cached():
    service, urls = _service_for([TimeoutError("offline"), {"results": [_location()]}, _forecast()])

    with pytest.raises(WeatherUnavailableError):
        service.get_current("Example City", "Exampleland")
    weather = service.get_current("Example City", "Exampleland")

    assert weather.city_name == "Example City"
    assert len(urls) == 3


def test_empty_city_or_country_is_rejected_before_network_request():
    service, urls = _service_for([])

    with pytest.raises(WeatherUnavailableError, match="required"):
        service.get_current("", "Exampleland")
    with pytest.raises(WeatherUnavailableError, match="required"):
        service.get_current("Example City", "")

    assert urls == []


def test_weather_details_include_conditions_and_both_times():
    weather = CurrentWeather(
        city_name="Example City",
        country_name="Exampleland",
        temperature_c=23.4,
        apparent_temperature_c=25.1,
        relative_humidity_percent=61,
        weather_code=2,
        wind_speed_kmh=13.7,
        observed_at="2025-02-03T12:15",
        timezone="Etc/GMT+3",
        fetched_at=datetime(2025, 2, 3, 12, 20, tzinfo=UTC),
    )

    details = format_weather_details(weather)

    assert "Temperature: 23.4 °C" in details
    assert "Feels like: 25.1 °C" in details
    assert "Humidity: 61%" in details
    assert "Conditions: Partly cloudy" in details
    assert "Wind: 13.7 km/h" in details
    assert "Model data time: 2025-02-03T12:15 (Etc/GMT+3)" in details
    assert "Retrieved:" in details
