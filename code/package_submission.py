import csv
import json
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CODE = ROOT / "code"
EVALUATION = CODE / "evaluation"
TRACES = EVALUATION / "traces"

ZIP_PATH = ROOT / "code.zip"

required_files = [
    "agent.py",
    "data_loader.py",
    "performance.py",
    "creative_analyzer.py",
    "budget_optimizer.py",
    "booking_optimizer.py",
    "bundle_optimizer.py",
    "prompts.py",
    "evaluator.py",
    "bundle_evaluator.py",
    "decision_corrector.py",
    "metric_corrector.py",
    "response_corrector.py",
    "main.py",
    "fast_main.py",
    "consolidate_results.py",
    "generate_final_usage.py",
    "README.md",
    "requirements.txt",
    "evaluation/evaluation.md",
    "evaluation/usage_report.md"
]

with (ROOT / "dataset" / "marketing_requests.csv").open(
    encoding="utf-8-sig"
) as file:
    requests = list(csv.DictReader(file))

expected = {row["case_id"] for row in requests}

with (ROOT / "output.csv").open(
    encoding="utf-8"
) as file:
    output = list(csv.DictReader(file))

output_ids = {row["case_id"] for row in output}

if len(output) != len(requests) or output_ids != expected:
    raise RuntimeError("Output case IDs do not match requests")

with (EVALUATION / "scored_checkpoint.json").open(
    encoding="utf-8"
) as file:
    records = json.load(file)

if set(records) != expected:
    raise RuntimeError("Checkpoint case IDs do not match")

for case_id in expected:
    if records[case_id]["evaluation"]["verdict"] != "PASS":
        raise RuntimeError(f"Failed local evaluation: {case_id}")

files_to_zip = []

for name in required_files:
    path = CODE / name

    if not path.is_file():
        raise FileNotFoundError(path)

    files_to_zip.append(path)

for case_id in sorted(expected):
    path = TRACES / f"{case_id}.json"

    if not path.is_file():
        raise FileNotFoundError(path)

    with path.open(encoding="utf-8") as file:
        trace = json.load(file)

    if "agent_response" not in trace:
        raise RuntimeError(f"Missing agent response: {case_id}")

    if "final_response" not in trace:
        raise RuntimeError(f"Missing final response: {case_id}")

    files_to_zip.append(path)

temporary = ROOT / "code.tmp.zip"

with zipfile.ZipFile(
    temporary,
    "w",
    compression=zipfile.ZIP_DEFLATED,
    compresslevel=6
) as archive:

    for path in files_to_zip:
        relative = path.relative_to(CODE).as_posix()
        archive.write(path, relative)

with zipfile.ZipFile(temporary, "r") as archive:

    damaged = archive.testzip()

    if damaged:
        raise RuntimeError(f"Damaged archive entry: {damaged}")

    names = archive.namelist()

    for name in names:
        parts = Path(name).parts

        if any(part in {
            ".env",
            ".venv",
            "__pycache__",
            "dataset"
        } for part in parts):
            raise RuntimeError(f"Forbidden entry: {name}")

    trace_count = sum(
        name.startswith("evaluation/traces/")
        and name.endswith(".json")
        for name in names
    )

    if trace_count != len(expected):
        raise RuntimeError("Incorrect scored trace count")

temporary.replace(ZIP_PATH)

print("=" * 65)
print("CODE SUBMISSION PACKAGE")
print("=" * 65)
print("Scored requests:", len(expected))
print("Local PASS:", len(expected))
print("Local FAIL:", 0)
print("Required solution files:", len(required_files))
print("Scored agent traces:", trace_count)
print("Total archived files:", len(names))
print("Archive integrity: PASS")
print("Forbidden file path check: PASS")
print("ZIP size:", round(ZIP_PATH.stat().st_size / 1048576, 2), "MB")
print("Created:", ZIP_PATH)
print("=" * 65)