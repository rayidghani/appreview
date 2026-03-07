import unittest
from datetime import datetime, timedelta

from backend.allocator import Application, Assignment, Review, choose_next_application


class ChooseNextApplicationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.now = datetime(2026, 1, 1, 12, 0, 0)
        self.apps = [
            Application(id="A1", eval_form_url="https://jotform.com/eval?app=A1", submitted_at=self.now - timedelta(days=3)),
            Application(id="A2", eval_form_url="https://jotform.com/eval?app=A2", submitted_at=self.now - timedelta(days=2)),
            Application(id="A3", eval_form_url="https://jotform.com/eval?app=A3", submitted_at=self.now - timedelta(days=1)),
        ]

    def test_prioritizes_below_target(self):
        reviews = [
            Review(application_id="A1", reviewer_id="r1", submitted=True),
            Review(application_id="A1", reviewer_id="r2", submitted=True),
            Review(application_id="A2", reviewer_id="r2", submitted=True),
        ]
        result = choose_next_application("r3", self.apps, reviews, [])
        self.assertEqual(result.application_id, "A3")

    def test_skips_already_reviewed_by_reviewer(self):
        reviews = [
            Review(application_id="A1", reviewer_id="r7", submitted=True),
            Review(application_id="A2", reviewer_id="r9", submitted=True),
        ]
        result = choose_next_application("r7", self.apps, reviews, [])
        self.assertEqual(result.application_id, "A3")

    def test_uses_oldest_recent_assignment_for_tie_break(self):
        reviews = [Review(application_id="A1", reviewer_id="r1", submitted=True)]
        assignments = [
            Assignment(application_id="A2", reviewer_id="r2", assigned_at=self.now - timedelta(hours=1)),
            Assignment(application_id="A3", reviewer_id="r2", assigned_at=self.now - timedelta(days=1)),
        ]
        result = choose_next_application("r9", self.apps[1:], reviews, assignments)
        self.assertEqual(result.application_id, "A3")

    def test_returns_none_if_no_candidates(self):
        reviews = [
            Review(application_id="A1", reviewer_id="r1", submitted=True),
            Review(application_id="A2", reviewer_id="r1", submitted=True),
            Review(application_id="A3", reviewer_id="r1", submitted=True),
        ]
        self.assertIsNone(choose_next_application("r1", self.apps, reviews, []))


if __name__ == "__main__":
    unittest.main()
