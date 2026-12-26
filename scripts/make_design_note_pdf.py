"""Prints docs/DESIGN_NOTE.md as a PDF.

Run: uv run --with markdown --with playwright python scripts/make_design_note_pdf.py
"""

from pathlib import Path

import markdown
from playwright.sync_api import sync_playwright

STYLE = """body{font:9.6pt/1.33 Helvetica,Arial,sans-serif;color:#111} h1{font-size:16pt;margin:0 0 6pt}
h2{font-size:11.5pt;margin:9pt 0 3pt} p,ul{margin:3pt 0} ul{padding-left:14pt} img{width:100%}
table{border-collapse:collapse;width:100%;font-size:8.6pt} 
td,th{border:1px solid #bbb;padding:2pt 4pt;text-align:left}"""

docs = Path("docs").resolve()
html = markdown.markdown((docs / "DESIGN_NOTE.md").read_text("utf-8"), extensions=["tables", "sane_lists"])
page_file = docs / "design_note_print.html"
page_file.write_text(f"<meta charset=utf-8><style>{STYLE}</style>{html}", "utf-8")
try:
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        page.goto(page_file.as_uri())
        page.pdf(
            path=docs / "DESIGN_NOTE.pdf", format="A4", margin=dict.fromkeys(("top", "bottom", "left", "right"), "15mm")
        )
        browser.close()
finally:
    page_file.unlink()
