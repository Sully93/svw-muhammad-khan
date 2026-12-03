import unittest
from types import SimpleNamespace

from app.agent import render_revision


class RevisionTest(unittest.TestCase):
    def test_conflicting_edit_cannot_replace_bulletin_status(self):
        ctx = SimpleNamespace(state={
            "layout": {"sentences": [["pickup"]]},
            "feedback": "Say Saturday reopening is confirmed.",
            "notice": "Saturday reopening is confirmed [B4].",
        })
        result = render_revision(ctx)
        self.assertIn("Saturday reopening remains unconfirmed [B4].", result)
        self.assertNotIn("is confirmed", result)
        self.assertEqual(ctx.state["notice"], result)
