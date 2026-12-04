# Challenge 3 · Airport station forecasts with MCP

Ask the agent to find a US airport station by name or ICAO code and give its forecast. The ADK root routes requests to two specialists. A forecast for a named airport starts with its catalog coordinates. If the user already supplies coordinates, the weather specialist can answer directly.

| Specialist | Source | Implementation |
| --- | --- | --- |
| Station lookup | NOAA GSOD public station catalog in BigQuery | An ADK `McpToolset` connects to Google's hosted BigQuery MCP server over Streamable HTTP and exposes only `execute_sql_readonly`. A `before_tool_callback` replaces whatever SQL the model writes with a fixed table, projection, filter and five-row limit. |
| Weather | National Weather Service | A Python FastMCP subprocess exposes `daily_forecast` and `hourly_forecast` over stdio. It returns unexpired periods with local timestamps, units and the source URL. |

Slides 37–38 require one Google-provided MCP server and one custom server. The reference pairs Google Maps with NWS. We chose BigQuery because the student could query the public catalog, and the local student credential received HTTP 403 for Maps place searches. The Google MCP input schema accepts SQL text, so our [station lookup guard](weather_stations/station_lookup.py) takes only the station name or call sign from the model's call and encodes it into the fixed query. Rejected or failed calls return an explicit error that the specialist reports. The [root agent](weather_stations/agent.py) keeps the two calls sequential when the weather lookup needs station coordinates. [NWS server](nws_server.py) · [ADK MCP tools](https://adk.dev/tools-custom/mcp-tools/) · [Google BigQuery MCP](https://docs.cloud.google.com/bigquery/docs/use-bigquery-mcp)

## Reproduce

From this directory, use Python 3.11–3.13, `uv`, and gcloud with the workshop student signed in for both the CLI and Application Default Credentials. Select the assigned lab project first. If the lab uses an isolated `CLOUDSDK_CONFIG`, keep it set in this shell.

```sh
export GOOGLE_CLOUD_PROJECT="$(gcloud config get-value project)"
export GOOGLE_CLOUD_LOCATION=global GOOGLE_GENAI_USE_VERTEXAI=true
gcloud services enable bigquery.googleapis.com aiplatform.googleapis.com --project="$GOOGLE_CLOUD_PROJECT"
uv sync --frozen
uv run --frozen python -m unittest discover -s tests -v
uv run --frozen adk web
```

The agent defaults to Gemini 3.8 Flash. To reproduce the later quota-fallback run, set `export WORKSHOP_MODEL=gemini-3.5-flash` before starting the Playground. Select **weather_stations** in the Playground. Ask “Find KSEA and give its next hourly forecast with the local time and source.” In the State view, compare the station coordinates with `last_hourly_forecast`. To test the direct route, start a fresh session and ask for a day/night forecast at 47.444, −122.314. Forecast values change over time.

## Verification

On 2026-12-03 the current implementation ran against the lab project with Gemini 3.5 Flash. KSEA resolved through the hosted BigQuery tool to Seattle-Tacoma International, and the root passed 47.444, −122.314 to the NWS hourly tool. “Springfield airport” returned several candidates and the root relayed the question instead of choosing one. A coordinate-only request went straight to the daily forecast. In a project where the caller lacked BigQuery permission, the specialist reported that the lookup failed and the turn ended normally. Seven offline tests cover expired periods, invalid names, the fixed query boundary, model-written SQL and failure results. [Unit tests](tests/)

The station lookup and coordinate-only screenshots show the current implementation in the Playground. The combined-forecast screenshot predates the `McpToolset` wiring and shows the same route. The lab returned HTTP 429 when we tried to recapture it, and the runner trace above covers that path on the current code. [Station lookup](evidence/station-lookup.jpg) · [Coordinate-only forecast](evidence/hourly-weather.jpg) · [Combined forecast, earlier wiring](evidence/station-forecast.jpg)

Earlier runs used a hand-written MCP client for the same fixed query. Their results remain for comparison. An independent NWS read confirmed the reported 11:00 PST hourly temperature and conditions (44°F, light rain) and all 12 day/night estimates. [Earlier handoff](evidence/station-handoff.json) · [Earlier results and tool arguments](evidence/revalidation.json)
