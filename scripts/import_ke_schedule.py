"""Convert an official K-Electric load-shed PDF into data/ke_schedule.json.

Usage (needs the extra dependency ``pip install pdfplumber``):
    python scripts/import_ke_schedule.py LSM.pdf --url https://... [--out data/ke_schedule.json]

Nothing is guessed: rows that cannot be read are reported and skipped.
"""
import argparse
import datetime as dt
import json
import re
from pathlib import Path

import pdfplumber

SLOT = re.compile(r"^(\d{4})\s*[~-]\s*(\d{4})$")
EFFECTIVE = re.compile(r"applicable from\s+(\d{1,2})\w{2}\s+(\w+),?\s+(\d{4})", re.I)


def clean(text):
    return re.sub(r"\s+", " ", text or "").strip()


def valid(hhmm):
    return int(hhmm[:2]) <= 24 and int(hhmm[2:]) < 60


def parse(pdf_path):
    feeders, skipped, effective = [], [], None
    with pdfplumber.open(pdf_path) as pdf:
        for number, page in enumerate(pdf.pages, 1):
            if effective is None and (m := EFFECTIVE.search(clean(page.extract_text()))):
                effective = dt.datetime.strptime(" ".join(m.groups()), "%d %B %Y").date()
            for table in page.extract_tables():
                for row in table:
                    cells = [clean(c) for c in row]
                    matches = [SLOT.match(c) for c in cells[2:]]
                    slots = [f"{m[1][:2]}:{m[1][2:]}-{m[2][:2]}:{m[2][2:]}"
                             for m in matches if m and valid(m[1]) and valid(m[2])]
                    odd = [c for c, m in zip(cells[2:], matches) if c not in ("", "0", "-") and not m]
                    if slots and cells[0] and cells[1] and not odd:
                        feeders.append({"feeder": cells[0], "grid": cells[1], "slots": slots})
                    elif slots or (cells[0] and len(cells) > 1 and cells[1] and cells[0] != "Feeder Name"):
                        skipped.append((number, cells))
    return feeders, skipped, effective


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pdf")
    ap.add_argument("--url", required=True)
    ap.add_argument("--out", default=str(Path(__file__).parents[1] / "data" / "ke_schedule.json"))
    args = ap.parse_args()
    feeders, skipped, effective = parse(args.pdf)
    if effective is None:
        raise SystemExit("No 'applicable from' date found; refusing to import an undated schedule.")
    data = {
        "meta": {
            "title": "Load-shed Schedule for KE territory",
            "publisher": "K-Electric",
            "kind": "official",
            "effective_date": effective.isoformat(),
            "retrieved_date": dt.date.today().isoformat(),
            "source_url": args.url,
            "source_page": "https://www.ke.com.pk/customer-services/load-shed-schedule/",
            "note": "Published timings are tentative and may vary slightly. This is not a live outage feed.",
        },
        "feeders": sorted(feeders, key=lambda f: (f["grid"], f["feeder"])),
    }
    Path(args.out).write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"{len(feeders)} feeders, effective {effective}; {len(skipped)} skipped")
    for s in skipped:
        print("  skipped", s)


if __name__ == "__main__":
    main()
