"""Unit and route tests for the Learner's Driving Test Quiz Flask app."""

import unittest

from app import QUESTION_MAP, app
from questions import CATEGORIES, QUESTIONS


class TestQuestionBank(unittest.TestCase):
    def test_questions_not_empty(self):
        self.assertGreaterEqual(len(QUESTIONS), 15)

    def test_question_structure(self):
        seen_ids = set()
        for q in QUESTIONS:
            self.assertIn(q["category"], CATEGORIES)
            self.assertNotEqual(q["category"], "All")
            self.assertNotIn(q["id"], seen_ids)
            seen_ids.add(q["id"])
            self.assertEqual(len(q["options"]), 4)
            self.assertTrue(0 <= q["correct_index"] < len(q["options"]))
            self.assertTrue(q["question"].strip())
            self.assertTrue(q["explanation"].strip())


class TestQuizApp(unittest.TestCase):
    def setUp(self):
        app.config["TESTING"] = True
        self.client = app.test_client()

    def test_index_page(self):
        resp = self.client.get("/")
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b"Learner's Driving Test Quiz", resp.data)
        self.assertIn(b"Road Signs", resp.data)

    def test_quiz_and_result_redirect_without_session(self):
        resp_quiz = self.client.get("/quiz")
        self.assertEqual(resp_quiz.status_code, 302)
        self.assertTrue(resp_quiz.location.endswith("/"))

        resp_result = self.client.get("/result")
        self.assertEqual(resp_result.status_code, 302)
        self.assertTrue(resp_result.location.endswith("/"))

    def test_start_quiz_filters_category_and_count(self):
        resp = self.client.post(
            "/start",
            data={"category": "Road Signs", "count": "3"},
            follow_redirects=True,
        )
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b"Question 1 of 3", resp.data)
        self.assertIn(b"Road Signs", resp.data)

        with self.client.session_transaction() as sess:
            quiz = sess["quiz"]
            self.assertEqual(len(quiz["question_ids"]), 3)
            for qid in quiz["question_ids"]:
                self.assertEqual(QUESTION_MAP[qid]["category"], "Road Signs")

    def test_submit_without_option_shows_error(self):
        self.client.post("/start", data={"category": "All", "count": "5"})
        resp = self.client.post(
            "/quiz", data={"action": "submit"}, follow_redirects=True
        )
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b"Please select an answer before submitting.", resp.data)

    def test_submit_invalid_option_shows_error(self):
        self.client.post("/start", data={"category": "All", "count": "5"})
        resp = self.client.post(
            "/quiz",
            data={"action": "submit", "option": "99"},
            follow_redirects=True,
        )
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b"Invalid option selected.", resp.data)

    def test_full_quiz_pass_flow(self):
        self.client.post("/start", data={"category": "All", "count": "5"})

        with self.client.session_transaction() as sess:
            qids = list(sess["quiz"]["question_ids"])

        for qid in qids:
            correct_idx = str(QUESTION_MAP[qid]["correct_index"])
            resp = self.client.post(
                "/quiz",
                data={"action": "submit", "option": correct_idx},
                follow_redirects=True,
            )
            self.assertEqual(resp.status_code, 200)
            self.assertIn(b"Correct!", resp.data)

            resp = self.client.post(
                "/quiz", data={"action": "next"}, follow_redirects=True
            )
            self.assertEqual(resp.status_code, 200)

        self.assertIn(b"PASSED", resp.data)
        self.assertIn(b"5 / 5 (100%)", resp.data)

    def test_full_quiz_fail_flow(self):
        self.client.post("/start", data={"category": "All", "count": "5"})

        with self.client.session_transaction() as sess:
            qids = list(sess["quiz"]["question_ids"])

        for qid in qids:
            wrong_idx = str((QUESTION_MAP[qid]["correct_index"] + 1) % 4)
            resp = self.client.post(
                "/quiz",
                data={"action": "submit", "option": wrong_idx},
                follow_redirects=True,
            )
            self.assertEqual(resp.status_code, 200)
            self.assertIn(b"Incorrect.", resp.data)

            resp = self.client.post(
                "/quiz", data={"action": "next"}, follow_redirects=True
            )
            self.assertEqual(resp.status_code, 200)

        self.assertIn(b"NEEDS PRACTICE", resp.data)
        self.assertIn(b"0 / 5 (0%)", resp.data)

    def test_reset_clears_session(self):
        self.client.post("/start", data={"category": "All", "count": "5"})
        resp = self.client.get("/reset", follow_redirects=True)
        self.assertEqual(resp.status_code, 200)
        with self.client.session_transaction() as sess:
            self.assertNotIn("quiz", sess)


if __name__ == "__main__":
    unittest.main()
