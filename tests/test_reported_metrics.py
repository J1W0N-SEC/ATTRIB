"""README <-> artifact consistency. Offline: no arvo.db, no API key, stdlib only.

    python -m unittest discover -s tests -v
"""
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "code"))
import verify_reported_metrics as v  # noqa: E402

README = (ROOT / "README.md").read_text(encoding="utf-8")


class ReportedMetricsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.got = v.compute()

    def test_every_reported_value_reproduces(self):
        for key, expected in v.EXPECTED.items():
            with self.subTest(key=key):
                self.assertEqual(self.got[key], expected)

    def test_readme_prints_the_verified_figures(self):
        # Figures as they appear in README tables and text.
        figures = [
            "0.500 (41/82)", "0.594 (41/69)", "0.543", "0.922", "86.65%", "70.40% (88/125)",
            "0.304 (7/23)", "0.778 (7/9)", "0.438", "0.750", "65.38%", "64.29% (9/14)",
            "| 85.49% | 78.14% | 47.00% | 68.12% |", "| 85.49% | 73.24% | 46.43% | 56.52% |",
            "| 86.65% | 75.13% | 50.00% | 59.42% |", "| 86.65% | 50.00% | 0.00% | 0.00% |",
            "| 85.30% | 78.03% | 47.47% (47/99) | 68.12% |", "| 82.40% | 71.45% | 46.43% (39/84) | 56.52% |",
            "82.69%", "84.62%", "8/15 Dependency", "8/9 Dependency", "**different runs**",
            "117 of 125 Stage 3 responses", "481 of 517 cases", "445 of the 517 cases", "38 of 52",
        ]
        flat = re.sub(r"\s+", " ", README)
        for fig in figures:
            with self.subTest(fig=fig):
                self.assertIn(fig, flat)

    def test_readme_stage_rows_match_computed(self):
        for stage in ("stage1", "stage2"):
            for rule in ("draft_rule", "unknown_as_error"):
                acc, bal, prec, rec = self.got[f"517.{stage}.{rule}"].split(" / ")
                if rule == "draft_rule":
                    prec = prec.split(" ")[0]  # README prints the percentage only
                with self.subTest(stage=stage, rule=rule):
                    self.assertIn(f"| {acc} | {bal} | {prec} | {rec} |", README)

    def test_label_free_stages_do_not_reference_labels(self):
        for name in ("llm_inference_results_checkpoint_module1_bugtype_groups.json",
                     "llm_inference_results_checkpoint_module2_subgroups.json"):
            with self.subTest(name=name):
                text = (ROOT / "artifacts" / name).read_text(encoding="utf-8")
                self.assertIsNone(v.LABEL_MENTION.search(text))

    def test_recomputed_files_match_stored_when_present(self):
        self.assertEqual(v.compare_recomputed(), 0)


if __name__ == "__main__":
    unittest.main()
