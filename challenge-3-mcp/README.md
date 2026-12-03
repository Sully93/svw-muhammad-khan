# Challenge 3 · Airport station lookup and weather with MCP

Ask for a US airport weather station, an hourly forecast at coordinates, or a forecast at a station identified by its call sign. The ADK root delegates station lookup to a specialist backed by Google’s hosted BigQuery MCP server. A second specialist calls the custom Python NWS MCP server to retrieve live forecasts. For a combined request, the root passes the catalog coordinates to the weather specialist.

| Specialist | MCP transport | Tools |
|---|---|---|
| Station lookup | Streamable HTTP to the Google BigQuery MCP endpoint | `execute_sql_readonly` queries the NOAA GSOD stations table |
| Weather | stdio to `nws_server.py` using the project interpreter | `daily_forecast` and `hourly_forecast` |

NWS forecasts include local period timestamps, temperature units, conditions, and the originating forecast URL. The server skips elapsed periods. The State view shows the last arguments for each MCP tool called.

## Run in Agent Playground

Use the workshop student identity for both gcloud and Application Default Credentials. Select the assigned project. If using an isolated gcloud configuration, export its CLOUDSDK_CONFIG in the same shell.

```sh
export GOOGLE_CLOUD_PROJECT="$(gcloud config get-value project)"
export GOOGLE_CLOUD_LOCATION=global
export GOOGLE_GENAI_USE_VERTEXAI=true
gcloud services enable bigquery.googleapis.com aiplatform.googleapis.com
uv sync --locked
uv run adk web
```

Select **weather_stations**. The station specialist accepts one name or ICAO code. Python fixes the query structure, table, projection, and five-row limit before invoking the hosted read-only MCP tool. The MCP schema accepts SQL text, so the lookup encodes the station value as a literal. The Google-hosted server uses a refreshed student OAuth header and the lab quota project. The public NWS API takes no credential. Run the elapsed-period regression with `uv run python -m unittest discover -s tests`.

## Workshop implementation choice

Slides 37–38 require a Google-provided MCP server and a custom MCP server. The example uses Google Maps. In this project the student could list Maps tools but place lookup returned HTTP 403 for insufficient OAuth scope. The student also lacked permission to create a Maps-only API key or obtain a scoped token for the Qwiklabs service account. BigQuery fulfills the Google-hosted role using existing student permission and provides coordinates appropriate for an airport forecast.

[ADK MCP toolsets](https://adk.dev/tools-custom/mcp-tools/) · [Google BigQuery MCP server](https://docs.cloud.google.com/bigquery/docs/use-bigquery-mcp) · [NWS API](https://www.weather.gov/documentation/services-web-api)

## Review against slides 37–38

Tested December 3, 2026 in the workshop project with ADK 2.11.0 and Gemini 3.8 Flash.

| Requirement | Observed result |
|---|---|
| Custom MCP server with multiple Python functions | A stdio MCP client initialized the server, listed both tools, and called each against NWS. Invalid latitude returned an MCP tool error. The coordinate-only Playground test called the hourly tool and returned 47°F at 07:00 PST and 46°F at 08:00 PST, matching the service. [Hourly test](evidence/hourly-weather.jpg) |
| Existing Google MCP server and a specialist | The station specialist called the hosted BigQuery read-only SQL tool. A separate MCP query confirmed Seattle-Tacoma International, call sign KSEA, USAF ID 727930 and coordinates (47.444, -122.314). [Station lookup](evidence/station-lookup.jpg) |
| Root routing and cross-server handoff | The combined session visited the station specialist first. Its coordinates matched the recorded arguments to the custom daily tool. The December 4 daytime result agreed with NWS grid SEW/124,60: mostly cloudy, high 48°F. [Combined run](evidence/station-forecast.jpg) |

During review, the hourly API response included an already elapsed period. The custom server now filters on the period end timestamp. The offline regression and the live Playground retest both passed.

### Station query review

The three Playground screenshots above record the original implementation, where the station specialist composed SQL. In the revised implementation the model supplies only a station name or ICAO code to `find_station`. The fixed query calls the same Google BigQuery MCP tool. An ADK runner retest verified the two-hop forecast. KSEA and Seattle-Tacoma both resolved to 47.444, −122.314, and an unknown station returned no matches. The root passed those coordinates to the hourly tool, and NWS returned HTTP 200. All three offline tests passed. [Revised station lookup and forecast evidence](evidence/station-handoff.json)
