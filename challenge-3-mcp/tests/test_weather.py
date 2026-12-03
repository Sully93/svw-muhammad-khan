"""Regression test for expired periods lingering at the start of an NWS feed."""

import unittest
from unittest.mock import patch

import httpx

from nws_server import hourly_forecast


class WeatherTest(unittest.TestCase):
    def test_skips_elapsed_forecast_period(self):
        source = "https://api.weather.gov/gridpoints/SEW/124,68/forecast/hourly"
        period = {"name": "", "temperature": 47, "temperatureUnit": "F",
                  "windSpeed": "3 mph", "windDirection": "S", "shortForecast": "Light Rain"}
        periods = [
            dict(period, startTime="2000-12-03T06:00:00-08:00", endTime="2000-12-03T07:00:00-08:00"),
            dict(period, startTime="2099-12-03T07:00:00-08:00", endTime="2099-12-03T08:00:00-08:00"),
        ]

        def route(request):
            props = {"periods": periods} if str(request.url) == source else {"forecastHourly": source}
            return httpx.Response(200, json={"properties": props})

        with httpx.Client(transport=httpx.MockTransport(route)) as client:
            with patch("nws_server.httpx.Client") as factory:
                factory.return_value.__enter__.return_value = client
                result = hourly_forecast(47.61, -122.34)
        self.assertEqual(result["source"], source)
        self.assertEqual(result["periods"], periods[1:])


if __name__ == "__main__":
    unittest.main()
