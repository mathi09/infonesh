"""Rebuild the PDF fixtures from the synthetic Word manuscripts with LibreOffice.

The PDFs are committed so tests do not need LibreOffice. Run again after changing a manuscript spec:

    cd backend && PYTHONPATH=. .venv/bin/python tests/fixtures/pdf/make_pdfs.py

Needs `soffice` (LibreOffice) on the PATH. encrypted.pdf is a one-line text file exported with the open
password "secret", used to test that password-protected PDFs are refused.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
from pathlib import Path

from tests.fixtures.build_fixtures import build_one, load_spec

HERE = Path(__file__).parent
MANUSCRIPTS = [("m1_quant_en", True), ("m1_quant_en", False), ("m3_quant_ms", True)]
PASSWORD_FILTER = "pdf:writer_pdf_Export:" + json.dumps(
    {
        "EncryptFile": {"type": "boolean", "value": "true"},
        "DocumentOpenPassword": {"type": "string", "value": "secret"},
    }
)


def _convert(src: Path, out_dir: Path, target: str = "pdf") -> Path:
    subprocess.run(
        ["soffice", "--headless", "--convert-to", target, "--outdir", str(out_dir), str(src)],
        check=True,
        capture_output=True,
        timeout=180,
    )
    return out_dir / (src.stem + ".pdf")


def main() -> None:
    if shutil.which("soffice") is None:
        raise SystemExit("LibreOffice (soffice) is not installed.")
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        for spec_id, planted in MANUSCRIPTS:
            name = f"{spec_id}_{'planted' if planted else 'clean'}"
            docx = work / f"{name}.docx"
            docx.write_bytes(build_one(load_spec(spec_id), planted))
            shutil.copy(_convert(docx, work), HERE / f"{name}.pdf")
            print("wrote", name + ".pdf")
        note = work / "encrypted.txt"
        note.write_text("This file is protected with a password.\n", encoding="utf-8")
        shutil.copy(_convert(note, work, PASSWORD_FILTER), HERE / "encrypted.pdf")
        print("wrote encrypted.pdf")


if __name__ == "__main__":
    main()
