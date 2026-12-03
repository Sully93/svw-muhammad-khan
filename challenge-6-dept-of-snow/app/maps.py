"""Call Google's stateless Maps MCP endpoint using the attached identity."""
import os

import google.auth
from google.adk.tools import ToolContext
from google.auth.exceptions import GoogleAuthError
from google.auth.transport.requests import AuthorizedSession
from requests import RequestException

MAPS = "https://mapstools.googleapis.com/mcp"
SCOPE = "https://www.googleapis.com/auth/maps-platform.mapstools"


def search_places(text_query: str, tool_context: ToolContext) -> dict:
    """Look up a real named place using Google Maps. Never use this for road closures."""
    try:
        credentials, project = google.auth.default(scopes=[SCOPE])
        with AuthorizedSession(credentials) as session:
            response = session.post(MAPS, headers={
                "X-Goog-User-Project": os.environ.get("GOOGLE_CLOUD_PROJECT") or project,
                "Accept": "application/json, text/event-stream",
            }, json={"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                     "params": {"name": "search_places", "arguments": {
                         "textQuery": text_query, "pageSize": 1}}}, timeout=20)
            # AgentTool forwards state deltas to the operator session. Keep only
            # service status and counts so a reviewer can verify a real tool hit.
            tool_context.state["maps_lookup_evidence"] = {
                "http_status": response.status_code, "content_items": 0
            }
            if not response.ok:
                return {"source": "Google Maps MCP", "available": False, "http_status": response.status_code}
            message = response.json()
            result = message.get("result", {})
            if result.get("isError") or not result.get("content"):
                return {"source": "Google Maps MCP", "available": False}
            tool_context.state["maps_lookup_evidence"] = {
                "http_status": response.status_code, "content_items": len(result["content"])
            }
            return {"source": "Google Maps MCP", "available": True, "content": result["content"]}
    except (RequestException, GoogleAuthError, ValueError):
        tool_context.state["maps_lookup_evidence"] = {"content_items": 0}
        return {"source": "Google Maps MCP", "available": False}
