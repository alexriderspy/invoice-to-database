# pipeline/run.py
import sys
from pathlib import Path
from sqlalchemy.exc import IntegrityError
from pipeline.db import supplier_accounts, invoices_seen, save_invoice, queue_for_review
from pipeline.extract import extract
from pipeline.validate import validate, needs_review

def process(path: Path) -> tuple[list[str], float]:
    """One invoice, start to finish. Returns the problems found (none means it was saved)."""
    inv, usage = extract(path)
    if inv is None:
        problems = ["The model couldn't read this file"]
    else:
        problems = validate(inv, supplier_accounts(), invoices_seen())
        problems += [f"Unsure about: {field}" for field in inv.uncertain_fields]
    if needs_review(inv, problems):
        queue_for_review(inv, problems, path.name)
    else:
        try:
            save_invoice(inv, path.name)
        except IntegrityError:                      # a copy got saved a moment before this one
            problems = [f"Invoice {inv.invoice_number} from this supplier is already in the books"]
            queue_for_review(inv, problems, path.name)
    return problems, usage["seconds"]

def run(folder: Path):
    saved = reviewed = 0
    for path in sorted(folder.glob("*")):
        if path.suffix.lower() not in {".pdf", ".jpg", ".jpeg", ".png"}:
            continue
        problems, seconds = process(path)
        if problems:
            reviewed += 1
            print(f"{path.name}  review  ({seconds} s)  {problems[0]}")
        else:
            saved += 1
            print(f"{path.name}  saved   ({seconds} s)")
    print(f"Saved straight away: {saved}   Sent to review: {reviewed}")

if __name__ == "__main__":
    run(Path(sys.argv[1]))
