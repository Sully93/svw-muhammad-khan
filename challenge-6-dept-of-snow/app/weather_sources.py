"""Carry the current Search-grounded URLs into the operator's weather answer."""

from urllib.parse import urlsplit

from google.genai import types

SOURCES = "weather_grounding_sources"


def begin_turn(callback_context):
    # The child AgentTool forwards session keys across its isolated runner.
    # A new operator turn must never reuse sources from an earlier lookup.
    callback_context.state[SOURCES] = {}


def capture(callback_context, llm_response):
    if llm_response.error_code or llm_response.partial:
        return None
    metadata = llm_response.grounding_metadata
    links = {}
    for chunk in (metadata.grounding_chunks or []) if metadata else []:
        web = chunk.web
        if web and web.uri and urlsplit(web.uri).scheme == "https":
            # A search URL may contain spaces, which would end the rendered link early.
            links[web.uri.replace(" ", "%20")] = web.title or web.domain or "Weather source"
    callback_context.state[SOURCES] = links
    return cite(callback_context, llm_response)


def cite(callback_context, llm_response):
    links = callback_context.state.get(SOURCES, {})
    content = llm_response.content
    if not links or llm_response.error_code or llm_response.partial or not content:
        return None
    parts = content.parts or []
    if any(p.function_call for p in parts) or not any(p.text and not p.thought for p in parts):
        return None
    visible = " ".join(p.text for p in parts if p.text and not p.thought)
    citations = [f"- [{label}]({url})" for url, label in links.items() if url not in visible]
    if citations:
        appendix = types.Part(text="\n\nWeather observation sources\n" + "\n".join(citations))
        return llm_response.model_copy(update={"content": content.model_copy(update={"parts": [*parts, appendix]})})
    return None
