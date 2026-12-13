import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

checkpoint = (
    ROOT / "code" / "evaluation" /
    "scored_checkpoint.json"
)

target_cases = {
    "case_132",
    "case_208",
    "case_229",
    "case_323",
    "case_643"
}

with checkpoint.open(encoding="utf-8") as file:
    records = json.load(file)

removed = []

for case_id in sorted(target_cases):

    if case_id in records:

        if records[case_id]["evaluation"]["verdict"] == "FAIL":

            del records[case_id]
            removed.append(case_id)

temporary = checkpoint.with_suffix(".json.tmp")

with temporary.open(
    "w",
    encoding="utf-8",
    newline="\n"
) as file:

    json.dump(
        records,
        file,
        indent=2,
        ensure_ascii=False
    )

temporary.replace(checkpoint)

print("CASES PREPARED FOR RETRY:")

for case_id in removed:
    print(case_id)

print("\nRemoved cases:", len(removed))
print("Preserved cases:", len(records))
print("\nTARGETED RETRY PREPARATION COMPLETED")