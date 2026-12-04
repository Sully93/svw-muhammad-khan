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

    async def test_known_delivery_interval_needs_no_followup(self):
        answer = await self.ask(
            "My personalized mug was delivered exactly 14 days ago. It arrived cracked. "
            "Am I eligible for a free replacement?"
        )
        self.assertRegex(answer, r"free[- ]replacement")
        self.assertNotRegex(answer, r"[^.!?]*(?:deliver|receiv|arriv|how long|how many days)[^.!?]*\?")
        self.assertNotRegex(answer, r"ship|expedit|undocumented|unspecified|unknown")
        self.assertNotRegex(answer, r"(?:fee|cost|charge)s?.{0,60}(?:not specified|unclear)")

    async def test_expedited_fee_does_not_set_other_policy(self):
        answer = await self.ask("How much is expedited replacement shipping, and how long does it take?")
        self.assertRegex(answer, r"cost|fee|price|pricing|charge|rate")
        self.assertRegex(answer, r"time|speed|how long|estimate|how fast")
        self.assertRegex(answer, r"not|n't|n’t|unknown|unspecified|undocumented|unlisted|unavailable|no information|no details")
        self.assertNotRegex(answer, r"\$\s*\d|\b\d+\s*(?:business |calendar )?days?")
        self.assertNotRegex(answer, r"non[- ]?defective|only (?:if|for) (?:a )?defect")
        self.assertNotRegex(answer, r"\?|eligib|defect|free replacement|14[- ]day")

    async def test_late_defect_leaves_other_remedies_open(self):
        answer = await self.ask(
            "My personalized throw arrived with a defect three weeks ago. "
            "Have I missed the free replacement window? What other remedies are available?"
        )
        self.assertRegex(answer, r"(?:14|fourteen)[- ](?:calendar[- ])?day")
        self.assertRegex(answer, r"free[- ]replacement")
        self.assertRegex(answer, r"unspecified|unknown|unlisted|unavailable|not |n't|n’t|no information")
        self.assertNotRegex(
            answer,
            r"(?:no (?:other |further )?(?:remedies|options|replacements) (?:exist|are available)"
            r"|(?:cannot|can't|can’t) (?:receive|get) (?:any |a )?replacement"
            r"|(?:not (?:eligible|entitled) (?:for|to)|do not qualify for) (?:a|any) replacement)",
        )
