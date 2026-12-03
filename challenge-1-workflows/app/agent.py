"""Prepare and review library service notices using a fictional branch bulletin."""

import os
from typing import Literal

from google.adk.agents import Agent
from google.adk.apps import App
from google.adk.events import Event, EventActions
from google.adk.workflow import START, Workflow
from google.genai import types
from pydantic import BaseModel, Field

MODEL = os.getenv("WORKSHOP_MODEL", "gemini-3.8-flash")
BULLETIN = """B1: Aurora Bay Library (fictional) opens weekdays 09:00–18:00.
B2: On Friday, December 4, 2026 the main reading room closes at 15:00 for repairs.
B3: The returns slot remains available 24 hours. Staffed pickup ends at 17:00 that Friday.
B4: Saturday reopening has not been confirmed."""


research = Agent(
    name="research", model=MODEL, output_key="findings",
    instruction=f"Research the request using only this bulletin. List relevant facts "
    f"with their B identifiers and flag unknowns.\n{BULLETIN}",
)
validate = Agent(
    name="validate", model=MODEL, output_key="validation",
    instruction=f"Check the research against this original bulletin. Identify supported "
    f"facts, conflicts and unsupported claims. Distinguish branch and room hours.\n{BULLETIN}",
)
refine = Agent(
    name="refine", model=MODEL, output_key="notice",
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
    sentences: list[list[Fact]] = Field(min_length=1)


layout_editor = Agent(
    name="layout_editor", model=MODEL, output_key="layout", output_schema=RevisionLayout,
    instruction="Arrange bulletin fact IDs into sentences for a revised notice. "
    "Keep the facts the original request covers. Honor requests about length and order. "
    "When feedback contradicts a bulletin fact, retain that fact. Use each ID at most once.",
)


def render_revision(ctx):
    raw = ctx.state["layout"]
    if isinstance(raw, str):
        layout = RevisionLayout.model_validate_json(raw)
    else:
        layout = RevisionLayout.model_validate(raw)
    sentences = []
    groups = [group for group in layout.sentences if group]
    if "saturday" in (ctx.state["notice"] + ctx.state["feedback"]).casefold():
        if not any("saturday" in group for group in groups):
            groups.append(["saturday"])
    for group in groups:
        clauses = [FACTS[key] for key in group]
        if clauses:
            sentence = clauses[0] if len(clauses) == 1 else ", ".join(clauses[:-1]) + " and " + clauses[-1]
            sentences.append(sentence[0].upper() + sentence[1:] + ".")
    if sentences:
        ctx.state["notice"] = " ".join(sentences)
    return ctx.state["notice"]


def reply(text):
    return types.Content(role="model", parts=[types.Part(text=text)])


def route(node_input: str, ctx):
    message = node_input.strip()
    if ctx.state.get("reviewing"):
        if message.casefold() == "approve":
            return Event(actions=EventActions(route="approved"))
        ctx.state["feedback"] = message
        return Event(actions=EventActions(route="revision"))
    ctx.state["request"] = message
    ctx.state["feedback"] = ""
    ctx.state["notice"] = ""
    return Event(actions=EventActions(route="new"))


def approve_notice(ctx):
    ctx.state["reviewing"] = False
    return reply("Approved notice:\n" + ctx.state["notice"])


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
    return reply(ctx.state["notice"] + "\n\nIs this notice adequate? Reply APPROVE or describe your edits.")


root_agent = Workflow(
    name="challenge_1_workflows",
    edges=[
        (START, route, {"new": research_request, "revision": revision_brief, "approved": approve_notice}),
        (research_request, research, check_findings, validate, drafting_brief),
        (drafting_brief, refine, request_review),
        (revision_brief, layout_editor, render_revision, request_review),
    ],
)
app = App(name="app", root_agent=root_agent)
