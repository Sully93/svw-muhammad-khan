"""Locate stations with Google BigQuery and forecast their weather with the NWS MCP server."""

import os
import sys
from pathlib import Path

from google.adk.agents import Agent
from google.adk.tools.agent_tool import AgentTool
from google.adk.tools.mcp_tool import McpToolset
from google.adk.tools.mcp_tool.mcp_session_manager import StdioConnectionParams
from mcp import StdioServerParameters

from .station_lookup import find_station

MODEL = os.getenv("WORKSHOP_MODEL", "gemini-3.8-flash")
SERVER = Path(__file__).resolve().parents[1] / "nws_server.py"


def trace_call(tool, args, tool_context, tool_response):
    """Keep the actual MCP call arguments visible in the Playground State panel."""
    tool_context.state[f"last_{tool.name}"] = dict(args)


stations = Agent(
    name="station_specialist", model=MODEL,
    description="Locate US NOAA weather stations by name or ICAO call sign using Google BigQuery.",
    instruction="Use find_station with a station name or call sign, such as KSEA. Report the matching "
    "catalog name, call sign, exact coordinates and source. If several candidates could fit "
    "the question, ask the user which one they mean. If no match exists, ask for a station or coordinates.",
    tools=[find_station],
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
