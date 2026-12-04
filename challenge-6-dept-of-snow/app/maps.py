"""Connect the place specialist to Google's hosted Maps MCP server."""
import os

import google.auth
from google.adk.models.llm_response import LlmResponse
from google.adk.tools.mcp_tool import McpToolset
from google.adk.tools.mcp_tool.mcp_session_manager import StreamableHTTPConnectionParams
from google.auth.transport.requests import Request
from google.genai import types

MAPS = "https://mapstools.googleapis.com/mcp"
SCOPE = "https://www.googleapis.com/auth/maps-platform.mapstools"
EVIDENCE = "maps_lookup_evidence"
UNAVAILABLE = ("MAPS UNAVAILABLE: Google Maps did not return a verified place for this request. "
               "Report that the lookup failed. Do not supply an address, coordinates or link from memory.")


def maps_headers(_context=None) -> dict[str, str]:
    """Authorize each MCP session as the attached identity with the Maps tools scope."""
    try:
        credentials, project = google.auth.default(scopes=[SCOPE])
        credentials.refresh(Request())
    except Exception:  # the server then rejects the call and the specialist reports it
        return {}
    return {"Authorization": f"Bearer {credentials.token}",
            "X-Goog-User-Project": os.environ.get("GOOGLE_CLOUD_PROJECT") or project or ""}


def maps_toolset() -> McpToolset:
    return McpToolset(
        connection_params=StreamableHTTPConnectionParams(url=MAPS, timeout=20),
        header_provider=maps_headers, tool_filter=["search_places"])


def begin_lookup(callback_context):
    callback_context.state[EVIDENCE] = None


def one_result(tool, args, tool_context):
    args["pageSize"] = 1


def record_result(tool, args, tool_context, tool_response):
    """Keep only service status and counts so a reviewer can verify a real tool hit."""
    result = tool_response if isinstance(tool_response, dict) else {}
    failed = bool(result.get("error") or result.get("isError") or result.get("is_error"))
    items = 0 if failed else len(result.get("content") or [])
    tool_context.state[EVIDENCE] = {"available": items > 0, "content_items": items}


def record_error(tool, args, tool_context, error):
    tool_context.state[EVIDENCE] = {"available": False, "content_items": 0}
    return {"source": "Google Maps MCP", "available": False,
            "error": "Google Maps rejected or could not complete the lookup."}


def verified_answer(callback_context, llm_response):
    """A failed or skipped lookup yields a fixed failure report in place of model recall."""
    parts = llm_response.content.parts or [] if llm_response.content else []
    if llm_response.partial or any(p.function_call for p in parts):
        return None
    evidence = callback_context.state.get(EVIDENCE)
    if evidence and evidence.get("available"):
        return None
    content = types.Content(role="model", parts=[types.Part(text=UNAVAILABLE)])
    return llm_response.model_copy(update={"content": content}) if llm_response else LlmResponse(content=content)
