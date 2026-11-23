"""Verify the generated report: structure, placeholders, images, table sizes."""
import io
import re
import sys
from docx import Document
from docx.oxml.ns import qn
from docx.table import Table
from docx.text.paragraph import Paragraph

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

PATH = "编译原理实验报告-MiniLang-刘澎.docx"
doc = Document(PATH)


def blocks(doc):
    for child in doc.element.body.iterchildren():
        if child.tag == qn("w:p"):
            yield Paragraph(child, doc)
        elif child.tag == qn("w:tbl"):
            yield Table(child, doc)


items = list(blocks(doc))
print(f"body blocks: {len(items)}")
print(f"inline images: {len(doc.inline_shapes)}")
print(f"sections: {len(doc.sections)}")

headings = []
tables = 0
problems = []
placeholder_re = re.compile(r"【[^】]*】|填写提示|待填写")
for index, block in enumerate(items):
    if isinstance(block, Paragraph):
        style = block.style.name if block.style is not None else ""
        text = block.text
        if style.startswith("Heading"):
            headings.append((style, text))
        if placeholder_re.search(text):
            problems.append(f"placeholder left in paragraph: {text[:60]!r}")
        if style == "Normal" and not text.strip():
            continue
    else:
        tables += 1
        rows, cols = len(block.rows), len(block.columns)
        empty = 0
        for row in block.rows:
            for cell in row.cells:
                if not cell.text.strip() and not cell._tc.findall(".//" + qn("w:drawing")):
                    empty += 1
        if empty:
            problems.append(f"table {tables} ({rows}x{cols}) has {empty} empty cells")
        for row in block.rows:
            for cell in row.cells:
                if placeholder_re.search(cell.text):
                    problems.append(f"placeholder left in table: {cell.text[:50]!r}")

print(f"tables: {tables}")
print("headings:")
for style, text in headings:
    print(f"  {style:<10} {text}")

print("problems:", len(problems))
for problem in problems:
    print(" -", problem)

text_len = sum(len(p.text) for p in doc.paragraphs)
cell_len = sum(len(c.text) for t in doc.tables for r in t.rows for c in r.cells)
print(f"paragraph chars: {text_len}, table chars: {cell_len}")

# per-section quick check of table dimensions
print("table sizes:", [(len(t.rows), len(t.columns)) for t in doc.tables])