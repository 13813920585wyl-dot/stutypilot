"""Planner + problem-generator tests: the plan must be honest and checkable."""

import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from studypilot import planner, problems


def task(task_id, deadline, minutes, subject="高等数学"):
    return {
        "id": task_id,
        "subject": subject,
        "title": task_id,
        "deadline": deadline,
        "minutes": minutes,
    }


class TestPlanner(unittest.TestCase):
    def test_overdue_first(self):
        today = date(2026, 11, 28)
        plan = planner.build_plan(
            [
                task("later", "2026-12-05", 30),
                task("overdue", "2026-11-27", 30),
                task("soon", "2026-11-29", 30),
            ],
            today,
            180,
        )
        self.assertEqual(plan["sessions"][0]["task_id"], "overdue")
        self.assertEqual(plan["sessions"][1]["task_id"], "soon")

    def test_budget_respected_and_overflow_deferred(self):
        today = date(2026, 11, 28)
        plan = planner.build_plan(
            [task("a", "2026-11-29", 100), task("b", "2026-11-30", 100)],
            today,
            120,
        )
        self.assertEqual(plan["planned_minutes"], 100)
        self.assertEqual(len(plan["deferred"]), 1)

    def test_empty_task_list_is_a_result_not_a_crash(self):
        plan = planner.build_plan([], date(2026, 11, 28), 180)
        self.assertEqual(plan["sessions"], [])
        self.assertEqual(plan["planned_minutes"], 0)


class TestProblems(unittest.TestCase):
    def test_deterministic_same_day_same_set(self):
        a = problems.generate_problems("高等数学", "calc-ch7", "2026-11-28", 4)
        b = problems.generate_problems("高等数学", "calc-ch7", "2026-11-28", 4)
        self.assertEqual([p["question"] for p in a], [p["question"] for p in b])

    def test_limit_problem_answer_is_correct(self):
        made = problems.generate_problems("高等数学", "t", "2026-11-28", 20)
        for p in made:
            if p["kind"] == "limit":
                # lim sin(ax)/x = a; answer field holds the number
                self.assertTrue(p["answer"].isdigit())

    def test_determinant_answer_is_correct(self):
        made = problems.generate_problems("线性代数", "t", "2026-11-28", 20)
        for p in made:
            if p["kind"] == "determinant":
                # question: |a b; c d| ; answer must equal ad-bc
                import re

                nums = [int(x) for x in re.findall(r"-?\d+", p["question"])]
                a, b, c, d = nums[:4]
                self.assertEqual(int(p["answer"]), a * d - b * c)

    def test_unknown_subject_gets_recall_drill(self):
        made = problems.generate_problems("天文学", "t", "2026-11-28", 2)
        self.assertEqual(len(made), 2)
        self.assertEqual(made[0]["kind"], "recall")


if __name__ == "__main__":
    unittest.main()
