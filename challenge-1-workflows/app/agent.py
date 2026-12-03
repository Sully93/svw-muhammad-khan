"""Prepare and review library service notices using a fictional branch bulletin."""

import os

from google.adk.agents import Agent
from google.adk.apps import App
from google.adk.events import Event, EventActions
from google.adk.workflow import START, Workflow
from google.genai import types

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


def reply(text):
    return types.Content(role="model", parts=[types.Part(text=text)])


def route(node_input: str, ctx):
    message = node_input.strip()
    if ctx.state.get("reviewing"):
        if message.casefold() == "approve":
            ctx.state["reviewing"] = False
            return reply("Approved notice:\n" + ctx.state["notice"])
        ctx.state["feedback"] = message
        return Event(actions=EventActions(route="revision"))
    ctx.state["request"] = message
    ctx.state["feedback"] = ""
    ctx.state["notice"] = ""
    return Event(actions=EventActions(route="new"))


def research_request(ctx):
    return ctx.state["request"]


def check_findings(ctx):
    return f"Request: {ctx.state['request']}\nResearch: {ctx.state['findings']}"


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
        (START, route, {"new": research_request, "revision": drafting_brief}),
        (research_request, research, check_findings, validate, drafting_brief),
        (drafting_brief, refine, request_review),
    ],
)
app = App(name="app", root_agent=root_agent)
