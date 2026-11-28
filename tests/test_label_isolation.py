"""--withhold-labels keeps reference labels out of every prompt. Offline:
no arvo.db, no API key (the LLM is a stub that records prompts).

    python -m unittest discover -s tests -v
"""
import argparse
import ast
import dataclasses
import importlib.util
import io
import json
import logging
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "code"))
_tmp = tempfile.TemporaryDirectory()
os.environ["ARVO_DB_PATH"] = str(Path(_tmp.name) / "absent.db")  # never touch a real DB

import label_isolation as li  # noqa: E402

spec = importlib.util.spec_from_file_location("m03", ROOT / "code" / "03_llm_inference_modules.py")
m03 = importlib.util.module_from_spec(spec)
with redirect_stdout(io.StringIO()):
    spec.loader.exec_module(m03)

CANARY = "CANARY-LABEL-7f3e"
LOG = logging.getLogger("test")
LOG.addHandler(logging.NullHandler())


def _build(cls, d):
    names = {f.name for f in dataclasses.fields(cls)}
    return cls(**{k: v for k, v in d.items() if k in names})


def _stage3_inputs(n_groups=4):
    ck = json.loads((ROOT / "artifacts/llm_inference_results_checkpoint_module2_subgroups.json").read_text(encoding="utf-8"))
    bgs = []
    for g in ck["bug_type_groups"]:
        bg = _build(m03.BugTypeGroupInfo, g)
        bg.individual_root_causes = {int(k): _build(m03.IndividualRootCause, v) for k, v in g["individual_root_causes"].items()}
        bgs.append(bg)
    sgs = [_build(m03.SubGroupInfo, s) for s in ck["sub_groups"] if len(s["localIds"]) >= 2][:n_groups]
    ids = {i for s in sgs for i in s.localIds}
    feats = [_build(m03.VulnerabilityFeatures, f) for f in ck["features"] if f["localId"] in ids]
    return bgs, sgs, feats


def _run_stage3(ground_truth, guard):
    """Run Module 3 with a stub LLM; return every prompt it would have sent."""
    mod = m03.LLMInferenceModules(llm_api_key="test-key")
    mod.label_guard = guard
    prompts = []
    def fake_openai_call(self, prompt, system_prompt=None, logger=None, max_retries=3):
        # Run the real guard first, then answer without any network access.
        if self.label_guard:
            li.assert_no_label_text(prompt)
            li.assert_no_label_text(system_prompt)
        prompts.append((system_prompt or "") + "\n" + prompt)
        # Alternate answers so the Dependency-only paths (contradiction scan) run too.
        dep = len(prompts) % 2 == 0
        return ("ROOT_CAUSE_TYPE: %s\nGROUP_LEVEL_ROOT_CAUSE_DEPENDENCY: libpng\n"
                "MAIN_PROJECT_SCORE: %s\nDEPENDENCY_SCORE: %s\nCONTRADICTION: no"
                % ("Dependency_Specific" if dep else "Main_Project_Specific",
                   "0.2" if dep else "0.9", "0.8" if dep else "0.1"))

    mod.call_llm = fake_openai_call.__get__(mod)
    bgs, sgs, feats = _stage3_inputs()
    with redirect_stdout(io.StringIO()):
        out = mod.infer_cross_group_root_cause(bgs, sgs, feats, ground_truth=ground_truth)
    return out, prompts


def _labels_with_canary():
    gt, _ = m03.load_ground_truth(str(ROOT / "artifacts/ground_truth_uuv517.json"), LOG)
    for entry in gt.values():
        entry["Heuristically_Root_Cause_Type"] = entry["Heuristically_Root_Cause_Type"] + " " + CANARY
    return gt


class Stage3PromptTests(unittest.TestCase):
    def test_label_informed_mode_puts_labels_in_prompts(self):
        # Positive control: the historical path does leak, so the check can see a leak.
        _, prompts = _run_stage3(_labels_with_canary(), guard=False)
        self.assertTrue(any(CANARY in p for p in prompts))
        self.assertTrue(any(li.LABEL_MARKERS.search(p) for p in prompts))

    def test_guard_refuses_label_informed_prompts(self):
        with self.assertRaises(li.LabelLeakError):
            mod = m03.LLMInferenceModules(llm_api_key="test-key")
            mod.label_guard = True
            mod.call_llm("Analyze.\n- localId 1: Rules R1, GT Type: Main_Project_Specific")

    def test_withhold_mode_sends_no_label_text(self):
        out, prompts = _run_stage3({}, guard=True)
        self.assertTrue(prompts)
        self.assertEqual(len(out), 4)
        for p in prompts:
            self.assertNotIn(CANARY, p)
            self.assertIsNone(li.LABEL_MARKERS.search(p))


class MarkerTests(unittest.TestCase):
    def test_instruction_text_is_not_a_label(self):
        # Present in historical templates regardless of mode; carries no label values.
        for text in ("Analyze the root cause of this vulnerability independently (ignore any ground truth labels).",
                     "7. **Discrepancy Analysis with Heuristic Ground Truth:**\n   If heuristic GT is available and differs",
                     "No heuristic GT available",
                     "- **If Heuristic GT indicates Dependency_Specific and the stack trace shows a dependency path"):
            li.assert_no_label_text(text)

    def test_label_blocks_are_detected(self):
        for text in ("**Heuristic Ground Truth Rules (for self-validation):**",
                     "**Heuristic Ground Truth (for reference and discrepancy analysis):**\n- localId 1: Main_Project_Specific (N/A)",
                     "GT Dependency: zlib", '{"Heuristically_Root_Cause_Type": "Main_Project_Specific"}'):
            with self.assertRaises(li.LabelLeakError):
                li.assert_no_label_text(text)


class ArgumentTests(unittest.TestCase):
    def args(self, **kw):
        base = dict(resume_from=None, output="pilot-withheld.json", project=None, bug_type=None,
                    num=None, offset=0, sample_file=None, localIds=None)
        base.update(kw)
        return argparse.Namespace(**base)

    def test_ids_from_flags_and_sample_file(self):
        self.assertEqual(li.withhold_labels_local_ids(self.args(localIds=["1,2", "3"])), [1, 2, 3])
        with tempfile.TemporaryDirectory() as d:
            for name, body in (("s.json", '{"localIds": [5, 6]}'), ("s.csv", "localId,stratum\n5,a\n6,b\n"), ("s.txt", "# x\n5\n6\n")):
                p = Path(d, name)
                p.write_text(body, encoding="utf-8")
                self.assertEqual(li.withhold_labels_local_ids(self.args(sample_file=str(p))), [5, 6])

    def test_rejected_runs(self):
        for kw in ({}, {"localIds": ["1"], "resume_from": "ck.json"},
                   {"localIds": ["1"], "output": li.HISTORICAL_OUTPUT}, {"localIds": ["1"], "project": "p"},
                   {"localIds": ["1"], "num": 5}, {"localIds": ["1,1"]}):
            with self.subTest(kw=kw), self.assertRaises(ValueError):
                li.withhold_labels_local_ids(self.args(**kw))


class MainWiringTests(unittest.TestCase):
    def test_reference_file_is_only_read_outside_withhold_mode(self):
        tree = ast.parse((ROOT / "code/03_llm_inference_modules.py").read_text(encoding="utf-8"))
        main = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "main")
        gate = [n for n in ast.walk(main) if isinstance(n, ast.If) and ast.unparse(n.test) == "args.withhold_labels"
                and any("load_ground_truth" in ast.unparse(s) for s in n.orelse)]
        self.assertEqual(len(gate), 1)
        self.assertIn("{}", ast.unparse(gate[0].body[0]))
        reads = [n for n in ast.walk(main) if isinstance(n, ast.Attribute) and ast.unparse(n) == "args.gt_file"]
        inside_else = {id(n) for s in gate[0].orelse for n in ast.walk(s)}
        self.assertTrue(reads and all(id(n) in inside_else for n in reads))

    def test_historical_loader_unchanged(self):
        gt, data = m03.load_ground_truth(str(ROOT / "artifacts/ground_truth_uuv52.json"), LOG)
        self.assertEqual(len(gt), 52)
        self.assertEqual(len(data["ground_truth"]), 52)


if __name__ == "__main__":
    unittest.main()


class ValidationSampleTests(unittest.TestCase):
    def test_committed_sample_matches_the_preregistered_rule(self):
        import select_validation_sample as sv
        self.assertEqual((ROOT / "docs/validation/sample_2026-11-28.csv").read_text(encoding="utf-8"), sv.render(sv.select()))

    def test_sample_is_balanced_and_carries_no_labels(self):
        import select_validation_sample as sv
        text = sv.SAMPLE_FILE.read_text(encoding="utf-8")
        self.assertEqual(text.splitlines()[0], "localId")
        self.assertEqual(len(text.splitlines()) - 1, 24)
        gt = {int(r["localId"]): r["Heuristically_Root_Cause_Type"]
              for r in json.loads((ROOT / "artifacts/ground_truth_uuv517.json").read_text(encoding="utf-8"))["ground_truth"]}
        ids = [int(x) for x in text.splitlines()[1:]]
        self.assertEqual(sorted(gt[i] for i in ids).count("Dependency_Specific"), 12)
        self.assertIsNone(li.LABEL_MARKERS.search(text))
