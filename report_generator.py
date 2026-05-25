import json
from pathlib import Path


OUTPUT_PATH = Path(__file__).resolve().parent / "output"
REPORT_FILE = OUTPUT_PATH / "review_report.json"


def save_report(report):
    OUTPUT_PATH.mkdir(parents=True, exist_ok=True)
    with REPORT_FILE.open("w", encoding="utf-8") as file:
        json.dump(report, file, indent=2)
    return str(REPORT_FILE)
