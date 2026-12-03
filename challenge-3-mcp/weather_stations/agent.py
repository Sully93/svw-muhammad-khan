"""Locate stations with Google BigQuery and forecast their weather with the NWS MCP server."""

import os
import sys
from pathlib import Path

import google.auth
from google.auth.transport.requests import Request
from google.adk.agents import Agent
from google.adk.tools.agent_tool import AgentTool
from google.adk.tools.mcp_tool import McpToolset
from google.adk.tools.mcp_tool.mcp_session_manager import (
    StdioConnectionParams,
    StreamableHTTPConnectionParams,
)
from mcp import StdioServerParameters

MODEL = os.getenv("WORKSHOP_MODEL", "gemini-3.8-flash")
PROJECT = os.environ["GOOGLE_CLOUD_PROJECT"]
credentials, _ = google.auth.default()
SERVER = Path(__file__).resolve().parents[1] / "nws_server.py"


def bigquery_headers(context):
    headers = {"X-Goog-User-Project": PROJECT}
    credentials.before_request(Request(), "POST", "https://bigquery.googleapis.com/mcp", headers)
    return headers


def trace_call(tool, args, tool_context, tool_response):
    """Keep the actual MCP call arguments visible in the Playground State panel."""
    tool_context.state[f"last_{tool.name}"] = dict(args)


stations = Agent(
    name="station_specialist", model=MODEL,
    description="Locate US NOAA weather stations by name or ICAO call sign using Google BigQuery.",
    instruction=f"Use execute_sql_readonly with projectId={PROJECT}. Read only "
    "`bigquery-public-data.noaa_gsod.stations`. Select name, call, usaf, lat, lon. "
    "Filter by the requested call sign or station name and country='US', exclude null coordinates, "
    "order by `end` descending and limit to five. Return the catalog name, call sign, exact decimal "
    "coordinates and the table name. If no identifiable match exists, ask for a station or coordinates.",
    tools=[McpToolset(connection_params=StreamableHTTPConnectionParams(
        url="https://bigquery.googleapis.com/mcp", timeout=30),
        header_provider=bigquery_headers, tool_filter=["execute_sql_readonly"])],
    after_tool_callback=trace_call,
)
weather = Agent(
    name="weather_specialist", model=MODEL,
    description="Get National Weather Service day/night or hourly forecasts for US decimal coordinates.",
    instruction="For coordinates, call daily_forecast or hourly_forecast as requested. "
    "Return only matching periods with local dates, temperatures, units and conditions. "
    "Include the source URL. If the tool fails, report the reason without estimating.",
    tools=[McpToolset(connection_params=StdioConnectionParams(
        server_params=StdioServerParameters(command=sys.executable, args=[str(SERVER)]),
        timeout=30), tool_filter=["daily_forecast", "hourly_forecast"])],
    after_tool_callback=trace_call,
)
root_agent = Agent(
    name="visitor_assistant", model=MODEL,
    instruction="Use station_specialist for named stations and airport call signs. For coordinates supplied by the user, "
    "send forecast questions straight to weather_specialist. For weather at a named station, "
    "first obtain coordinates from station_specialist and pass those exact coordinates to "
    "weather_specialist. Stop if the place cannot be resolved. Return a concise response, "
    "local dates, units, and source links. Only report data returned by the tools this turn.",
    tools=[AgentTool(agent=stations), AgentTool(agent=weather)],
)
