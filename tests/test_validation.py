import zipfile

import pytest

from docgun.domain.errors import MalformedDocumentError
from docgun.security.validation import validate_file_signature


def test_docx_requires_docx_package_member(tmp_path):
    path = tmp_path / "renamed.docx"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("[Content_Types].xml", "<Types />")
        archive.writestr("xl/workbook.xml", "<workbook />")

    with pytest.raises(MalformedDocumentError, match="word/document.xml"):
        validate_file_signature(path)


def test_xlsx_requires_workbook_package_member(tmp_path):
    path = tmp_path / "renamed.xlsx"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("[Content_Types].xml", "<Types />")
        archive.writestr("word/document.xml", "<document />")

    with pytest.raises(MalformedDocumentError, match="xl/workbook.xml"):
        validate_file_signature(path)
