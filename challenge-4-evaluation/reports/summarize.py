"""Condense ADK eval result files into one comparison report.

usage: python summarize.py OUT.json LABEL=RESULT.evalset_result.json[,RESULT2...] [LABEL=...]
Each RESULT file is written by `adk eval` under <agent>/.adk/eval_history/. Several files for
one label are merged by case, so cases can be run one at a time. A case whose inference or
judging failed has no scores and is reported as not evaluated, never as passed.
"""
import json
import sys
from pathlib import Path

INFORMATIONAL = {"tool_call_count_v1", "inference_call_count_v1", "token_usage_v1", "invocation_duration_v1"}


def text(content):
    return "\n".join(p["text"] for p in (content or {}).get("parts") or [] if p.get("text") and not p.get("thought"))


def load(path):
    data = json.loads(Path(path).read_text())
    return json.loads(data) if isinstance(data, str) else data


def summarize(paths):
    cases = {}
    results = [case for path in paths.split(",") for case in load(path)["eval_case_results"]]
    for case in results:
        turns = []
        for turn in case["eval_metric_result_per_invocation"]:
            scores, rubrics = {}, {}
            for metric in turn["eval_metric_results"]:
                if metric["metric_name"] in INFORMATIONAL:
                    continue
                scores[metric["metric_name"]] = metric["score"]
                for rubric in (metric.get("details") or {}).get("rubric_scores") or []:
                    rubrics[rubric["rubric_id"]] = {"score": rubric["score"], "rationale": rubric.get("rationale")}
            turns.append({"prompt": text(turn["actual_invocation"]["user_content"]),
                          "reply": text(turn["actual_invocation"].get("final_response")),
                          "scores": scores, "rubrics": rubrics})
        overall = {m["metric_name"]: {"score": m["score"], "threshold": m["threshold"]}
                   for m in case["overall_eval_metric_results"] if m["metric_name"] not in INFORMATIONAL}
        evaluated = bool(overall) and all(m["score"] is not None for m in overall.values())
        passed = evaluated and all(m["score"] >= m["threshold"] for m in overall.values())
        if evaluated or case["eval_id"] not in cases:
            cases[case["eval_id"]] = {"evaluated": evaluated, "passed": passed, "overall": overall, "turns": turns}
    return cases


def main():
    out, runs = sys.argv[1], dict(arg.split("=", 1) for arg in sys.argv[2:])
    report = {label: summarize(path) for label, path in runs.items()}
    Path(out).write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    metrics = sorted({name for cases in report.values() for case in cases.values() for name in case["overall"]})
    rubrics = sorted({name for cases in report.values() for case in cases.values()
                      for turn in case["turns"] for name in turn["rubrics"]})
    print("| Measure | " + " | ".join(report) + " |\n| --- | " + " | ".join("---:" for _ in report) + " |")

    def row(name, count):
        print(f"| {name} | " + " | ".join(f"{count(cases)}/{len(cases)}" for cases in report.values()) + " |")

    row("Cases passing every criterion", lambda cases: sum(case["passed"] for case in cases.values()))
    for metric in metrics:
        row(metric, lambda cases, m=metric: sum(
            case["evaluated"] and case["overall"][m]["score"] >= case["overall"][m]["threshold"]
            for case in cases.values()))
    for rubric in rubrics:
        row(f"rubric · {rubric}", lambda cases, r=rubric: sum(
            case["evaluated"] and all(turn["rubrics"].get(r, {}).get("score") == 1.0 for turn in case["turns"])
            for case in cases.values()))
    for label, cases in report.items():
        failed = [name for name, case in cases.items() if case["evaluated"] and not case["passed"]]
        skipped = [name for name, case in cases.items() if not case["evaluated"]]
        print(f"\n{label} failures: {', '.join(failed) or 'none'} · not evaluated: {', '.join(skipped) or 'none'}")


if __name__ == "__main__":
    main()
