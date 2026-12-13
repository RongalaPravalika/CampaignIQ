import json
from pathlib import Path
from collections import defaultdict
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parent.parent

EVALUATION = ROOT / "code" / "evaluation"
TRACES = EVALUATION / "traces"

CHECKPOINT = EVALUATION / "scored_checkpoint.json"
REPORT = EVALUATION / "usage_report.md"

with CHECKPOINT.open(encoding="utf-8") as file:
    records = json.load(file)

models = defaultdict(lambda: {
    "cases": 0,
    "api_calls": 0,
    "input_tokens": 0,
    "output_tokens": 0,
    "thinking_tokens": 0,
    "total_tokens": 0
})

case_rows = []

for case_id, record in records.items():

    trace_path = TRACES / f"{case_id}.json"

    with trace_path.open(encoding="utf-8") as file:
        trace = json.load(file)

    model = trace.get("model", "unknown")

    usage = record.get("usage", {})

    stats = models[model]

    stats["cases"] += 1

    calls = record.get("api_calls", 0)

    stats["api_calls"] += calls

    for key in [
        "input_tokens",
        "output_tokens",
        "thinking_tokens",
        "total_tokens"
    ]:
        stats[key] += int(usage.get(key, 0) or 0)

    case_rows.append([
        case_id,
        model,
        calls,
        usage.get("input_tokens", 0),
        usage.get("output_tokens", 0),
        usage.get("thinking_tokens", 0),
        usage.get("total_tokens", 0)
    ])

totals = {
    key: sum(stats[key] for stats in models.values())
    for key in [
        "cases",
        "api_calls",
        "input_tokens",
        "output_tokens",
        "thinking_tokens",
        "total_tokens"
    ]
}

passed = sum(
    record["evaluation"]["verdict"] == "PASS"
    for record in records.values()
)

failed = len(records) - passed

lines = [
    "# Agent Token Usage and Cost Report",
    "",
    "Generated: " + datetime.now(timezone.utc).isoformat(),
    "",
    "## Execution Summary",
    "",
    f"- Scored requests: {len(records)}",
    f"- Local evaluator PASS: {passed}",
    f"- Local evaluator FAIL: {failed}",
    f"- Recorded API calls: {totals['api_calls']}",
    f"- Input tokens: {totals['input_tokens']:,}",
    f"- Output tokens: {totals['output_tokens']:,}",
    f"- Thinking tokens: {totals['thinking_tokens']:,}",
    f"- Total tokens: {totals['total_tokens']:,}",
    "",
    "## Model-wise Usage",
    "",
    "| Model | Cases | API calls | Input | Output | Thinking | Total |",
    "|---|---:|---:|---:|---:|---:|---:|"
]

for model, stats in sorted(models.items()):

    lines.append(
        f"| {model} "
        f"| {stats['cases']} "
        f"| {stats['api_calls']} "
        f"| {stats['input_tokens']:,} "
        f"| {stats['output_tokens']:,} "
        f"| {stats['thinking_tokens']:,} "
        f"| {stats['total_tokens']:,} |"
    )

lines.extend([
    "",
    "## Cost and Billing",
    "",
    "Provider: Google Gemini API.",
    "",
    "Actual billed cost: Not independently verified.",
    "",
    "Pricing estimates require verified model-specific "
    "rates and billing-tier information.",
    "",
    "The reported usage is derived from retained scored "
    "checkpoint records and associated agent traces.",
    "",
    "Earlier overwritten attempts, development calls, "
    "sample requests and interrupted calls may not be "
    "included in these totals.",
    "",
    "Final deterministic correction and consolidation "
    "required no additional model calls.",
    "",
    "Local evaluation results do not represent the "
    "official HackerRank score.",
    "",
    "## Per-case Token Usage",
    "",
    "| Case ID | Model | Calls | Input | Output | Thinking | Total |",
    "|---|---|---:|---:|---:|---:|---:|"
])

for row in case_rows:

    lines.append(
        "| " + " | ".join(map(str, row)) + " |"
    )

with REPORT.open(
    "w",
    encoding="utf-8",
    newline="\n"
) as file:

    file.write("\n".join(lines) + "\n")

print("=" * 65)
print("FINAL TOKEN USAGE SUMMARY")
print("=" * 65)

for model, stats in sorted(models.items()):

    print("\nModel:", model)

    for key, value in stats.items():
        print(f"{key}: {value:,}")

print("\nOVERALL TOTALS")

for key, value in totals.items():
    print(f"{key}: {value:,}")

print("\nActual billed cost: Not verified")
print("Report generated:", REPORT)
print("=" * 65)