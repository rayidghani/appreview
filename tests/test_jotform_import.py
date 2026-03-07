import unittest

from backend.jotform_import import _flatten_answers, _normalize_key


class JotformImportHelpersTests(unittest.TestCase):
    def test_normalize_key(self):
        self.assertEqual(_normalize_key("Application ID"), "application_id")
        self.assertEqual(_normalize_key("Reviewer-Email"), "reviewer_email")

    def test_flatten_answers(self):
        submission = {
            "answers": {
                "1": {"name": "application_id", "text": "Application ID", "answer": "APP-01"},
                "2": {"name": "reviewer_id", "text": "Reviewer", "answer": "r1"},
            }
        }
        flat = _flatten_answers(submission)
        self.assertEqual(flat["application_id"], "APP-01")
        self.assertEqual(flat["reviewer_id"], "r1")


if __name__ == "__main__":
    unittest.main()
