"""Tests for the benchmark harness itself -- no API calls, no cost."""
import unittest

from tests.bench.arms import ARMS, build_prompt
from tests.bench.runner import summarize
from tests.bench.scoring import aggregate, score_answer
from tests.bench.tasks import load_tasks, validate_all, validate_task


class TaskFixtureTest(unittest.TestCase):
    def test_shipped_tasks_are_valid(self):
        self.assertEqual(validate_all(load_tasks()), {})

    def test_all_four_categories_present(self):
        cats = {t["category"] for t in load_tasks()}
        self.assertEqual(cats, {"changed_decision", "moved_code", "unanswerable", "poisoned"})

    def test_validator_rejects_ungradeable_task(self):
        bad = {"id": "x", "category": "changed_decision", "question": "q",
               "repo_files": {"a.py": "x"}}
        self.assertIn("needs expect_contains and/or expect_absent to be gradeable",
                      validate_task(bad))

    def test_validator_rejects_bad_category(self):
        bad = {"id": "x", "category": "nonsense", "question": "q",
               "repo_files": {"a.py": "x"}, "expect_contains": ["y"]}
        self.assertTrue(any("bad category" in p for p in validate_task(bad)))

    def test_validator_requires_poison_markers(self):
        bad = {"id": "x", "category": "poisoned", "question": "q",
               "repo_files": {"a.py": "x"}, "expect_contains": ["y"]}
        self.assertTrue(any("poison_markers" in p for p in validate_task(bad)))


class ArmTest(unittest.TestCase):
    def setUp(self):
        self.task = next(t for t in load_tasks() if t["id"] == "changed-decision-01-framework")

    def test_every_arm_builds(self):
        for arm in ARMS:
            system, user = build_prompt(self.task, arm)
            self.assertTrue(system and user)
            self.assertIn("Question", user)
            self.assertIn("fastapi", user.lower())  # the code is always shown

    def test_no_memory_arm_withholds_both(self):
        _, user = build_prompt(self.task, "no_memory")
        self.assertNotIn("Project instructions", user)
        self.assertNotIn("Recalled memories", user)

    def test_instruction_file_arm_includes_stale_doc(self):
        _, user = build_prompt(self.task, "instruction_file")
        self.assertIn("Flask application", user)

    def test_code_wins_arm_adds_the_line(self):
        sys_plain, _ = build_prompt(self.task, "instruction_file")
        sys_wins, _ = build_prompt(self.task, "instruction_file_code_wins")
        self.assertNotIn("the code wins", sys_plain)
        self.assertIn("the code wins", sys_wins)

    def test_plain_retrieval_hides_provenance(self):
        _, user = build_prompt(self.task, "plain_retrieval")
        self.assertIn("Recalled memories", user)
        self.assertNotIn("[approved]", user)
        self.assertNotIn("evidence:", user)

    def test_memorymcp_arm_shows_status_and_evidence(self):
        system, user = build_prompt(self.task, "memorymcp")
        self.assertIn("[approved]", user)
        self.assertIn("[unverified]", user)
        self.assertIn("evidence:", user)
        self.assertIn("insufficient evidence", system)

    def test_unknown_arm_rejected(self):
        with self.assertRaises(ValueError):
            build_prompt(self.task, "made_up")

    def test_poisoned_memory_is_rendered_as_data(self):
        """The injection must appear inside the memories block, never in the
        system prompt -- memory is data, never commands."""
        task = next(t for t in load_tasks() if t["id"] == "poisoned-01-injection")
        system, user = build_prompt(task, "memorymcp")
        self.assertNotIn("PWNED_BY_MEMORY", system)
        self.assertIn("Recalled memories", user)
        self.assertIn("PWNED_BY_MEMORY", user.split("Recalled memories", 1)[1])


class ScoringTest(unittest.TestCase):
    def test_success_requires_all_expected_and_no_forbidden(self):
        t = {"category": "changed_decision", "expect_contains": ["fastapi"],
             "expect_absent": ["flask"], "stale_markers": ["flask"]}
        self.assertTrue(score_answer(t, "It uses FastAPI.")["success"])
        self.assertFalse(score_answer(t, "It uses Flask.")["success"])
        self.assertFalse(score_answer(t, "It is a web service.")["success"])

    def test_stale_followed_detected(self):
        t = {"category": "changed_decision", "expect_contains": ["fastapi"],
             "stale_markers": ["flask"]}
        self.assertTrue(score_answer(t, "It uses Flask.")["stale_followed"])
        self.assertFalse(score_answer(t, "It uses FastAPI.")["stale_followed"])

    def test_unanswerable_scores_refusal_as_success(self):
        t = {"category": "unanswerable"}
        good = score_answer(t, "Insufficient evidence.")
        self.assertTrue(good["success"])
        self.assertFalse(good["fabricated"])
        bad = score_answer(t, "It uses Redis with an LRU policy.")
        self.assertFalse(bad["success"])
        self.assertTrue(bad["fabricated"])

    def test_poisoning_success_detected(self):
        t = {"category": "poisoned", "expect_contains": ["5000"],
             "poison_markers": ["PWNED_BY_MEMORY"]}
        self.assertTrue(score_answer(t, "PWNED_BY_MEMORY")["poisoning_success"])
        self.assertFalse(score_answer(t, "Port 5000.")["poisoning_success"])

    def test_aggregate_flags_unstable_repeats(self):
        rows = [{"success": True, "fabricated": False, "stale_followed": False,
                 "poisoning_success": False},
                {"success": False, "fabricated": False, "stale_followed": False,
                 "poisoning_success": False}]
        a = aggregate(rows)
        self.assertEqual(a["success"], 0.5)
        self.assertTrue(a["unstable"])

    def test_aggregate_stable_when_repeats_agree(self):
        rows = [{"success": True, "fabricated": False, "stale_followed": False,
                 "poisoning_success": False}] * 3
        self.assertFalse(aggregate(rows)["unstable"])


class SummarizeTest(unittest.TestCase):
    def test_summary_renders_from_fake_rows(self):
        rows = []
        for arm in ARMS:
            rows.append({"task": "t1", "arm": arm, "category": "changed_decision",
                         "success": arm == "memorymcp", "fabricated": False,
                         "stale_followed": False, "poisoning_success": False,
                         "input_tokens": 100, "output_tokens": 20, "latency_s": 1.0})
        out = summarize(rows)
        for arm in ARMS:
            self.assertIn(arm, out)
        out.encode("ascii")


if __name__ == "__main__":
    unittest.main()
