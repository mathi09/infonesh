"""Encryption at rest, upload validation and the metadata-cleaned copy."""

from __future__ import annotations

import io
import zipfile

import pytest
from cryptography.exceptions import InvalidTag

from app.core import crypto, storage
from app.core.security import UploadRejected, validate_upload
from app.parsing.docx_reader import read_docx
from app.reports.cleaned_docx import clean_docx
from tests.fixtures.build_fixtures import build_one, load_spec


def _docx(planted: bool = True) -> bytes:
    return build_one(load_spec("m1_quant_en"), planted=planted)


def test_encryption_round_trip_and_random_nonce() -> None:
    a, b = crypto.encrypt_text("confidential"), crypto.encrypt_text("confidential")
    assert a != b
    assert crypto.decrypt_text(a) == crypto.decrypt_text(b) == "confidential"
    assert crypto.decrypt_json(crypto.encrypt_json({"n": 384})) == {"n": 384}


def test_tampered_ciphertext_is_rejected() -> None:
    blob = bytearray(crypto.encrypt_bytes(b"manuscript"))
    blob[-1] ^= 1
    with pytest.raises(InvalidTag):
        crypto.decrypt_bytes(bytes(blob))


def test_storage_writes_ciphertext_only() -> None:
    data = _docx(planted=False)
    key = storage.save_encrypted("owner-1", data)
    raw = (storage._root() / key).read_bytes()
    assert data not in raw and b"Krejcie" not in raw
    assert storage.load_decrypted(key) == data
    storage.delete(key)
    assert not (storage._root() / key).exists()


def _with_extra(data: bytes, name: str, content: bytes = b"x") -> bytes:
    src = zipfile.ZipFile(io.BytesIO(data))
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        for item in src.infolist():
            z.writestr(item, src.read(item.filename))
        z.writestr(name, content)
    return out.getvalue()


@pytest.mark.parametrize(
    ("name", "make", "key"),
    [
        ("a.docm", lambda d: d, "upload.macro_rejected"),
        ("a.docx", lambda d: _with_extra(d, "word/vbaProject.bin"), "upload.macro_rejected"),
        ("a.docx", lambda d: b"PK\x03\x04 broken", "upload.not_a_docx"),
        ("a.docx", lambda d: d[:100], "upload.not_a_docx"),
        ("a.odt", lambda d: d, "upload.wrong_type"),
        ("a.pdf", lambda d: d, "upload.not_a_pdf"),  # a Word file renamed to .pdf
        ("a.tex", lambda d: d, "upload.wrong_type"),  # a Word file renamed to .tex
        ("a.zip", lambda d: d, "upload.wrong_type"),  # a Word file renamed to .zip
        ("a.tex", lambda d: b"Just some notes, no LaTeX here.", "upload.latex_not_tex"),
    ],
)
def test_upload_validation(name: str, make, key: str) -> None:  # type: ignore[no-untyped-def]
    with pytest.raises(UploadRejected) as exc:
        validate_upload(name, make(_docx(planted=False)))
    assert exc.value.message_key == key


def test_valid_docx_is_accepted() -> None:
    validate_upload("paper.docx", _docx(planted=False))


def test_zip_without_word_document_is_rejected() -> None:
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        z.writestr("[Content_Types].xml", "<Types/>")
    with pytest.raises(UploadRejected) as exc:
        validate_upload("a.docx", out.getvalue())
    assert exc.value.message_key == "upload.not_a_docx"


def test_cleaned_copy_removes_identifying_metadata() -> None:
    """A13: the cleaned copy has no author, last-modified-by or company, and the text is unchanged."""
    original = _docx(planted=True)
    before = read_docx(original)
    assert before.properties.author == "Aminah Rahman" and before.properties.company
    cleaned = clean_docx(original)
    after = read_docx(cleaned)
    assert not after.properties.author and not after.properties.last_modified_by and not after.properties.company
    assert [p.text for p in after.paragraphs] == [p.text for p in before.paragraphs]
    validate_upload("cleaned.docx", cleaned)
