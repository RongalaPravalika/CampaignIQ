import json
import shutil

from pathlib import Path
from datetime import datetime

root = Path(__file__).resolve().parent.parent

path = root / "code" / "evaluation" / "scored_checkpoint.json"

if not path.exists():
    raise FileNotFoundError(path)

timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

backup = path.with_name(
    f"scored_checkpoint_backup_{timestamp}.json"
)

shutil.copy2(path, backup)

with path.open(encoding="utf-8") as file:
    records = json.load(file)

failed = [
    case_id
    for case_id, record in records.items()
    if record["evaluation"]["verdict"] == "FAIL"
]

for case_id in failed:
    del records[case_id]
    print("Marked for retry:", case_id)

temporary = path.with_suffix(".json.tmp")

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

temporary.replace(path)

print("=" * 50)
print("Failed cases removed:", len(failed))
print("Successful cases preserved:", len(records))
print("Backup saved:", backup)
print("READY FOR RETRY")
print("=" * 50)