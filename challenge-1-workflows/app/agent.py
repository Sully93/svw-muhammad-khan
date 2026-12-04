"""Prepare and review library service notices using a fictional branch bulletin."""

import os
import re
from typing import Literal

from google.adk.agents import Agent
from google.adk.apps import App
from google.adk.models import Gemini
from google.adk.events import Event, EventActions
from google.adk.workflow import START, Workflow
from google.genai import types
from pydantic import BaseModel, Field

MODEL = os.getenv("WORKSHOP_MODEL", "gemini-3.8-flash")
BULLETIN = """B1: Aurora Bay Library (fictional) opens weekdays 09:00–18:00.
B2: On Friday, December 4, 2026 the main reading room closes at 15:00 for repairs.
B3: The returns slot remains available 24 hours. Staffed pickup ends at 17:00 that Friday.
B4: Saturday reopening has not been confirmed."""


def model():
    # The lab endpoints return HTTP 429 in bursts of up to a minute. Back off before failing the turn.
    return Gemini(model=MODEL, retry_options=types.HttpRetryOptions(
        attempts=6, initial_delay=2, max_delay=30, http_status_codes=[429, 500, 503]))


research = Agent(
    name="research", model=model(), output_key="findings",
    instruction=f"Research the request using only this bulletin. List relevant facts "
    f"with their B identifiers and flag unknowns. Report findings only. A later step "
    f"writes the notice.\n{BULLETIN}",
)
validate = Agent(
    name="validate", model=model(), output_key="validation",
    instruction=f"Check the research against this original bulletin. Identify supported "
    f"facts, conflicts and unsupported claims. Distinguish branch and room hours.\n{BULLETIN}",
)
refine = Agent(
    name="refine", model=model(), output_key="notice",
    instruction="Write a concise public notice using the verified facts. Cite the B identifiers. "
    "Apply any requested edits while keeping facts intact. Never invent reopening times.",
)


# Revision feedback can change presentation. Only the bulletin defines the facts.
Fact = Literal["branch", "room", "pickup", "returns", "saturday"]
FACTS = {
    "branch": "regular weekday branch hours are 09:00–18:00 [B1]",
    "room": "the main reading room closes at 15:00 on Friday, December 4 for repairs [B2]",
    "pickup": "staffed pickup ends at 17:00 on Friday, December 4 [B3]",
    "returns": "the returns slot remains available 24 hours [B3]",
    "saturday": "Saturday reopening remains unconfirmed [B4]",
}


class RevisionLayout(BaseModel):
    title: str | None = Field(default=None, max_length=80, description=(
        "Short heading, when the feedback asks for one or the previous notice has one. "
        "No hours, dates or status."))
    sentences: list[list[Fact]] = Field(min_length=1)
    not_applied: str | None = Field(default=None, max_length=200, description=(
        "Any requested change that order, grouping, length or a title cannot express, "
        "such as tone or a new fact. Null when every request was applied."))


layout_editor = Agent(
    name="layout_editor", model=model(), output_key="layout", output_schema=RevisionLayout,
    instruction="Arrange bulletin fact IDs into sentences for a revised notice. "
    "Keep the facts the original request covers. Honor requests about length, order and a title. "
    "When feedback contradicts a bulletin fact, retain that fact. Use each ID at most once. "
    "Name any request you could not apply in not_applied.",
)
# A heading may name the notice. Hours and status come from the bulletin facts.
FACTUAL_TITLE = re.compile(r"\d|confirm|open|clos|cancel|extend", re.I)
LIMITS = ("Revisions can reorder, group, shorten or title the bulletin facts. "
          "Their wording comes from the bulletin.")


def render_revision(ctx):
    raw = ctx.state["layout"]
    if isinstance(raw, str):
        layout = RevisionLayout.model_validate_json(raw)
    else:
        layout = RevisionLayout.model_validate(raw)
    used = set()
    groups = []
    for group in layout.sentences:
        group = [key for key in dict.fromkeys(group) if key not in used]
        used.update(group)
        if group:
            groups.append(group)
    if "saturday" in (ctx.state["notice"] + ctx.state["feedback"]).casefold() and "saturday" not in used:
        groups.append(["saturday"])
    sentences = []
    for group in groups:
        clauses = [FACTS[key] for key in group]
        sentence = clauses[0] if len(clauses) == 1 else ", ".join(clauses[:-1]) + " and " + clauses[-1]
        sentences.append(sentence[0].upper() + sentence[1:] + ".")
    notes = [layout.not_applied.strip().rstrip(".")] if layout.not_applied and layout.not_applied.strip() else []
    title = (layout.title or "").strip().strip("*# ")
    if title and FACTUAL_TITLE.search(title):
        notes.append("a title that states hours or status")
        title = ""
    if sentences:
        ctx.state["notice"] = (f"**{title}**\n\n" if title else "") + " ".join(sentences)
    ctx.state["revision_note"] = f"Not applied: {'; '.join(notes)}. {LIMITS}" if notes else ""
    return ctx.state["notice"]


def reply(text):
    return types.Content(role="model", parts=[types.Part(text=text)])


Route = Literal["new", "revision", "approved", "discarded", "help"]


class Intent(BaseModel):
    route: Route


root_router = Agent(
    name="root_router", model=model(), output_key="intent", output_schema=Intent,
    instruction="You are the front desk for a library notice workflow. Read the review status and "
    "the operator's message, then choose the path that handles it.\n"
    "new: no draft is under review and the operator asks for a service notice.\n"
    "revision: a draft is under review and the operator asks for any change to it. Choose this "
    "whenever approval comes with a change, a condition or a refusal.\n"
    "approved: a draft is under review and the operator accepts it as written and asks for nothing else.\n"
    "discarded: a draft is under review and the operator abandons it or wants to start over.\n"
    "help: a greeting, thanks, or anything that is not a notice request.",
)


def intake(node_input: str, ctx):
    ctx.state["message"] = node_input.strip()
    status = "A draft is under review." if ctx.state.get("reviewing") else "No draft is under review."
    return f"{status}\nOperator message: {ctx.state['message']}"


def route(ctx):
    raw = ctx.state.get("intent") or {}
    choice = (Intent.model_validate_json(raw) if isinstance(raw, str) else Intent.model_validate(raw)).route
    message = ctx.state["message"]
    # The router reads intent. Session state decides which paths are open.
    if ctx.state.get("reviewing"):
        if choice in ("approved", "discarded"):
            return Event(actions=EventActions(route=choice))
        ctx.state["feedback"] = message
        return Event(actions=EventActions(route="revision"))
    if choice != "new":
        return Event(actions=EventActions(route="help"))
    ctx.state["request"] = message
    ctx.state["feedback"] = ""
    ctx.state["notice"] = ""
    ctx.state["revision_note"] = ""
    return Event(actions=EventActions(route="new"))


def approve_notice(ctx):
    ctx.state["reviewing"] = False
    return reply("Approved notice:\n" + ctx.state["notice"])


def discard_notice(ctx):
    ctx.state["reviewing"] = False
    return reply("Draft discarded. Send a new request to start another notice.")


def usage(ctx):
    return reply("Tell me which library service notice to draft, for example: "
                 "\"Draft a Friday notice covering reading room hours and staffed pickup.\"")


def research_request(ctx):
    return ctx.state["request"]


def check_findings(ctx):
    return f"Request: {ctx.state['request']}\nResearch: {ctx.state['findings']}"


def revision_brief(ctx):
    return drafting_brief(ctx)


def drafting_brief(ctx):
    return (
        f"Request: {ctx.state['request']}\nFindings: {ctx.state['findings']}\n"
        f"Fact check: {ctx.state['validation']}\nPrevious notice: {ctx.state['notice']}\n"
        f"Requested edits: {ctx.state['feedback']}"
    )


def request_review(ctx):
    ctx.state["reviewing"] = True
    note = ctx.state.get("revision_note") or ""
    return reply(ctx.state["notice"] + ("\n\n" + note if note else "")
                 + "\n\nIs this notice adequate? Reply APPROVE, describe your edits, or say START OVER.")


root_agent = Workflow(
    name="challenge_1_workflows",
    edges=[
        (START, intake, root_router, route,
         {"new": research_request, "revision": revision_brief, "approved": approve_notice,
          "discarded": discard_notice, "help": usage}),
        (research_request, research, check_findings, validate, drafting_brief),
        (drafting_brief, refine, request_review),
        (revision_brief, layout_editor, render_revision, request_review),
    ],
)
app = App(name="app", root_agent=root_agent)
