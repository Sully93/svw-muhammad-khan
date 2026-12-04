"""Constrain Google's hosted BigQuery MCP tool to one read-only NOAA station lookup."""

import base64
import json
import os
import re

import google.auth
from google.adk.tools.mcp_tool import McpToolset
from google.adk.tools.mcp_tool.mcp_session_manager import StreamableHTTPConnectionParams
from google.auth.transport.requests import Request

ENDPOINT = "https://bigquery.googleapis.com/mcp"
TOOL = "execute_sql_readonly"
TABLE = "bigquery-public-data.noaa_gsod.stations"
FIELDS = ("name", "call", "usaf", "lat", "lon")
LITERAL = re.compile(r"'((?:[^'\\]|\\.|'')*)'")


def bigquery_headers(_context=None) -> dict[str, str]:
    """Authorize each MCP session with Application Default Credentials."""
    try:
        credentials, project = google.auth.default(scopes=["https://www.googleapis.com/auth/cloud-platform"])
        credentials.refresh(Request())
    except Exception:  # the server then rejects the call and the specialist reports it
        return {}
    return {"Authorization": f"Bearer {credentials.token}",
            "X-Goog-User-Project": os.environ.get("GOOGLE_CLOUD_PROJECT") or project or ""}


def bigquery_toolset() -> McpToolset:
    """Google's hosted BigQuery MCP server, limited to its read-only SQL tool."""
    return McpToolset(
        connection_params=StreamableHTTPConnectionParams(url=ENDPOINT, timeout=30),
        header_provider=bigquery_headers, tool_filter=[TOOL])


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


def requested_station(query: str) -> str:
    """Take the station name or call sign from the model's query, ignoring its SQL."""
    literals = [re.sub(r"''|\\'", "'", text).strip("% ") for text in LITERAL.findall(query)]
    literals = [text for text in literals if text and text.upper() != "US"]
    return literals[0] if literals else query


def fixed_query(tool, args, tool_context):
    """Send the fixed catalog lookup whatever SQL the model wrote."""
    try:
        query = station_query(requested_station(str(args.get("query", ""))))
    except ValueError as error:
        return {"source": TABLE, "error": str(error)}
    args.clear()
    args.update({"projectId": os.environ["GOOGLE_CLOUD_PROJECT"], "query": query})
    tool_context.state[f"last_{TOOL}"] = dict(args)


def station_rows(tool, args, tool_context, tool_response):
    """Return catalog rows in a small typed shape, or an explicit failure."""
    result = tool_response if isinstance(tool_response, dict) else {}
    if result.get("source") == TABLE:  # already answered by fixed_query
        return None
    failure = {"source": TABLE, "error": "BigQuery could not complete the station lookup."}
    if result.get("error") or result.get("isError") or result.get("is_error"):
        return failure
    try:
        page = result.get("structuredContent") or json.loads(result["content"][0]["text"])
    except (KeyError, IndexError, TypeError, ValueError):
        return failure
    if not page.get("jobComplete"):
        return {"source": TABLE, "error": "The station lookup did not complete in time."}
    matches = [dict(zip(FIELDS, (cell["v"] for cell in row["f"]), strict=True))
               for row in page.get("rows", [])]
    return {"source": TABLE, "matches": matches}


def lookup_failed(tool, args, tool_context, error):
    """A rejected or interrupted MCP call becomes a result the specialist can report."""
    return {"source": TABLE, "error": "BigQuery could not complete the station lookup."}
