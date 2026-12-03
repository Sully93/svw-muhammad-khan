import unittest

from harbor_support.agent import POLICY, PROMPTS, root_agent


class PromptTests(unittest.TestCase):
    def test_policy_is_included_verbatim(self):
        self.assertTrue(root_agent.instruction.endswith(POLICY))
        for number in range(1, 7):
            self.assertIn(f"\n{number}.", POLICY)

    def test_informational_agent_has_no_order_tools(self):
        self.assertEqual(root_agent.tools, [])

    def test_prompt_modes_share_faq_source(self):
        self.assertEqual(set(PROMPTS), {"baseline", "revised"})
        self.assertNotEqual(PROMPTS["baseline"], PROMPTS["revised"])
