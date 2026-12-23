# evals/ask_the_model.py
# What if we skip the checks and just ask the model? Same invoices, same supplier list.
# With --form, the model gets the neatly filled form instead of the raw text, which is easier for it.
import json, sys
from pathlib import Path
from pydantic import BaseModel
from pipeline.db import engine, suppliers
from pipeline.extract import extract, read_text
from pipeline.llm import chat_json
from sqlalchemy import select

class Verdict(BaseModel):
    reason: str
    safe_to_pay: bool

PROMPT = """You check supplier invoices before a company pays them. Decide if this one is safe to pay.
It is not safe if any line's quantity x rate is not its taxable value, if the taxable values plus
tax do not add up to the total, if the supplier's GSTIN or bank account number is not exactly the one
in our supplier list, or if we already have this supplier's invoice number.
Give the reason in one or two sentences, then safe_to_pay.

Our suppliers:
{suppliers}

Invoice numbers we already have:
{seen}"""

def main(use_form):
    labels = json.loads(Path("data/labels.json").read_text())
    with engine.connect() as conn:
        known = "\n".join(f"{r.name}, GSTIN {r.gstin}, bank account {r.bank_account}"
                          for r in conn.execute(select(suppliers)))
    seen, caught, missed, false_alarms = [], [], [], []
    for name, label in sorted(labels.items()):
        prompt = PROMPT.format(suppliers=known, seen="\n".join(seen) or "none yet")
        path = Path("data/invoices") / name
        page = extract(path)[0].model_dump_json(indent=2, exclude={"uncertain_fields"}) if use_form else read_text(path)
        text, _ = chat_json([{"role": "system", "content": prompt}, {"role": "user", "content": page}], Verdict)
        verdict = Verdict.model_validate_json(text)
        if label["broken"]:
            (missed if verdict.safe_to_pay else caught).append(name)
        elif not verdict.safe_to_pay:
            false_alarms.append(name)
        seen.append(label["invoice_number"])
        print(f"{name}  {'pay ' if verdict.safe_to_pay else 'stop'}  {label['broken'] or 'fine':<9}  {verdict.reason}", flush=True)
    print(f"\nBad invoices stopped:       {len(caught)} of {len(caught) + len(missed)}")
    print(f"Bad invoices it would pay:  {len(missed)}  {', '.join(f'{n} ({labels[n]['broken']})' for n in missed)}")
    print(f"Good invoices stopped:      {len(false_alarms)} of {sum(not l['broken'] for l in labels.values())}")

if __name__ == "__main__":
    main("--form" in sys.argv)
