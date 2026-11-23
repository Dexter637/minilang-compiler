"""Dump the generated report in document order for content review."""
import io
import sys

from docx import Document
from docx.oxml.ns import qn
from docx.table import Table
from docx.text.paragraph import Paragraph

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
out = open(sys.argv[2] if len(sys.argv) > 2 else "tools/report_dump.txt", "wb")
sys.stdout = io.TextIOWrapper(out, encoding="utf-8")

doc = Document(sys.argv[1])
n = 0
for child in doc.element.body.iterchildren():
    if child.tag == qn("w:p"):
        p = Paragraph(child, doc)
        style = p.style.name if p.style is not None else ""
        images = len(child.findall(".//" + qn("w:drawing")))
        print(f"[{n:03d}] P ({style}) ({len(p.text)} chars) {'[IMG]' if images else ''}")
        if p.text.strip():
            print("      " + p.text.replace("\n", "\n      "))
    elif child.tag == qn("w:tbl"):
        t = Table(child, doc)
        print(f"[{n:03d}] TABLE {len(t.rows)}x{len(t.columns)}")
        for ri, row in enumerate(t.rows):
            cells = []
            seen = set()
            for cell in row.cells:
                if cell._tc in seen:
                    continue
                seen.add(cell._tc)
                text = " / ".join(line for line in cell.text.splitlines() if line != "")
                cells.append(text)
            print(f"      row{ri}: " + " | ".join(cells))
    n += 1