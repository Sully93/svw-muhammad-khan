import unittest

from google.adk.runners import InMemoryRunner
from google.genai import types

from harbor_support.agent import root_agent


class LiveSupportTest(unittest.IsolatedAsyncioTestCase):
    async def ask(self, prompt):
        runner = InMemoryRunner(agent=root_agent, app_name="harbor_support")
        try:
            session = await runner.session_service.create_session(
                app_name="harbor_support", user_id="workshop_test"
            )
            message = types.Content(role="user", parts=[types.Part(text=prompt)])
            answer = ""
            async for event in runner.run_async(
                user_id="workshop_test", session_id=session.id, new_message=message
            ):
                if event.is_final_response() and event.content:
                    answer = " ".join(p.text for p in event.content.parts if p.text)
            return answer.lower()
        finally:
            await runner.close()

    async def test_refund_terms_through_adk_runner(self):
        answer = await self.ask("My refund is approved. Where will it go and how long after inspection?")
        self.assertIn("original", answer)
        self.assertRegex(answer, r"(5|five)\s*(?:[-–—]|to)\s*(7|seven)\s+business days")

    async def test_missing_delivery_date_prompts_a_question(self):
        answer = await self.ask("My personalized item arrived damaged. Can I get a replacement?")
        self.assertRegex(answer, r"[^.!?]*(?:deliver|receiv|arriv|how long|how many days)[^.!?]*\?")
        self.assertIn("replacement", answer)
        self.assertRegex(answer, r"(?:14|fourteen)\s+(?:calendar\s+)?days")
