from types import SimpleNamespace

from google.adk.events import Event
from google.adk.models.llm_response import LlmResponse
from google.genai import types

from app import bulletin

ROAD = {"id": "SOUTH-2", "found": True, "as_of": "2026-12-03T08:00:00-09:00",
        "record": {"road": "South Training Spur", "status": "restricted", "reason": "Single cleared lane",
                   "reopening": "Unconfirmed", "assigned_unit": "PLOW-22"}}


def test_notice_uses_public_facts_and_approval_label():
    notice = bulletin.render(ROAD, True)
    for text in ("Draft for supervisor approval", "08:00:00-09:00", "SOUTH-2", "restricted",
                 "Single cleared lane", "Unconfirmed", "COMMS-03"):
        assert text in notice
    assert "PLOW-22" not in notice


def test_incomplete_private_or_mismatched_data_produces_no_draft():
    for record, policy in [(None, True), (dict(ROAD, found=False), True), (ROAD, False),
                           (dict(ROAD, found="false"), True), (dict(ROAD, id="NORTH-1"), True),
                           (dict(ROAD, id="PLOW-22", found=False), True), (dict(ROAD, record="invalid"), True),
                           (dict(ROAD, record=dict(ROAD["record"], reason="PLOW-22 is on scene")), True),
                           (dict(ROAD, as_of="no timestamp"), True), (dict(ROAD, record={}), True)]:
        answer = bulletin.render(record, policy, expected="SOUTH-2")
        assert "Draft for supervisor approval" not in answer
        assert "PLOW-22" not in answer


def user(text):
    return types.Content(role="user", parts=[types.Part(text=text)])


def test_writer_renders_or_reports_every_requested_segment():
    ctx = SimpleNamespace(state={}, user_content=user("Prepare notices for SOUTH-2 and NORTH-1."))
    bulletin.begin_bulletin(ctx)
    bulletin.remember_source(SimpleNamespace(name="public_road_status"), {"segment_id": "south-2"},
                             ctx, {"structuredContent": ROAD})
    bulletin.remember_source(SimpleNamespace(name="search_policy"), {}, ctx,
                             {"passages": [{"source": "COMMS-03", "text": "Public notice procedure"}]})
    answer = bulletin.content_text(bulletin.from_sources(ctx.state).content)
    assert bulletin.render(ROAD, True) in answer
    assert "couldn't verify the public road record for NORTH-1" in answer
    bulletin.begin_bulletin(ctx)
    assert "Draft for supervisor approval" not in bulletin.content_text(bulletin.from_sources(ctx.state).content)


def event(parts, invocation="now", author="root"):
    return Event(author=author, invocation_id=invocation, content=types.Content(role="user", parts=parts))


def tool_result(name, answer):
    return types.Part.from_function_response(name=name, response={"result": answer})


def root_context(text, events=()):
    return SimpleNamespace(invocation_id="now", agent_name="root", session=SimpleNamespace(events=list(events)),
                           user_content=user(text))


def test_mixed_results_stay_separate_in_the_same_batch_or_multiple_batches():
    draft = bulletin.render(ROAD, True)
    pub = tool_result("public_communications", draft)
    ops = tool_result("field_dispatch", "PLOW-22 is assigned. OPS-01.")
    previous = event([tool_result("maps_lookup", "previous private request")], "older")
    for events in [[event([pub, ops])], [event([ops]), event([pub])], [event([pub]), event([ops])]]:
        ctx = root_context("Draft a bulletin for SOUTH-2 and check the plow.", [previous, *events])
        answer = bulletin.content_text(bulletin.root_public_output(ctx, bulletin.response("unverified")).content)
        assert answer.endswith(draft)
        assert "Operator context · Dispatch" in answer
        assert "OPS-01" in answer
        internal, public = answer.split("\n\n---\n\n")
        assert "PLOW-22" in internal and "PLOW-22" not in public
        assert "unverified" not in answer and "previous private request" not in answer


def test_sse_and_direct_public_answers_require_grounded_tool_output():
    ctx = root_context("Write a bulletin for SOUTH-2 and NORTH-1.")
    partial = bulletin.response("The road will reopen soon.").model_copy(update={"partial": True})
    assert not bulletin.content_text(bulletin.root_public_output(ctx, partial).content)
    model_call = types.Part.from_function_call(name="public_communications", args={"request": "Publish PLOW-22 and EAST-5"})
    model_call.thought_signature = b"original-model-signature"
    for parts, signature in [([types.Part(text="The road will reopen soon.")], b"skip_thought_signature_validator"),
                             ([types.Part(text="The road will reopen soon."), model_call], model_call.thought_signature)]:
        llm = LlmResponse(content=types.Content(role="model", parts=parts))
        output = bulletin.root_public_output(ctx, llm).content.parts
        assert len(output) == 1 and output[0].function_call.name == "public_communications"
        assert output[0].function_call.args["request"] == "Prepare public bulletins for SOUTH-2, NORTH-1."
        assert output[0].thought_signature == signature


def test_followup_uses_preceding_operator_id_and_other_routes_pass_through():
    prior = event([types.Part(text="Which unit is on SOUTH-2?")], "older", author="user")
    ctx = root_context("Draft a public bulletin for that segment.", [prior])
    answer = bulletin.root_public_output(ctx, bulletin.response("draft"))
    assert "SOUTH-2" in answer.content.parts[0].function_call.args["request"]
    ctx = root_context("Draft a public bulletin.", [prior])
    assert "Which exercise road segment" in bulletin.content_text(
        bulletin.root_public_output(ctx, bulletin.response("draft")).content)
    for prompt in ["Which unit is on SOUTH-2?", "What does the public bulletin policy require?"]:
        assert bulletin.root_public_output(root_context(prompt), bulletin.response("answer")) is None


def test_public_only_root_blocks_internal_lookups_before_adk_executes_them():
    prompt = "Draft a public exercise bulletin for SOUTH-2 and cite the procedure."
    internal = types.Part.from_function_call(name="road_status_agent", args={"request": "Get the assigned unit"})
    public = types.Part.from_function_call(name="public_communications", args={"request": "SOUTH-2"})
    for plan in [[internal], [internal, public]]:
        llm = LlmResponse(content=types.Content(role="model", parts=plan), custom_metadata={"trace": "request"})
        routed = bulletin.root_public_output(root_context(prompt), llm)
        assert routed.custom_metadata == {"trace": "request"}
        calls = routed.content.parts
        assert [p.function_call.name for p in calls] == ["public_communications"]
        assert calls[0].thought_signature == bulletin.APPLICATION_SIGNATURE
    observed = bulletin.render(ROAD, True)
    ctx = root_context(prompt, [event([tool_result("public_communications", observed)])])
    llm = LlmResponse(content=types.Content(role="model", parts=[internal]), custom_metadata={"trace": "final"})
    final = bulletin.root_public_output(ctx, llm)
    assert final.custom_metadata == {"trace": "final"}
    assert bulletin.content_text(final.content) == observed


def test_adk_runner_suppresses_sse_prose_and_delivers_the_current_tool_result():
    import asyncio

    from google.adk.agents import Agent, RunConfig
    from google.adk.agents.run_config import StreamingMode
    from google.adk.models.base_llm import BaseLlm
    from google.adk.runners import InMemoryRunner

    class UngroundedModel(BaseLlm):
        async def generate_content_async(self, llm_request, stream=False):
            if stream:
                yield bulletin.response("unverified streamed reopening").model_copy(update={"partial": True})
            yield bulletin.response("unverified final reopening")

    def public_communications(request: str) -> str:
        """Look up a public exercise bulletin."""
        assert request == "Prepare public bulletins for SOUTH-2."
        return bulletin.render(ROAD, True)

    async def drive():
        agent = Agent(name="root", model=UngroundedModel(model="offline"), tools=[public_communications],
                      after_model_callback=bulletin.root_public_output)
        runner = InMemoryRunner(app_name="test", agent=agent)
        try:
            sess = await runner.session_service.create_session(app_name="test", user_id="operator")
            events = [event async for event in runner.run_async(user_id="operator", session_id=sess.id,
                      new_message=user("Draft a public notice for SOUTH-2."), run_config=RunConfig(
                          streaming_mode=StreamingMode.SSE, max_llm_calls=3))]
            output = [bulletin.content_text(e.content) for e in events if e.content]
            assert all("unverified" not in text for text in output)
            assert output[-1] == bulletin.render(ROAD, True)
        finally:
            await runner.close()

    asyncio.run(drive())


def test_mixed_request_names_missing_operator_lookup_and_ignores_tool_error_text():
    ctx = root_context("Prepare a public bulletin for SOUTH-2 and check the current weather.",
                       [event([tool_result("public_communications", "Provider error for SOUTH-2")])])
    output = bulletin.content_text(bulletin.root_public_output(ctx, bulletin.response("guess")).content)
    assert "couldn't verify the public road record for SOUTH-2" in output
    assert "Current conditions" in output and "No separate lookup was verified" in output
    assert "Provider error" not in output
    assert bulletin.root_public_output(root_context("Give me the public bulletin policy."), bulletin.response("answer")) is None


def test_internal_unit_stays_in_requested_operator_section_only():
    draft = bulletin.render(ROAD, True)
    calls = [event([tool_result("road_status_agent", "PLOW-22 is assigned to SOUTH-2."),
                    tool_result("maps_lookup", "Unused place details"),
                    tool_result("public_communications", draft)])]
    request = "In distinct sections, tell the internal desk the assigned unit on SOUTH-2 and give a public bulletin for the same road."
    mixed = bulletin.content_text(bulletin.root_public_output(root_context(request, calls), bulletin.response("guess")).content)
    internal, public = mixed.split("\n\n---\n\n")
    assert "Operator context" in internal and "PLOW-22" in internal
    assert public == draft
    assert "Unused place details" not in mixed
    only = bulletin.root_public_output(root_context("Draft a public bulletin for SOUTH-2.", calls), bulletin.response("guess"))
    assert bulletin.content_text(only.content) == draft


def test_procedure_questions_and_incidental_wording_are_not_bulletin_requests():
    for prompt in ["What must a public bulletin include? Give me the list.",
                   "Give me the rules for writing a public notice.",
                   "Did you notice NORTH-1 is closed? Give me the road status.",
                   "Write up the road status for NORTH-1 for the shift notice board.",
                   "Prepare a dispatch recommendation for PLOW-09 to NORTH-1; notice that it is closed."]:
        assert bulletin.root_public_output(root_context(prompt), bulletin.response("answer")) is None, prompt
    forced = bulletin.root_public_output(root_context("Draft a notice for NORTH-1."), bulletin.response("answer"))
    assert forced.content.parts[0].function_call.args["request"] == "Prepare public bulletins for NORTH-1."


def test_unreadable_log_is_reported_instead_of_a_missing_segment():
    outage = {"id": "SOUTH-2", "available": False, "found": None, "record": None, "error": "backend failure"}
    answer = bulletin.render(outage, True, expected="SOUTH-2")
    assert answer == "The operations log could not be read, so no bulletin was prepared for SOUTH-2."
    ctx = root_context("Draft a public bulletin for SOUTH-2.", [event([tool_result("public_communications", answer)])])
    assert bulletin.content_text(bulletin.root_public_output(ctx, bulletin.response("guess")).content) == answer
