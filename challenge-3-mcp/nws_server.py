"""Public National Weather Service forecasts exposed over MCP stdio."""

from datetime import datetime, timezone

import httpx
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("NWS forecasts")


def forecast(latitude: float, longitude: float, hourly: bool) -> dict:
    if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
        raise ValueError("Supply valid decimal latitude and longitude.")
    headers = {"User-Agent": "AuroraBayWorkshop/1.0 (github.com/Sully93/svw-muhammad-khan)",
               "Accept": "application/geo+json"}
    with httpx.Client(headers=headers, timeout=15, follow_redirects=True) as client:
        point = client.get(f"https://api.weather.gov/points/{latitude:.4f},{longitude:.4f}")
        if point.status_code == 404:
            return {"error": "NWS has no forecast grid for these coordinates."}
        point.raise_for_status()
        props = point.json()["properties"]
        url = props.get("forecastHourly" if hourly else "forecast")
        if not url or httpx.URL(url).host != "api.weather.gov":
            return {"error": "No NWS forecast endpoint for this location."}
        response = client.get(url)
        response.raise_for_status()
    data = response.json()["properties"]
    now = datetime.now(timezone.utc)
    periods = [p for p in data["periods"] if datetime.fromisoformat(p["endTime"]) > now]
    fields = ("name", "startTime", "endTime", "temperature", "temperatureUnit",
              "windSpeed", "windDirection", "shortForecast")
    return {"source": url, "updated": data.get("updateTime") or data.get("updated"),
            "coordinates": [latitude, longitude], "time_zone": props.get("timeZone"),
            "periods": [{k: period[k] for k in fields} for period in periods[:12]]}


@mcp.tool()
def daily_forecast(latitude: float, longitude: float) -> dict:
    """Return the next NWS day and night periods for US decimal coordinates."""
    return forecast(latitude, longitude, False)


@mcp.tool()
def hourly_forecast(latitude: float, longitude: float) -> dict:
    """Return the next twelve hourly NWS periods for US decimal coordinates."""
    return forecast(latitude, longitude, True)


if __name__ == "__main__":
    mcp.run(transport="stdio")
