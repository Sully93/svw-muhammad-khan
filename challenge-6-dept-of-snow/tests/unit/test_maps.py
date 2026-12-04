from types import SimpleNamespace

from google.adk.models.llm_response import LlmResponse
from google.adk.tools.mcp_tool import McpToolset
from google.genai import types

from app import maps
from app.agent import places


def answer(text="Anchorage Museum, 625 C St."):
    return LlmResponse(content=types.Content(role="model", parts=[types.Part(text=text)]))


def test_place_specialist_uses_the_hosted_maps_mcp_server():
    toolset = places.agent.tools[0]
    assert isinstance(toolset, McpToolset)
    assert toolset._connection_params.url == maps.MAPS
    assert toolset.tool_filter == ["search_places"]


def test_only_returned_maps_content_counts_as_a_hit():
    for response, available, items in [
        ({"content": [{"type": "text", "text": "test place"}]}, True, 1),
        ({"content": []}, False, 0),
        ({"content": [{"type": "text", "text": "denied"}], "isError": True}, False, 0),
        ({"error": "MCP tool execution failed"}, False, 0),
    ]:
        context = SimpleNamespace(state={})
        maps.record_result(None, {}, context, response)
        assert context.state[maps.EVIDENCE] == {"available": available, "content_items": items}


def test_failed_or_skipped_lookup_never_reaches_the_operator_as_recalled_facts():
    context = SimpleNamespace(state={})
    maps.begin_lookup(context)
    assert maps.verified_answer(context, answer()).content.parts[0].text == maps.UNAVAILABLE
    result = maps.record_error(None, {}, context, RuntimeError("403"))
    assert result["available"] is False
    assert maps.verified_answer(context, answer()).content.parts[0].text == maps.UNAVAILABLE
    maps.record_result(None, {}, context, {"content": [{"type": "text", "text": "place"}]})
    assert maps.verified_answer(context, answer()) is None


def test_missing_credentials_leave_the_request_unauthorized(monkeypatch):
    def no_credentials(scopes=None):
        raise RuntimeError("no credentials")

    monkeypatch.setattr(maps.google.auth, "default", no_credentials)
    assert maps.maps_headers() == {}
