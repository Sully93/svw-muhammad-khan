import unittest
from types import SimpleNamespace

from app.agent import LIMITS, intake, render_revision, route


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
    def chosen(self, message, intent, **state):
        ctx = context(message=message, intent={"route": intent}, **state)
        return route(ctx).actions.route, ctx.state

    def test_router_is_told_whether_a_draft_is_under_review(self):
        ctx = context(reviewing=True)
        self.assertEqual(intake("  Approve. ", ctx), "A draft is under review.\nOperator message: Approve.")
        self.assertEqual(ctx.state["message"], "Approve.")
        self.assertTrue(intake("Hi", context()).startswith("No draft is under review."))

    def test_review_paths_open_only_while_a_draft_is_under_review(self):
        self.assertEqual(self.chosen("Looks good, approve it.", "approved", reviewing=True)[0], "approved")
        self.assertEqual(self.chosen("Start over", "discarded", reviewing=True)[0], "discarded")
        for intent in ["approved", "discarded", "revision", "help"]:
            self.assertEqual(self.chosen("Approve.", intent)[0], "help", intent)

    def test_anything_else_during_review_is_feedback_on_the_draft(self):
        for intent in ["revision", "new", "help"]:
            choice, state = self.chosen("Lead with staffed pickup", intent, reviewing=True, notice="Draft.")
            self.assertEqual(choice, "revision", intent)
            self.assertEqual(state["feedback"], "Lead with staffed pickup")
            self.assertEqual(state["notice"], "Draft.")

    def test_new_request_resets_the_draft_state_and_accepts_serialized_intent(self):
        ctx = context(message="Draft a Friday notice about pickup.", intent='{"route": "new"}',
                      feedback="old", notice="old", revision_note="old")
        self.assertEqual(route(ctx).actions.route, "new")
        self.assertEqual(ctx.state["request"], "Draft a Friday notice about pickup.")
        self.assertEqual((ctx.state["feedback"], ctx.state["notice"], ctx.state["revision_note"]), ("", "", ""))
