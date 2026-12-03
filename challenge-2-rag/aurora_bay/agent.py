"""Route fictional town questions and real-world travel questions to their sources."""

import os
from datetime import datetime
from zoneinfo import ZoneInfo

from google.adk.agents import Agent
from google.adk.models.llm_response import LlmResponse
from google.adk.tools import VertexAiSearchTool, google_search
from google.adk.tools.agent_tool import AgentTool
from google.genai import types

MODEL = os.getenv("WORKSHOP_MODEL", "gemini-3.8-flash")
STORE = os.environ["DISCOVERY_ENGINE_DATASTORE_FULL_NAME"]


def date_aware(instructions):
    def prompt(context):
        today = datetime.now(ZoneInfo("America/Anchorage")).date()
        return (
            f"Today's date in Alaska is {today.isoformat()}. " + instructions
            + " If dated evidence is missing, say only what this search could verify. "
            "Do not infer why a source is unavailable or claim an absence of active alerts. "
            "For active road or severe-weather alerts, search for the responsible official live feed, "
            "link it, and say that current status needs verification there. Search snippets can lag "
            "updates. Omit alert classifications, forecasts, closure claims, and quantities."
        )
    return prompt


def attach_sources(callback_context, llm_response: LlmResponse):
    """Return only grounded responses and expose their source references to the router."""
    if llm_response.error_code or not llm_response.content or llm_response.partial:
        return None
    metadata = llm_response.grounding_metadata
    private = callback_context.agent_name == "private_faq"
    sources = []
    chunks = metadata.grounding_chunks if metadata else None
    for chunk in chunks or []:
        source = chunk.retrieved_context if private else chunk.web
        if source and source.uri:
            label = source.uri.rsplit("/", 1)[-1] if private else (source.title or "Web source")
            reference = label if private else f"[{label}]({source.uri})"
            if reference not in sources:
                sources.append(reference)
    if sources:
        answer = "\n".join(part.text for part in llm_response.content.parts or [] if part.text and not part.thought)
        answer += "\n\nSources\n" + "\n".join(f"- {s}" for s in sources)
    else:
        answer = "No supporting source was returned for this question."
    return llm_response.model_copy(update={"content": types.Content(role="model", parts=[types.Part(text=answer)])})


private_faq = Agent(
    name="private_faq", model=MODEL, description="Search the fictional Aurora Bay town FAQs.",
    instruction="Search the private FAQs for this question. Give a brief answer with the FAQ number. "
    "If the requested detail is missing, state that clearly. Never invent town facts.",
    tools=[VertexAiSearchTool(data_store_id=STORE)], after_model_callback=attach_sources,
)
public_search = Agent(
    name="public_search", model=MODEL, description="Search the public web for current real-world information.",
    instruction=date_aware("Use Google Search for the question. Prefer official public agencies. Give a brief answer. "
    "Distinguish resource directories from active alerts. For active advisories include date, affected area "
    "and source when available. Say when current status cannot be established."),
    tools=[google_search], after_model_callback=attach_sources,
)
root_agent = Agent(
    name="aurora_bay_router", model=MODEL,
    description="Answers visitor questions using private town FAQs and public sources.",
    instruction=date_aware("Use a specialist for every factual question. For fictional Aurora Bay, call private_faq. "
    "For public or current real-world information, call public_search. For a mixed question, use both. "
    "If the private answer is insufficient and public sources can answer, call public_search for the public "
    "part only. Never send private passages or internal identifiers to public search. Never substitute a real "
    "town for the fictional one. Report missing evidence. Preserve specialist source filenames and web links."),
    tools=[AgentTool(agent=private_faq), AgentTool(agent=public_search)],
)
