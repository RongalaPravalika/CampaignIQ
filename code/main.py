import csv
import json
import time
import argparse
import traceback

from pathlib import Path
from datetime import datetime, timezone

from agent import MarketingAgent
from data_loader import DataLoader
from evaluator import MarketingEvaluator
from decision_corrector import DecisionCorrector


ROOT = Path(__file__).resolve().parent.parent
DATASET = ROOT / "dataset"
EVALUATION = ROOT / "code" / "evaluation"

EVALUATION.mkdir(parents=True, exist_ok=True)

FIELDS = [
    "case_id",
    "allocations_json",
    "unallocated_budget_usd",
    "decision_metrics_json",
    "creative_recommendations_json",
    "comparisons_json",
    "evidence_refs_json",
    "rationale"
]

JSON_FIELDS = [
    "allocations_json",
    "decision_metrics_json",
    "creative_recommendations_json",
    "comparisons_json",
    "evidence_refs_json"
]


def read_requests(path):

    with path.open(
        "r",
        encoding="utf-8-sig",
        newline=""
    ) as file:

        return list(csv.DictReader(file))


def save_json(path, data):

    temporary = path.with_suffix(
        path.suffix + ".tmp"
    )

    with temporary.open(
        "w",
        encoding="utf-8",
        newline="\n"
    ) as file:

        json.dump(
            data,
            file,
            indent=2,
            ensure_ascii=False,
            allow_nan=False,
            default=str
        )

    temporary.replace(path)


def load_checkpoint(path):

    if not path.exists():
        return {}

    with path.open(
        "r",
        encoding="utf-8"
    ) as file:

        return json.load(file)


def write_output(requests, records, output_path):

    temporary = output_path.with_suffix(".csv.tmp")

    with temporary.open(
        "w",
        encoding="utf-8",
        newline=""
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=FIELDS,
            lineterminator="\n"
        )

        writer.writeheader()

        for request in requests:

            case_id = request["case_id"]

            if case_id not in records:
                continue

            row = dict(records[case_id]["result"])

            for field in JSON_FIELDS:

                row[field] = json.dumps(
                    row[field],
                    ensure_ascii=False,
                    separators=(",", ":"),
                    allow_nan=False
                )

            writer.writerow({
                field: row[field]
                for field in FIELDS
            })

    temporary.replace(output_path)


def generate_evaluation_report(
    requests,
    records,
    report_path
):

    passed = 0
    failed = 0
    incomplete = 0
    scores = []

    lines = [
        "# Marketing Agent Evaluation",
        "",
        "Local deterministic evaluator.",
        "",
        "| Case ID | Verdict | Score | Issues |",
        "|---|---|---:|---|"
    ]

    for request in requests:

        case_id = request["case_id"]

        if case_id not in records:

            incomplete += 1

            lines.append(
                f"| {case_id} | INCOMPLETE | "
                "- | Not processed |"
            )

            continue

        evaluation = records[case_id]["evaluation"]

        verdict = evaluation["verdict"]
        score = evaluation["score"]

        scores.append(score)

        if verdict == "PASS":
            passed += 1
        else:
            failed += 1

        issues = "; ".join(
            evaluation.get("issues", [])
        ) or "None"

        issues = issues.replace("|", "/")
        issues = issues.replace("\n", " ")

        lines.append(
            f"| {case_id} | {verdict} | "
            f"{score} | {issues} |"
        )

    average = (
        sum(scores) / len(scores)
        if scores else 0
    )

    lines.extend([
        "",
        "## Summary",
        "",
        f"- Total requests: {len(requests)}",
        f"- Completed: {len(scores)}",
        f"- Passed: {passed}",
        f"- Failed: {failed}",
        f"- Incomplete: {incomplete}",
        f"- Average local score: {average:.2f}",
        "",
        "These results are not official competition scores."
    ])

    report_path.write_text(
        "\n".join(lines) + "\n",
        encoding="utf-8"
    )


def generate_usage_report(
    records,
    model,
    report_path
):

    totals = {
        "input_tokens": 0,
        "output_tokens": 0,
        "thinking_tokens": 0,
        "total_tokens": 0
    }

    elapsed = 0.0
    calls = 0

    for record in records.values():

        usage = record.get("usage", {})

        for key in totals:
            totals[key] += usage.get(key, 0)

        elapsed += record.get(
            "elapsed_seconds", 0
        )

        calls += record.get("api_calls", 0)

    lines = [
        "# Agent Usage Report",
        "",
        f"- Model: {model}",
        f"- Completed requests: {len(records)}",
        f"- Recorded API calls: {calls}",
        f"- Input tokens: {totals['input_tokens']}",
        f"- Output tokens: {totals['output_tokens']}",
        f"- Thinking tokens: {totals['thinking_tokens']}",
        f"- Total tokens: {totals['total_tokens']}",
        f"- Execution time: {elapsed:.2f} seconds",
        "",
        "## Cost",
        "",
        "Actual billed cost: Not yet verified.",
        "",
        "Token totals cover completed checkpointed cases.",
        "Failed or interrupted calls may not be included.",
        "",
        "## Per-case usage",
        "",
        "| Case | Input | Output | Thinking | Total |",
        "|---|---:|---:|---:|---:|"
    ]

    for case_id, record in records.items():

        usage = record.get("usage", {})

        lines.append(
            f"| {case_id} | "
            f"{usage.get('input_tokens', 0)} | "
            f"{usage.get('output_tokens', 0)} | "
            f"{usage.get('thinking_tokens', 0)} | "
            f"{usage.get('total_tokens', 0)} |"
        )

    report_path.write_text(
        "\n".join(lines) + "\n",
        encoding="utf-8"
    )


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--sample",
        action="store_true"
    )

    parser.add_argument(
        "--limit",
        type=int,
        default=None
    )

    parser.add_argument(
        "--delay",
        type=float,
        default=5.0
    )

    parser.add_argument(
        "--retries",
        type=int,
        default=3
    )

    args = parser.parse_args()

    if args.limit is not None and args.limit < 1:
        parser.error("--limit must be positive")

    if args.retries < 1 or args.delay < 0:
        parser.error("Invalid retry or delay value")

    mode = "sample" if args.sample else "scored"

    if args.sample:

        request_path = (
            DATASET /
            "sample_marketing_requests.csv"
        )

        output_path = ROOT / "sample_generated_output.csv"

        run_dir = EVALUATION / "sample"

    else:

        request_path = (
            DATASET /
            "marketing_requests.csv"
        )

        output_path = ROOT / "output.csv"

        run_dir = EVALUATION

    run_dir.mkdir(
        parents=True,
        exist_ok=True
    )

    checkpoint_path = (
        run_dir / f"{mode}_checkpoint.json"
    )

    error_path = run_dir / "errors.json"

    requests = read_requests(request_path)

    selected_requests = (
        requests[:args.limit]
        if args.limit is not None
        else requests
    )

    records = load_checkpoint(checkpoint_path)
    errors = load_checkpoint(error_path)

    agent = MarketingAgent()
    loader = DataLoader()
    evaluator = MarketingEvaluator()
    corrector = DecisionCorrector()

    agent.trace_dir = run_dir / "traces"

    agent.trace_dir.mkdir(
        parents=True,
        exist_ok=True
    )

    print("=" * 60)
    print("MARKETING CAMPAIGN AI AGENT")
    print("=" * 60)
    print("Mode:", mode)
    print("Model:", agent.model)
    print("Dataset requests:", len(requests))
    print("Selected requests:", len(selected_requests))
    print("Previously completed:", len(records))
    print("=" * 60)

    stop_run = False

    for index, request in enumerate(
        selected_requests,
        start=1
    ):

        case_id = request["case_id"]

        if case_id in records:

            print(
                f"[{index}/{len(selected_requests)}] "
                f"{case_id} already completed"
            )

            continue

        print(
            f"\n[{index}/{len(selected_requests)}] "
            f"Processing {case_id}"
        )

        started = time.perf_counter()

        usage_before = dict(agent.usage)

        for attempt in range(
            1,
            args.retries + 1
        ):

            try:

                original = agent.run_case(request)

                data = loader.get_case_data(request)

                corrected = corrector.correct(
                    request,
                    original,
                    data
                )

                evaluation = evaluator.evaluate(
                    request,
                    corrected,
                    data
                )

                usage = {
                    key: agent.usage.get(key, 0)
                    - usage_before.get(key, 0)
                    for key in (
                        "input_tokens",
                        "output_tokens",
                        "thinking_tokens",
                        "total_tokens"
                    )
                }

                elapsed = (
                    time.perf_counter() - started
                )

                record = {
                    "result": corrected,
                    "evaluation": evaluation,
                    "corrections": corrector.corrections[-1],
                    "usage": usage,
                    "api_calls": (
                        agent.usage["requests"]
                        - usage_before.get("requests", 0)
                    ),
                    "elapsed_seconds": round(elapsed, 3),
                    "timestamp": datetime.now(
                        timezone.utc
                    ).isoformat()
                }

                trace_path = (
                    agent.trace_dir /
                    f"{case_id}.json"
                )

                with trace_path.open(
                    encoding="utf-8"
                ) as file:

                    trace = json.load(file)

                trace["final_response"] = corrected
                trace["evaluation"] = evaluation
                trace["corrections"] = record["corrections"]

                save_json(trace_path, trace)

                records[case_id] = record

                save_json(
                    checkpoint_path,
                    records
                )

                errors.pop(case_id, None)

                save_json(error_path, errors)

                write_output(
                    requests,
                    records,
                    output_path
                )

                print(
                    "Verdict:",
                    evaluation["verdict"]
                )

                print(
                    "Score:",
                    evaluation["score"]
                )

                print(
                    "Tokens:",
                    usage["total_tokens"]
                )

                print(
                    "Time:",
                    round(elapsed, 2),
                    "seconds"
                )

                break

            except Exception as error:

                message = str(error)

                print(
                    f"Attempt {attempt} failed:",
                    type(error).__name__
                )

                errors[case_id] = {
                    "attempt": attempt,
                    "error_type": type(error).__name__,
                    "message": message,
                    "traceback": traceback.format_exc()
                }

                save_json(error_path, errors)

                status = getattr(error, "code", None)

                if status in (400, 401, 403, 404):

                    print(
                        "Stopping because API configuration "
                        "or request requires attention."
                    )

                    stop_run = True
                    break

                if attempt < args.retries:

                    wait = (
                        60 * attempt
                        if status == 429
                        else 10 * attempt
                    )

                    print(
                        f"Retrying after {wait} seconds..."
                    )

                    time.sleep(wait)

                else:

                    print(
                        "Retry limit reached. "
                        "Checkpoint saved."
                    )

                    stop_run = True

        if stop_run:
            break

        time.sleep(args.delay)

    write_output(
        requests,
        records,
        output_path
    )

    generate_evaluation_report(
        requests,
        records,
        run_dir / "evaluation.md"
    )

    generate_usage_report(
        records,
        agent.model,
        run_dir / "usage_report.md"
    )

    passed = sum(
        item["evaluation"]["verdict"] == "PASS"
        for item in records.values()
    )

    failed = len(records) - passed

    print("\n" + "=" * 60)
    print("EXECUTION SUMMARY")
    print("=" * 60)
    print("Completed:", len(records))
    print("Passed:", passed)
    print("Failed:", failed)
    print("Remaining:", len(requests) - len(records))
    print("Output:", output_path)
    print("Checkpoint:", checkpoint_path)

    if len(records) == len(requests):
        print("ALL REQUESTS COMPLETED")
    else:
        print("PARTIAL RUN SAVED")

    print("=" * 60)


if __name__ == "__main__":

    main()