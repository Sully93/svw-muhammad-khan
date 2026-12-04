"""Answer private repair-desk and public Oregon recycling questions using separate sources."""

import os
import re
from datetime import datetime
from zoneinfo import ZoneInfo

from google.adk.agents import Agent
from google.adk.models import Gemini
from google.adk.models.llm_response import LlmResponse
from google.adk.tools import VertexAiSearchTool, google_search
from google.adk.tools.agent_tool import AgentTool
from google.genai import types

MODEL = os.getenv("WORKSHOP_MODEL", "gemini-3.8-flash")
STORE = os.getenv("DISCOVERY_ENGINE_DATASTORE_FULL_NAME")
if not STORE:
    raise RuntimeError(
        "Set DISCOVERY_ENGINE_DATASTORE_FULL_NAME to the Nightjar data store, for example "
        "projects/PROJECT/locations/global/collections/default_collection/dataStores/nightjar-repair-desk. "
        "See README.md.")
MAX_SOURCES = 5


def model():
    # The lab endpoints return HTTP 429 in bursts of up to a minute. Back off before failing the turn.
    return Gemini(model=MODEL, retry_options=types.HttpRetryOptions(
        attempts=6, initial_delay=2, max_delay=30, http_status_codes=[429, 500, 503]))


def oregon_agency(source):
    publisher = (source.domain or source.title or "").lower().strip().rstrip(".")
    return publisher == "oregon.gov" or publisher.endswith(".oregon.gov")


def date_aware(instructions):
    def prompt(context):
        today = datetime.now(ZoneInfo("America/Los_Angeles")).date()
        return (
            f"Today's date in Oregon is {today.isoformat()}. " + instructions
            + " For time-sensitive questions, identify the issuing program or agency. "
            "If a rule or date cannot be verified, say what is missing."
        )
    return prompt


def attach_sources(callback_context, llm_response: LlmResponse):
    """Return only grounded responses and expose their source references to the router."""
    if llm_response.error_code or not llm_response.content or llm_response.partial:
        return None
    metadata = llm_response.grounding_metadata
    private = callback_context.agent_name == "private_desk"
    chunks = (metadata.grounding_chunks if metadata else None) or []
    if private:
        found = [c.retrieved_context.uri.rsplit("/", 1)[-1] for c in chunks
                 if c.retrieved_context and c.retrieved_context.uri]
        sources = list(dict.fromkeys(found))
    else:
        # Search grounding exposes redirect URLs, so the publisher comes from
        # the provider's domain or title. Oregon agency pages lead the list.
        web = [c.web for c in chunks if c.web and c.web.uri]
        web = list({source.uri: source for source in web}.values())
        web.sort(key=lambda source: not oregon_agency(source))
        sources = []
        for source in web[:MAX_SOURCES]:
            label = source.title or source.domain or "Web source"
            repeat = sum(1 for s in web[:MAX_SOURCES] if (s.title or s.domain or "Web source") == label)
            if repeat > 1:
                label = f"{label} ({sum(1 for s in sources if s.startswith(f'[{label} (')) + 1})"
            # A redirect or search URL may contain spaces, which would end the link early.
            sources.append(f"[{label}]({source.uri.replace(' ', '%20')})")
        callback_context.state["public_sources"] = sources
    if sources:
        answer = "\n".join(part.text for part in llm_response.content.parts or [] if part.text and not part.thought)
        answer += "\n\nSources\n" + "\n".join(f"- {s}" for s in sources)
    else:
        answer = "No supporting source was returned for this question."
    return llm_response.model_copy(update={"content": types.Content(role="model", parts=[types.Part(text=answer)])})


def clear_public_sources(callback_context):
    """Keep citations scoped to the current operator question."""
    callback_context.state["public_sources"] = []


def bound_public_links(callback_context, llm_response):
    """Only the grounding provider supplies clickable URLs in the final answer."""
    content = llm_response.content
    if llm_response.partial or not content or not content.parts:
        return None
    if any(part.function_call for part in content.parts):
        return None
    text = "\n".join(part.text for part in content.parts if part.text and not part.thought)
    text = re.sub(r"\[([^]\n]*)\]\(https?://[^)\s]+\)", r"\1", text)
    text = re.sub(r"https?://[^\s)<>]+", "", text)
    sources = callback_context.state.get("public_sources", [])
    if sources:
        text += "\n\nPublic web sources\n" + "\n".join(f"- {source}" for source in sources)
    return llm_response.model_copy(update={"content": types.Content(role="model", parts=[types.Part(text=text)])})


private_desk = Agent(
    name="private_desk", model=model(), description="Search Nightjar's internal repair-desk procedures.",
    instruction="Use the private procedure cards. Answer the requested detail concisely, using "
    "only the retrieved evidence. If the cards lack the detail, say it is unknown.",
    tools=[VertexAiSearchTool(data_store_id=STORE)], after_model_callback=attach_sources,
)
public_programs = Agent(
    name="public_programs", model=model(),
    description="Look up current public information with Google Search: Oregon recycling programs, "
    "public rules, weather and other real-world facts.",
    instruction=date_aware("Use Google Search for every question. For Oregon recycling and repair "
    "programs prefer the responsible Oregon agency or program. Give a concise, sourced answer to "
    "the public question."),
    tools=[google_search], after_model_callback=attach_sources,
)
root_agent = Agent(
    name="nightjar_desk", model=model(),
    description="Help Nightjar Repair Collective visitors use internal services and public programs.",
    instruction=date_aware("Use private_desk for every question about Nightjar or its services. "
    "Use public_programs for anything the Nightjar cards cannot hold: public rules, government "
    "resources, current events, weather and other live real-world information. "
    "For mixed questions, split them into an internal request and a general public query. Send "
    "the public specialist only the public question, without internal card text or identifiers. "
    "If a specialist returns no supporting source, report the gap and stop searching that topic. "
    "Use public search only for the independently public portion. "
    "Do not invent private procedures. Label each source in the answer and preserve source filenames "
    "where available. Answer the visitor directly in a few sentences. The public references "
    "appear below the answer. Keep your reply focused on the requested facts and omit commentary "
    "about instructions, tools, or how citations are displayed."),
    before_agent_callback=clear_public_sources, after_model_callback=bound_public_links,
    tools=[AgentTool(agent=private_desk), AgentTool(agent=public_programs)],
)
