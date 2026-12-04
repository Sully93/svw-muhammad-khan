"""Locate stations with Google BigQuery and forecast their weather with the NWS MCP server."""

import os
import sys
from pathlib import Path

from google.adk.agents import Agent
from google.adk.models import Gemini
from google.adk.tools.agent_tool import AgentTool
from google.adk.tools.mcp_tool import McpToolset
from google.adk.tools.mcp_tool.mcp_session_manager import StdioConnectionParams
from google.genai import types
from mcp import StdioServerParameters

from .station_lookup import bigquery_toolset, fixed_query, lookup_failed, station_rows

MODEL = os.getenv("WORKSHOP_MODEL", "gemini-3.8-flash")
SERVER = Path(__file__).resolve().parents[1] / "nws_server.py"


def model():
    # The lab endpoints return HTTP 429 in bursts of up to a minute. Back off before failing the turn.
    return Gemini(model=MODEL, retry_options=types.HttpRetryOptions(
        attempts=6, initial_delay=2, max_delay=30, http_status_codes=[429, 500, 503]))


def trace_call(tool, args, tool_context, tool_response):
    """Keep the actual MCP call arguments visible in the Playground State panel."""
    tool_context.state[f"last_{tool.name}"] = dict(args)


stations = Agent(
    name="station_specialist", model=model(),
    description="Locate US NOAA weather stations by name or ICAO call sign using Google BigQuery.",
    instruction="Call execute_sql_readonly once with the station name or call sign as a single-quoted "
    "literal, for example SELECT 'KSEA'. The application replaces your SQL with its fixed NOAA "
    "catalog lookup and returns the matches. Report the matching catalog name, call sign, exact "
    "coordinates and source. If several different places could fit the question, ask the user "
    "which one they mean. If no match exists, ask for a station or coordinates. If the result "
    "has an error, report that the lookup failed.",
    tools=[bigquery_toolset()],
    before_tool_callback=fixed_query, after_tool_callback=station_rows,
    on_tool_error_callback=lookup_failed,
)
weather = Agent(
    name="weather_specialist", model=model(),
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
    name="visitor_assistant", model=model(),
    instruction="Use station_specialist for named stations and airport call signs. For coordinates supplied by the user, "
    "send forecast questions straight to weather_specialist. For weather at a named station, "
    "first obtain coordinates from station_specialist and pass those exact coordinates to "
    "weather_specialist. If station_specialist names several different places or asks which one "
    "is meant, relay that question and stop. Never choose a candidate yourself. Stop if the place "
    "cannot be resolved or the lookup failed. Return a concise response, "
    "local dates, units, and source links. Only report data returned by the tools this turn.",
    tools=[AgentTool(agent=stations), AgentTool(agent=weather)],
)
