"""Route storm-response requests to specialists with access to their sources."""
import os
import sys
from pathlib import Path

from google.adk.agents import Agent
from google.adk.apps import App
from google.adk.tools import google_search
from google.adk.tools.agent_tool import AgentTool
from google.adk.tools.mcp_tool import McpToolset
from google.adk.tools.mcp_tool.mcp_session_manager import StdioConnectionParams
from mcp import StdioServerParameters

from . import bulletin, weather_sources
from .maps import search_places
from .policy import search_policy

MODEL = os.getenv("WORKSHOP_MODEL", "gemini-3.8-flash")

def backend(*tools):
    return McpToolset(connection_params=StdioConnectionParams(
        server_params=StdioServerParameters(command=sys.executable,
            args=[str(Path(__file__).with_name("ads_mcp.py"))],
            env={key: os.environ[key] for key in ("ADS_BUCKET", "GOOGLE_CLOUD_PROJECT","CLOUDSDK_CONFIG",
                "GOOGLE_APPLICATION_CREDENTIALS") if key in os.environ}), timeout=30),
        tool_filter=list(tools))


def specialist(name, description, instructions, tools, **callbacks):
    return AgentTool(agent=Agent(name=name, model=MODEL, description=description,
        instruction=instructions, tools=tools, **callbacks))


dispatch = specialist("field_dispatch", "Plow availability and dispatch recommendations.",
    "Read unit_status and road_status for supplied IDs and retrieve dispatch policy. "
    "Use only returned records. Report timestamp and policy ID. Recommendations only.",
    [backend("unit_status", "road_status"), search_policy])
roads = specialist("road_status_agent", "Road log, closure, reopening and road procedures.",
    "Read road_status for the supplied ID and retrieve closure policy. Include as_of, source and "
    "policy ID. Unknown ID means no verified status. Never infer reopening.",
    [backend("road_status"), search_policy])
comms = specialist("public_communications", "Draft a public bulletin for an exercise segment.",
    "For a bulletin, call public_road_status for each requested segment and search_policy "
    "with COMMS-03. The public record and retrieved procedure supply the fields for the notice.",
    [backend("public_road_status"), search_policy], before_agent_callback=bulletin.begin_bulletin,
    after_tool_callback=bulletin.remember_source, after_model_callback=bulletin.public_writer_output)
weather = specialist("current_conditions", "Search for current real-world conditions.",
    "Use Google Search and prioritize weather.gov or official Alaska sources. Report the location, "
    "valid date/time and a source link. If current information is unavailable say so. "
    "Never infer exercise road status.", [google_search], after_model_callback=weather_sources.capture)
maps = specialist("maps_lookup", "Find a named real place with Google Maps MCP.",
    "Use search_places. Return the matched place and Maps link from its response. "
    "Report service errors without guessing.", [search_places])
root_agent = Agent(name="snow_operations", model=MODEL, description="ADS storm exercise operator desk",
    instruction="For questions about a policy itself, use search_policy directly with the exact "
    "policy ID when supplied, or topic words otherwise. Cite the returned passage. "
    "For an operational request, before calling tools, check that an exercise road or bulletin request includes a "
    "segment identifier from the operator in this conversation. If missing, immediately ask which "
    "segment they mean and end the turn. Never choose a default ID. For the public bulletin itself use only "
    "public_communications. For mixed requests call the separate operator specialists as well. Keep the separately requested internal answer above the public bulletin. Exclude fleet IDs from the public bulletin. "
    "Route every fully specified operational question to the appropriate specialist tools. For multi-part "
    "requests call each relevant specialist. For exercise segments use field_dispatch, road_status_agent "
    "or public_communications. For current real weather use current_conditions. For a real place or "
    "map use maps_lookup. Keep exercise log facts separate from real-world conditions. Preserve source "
    "links, timestamps and policy IDs. Ask for missing segment or unit IDs. Never dispatch, reopen or "
    "publish. If a source fails, identify the gap without inventing facts.",
    tools=[dispatch, roads, comms, weather, maps, search_policy],
    before_agent_callback=weather_sources.begin_turn,
    after_model_callback=[bulletin.root_public_output, weather_sources.cite])
app = App(root_agent=root_agent, name="app")
