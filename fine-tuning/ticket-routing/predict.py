"""Compare two deployed models using validation.csv."""
import csv
from getpass import getpass
import json
import os
from pathlib import Path
from urllib.error import URLError
from urllib.request import Request, urlopen

PROMPT = "Route this ticket. Reply with exactly one label: billing, access, or technical."


def predict(model, ticket, key, url):
    payload = {
        "model": model, "temperature": 0, "max_tokens": 16,
        "messages": [{"role": "system", "content": PROMPT},
                     {"role": "user", "content": ticket}],
    }
    request = Request(url, data=json.dumps(payload).encode(), headers={
        "Content-Type": "application/json", "Authorization": f"Bearer {key}"})
    with urlopen(request, timeout=60) as response:
        choice = json.load(response)["choices"][0]
    if choice.get("finish_reason") != "stop":
        return "[invalid]"
    label = (choice["message"]["content"] or "").strip()
    return label if label in {"access", "technical", "billing"} else "[invalid]"


def main():
    folder = Path(__file__).resolve().parent
    output = folder / "predictions.csv"
    if output.exists():
        raise SystemExit("Move predictions.csv before running again.")
    with (folder / "validation.csv").open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    instance = input("Model instance number: ").strip()
    if not instance.isascii() or not instance.isdigit():
        raise SystemExit("Enter the numeric instance ID.")
    root = f"https://api.ecohash.com/inference-instances/{instance}/proxy/v1"
    key = os.getenv("ECOHASH_API_KEY") or getpass("Model API key: ").strip()
    req = Request(root + "/models", headers={"Authorization":"Bearer " + key})
    with urlopen(req,timeout=60) as response:
        ids = [item["id"] for item in json.load(response)["data"]]
    print("Available models:", ids)
    base = input("Base ID: ").strip()
    adapter = input("Adapter ID: ").strip()
    if base == adapter or base not in ids or adapter not in ids:
        raise SystemExit("Select two different IDs from the list.")
    for row in rows:
        for model, field in [(base, "Base prediction"), (adapter, "Fine-tuned prediction")]:
            row[field] = predict(model, row["Ticket"], key, root + "/chat/completions")
    with output.open("x", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print("Saved predictions.csv")


if __name__ == "__main__":
    try:
        main()
    except (URLError, TimeoutError, ValueError, KeyError, IndexError) as error:
        raise SystemExit(f"Prediction failed ({error}). Check the instance, key and IDs.")
