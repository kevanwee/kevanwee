"""Write an invented contract, mark it up, and account for an invented reply, all with redline.py.

    python make.py /path/to/word-redline/skills/word-redline/scripts/redline.py out
"""
import json, re, shutil, subprocess, sys, zipfile
from pathlib import Path
from docx import Document
from docx.shared import Cm, Pt

tool, out = sys.argv[1], Path(sys.argv[2])
here = Path(__file__).resolve().parent
out.mkdir(parents=True, exist_ok=True)
for name in ("marked.docx", "tracked.docx"):  # redline.py never writes over a file
    (out / name).unlink(missing_ok=True)

CLAUSES = [
    ("Fees.", "The Customer shall pay each invoice within 30 days of receipt."),
    ("Late payment.", "Overdue sums bear interest at 12% per annum until paid."),
    ("Renewal.", "This Agreement renews each year unless either party gives notice."),
    ("Audit.", "The Supplier may audit the Customer's use of the Services."),
    ("Liability.", "Each party's total liability is limited to the Fees paid in the last 12 months."),
]


def contract(path):
    doc = Document()
    page = doc.sections[0]
    page.page_width, page.page_height = Cm(21), Cm(22)
    page.left_margin = page.right_margin = Cm(1.6)
    page.top_margin = page.bottom_margin = Cm(1.2)
    style = doc.styles["List Number"]
    style.font.name, style.font.size = "Georgia", Pt(16)
    style.paragraph_format.space_after = Pt(9)
    title = doc.add_paragraph()
    words = title.add_run("Services Agreement: Heron Ltd and Marlin Pte Ltd")
    words.bold, words.font.name, words.font.size = True, "Georgia", Pt(17)
    for heading, text in CLAUSES:
        p = doc.add_paragraph(style="List Number")
        p.add_run(heading + " ").bold = True
        p.add_run(text)
    doc.save(path)


def run(name, *args):
    done = subprocess.run([sys.executable, tool, *map(str, args)], capture_output=True, text=True, encoding="utf-8", cwd=out)
    text = done.stdout + done.stderr
    (here / f"{name}.txt").write_text(text, encoding="utf-8", newline="\n")
    print(f"--- {name} (exit {done.returncode})\n{text}")


def changes(name, items):
    (here / name).write_text(json.dumps(items, indent=1) + "\n", encoding="utf-8", newline="\n")
    shutil.copy(here / name, out / name)


contract(out / "contract.docx")
run("read", "read", "contract.docx")
changes("ours.json", [
    {"find": "at 12% per annum", "replace": "at 6% per annum"},
    {"find": "gives notice", "replace": "gives 30 days' notice"},
    {"find": "audit the Customer's use of the Services", "comment": "Why is this audit right needed?"},
])
run("apply", "apply", "contract.docx", "ours.json", "marked.docx", "--author", "Heron Legal")

# The reply: tracked edits by the other side, then one number altered in the file with no tracking.
changes("theirs.json", [
    {"find": "within 30 days of receipt", "replace": "within 14 days of receipt"},
    {"find": "Each party's total liability", "replace": "The Supplier's total liability"},
    {"find": "each year unless", "replace": "each year, unless"},
])
run("reply", "apply", "contract.docx", "theirs.json", "tracked.docx", "--author", "Marlin Legal")
with zipfile.ZipFile(out / "tracked.docx") as source, zipfile.ZipFile(out / "received.docx", "w", zipfile.ZIP_DEFLATED) as target:
    for item in source.infolist():
        data = source.read(item)
        if item.filename == "word/document.xml":
            assert data.count(b"last 12 months") == 1
            data = data.replace(b"last 12 months", b"last 3 months")
        target.writestr(item, data)
run("list", "list", "received.docx")
run("compare", "compare", "contract.docx", "received.docx")
if (here / "groups.json").exists():
    shutil.copy(here / "groups.json", out / "groups.json")
    run("account", "account", "received.docx", "groups.json")
