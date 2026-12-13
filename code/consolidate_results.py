import json
from pathlib import Path
from datetime import datetime, timezone

from data_loader import DataLoader
from decision_corrector import DecisionCorrector
from evaluator import MarketingEvaluator

from main import (
    save_json,
    write_output
)

ROOT = Path(__file__).resolve().parent.parent

EVALUATION = ROOT / "code" / "evaluation"
TRACES = EVALUATION / "traces"

CHECKPOINT = EVALUATION / "scored_checkpoint.json"

loader = DataLoader()
evaluator = MarketingEvaluator()

requests = loader.load_requests()

with CHECKPOINT.open(encoding="utf-8") as file:
    records = json.load(file)

expected = {r["case_id"] for r in requests}

if set(records) != expected:
    raise RuntimeError(
        "Checkpoint case IDs do not match requests"
    )

for case_id in expected:

    if not (TRACES / f"{case_id}.json").exists():

        raise RuntimeError(
            f"Missing trace: {case_id}"
        )

passed = 0
failed = 0
updated = 0
failures = []

staged_traces = {}

print("=" * 65)
print("FINAL RESULT CONSOLIDATION")
print("=" * 65)

for index, request in enumerate(requests, 1):

    case_id = request["case_id"]

    record = records[case_id]

    trace_path = TRACES / f"{case_id}.json"

    with trace_path.open(encoding="utf-8") as file:
        trace = json.load(file)

    data = loader.get_case_data(request)

    previous = record["evaluation"]["verdict"]

    current_evaluation = MarketingEvaluator().evaluate(
        request,
        record["result"],
        data
    )

    # Reprocess previous and newly detected failures

    if (
        previous == "FAIL"
        or current_evaluation["verdict"] == "FAIL"
    ):

        corrector = DecisionCorrector()

        result = corrector.correct(
            request,
            trace["agent_response"],
            data
        )

        record["result"] = result

        record["corrections"] = corrector.corrections

        updated += 1

    else:

        result = record["result"]

    # Validate the final response

    evaluation = evaluator.evaluate(
        request,
        result,
        data
    )

    record["evaluation"] = evaluation

    record["revalidated_at"] = (
        datetime.now(timezone.utc).isoformat()
    )

    trace["final_response"] = result

    trace["evaluation"] = evaluation

    trace["corrections"] = record.get(
        "corrections",
        []
    )

    trace["revalidated_at"] = (
        record["revalidated_at"]
    )

    staged_traces[case_id] = trace

    if evaluation["verdict"] == "PASS":

        passed += 1

    else:

        failed += 1

        failures.append({
            "case_id": case_id,
            "issues": evaluation["issues"]
        })

    print(
        f"[{index}/{len(requests)}] "
        f"{case_id} | "
        f"{previous} -> {evaluation['verdict']} | "
        f"Score: {evaluation['score']}"
    )

print("\n" + "=" * 65)
print("VALIDATION SUMMARY")
print("=" * 65)

print("Total requests:", len(requests))
print("Reprocessed responses:", updated)
print("Passed:", passed)
print("Failed:", failed)

pass_rate = (
    passed / len(requests) * 100
    if requests else 0
)

print(f"Local pass rate: {pass_rate:.2f}%")
print("API requests consumed: 0")

failure_path = (
    EVALUATION / "final_validation_failures.json"
)

if failures:

    save_json(
        failure_path,
        failures
    )

    print("\nFAILED CASES:")

    for failure in failures:

        print(failure)

    print("\nValidation has remaining issues.")

    print(
        "Original checkpoint and output preserved."
    )

else:

    for case_id, trace in staged_traces.items():

        save_json(
            TRACES / f"{case_id}.json",
            trace
        )

    save_json(
        CHECKPOINT,
        records
    )

    write_output(
        requests,
        records,
        ROOT / "output.csv"
    )

    if failure_path.exists():

        failure_path.unlink()

    print("\nCHECKPOINT AND OUTPUT UPDATED")

    print("All cases passed local validation.")

    print("Final output:", ROOT / "output.csv")

print("\n" + "=" * 65)
print("CONSOLIDATION COMPLETED")
print("=" * 65)