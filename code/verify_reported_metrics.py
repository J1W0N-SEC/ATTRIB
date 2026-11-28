"""Recompute every number the README reports from the shipped artifacts.

Needs only the files in artifacts/ and docs/appendix/ (no arvo.db, no API key).
Each value is computed directly from per-case rows, independently of
04_evaluate_llm_inference.py, and compared with the value printed in the
README. Exit status 1 if any of them differ.

    python code/verify_reported_metrics.py
"""
import csv
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ART = ROOT / "artifacts"
MAIN, DEP = "Main_Project_Specific", "Dependency_Specific"

# Mentions of the heuristic reference in model-written text.
LABEL_MENTION = re.compile(r"heuristic (ground truth|GT)|\bGT\b|ground[ _-]truth", re.I)

# Values as printed in README.md (percentages to 2 dp, ratios to 3 dp).
EXPECTED = {
    "517.cases": "448 / 69", "517.dep_precision": "0.500 (41/82)", "517.dep_recall": "0.594 (41/69)",
    "517.dep_f1": "0.543", "517.main_f1": "0.922", "517.type_accuracy": "86.65%",
    "517.balanced_accuracy": "75.13%", "517.always_main_accuracy": "86.65%",
    "517.sub_group_type_match": "70.40% (88/125)",
    "52.cases": "43 / 9", "52.dep_precision": "0.304 (7/23)", "52.dep_recall": "0.778 (7/9)",
    "52.dep_f1": "0.438", "52.main_f1": "0.750", "52.type_accuracy": "65.38%",
    "52.always_main_accuracy": "82.69%", "52.sub_group_type_match": "64.29% (9/14)",
    "517.arvo_baseline": "86.65% / 50.00% / 0 dependency predictions",
    "52.arvo_baseline": "82.69% / 50.00% / 0 dependency predictions",
    "517.stage1.answers": "99 Dependency, 416 Main, 1 Unknown, 1 missing",
    "517.stage1.draft_rule": "85.49% / 78.14% / 47.00% (47/100) / 68.12%",
    "517.stage1.unknown_as_error": "85.30% / 78.03% / 47.47% (47/99) / 68.12%",
    "517.stage2.answers": "84 Dependency, 417 Main, 16 Unknown cases",
    "517.stage2.draft_rule": "85.49% / 73.24% / 46.43% (39/84) / 56.52%",
    "517.stage2.unknown_as_error": "82.40% / 71.45% / 46.43% (39/84) / 56.52%",
    "52.stage1_vs_stage3": "14 changed, 2 fixed, 12 broken; per-case 84.62%",
    "52.stage1_provenance": "stage1 from the 517-run checkpoint (14/14 CSV rows match); pilot features differ in 52/52 cases",
    "52.stage1.unknown_as_error": "84.62% / 86.30% / 53.33% (8/15) / 88.89%",
    "517.label_mentions": "117/125 sub-groups, 481/517 cases",
    "52.label_mentions": "14/14 sub-groups, 52/52 cases",
    "517.labels_in_prompt": "445/517 cases",
    "52.labels_in_prompt": "38/52 cases",
}


def load(name):
    return json.loads((ART / name).read_text(encoding="utf-8"))


def pct(x):
    return f"{x * 100:.2f}%"


def confusion(pred, label):
    """pred/label: dict localId -> type. Anything not MAIN/DEP counts as wrong."""
    ids = list(label)
    pos = sum(label[i] == DEP for i in ids)
    neg = len(ids) - pos
    pdep = sum(pred.get(i) == DEP for i in ids)
    pmain = sum(pred.get(i) == MAIN for i in ids)
    tp = sum(label[i] == DEP and pred.get(i) == DEP for i in ids)
    tn = sum(label[i] == MAIN and pred.get(i) == MAIN for i in ids)
    return dict(n=len(ids), pos=pos, neg=neg, pdep=pdep, pmain=pmain, tp=tp, tn=tn,
                acc=(tp + tn) / len(ids), bal=(tp / pos + tn / neg) / 2,
                prec=tp / pdep if pdep else 0.0, rec=tp / pos)


def stage_summary(c):
    return f"{pct(c['acc'])} / {pct(c['bal'])} / {pct(c['prec'])} ({c['tp']}/{c['pdep']}) / {pct(c['rec'])}"


def final_stage(slice_name, eval_file, inference_file):
    data = load(eval_file)
    rows = data["detailed_results"]
    assert len({r["localId"] for r in rows}) == len(rows), "duplicate case ids"
    label = {r["localId"]: r["gt_type"] for r in rows}
    pred = {r["localId"]: r["llm_type"] for r in rows}
    c = confusion(pred, label)
    f1 = 2 * c["tp"] / (c["pdep"] + c["pos"])
    main_tp = c["tn"]
    main_f1 = 2 * main_tp / (c["pmain"] + c["neg"])
    groups = defaultdict(list)
    for r in rows:
        groups[r["sub_group_id"]].append(r["type_match"])
    perfect = sum(all(v) for v in groups.values())
    out = {
        f"{slice_name}.cases": f"{c['neg']} / {c['pos']}",
        f"{slice_name}.dep_precision": f"{c['prec']:.3f} ({c['tp']}/{c['pdep']})",
        f"{slice_name}.dep_recall": f"{c['rec']:.3f} ({c['tp']}/{c['pos']})",
        f"{slice_name}.dep_f1": f"{f1:.3f}",
        f"{slice_name}.main_f1": f"{main_f1:.3f}",
        f"{slice_name}.type_accuracy": pct(c["acc"]),
        f"{slice_name}.always_main_accuracy": pct(c["neg"] / c["n"]),
        f"{slice_name}.sub_group_type_match": f"{pct(perfect / len(groups))} ({perfect}/{len(groups)})",
    }
    if slice_name == "517":
        out["517.balanced_accuracy"] = pct(c["bal"])
    base = data["summary"]["arvo_baseline"]
    out[f"{slice_name}.arvo_baseline"] = (f"{pct(base['accuracy_type'])} / {pct(base['balanced_accuracy_type'])} / "
                                         f"{base['predicted_dependency']} dependency predictions")

    infs = load(inference_file)["root_cause_inferences"]
    model_text = lambda i: str(i.get("llm_reasoning_process") or "") + str(i.get("group_pattern_justification") or "")
    hit = [i for i in infs if LABEL_MENTION.search(model_text(i))]
    total = sum(len(i["localIds"]) for i in infs)
    out[f"{slice_name}.label_mentions"] = (f"{len(hit)}/{len(infs)} sub-groups, "
                                          f"{sum(len(i['localIds']) for i in hit)}/{total} cases")
    # 03_llm_inference_modules.py lists the heuristic type/dependency of the
    # first five cases of each sub-group in the Stage 3 prompt.
    out[f"{slice_name}.labels_in_prompt"] = f"{sum(min(5, len(i['localIds'])) for i in infs)}/{total} cases"
    return out, label


def stage1(label):
    ck = load("llm_inference_results_checkpoint_module1_bugtype_groups.json")
    answers = {int(k): v["root_cause_type"] for g in ck["bug_type_groups"]
               for k, v in g["individual_root_causes"].items()}
    counts = Counter(answers.values())
    missing = len(set(label) - set(answers))
    # The draft's figures are reproduced when the missing case counts as Main
    # and the Unknown answer counts as a Dependency prediction.
    draft = {i: (DEP if answers.get(i, MAIN) not in (MAIN, DEP) else answers.get(i, MAIN)) for i in label}
    return {
        "517.stage1.answers": (f"{counts[DEP]} Dependency, {counts[MAIN]} Main, "
                               f"{sum(v for k, v in counts.items() if k not in (MAIN, DEP))} Unknown, {missing} missing"),
        "517.stage1.draft_rule": stage_summary(confusion(draft, label)),
        "517.stage1.unknown_as_error": stage_summary(confusion(answers, label)),
    }


def stage2(label):
    sub_groups = load("llm_inference_results_checkpoint_module2_subgroups.json")["sub_groups"]
    answers = {int(i): sg["inferred_root_cause_type"] for sg in sub_groups for i in sg["localIds"]}
    counts = Counter(answers.get(i) for i in label)
    # The draft's figures are reproduced when Unknown sub-groups count as Main.
    draft = {i: (MAIN if answers.get(i) not in (MAIN, DEP) else answers[i]) for i in label}
    return {
        "517.stage2.answers": (f"{counts[DEP]} Dependency, {counts[MAIN]} Main, "
                               f"{sum(v for k, v in counts.items() if k not in (MAIN, DEP))} Unknown cases"),
        "517.stage2.draft_rule": stage_summary(confusion(draft, label)),
        "517.stage2.unknown_as_error": stage_summary(confusion(answers, label)),
    }


def pilot_disagreements(label52):
    with (ROOT / "docs/appendix/stage1_vs_stage3_disagreements.csv").open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    ids = [int(x) for x in (ROOT / "docs/appendix/eval_set_52_localIds.csv").read_text(encoding="utf-8").split()[1:]]
    assert set(ids) == set(label52), "eval_set_52_localIds.csv does not match the 52-case evaluation"
    fixed = sum(r["stage1_correct"] == "False" and r["stage3_correct"] == "True" for r in rows)
    broke = sum(r["stage1_correct"] == "True" and r["stage3_correct"] == "False" for r in rows)
    final = load("evaluation_results_uuv52_regen.json")["detailed_results"]
    stage3_correct = sum(r["type_match"] for r in final)
    # Where the pilot's "Stage 1" answers come from: the CSV's stage1 column equals the
    # 517-case run's Module 1 checkpoint, while the pilot's Stage 3 comes from a separate
    # run whose features differ. So the CSV compares two runs, not two stages of one run.
    ck = load("llm_inference_results_checkpoint_module1_bugtype_groups.json")
    s1_517 = {int(k): v["root_cause_type"] for g in ck["bug_type_groups"] for k, v in g["individual_root_causes"].items()}
    same = sum(s1_517.get(int(r["localId"])) == r["stage1_type"] for r in rows)
    pilot_feat = {int(f["localId"]): f for f in load("llm_inference_results_partial.json")["features"]}
    full_feat = {int(f["localId"]): f for f in load("llm_inference_results.json")["features"]}
    differ = sum(json.dumps(pilot_feat[i].get("patch_summary")) != json.dumps(full_feat[i].get("patch_summary")) for i in pilot_feat)
    label52 = {r["localId"]: r["gt_type"] for r in final}
    return {
        "52.stage1_vs_stage3": (f"{len(rows)} changed, {fixed} fixed, {broke} broken; "
                                f"per-case {pct((stage3_correct + broke - fixed) / len(final))}"),
        "52.stage1_provenance": (f"stage1 from the 517-run checkpoint ({same}/{len(rows)} CSV rows match); "
                                 f"pilot features differ in {differ}/{len(pilot_feat)} cases"),
        "52.stage1.unknown_as_error": stage_summary(confusion({i: s1_517.get(i) for i in label52}, label52)),
    }


def compute():
    got, label517 = final_stage("517", "evaluation_results_uuv517.json", "llm_inference_results.json")
    got52, label52 = final_stage("52", "evaluation_results_uuv52_regen.json", "llm_inference_results_partial.json")
    got.update(got52)
    got.update(stage1(label517))
    got.update(stage2(label517))
    got.update(pilot_disagreements(label52))
    return got


def _flatten(obj, prefix=""):
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield from _flatten(v, f"{prefix}.{k}" if prefix else k)
    else:
        yield prefix, obj


def compare_recomputed():
    """Compare evaluation_recomputed_*.json (from reproduce_paper_metrics.sh)
    with the stored evaluation files. Fields that need arvo.db are skipped."""
    bad = 0
    for stored, fresh in (("evaluation_results_uuv517.json", "evaluation_recomputed_uuv517.json"),
                          ("evaluation_results_uuv52_regen.json", "evaluation_recomputed_uuv52.json")):
        if not (ART / fresh).exists():
            continue
        a = dict(_flatten(load(stored)))
        b = dict(_flatten(load(fresh)))
        keys = [k for k in a if k in b and "bha_" not in k and not k.startswith("summary.arvo_baseline")]
        diff = [k for k in keys if a[k] != b[k] and not (isinstance(a[k], float) and isinstance(b[k], float)
                                                          and abs(a[k] - b[k]) < 1e-9)]
        bad += len(diff)
        print(f"{'OK  ' if not diff else 'DIFF'} {fresh} vs {stored}: {len(keys) - len(diff)}/{len(keys)} fields equal"
              + (f" ({', '.join(diff[:5])})" if diff else ""))
    return bad


def main():
    got = compute()
    bad = compare_recomputed()
    for key in EXPECTED:
        ok = got.get(key) == EXPECTED[key]
        bad += not ok
        print(f"{'OK  ' if ok else 'DIFF'} {key:32} {got.get(key)}" + ("" if ok else f"   (README: {EXPECTED[key]})"))
    print(f"\n{len(EXPECTED) - bad}/{len(EXPECTED)} README values reproduced from artifacts")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
