"""Kill-switch tests: the switch must stop a run before it does anything."""

import os
import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from studypilot import config, runner


class TestKillSwitch(unittest.TestCase):
    def setUp(self):
        config.disengage_kill_switch()

    def tearDown(self):
        config.disengage_kill_switch()

    def test_stop_file_aborts_run_before_any_action(self):
        config.engage_kill_switch("test")
        code = runner.run(
            tasks_path=config.DATA_DIR / "tasks.json",
            run_date=date(2026, 11, 28),
        )
        self.assertEqual(code, 130)

    def test_env_var_aborts_run(self):
        os.environ["STUDYPILOT_STOP"] = "1"
        try:
            code = runner.run(
                tasks_path=config.DATA_DIR / "tasks.json",
                run_date=date(2026, 11, 28),
            )
        finally:
            del os.environ["STUDYPILOT_STOP"]
        self.assertEqual(code, 130)

    def test_clean_run_completes(self):
        code = runner.run(
            tasks_path=config.DATA_DIR / "tasks.json",
            run_date=date(2026, 11, 28),
        )
        self.assertEqual(code, 0)


if __name__ == "__main__":
    unittest.main()
