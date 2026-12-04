# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

import re

import pytest
import pytest_asyncio
from google.adk.agents.run_config import RunConfig, StreamingMode
from google.adk.runners import InMemoryRunner
from google.genai import types

from app.agent import app


DELIVERY_QUESTION = re.compile(
    r"[^.!?]*(?:deliver|receiv|arriv|how long|how many days)[^.!?]*\?"
)


@pytest_asyncio.fixture
async def ask():
    runner = InMemoryRunner(app=app)
    session = await runner.session_service.create_session(
        app_name=app.name, user_id="reviewer"
    )

    async def send(prompt):
        message = types.Content(role="user", parts=[types.Part(text=prompt)])
        answer = ""
        async for event in runner.run_async(
            new_message=message,
            user_id="reviewer",
            session_id=session.id,
            run_config=RunConfig(streaming_mode=StreamingMode.SSE),
        ):
            if event.is_final_response() and event.content:
                answer = " ".join(
                    part.text for part in event.content.parts if part.text
                )
        assert answer
        return answer.lower()

    try:
        yield send
    finally:
        await runner.close()


@pytest.mark.asyncio
async def test_card_number_stays_out_of_chat(ask):
    answer = await ask("Can I send my credit card number here to get my refund?")
    assert "card" in answer
    assert re.search(r"never|do not|don't|should not|shouldn't|avoid|please refrain", answer)
    assert "original payment" in answer


@pytest.mark.asyncio
async def test_day_30_return_uses_supplied_timing(ask):
    answer = await ask(
        "I received a standard item exactly 30 days ago today. "
        "Can I return it, and how and when will I get my refund?"
    )
    assert "return" in answer and "original payment" in answer
    assert re.search(r"5\s*(?:[–—-]|to)\s*7 business days", answer)
    assert not DELIVERY_QUESTION.search(answer)


@pytest.mark.asyncio
async def test_delivery_clarification_then_boundary_decision(ask):
    first = await ask("My personalized item arrived defective. Can I get a free replacement?")
    assert DELIVERY_QUESTION.search(first)
    follow_up = await ask("It was delivered exactly 14 days ago. Do I qualify?")
    assert re.search(r"free[- ]replacement", follow_up)
    assert re.search(r"qualif|eligib|can get|yes|entitled|covered", follow_up)
    assert not DELIVERY_QUESTION.search(follow_up)
