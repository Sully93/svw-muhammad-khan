"""Render public exercise bulletins from the retrieved public view and procedure."""

import json
import re
from datetime import datetime

from google.adk.models.llm_response import LlmResponse
from google.genai import types

RECORDS = "temp:bulletin_public_records"
POLICY = "temp:bulletin_public_policy"
WANTED = "temp:bulletin_requested_segments"
PUBLIC = "public_communications"
APPLICATION_SIGNATURE = b"skip_thought_signature_validator"
FLEET = re.compile(r"\bPLOW[-\s]?\d+\b", re.I)
IDENTIFIER = re.compile(r"\b[A-Z][A-Z0-9]*-\d+\b", re.I)
# "notice" counts only as a qualified noun or the object of a drafting verb, so
# "did you notice" and "notice board" stay with the operator specialists.
PUBLIC_TOPIC = re.compile(
    r"\b(bulletin|(?:public|resident|road|closure|service|exercise)\s+notices?|"
    r"(?:draft|write|prepare|compose|issue|create|produce|revise)\s+(?:an?\s+|the\s+)?notices?|"
    r"public (?:road )?(?:alert|update)|resident(?:s|.s) update)\b"
    r"(?!\s+(?:polic(?:y|ies)|procedure|requirements|board))", re.I)
# A question about bulletins that names no segment is a procedure question.
INFORMATIONAL = re.compile(
    r"^\s*(?:what|which|who|how|when|why|does|do|is|are|can|should|must)\b|"
    r"\b(?:rules?|requirements?|required|includes?|contain|checklist|allowed)\b", re.I)
DRAFT_ACTION = re.compile(r"\b(draft|write|prepare|give|create|issue|publish|compose|produce|revise|draw up)\b", re.I)
REFERENCE = re.compile(r"\b(same|that segment|those segments|for it|again)\b", re.I)
SEPARATE = re.compile(r"[;\n]|\band\s+(?=(?:also\s+)?(?:check|draft|write|give|look|tell|find|what|which|show|prepare|recommend|locate|report|provide|compare)\b)", re.I)
OPERATOR_TASKS = {
    "field_dispatch": re.compile(r"\b(dispatch|plow|unit|fleet|assignment)\b", re.I),
    "road_status_agent": re.compile(r"\b(road status|closure log|reopening status)\b", re.I),
    "current_conditions": re.compile(r"\b(weather|forecast|current conditions|temperature)\b", re.I),
    "maps_lookup": re.compile(r"\b(maps?|location|place|directions)\b", re.I),
    "search_policy": re.compile(r"\b(policy|procedure)\b", re.I),
}
LABELS = {"field_dispatch": "Dispatch", "road_status_agent": "Road operations",
          "current_conditions": "Current conditions", "maps_lookup": "Maps", "search_policy": "Procedure"}


def content_text(content):
    return " ".join(p.text for p in (content.parts or []) if p.text and not p.thought) if content else ""


def segments(text):
    return list(dict.fromkeys(m.group().upper() for m in IDENTIFIER.finditer(text)
                if m.group().upper().split("-")[0] not in {"PLOW", "OPS", "ROAD", "COMMS"}))


def begin_bulletin(callback_context):
    callback_context.state[WANTED] = segments(content_text(callback_context.user_content))
    callback_context.state[RECORDS] = {}
    callback_context.state[POLICY] = False


def remember_source(tool, args, tool_context, tool_response):
    result = tool_response if isinstance(tool_response, dict) else {}
    if tool.name == "search_policy":
        passages = result.get("passages") or []
        if any(isinstance(p, dict) and p.get("source") == "COMMS-03" and p.get("text") for p in passages):
            tool_context.state[POLICY] = True
    elif tool.name == "public_road_status":
        key = args.get("segment_id")
        if not isinstance(key, str) or key.strip().upper() not in tool_context.state.get(WANTED, []):
            return
        record = result.get("structuredContent") or result.get("structured_content")
        if record is None:
            try:
                record = json.loads(result["content"][0]["text"])
            except (KeyError, IndexError, TypeError, ValueError):
                record = None
        if isinstance(record, dict):
            record = record.get("result", record)
        records = dict(tool_context.state.get(RECORDS, {}))
        records[key.strip().upper()] = None if result.get("isError") or result.get("is_error") else record
        tool_context.state[RECORDS] = records


def render(record, has_policy, expected=None):
    segment = record.get("id") if isinstance(record, dict) else None
    if isinstance(record, dict) and record.get("available") is False:
        subject = expected if expected and segments(expected) == [expected] else "the requested segment"
        return f"The operations log could not be read, so no bulletin was prepared for {subject}."
    if not isinstance(segment, str) or segments(segment) != [segment] or expected and segment != expected:
        subject = expected if expected and segments(expected) == [expected] else "the requested segment"
        return f"I couldn't verify the public road record for {subject}. Please check the segment ID."
    if record.get("found") is False:
        return f"I couldn't find {segment} in the exercise road log. Please check the segment ID before preparing a bulletin."
    if record.get("found") is not True or not has_policy:
        return f"I couldn't verify the public road record and bulletin procedure for {segment}."
    road = record.get("record")
    fields = ("road", "status", "reason", "reopening")
    if not isinstance(road, dict) or not all(isinstance(road.get(k), str) and road[k].strip()
                                             and not FLEET.search(road[k]) for k in fields):
        return f"The public road record for {segment} needs verification before a bulletin can be prepared."
    try:
        observed = datetime.fromisoformat(record.get("as_of"))
        if observed.utcoffset() is None:
            raise ValueError("missing local offset")
    except (TypeError, ValueError):
        return f"The road log has no verified local observation time for {segment}."
    clock = observed.isoformat(sep=" ", timespec="auto")
    return (
        f"**Draft for supervisor approval**\n\n"
        f"As of {clock}, {road['road']} ({segment}) was {road['status']} ({road['reason']}). "
        f"The recorded reopening status was {road['reopening']}.\n\n"
        "Procedure: COMMS-03."
    )


def response(text, original=None):
    content = types.Content(role="model", parts=[types.Part(text=text)])
    if original is not None:
        # Keep the ADK request metadata used by tracing and native evaluations.
        return original.model_copy(update={"content": content})
    return LlmResponse(content=content)


def from_sources(state, original=None):
    records = state.get(RECORDS) or {}
    texts = [render(records.get(key), state.get(POLICY), key) for key in state.get(WANTED, [])]
    return response("\n\n".join(texts) if texts else render(None, False), original)


def public_writer_output(callback_context, llm_response):
    parts = llm_response.content.parts or [] if llm_response.content else []
    if any(p.function_call for p in parts):
        return None
    return from_sources(callback_context.state, llm_response)


def public_call(request):
    # The application supplies this routing decision. Use Gemini's marker for
    # a function call that has no originating model signature.
    part = types.Part.from_function_call(name=PUBLIC, args=request)
    part.thought_signature = APPLICATION_SIGNATURE
    return part


def root_public_output(callback_context, llm_response):
    """Keep tool planning, while publishing only current-turn specialist results."""
    prompt = content_text(callback_context.user_content)
    clauses = SEPARATE.split(prompt)
    public_clauses = [clause for clause in clauses if PUBLIC_TOPIC.search(clause)]
    noun_request = re.match(r"\s*(?:please[, ]+)?(?:a |the )?(?:public |resident )?(?:road )?(?:bulletin|notice|alert|update)\b", prompt, re.I)
    explicit = bool(public_clauses and (DRAFT_ACTION.search(prompt) or noun_request))
    if explicit and not segments(prompt) and not REFERENCE.search(prompt) and INFORMATIONAL.search(prompt):
        explicit = False
    events = callback_context.session.events
    results = [p.function_response for event in events
               if event.invocation_id == callback_context.invocation_id and event.author == callback_context.agent_name
               and event.content for p in event.content.parts or [] if p.function_response]
    parts = llm_response.content.parts or [] if llm_response.content else []
    calls = [p for p in parts if p.function_call]
    if not (explicit or any(r.name == PUBLIC for r in results) or any(p.function_call.name == PUBLIC for p in calls)):
        return None

    # AgentTool runs its child unary. The outer Gemini SSE stream emits partial
    # text before the aggregated tool call or final response. Never forward that text.
    if llm_response.partial:
        return llm_response.model_copy(update={"content": types.Content(role="model", parts=[])})
    wanted = segments(" ".join(public_clauses)) or segments(prompt)
    if not wanted and REFERENCE.search(prompt):
        for event in reversed(events):
            if event.author == "user" and event.invocation_id != callback_context.invocation_id:
                wanted = segments(content_text(event.content))
                if wanted:
                    break
    if not wanted:
        return response("Which exercise road segment should I use for the public bulletin?", llm_response)
    request = {"request": "Prepare public bulletins for " + ", ".join(wanted) + "."}
    other_tasks = " ".join(clause for clause in clauses if clause not in public_clauses)
    public_only = explicit and not any(pattern.search(other_tasks) for pattern in OPERATOR_TASKS.values())
    public_results = [r for r in results if r.name == PUBLIC]
    if public_only:
        # A pure bulletin needs no internal unit or road lookup, even when
        # the model proposes one. The public specialist retrieves its own policy.
        calls = [] if public_results else [p for p in calls if p.function_call.name == PUBLIC]
    if calls:
        kept = []
        for part in calls:
            if part.function_call.name == PUBLIC:
                if any(p.function_call.name == PUBLIC for p in kept):
                    continue
                call = part.function_call.model_copy(update={"args": request})
                part = part.model_copy(update={"function_call": call})
                if not kept and not part.thought_signature:
                    part = part.model_copy(update={"thought_signature": APPLICATION_SIGNATURE})
            kept.append(part)
        return llm_response.model_copy(update={"content": types.Content(role="model", parts=kept)})
    if not public_results and not llm_response.error_code:
        return llm_response.model_copy(update={"content": types.Content(role="model", parts=[public_call(request)])})
    drafts = []
    for result in public_results:
        draft = (result.response or {}).get("result")
        if (isinstance(draft, str) and draft.startswith(("**Draft for supervisor approval**", "I couldn't verify",
                                                         "I couldn't find", "The public road record", "The road log",
                                                         "The operations log"))
                and not FLEET.search(draft) and segments(draft)):
            drafts.append(draft)
    covered = segments(" ".join(drafts))
    drafts.extend(render(None, False, key) for key in wanted if key not in covered)
    operator_sections = []
    for name, pattern in OPERATOR_TASKS.items():
        if not pattern.search(other_tasks):
            continue
        returned = [r for r in results if r.name == name]
        # An internal road lookup also carries the assigned unit. Use it when
        # the operator specifically asked for that field and dispatch was unused.
        if name == "field_dispatch" and not returned and re.search(r"\b(assigned unit|unit assigned|which unit)\b", other_tasks, re.I):
            returned = [r for r in results if r.name == "road_status_agent"
                        and FLEET.search(str((r.response or {}).get("result", "")))]
        answers = []
        for result in returned:
            payload = result.response or {}
            answer = payload.get("result")
            if name == "search_policy":
                answer = "\n".join(f"{p['source']}: {p['text']}" for p in payload.get("passages", [])
                                   if isinstance(p, dict) and p.get("source") and p.get("text"))
            if isinstance(answer, str) and answer.strip():
                answers.append(answer.strip())
        body = "\n\n".join(dict.fromkeys(answers)) if answers else "No separate lookup was verified."
        operator_sections.append(f"**Operator context · {LABELS[name]}**\n\n{body}")
    public = "\n\n".join(dict.fromkeys(drafts))
    if operator_sections:
        return response("\n\n".join(operator_sections) + "\n\n---\n\n" + public, llm_response)
    return response(public, llm_response)
