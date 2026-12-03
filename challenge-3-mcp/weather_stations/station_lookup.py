"""Look up US NOAA stations through Google's hosted, read-only BigQuery MCP tool."""

import base64
import json
import os

import google.auth
from google.auth.transport.requests import Request
from google.adk.tools import ToolContext
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

ENDPOINT = "https://bigquery.googleapis.com/mcp"
TABLE = "bigquery-public-data.noaa_gsod.stations"


def station_query(station: str) -> str:
    term = station.strip()
    if not 2 <= len(term) <= 100 or not any(c.isalnum() for c in term):
        raise ValueError("Provide a station name or ICAO call sign between 2 and 100 characters.")
    # The hosted MCP schema accepts SQL text, with no queryParameters field.
    # Encode only the literal value; the table, fields and SQL structure are fixed.
    encoded = base64.b64encode(term.encode("utf-8")).decode("ascii")
    return rf"""
        WITH requested AS (SELECT UPPER(CAST(FROM_BASE64('{encoded}') AS STRING)) AS term)
        SELECT name, call, usaf, lat, lon
        FROM `{TABLE}` CROSS JOIN requested
        WHERE country = 'US' AND lat IS NOT NULL AND lon IS NOT NULL
          AND (UPPER(TRIM(call)) = term
               OR STRPOS(REGEXP_REPLACE(UPPER(name), r'[^\p{{L}}\p{{N}}]+', ' '),
                         REGEXP_REPLACE(term, r'[^\p{{L}}\p{{N}}]+', ' ')) > 0)
        ORDER BY IF(UPPER(TRIM(call)) = term, 0, 1), `end` DESC
        LIMIT 5
    """.strip()


async def find_station(station: str, tool_context: ToolContext) -> dict:
    """Find a US NOAA weather station by its catalog name or ICAO call sign."""
    try:
        query = station_query(station)
    except ValueError as error:
        return {"error": str(error)}
    project = os.environ["GOOGLE_CLOUD_PROJECT"]
    headers = {"X-Goog-User-Project": project}
    credentials, _ = google.auth.default()
    credentials.before_request(Request(), "POST", ENDPOINT, headers)
    arguments = {"projectId": project, "query": query}
    async with streamablehttp_client(ENDPOINT, headers=headers) as (read, write, _):
        async with ClientSession(read, write) as client:
            await client.initialize()
            result = await client.call_tool("execute_sql_readonly", arguments)
    tool_context.state["last_execute_sql_readonly"] = arguments
    if result.isError:
        return {"source": TABLE, "error": "BigQuery could not complete the station lookup."}
    page = json.loads(result.content[0].text)
    if not page.get("jobComplete"):
        return {"source": TABLE, "error": "The station lookup did not complete in time."}
    fields = ("name", "call", "usaf", "lat", "lon")
    matches = [
        dict(zip(fields, (cell["v"] for cell in row["f"]), strict=True))
        for row in page.get("rows", [])
    ]
    return {"source": TABLE, "matches": matches}
