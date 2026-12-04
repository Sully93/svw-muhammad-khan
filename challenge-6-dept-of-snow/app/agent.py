"""Route storm-response requests to specialists with access to their sources."""
import os
import sys
from pathlib import Path

from google.adk.agents import Agent
from google.adk.apps import App
from google.adk.models import Gemini
from google.adk.tools import google_search
from google.adk.tools.agent_tool import AgentTool
from google.adk.tools.mcp_tool import McpToolset
from google.adk.tools.mcp_tool.mcp_session_manager import StdioConnectionParams
from google.genai import types
from mcp import StdioServerParameters

from . import bulletin, links, maps, weather_sources
from .policy import search_policy

MODEL = os.getenv("WORKSHOP_MODEL", "gemini-3.8-flash")
# The lab endpoints return HTTP 429 in bursts of up to a minute. Back off before failing the turn.
RETRY = types.HttpRetryOptions(attempts=6, initial_delay=2, max_delay=30,
                               http_status_codes=[429, 500, 503])
OUTAGE = ("A tool result with available=false or an error means that source failed. Say the source "
          "could not be read. Never describe a failed read as a missing or unknown ID.")


def model():
    return Gemini(model=MODEL, retry_options=RETRY)


def backend(*tools):
    """ADS operations log, served by the stdio MCP server in ads_mcp.py."""
    return McpToolset(connection_params=StdioConnectionParams(
        server_params=StdioServerParameters(command=sys.executable,
            args=[str(Path(__file__).with_name("ads_mcp.py"))],
            env={key: os.environ[key] for key in ("ADS_BUCKET", "GOOGLE_CLOUD_PROJECT","CLOUDSDK_CONFIG",
                "GOOGLE_APPLICATION_CREDENTIALS") if key in os.environ}), timeout=30),
        tool_filter=list(tools))


def specialist(name, description, instructions, tools, **callbacks):
    return AgentTool(agent=Agent(name=name, model=model(), description=description,
        instruction=instructions, tools=tools, **callbacks))


dispatch = specialist("field_dispatch", "Plow availability and dispatch recommendations.",
    "For named IDs read unit_status and road_status. When the operator asks which plows are free "
    "and names no unit, call available_units. Never guess an ID. Retrieve dispatch policy with "
    "search_policy. Use only returned records. Report timestamp and policy ID. Recommendations only. "
    + OUTAGE, [backend("unit_status", "road_status", "available_units"), search_policy])
roads = specialist("road_status_agent", "Road log, closure, reopening and road procedures.",
    "Read road_status for the supplied ID and retrieve closure policy with search_policy. "
    "Include as_of, source and policy ID. found=false means the ID is not in the log, so it has "
    "no verified status. Never infer reopening. " + OUTAGE,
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
places = specialist("maps_lookup", "Find a named real place with Google Maps MCP.",
    "Call search_places for the named place. Return the matched place and the Maps link from "
    "its response. Use only what the tool returned.", [maps.maps_toolset()],
    before_agent_callback=maps.begin_lookup, before_tool_callback=maps.one_result,
    after_tool_callback=maps.record_result, on_tool_error_callback=maps.record_error,
    after_model_callback=maps.verified_answer)


def operator_answer(callback_context, llm_response):
    """Publish verified bulletin text, tool-returned links and this turn's weather sources."""
    routed = bulletin.root_public_output(callback_context, llm_response)
    if routed is not None:
        return routed
    sources = callback_context.state.get(weather_sources.SOURCES) or {}
    cleaned = links.scrub(callback_context, llm_response, extra=sources)
    cited = weather_sources.cite(callback_context, cleaned or llm_response)
    return cited or cleaned


root_agent = Agent(name="snow_operations", model=model(), description="ADS storm exercise operator desk",
    instruction="For questions about a policy or what a procedure requires, use search_policy directly with the exact "
    "policy ID when supplied, or topic words otherwise. Cite the returned passage. "
    "For an operational request, before calling tools, check that an exercise road or bulletin request includes a "
    "segment identifier from the operator in this conversation. If missing, immediately ask which "
    "segment they mean and end the turn. Never choose a default ID. Asking which plows are available "
    "needs no ID. For the public bulletin itself use only "
    "public_communications. For mixed requests call the separate operator specialists as well. Keep the separately requested internal answer above the public bulletin. Exclude fleet IDs from the public bulletin. "
    "Route every fully specified operational question to the appropriate specialist tools. For multi-part "
    "requests call each relevant specialist. For exercise segments use field_dispatch, road_status_agent "
    "or public_communications. For current real weather use current_conditions. For a real place or "
    "map use maps_lookup. Keep exercise log facts separate from real-world conditions. Preserve source "
    "links, timestamps and policy IDs. Ask for missing segment or unit IDs. Never dispatch, reopen or "
    "publish. If a source fails or a specialist reports it unavailable, say which source failed and "
    "give no facts for it. Never add an address, coordinate, link or URL that a tool did not return.",
    tools=[dispatch, roads, comms, weather, places, search_policy],
    before_agent_callback=weather_sources.begin_turn,
    after_model_callback=operator_answer)
app = App(root_agent=root_agent, name="app")
