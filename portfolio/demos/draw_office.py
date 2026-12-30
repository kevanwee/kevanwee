"""Draw the evidence files with the installed Word and Excel (Windows), so the previews show the real thing.

    python draw_office.py word contract.docx contract.png
    python draw_office.py excel terms.xlsx terms.png "Table!A1:E5" 17,18,16,10,15

The last argument narrows the columns in the drawing only, so the text is large enough to read in a small video.
"""
import sys, tempfile
from pathlib import Path
import fitz
import win32com.client

kind, source, target = sys.argv[1], Path(sys.argv[2]).resolve(), Path(sys.argv[3]).resolve()
pdf = Path(tempfile.mkdtemp()) / "page.pdf"
# DispatchEx starts a separate copy, so a document the user has open is left alone.
app = win32com.client.DispatchEx("Word.Application" if kind == "word" else "Excel.Application")
app.DisplayAlerts = 0
try:
    if kind == "word":
        doc = app.Documents.Open(str(source), ReadOnly=True, AddToRecentFiles=False)
        view = app.ActiveWindow.View
        view.RevisionsFilter.Markup = 2  # all mark-up
        view.MarkupMode = 2  # changes in the line, comments in the margin
        doc.ExportAsFixedFormat(str(pdf), 17, Item=7)  # PDF, with mark-up
        doc.Close(False)
    else:
        book = app.Workbooks.Open(str(source), ReadOnly=True)
        name, cells = sys.argv[4].split("!")
        sheet = book.Worksheets(name)
        for column, width in enumerate(sys.argv[5].split(","), 1):
            sheet.Columns(column).ColumnWidth = float(width)
        used = sheet.UsedRange
        used.WrapText, used.VerticalAlignment = True, -4108
        used.Rows.AutoFit()
        setup = sheet.PageSetup
        setup.PrintTitleRows = "$1:$1"
        setup.PrintArea, setup.Orientation = cells, 2
        setup.Zoom, setup.FitToPagesWide, setup.FitToPagesTall = False, 1, 1
        setup.PrintGridlines = setup.PrintHeadings = True
        sheet.ExportAsFixedFormat(0, str(pdf))
        book.Close(False)
finally:
    app.Quit()
fitz.open(pdf)[0].get_pixmap(dpi=300).save(target)
print(target)
