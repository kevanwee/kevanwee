"""Write four invented supplier agreements and build the comparison table with review_table.py.

    python make.py /path/to/tabular-review/skills/tabular-review/scripts/review_table.py out
"""
import json, shutil, subprocess, sys
from pathlib import Path
from docx import Document

tool, out = sys.argv[1], Path(sys.argv[2])
here = Path(__file__).resolve().parent
if (out / "review").exists():
    shutil.rmtree(out / "review")
(out / "contracts").mkdir(parents=True, exist_ok=True)

LAW = "This Agreement is governed by the laws of {}."
CAP = "The Supplier's total liability shall not exceed the Fees paid in the {} months before the claim."
NOTICE = "This Agreement renews each year unless a party gives {} days' written notice."
SUPPLIERS = {
    "heron": ("Singapore", "12", "30", "The Supplier shall keep the Customer's data in Singapore."),
    "marlin": ("England and Wales", "24", "60", "The Supplier may use subcontractors."),
    "osprey": ("Singapore", "12", "30", "The Supplier shall deposit the source code with an escrow agent."),
    "tern": ("Delaware", "3", "90", "The Supplier may use subcontractors."),
}
QUESTIONS = [
    {"id": "law", "heading": "Governing law", "type": "text", "question": "Which law governs the agreement?"},
    {"id": "cap", "heading": "Liability cap", "type": "text", "question": "What is the most the supplier can be liable for in total?"},
    {"id": "notice", "heading": "Notice to end", "type": "duration", "question": "How much notice stops the renewal?"},
    {"id": "escrow", "heading": "Source code escrow", "type": "yes_no", "question": "Must the supplier put its source code in escrow?"},
]


def run(name, *args):
    done = subprocess.run([sys.executable, tool, *map(str, args)], capture_output=True, text=True, encoding="utf-8", cwd=out)
    text = done.stdout + done.stderr
    (here / f"{name}.txt").write_text(text, encoding="utf-8", newline="\n")
    print(f"--- {name} (exit {done.returncode})\n{text}")


for name, (law, months, days, other) in SUPPLIERS.items():
    doc = Document()
    doc.add_paragraph(f"Software Agreement between Alder Ltd and {name.title()} Systems")
    for text in (other, CAP.format(months), NOTICE.format(days), LAW.format(law)):
        doc.add_paragraph(text, style="List Number")
    doc.save(out / "contracts" / f"{name}.docx")
(here / "questions.json").write_text(json.dumps(QUESTIONS, indent=1) + "\n", encoding="utf-8", newline="\n")
shutil.copy(here / "questions.json", out / "questions.json")
run("start", "start", "review", "contracts", "--questions", "questions.json")


def answers(wrong=False):
    folder = out / "review" / "answers"
    folder.mkdir(exist_ok=True)
    for number, (name, (law, months, days, other)) in enumerate(SUPPLIERS.items(), 1):
        # A misquotation, to show what the check does with it.
        cap = CAP.format("12" if wrong and name == "tern" else months)
        cells = {
            "law": {"answer": law, "quote": f"governed by the laws of {law}"},
            "cap": {"answer": f"{'12' if wrong and name == 'tern' else months} months' fees", "quote": cap},
            "notice": {"answer": f"{days} days", "quote": f"{days} days' written notice"},
            "escrow": {"answer": "Yes", "quote": other} if "escrow" in other else {"silent": ["escrow", "source code", "deposit"]},
        }
        (folder / f"D{number:02}.json").write_text(json.dumps(cells, indent=1), encoding="utf-8")


answers(wrong=True)
run("check-misquoted", "check", "review")
run("build-refused", "build", "review", "terms.xlsx")
answers()
run("check", "check", "review")
run("build", "build", "review", "terms.xlsx")
