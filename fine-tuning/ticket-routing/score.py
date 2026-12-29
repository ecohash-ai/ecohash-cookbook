import csv
import sys
from pathlib import Path

source = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).with_name("validation.csv")
with source.open(encoding="utf-8-sig", newline="") as f:
    rows = list(csv.DictReader(f))

for column in ("Base prediction", "Fine-tuned prediction"):
    answers = [row[column].strip() for row in rows]
    if not rows or not all(answers):
        print(f"{column}: complete all predictions first")
        continue
    hits = sum(answer == row["Expected queue"] for answer, row in zip(answers, rows))
    print(f"{column}: {hits}/{len(rows)} ({hits / len(rows):.1%})")
