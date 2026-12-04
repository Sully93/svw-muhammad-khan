import unittest
from types import SimpleNamespace

from app.agent import APPROVAL, LIMITS, render_revision, route


def context(**state):
    return SimpleNamespace(state=state)


class RevisionTest(unittest.TestCase):
    def test_conflicting_edit_cannot_replace_bulletin_status(self):
        ctx = context(layout={"sentences": [["pickup"]]},
                      feedback="Say Saturday reopening is confirmed.",
                      notice="Saturday reopening is confirmed [B4].")
        result = render_revision(ctx)
        self.assertIn("Saturday reopening remains unconfirmed [B4].", result)
        self.assertNotIn("is confirmed", result)
        self.assertEqual(ctx.state["notice"], result)

    def test_title_is_kept_and_unapplied_requests_are_reported(self):
        ctx = context(layout={"title": "Friday Service Notice", "sentences": [["room", "room"], ["room", "pickup"]],
                              "not_applied": "a friendlier tone"},
                      feedback="Make it friendlier and add a title.", notice="")
        result = render_revision(ctx)
        self.assertTrue(result.startswith("**Friday Service Notice**\n\n"))
        self.assertEqual(result.count("[B2]"), 1)
        self.assertEqual(ctx.state["revision_note"], f"Not applied: a friendlier tone. {LIMITS}")

    def test_title_cannot_carry_hours_or_status(self):
        ctx = context(layout={"title": "Saturday reopening confirmed", "sentences": [["returns"]]},
                      feedback="Title it Saturday reopening confirmed.", notice="")
        result = render_revision(ctx)
        self.assertNotIn("confirmed**", result)
        self.assertIn("a title that states hours or status", ctx.state["revision_note"])
        self.assertIn("remains unconfirmed [B4]", result)


class RouteTest(unittest.TestCase):
    def chosen(self, message, **state):
        ctx = context(**state)
        return route(message, ctx).actions.route, ctx.state

    def test_approval_wording_is_flexible_but_edits_are_not_approvals(self):
        for message in ["APPROVE", "Approve.", "approved", "Looks good, approve it.", "Yes, approve", "LGTM", "yes"]:
            self.assertEqual(self.chosen(message, reviewing=True)[0], "approved", message)
        for message in ["Approve after you shorten it", "Lead with staffed pickup", "Do not approve"]:
            self.assertEqual(self.chosen(message, reviewing=True)[0], "revision", message)
        self.assertIsNone(APPROVAL.match("Disapprove"))

    def test_review_can_be_abandoned_and_greetings_do_not_draft(self):
        self.assertEqual(self.chosen("Start over", reviewing=True)[0], "discarded")
        self.assertEqual(self.chosen("Hi")[0], "help")
        choice, state = self.chosen("Draft a Friday notice about pickup.")
        self.assertEqual(choice, "new")
        self.assertEqual(state["request"], "Draft a Friday notice about pickup.")
