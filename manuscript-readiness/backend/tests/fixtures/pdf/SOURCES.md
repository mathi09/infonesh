# PDF fixtures

All PDFs here are made from the synthetic manuscripts in `tests/fixtures/specs`. None is a real paper.

| File | Made from | How |
|---|---|---|
| `m1_quant_en_planted.pdf` | `m1_quant_en` with planted errors | LibreOffice 24.2 PDF export of the generated .docx |
| `m1_quant_en_clean.pdf` | `m1_quant_en`, clean version | same |
| `m3_quant_ms_planted.pdf` | `m3_quant_ms` with planted errors | same |
| `encrypted.pdf` | one line of text | LibreOffice export with the open password `secret` |

Rebuild them with `tests/fixtures/pdf/make_pdfs.py` (needs `soffice`). The other PDF layouts used in
`tests/test_pdf_input.py` (two columns, line numbers, running heads, hanging indents, scanned pages and so on) are
written in the test itself with `tests/fixtures/pdf_builder.py`, so they need no files.

LibreOffice does not copy the Word "Company" and "Last modified by" properties into the PDF. That is why the
m1 planted PDF has two fewer A13 metadata findings than the .docx.
