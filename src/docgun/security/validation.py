from __future__ import annotations

from pathlib import Path
import zipfile

from docgun.domain.errors import DocumentLimitError, MalformedDocumentError
from docgun.security.limits import IngestionLimits


def validate_file_size(path: Path, limits: IngestionLimits) -> None:
    size = path.stat().st_size
    if size > limits.max_file_size_bytes:
        raise DocumentLimitError(
            f"{path.name} is {size} bytes, exceeding limit {limits.max_file_size_bytes}"
        )


def validate_file_signature(path: Path) -> None:
    suffix = path.suffix.lower()
    with path.open("rb") as handle:
        header = handle.read(8)

    if suffix == ".pdf" and not header.startswith(b"%PDF-"):
        raise MalformedDocumentError("File extension is .pdf but signature is not PDF")
    if suffix in {".docx", ".xlsx", ".xlsm"}:
        if not header.startswith(b"PK\x03\x04"):
            raise MalformedDocumentError("Office document is not a ZIP/Open XML archive")
        validate_office_zip(path, suffix=suffix)


def validate_office_zip(
    path: Path,
    suffix: str,
    max_entries: int = 20_000,
    max_uncompressed_bytes: int = 512 * 1024 * 1024,
    max_compression_ratio: int = 100,
) -> None:
    try:
        with zipfile.ZipFile(path) as archive:
            infos = archive.infolist()
            if len(infos) > max_entries:
                raise MalformedDocumentError("Office archive contains too many entries")

            seen: set[str] = set()
            total_uncompressed = 0
            names = {info.filename for info in infos}
            for info in infos:
                name = info.filename
                normalized = name.replace("\\", "/")
                if normalized.startswith("/") or ".." in normalized.split("/"):
                    raise MalformedDocumentError("Office archive contains unsafe paths")
                if name in seen:
                    raise MalformedDocumentError("Office archive contains duplicate entries")
                seen.add(name)
                if info.flag_bits & 0x1:
                    raise MalformedDocumentError("Encrypted Office archives are unsupported")
                total_uncompressed += info.file_size
                if info.compress_size and info.file_size / info.compress_size > max_compression_ratio:
                    raise MalformedDocumentError("Office archive compression ratio is suspicious")

            if total_uncompressed > max_uncompressed_bytes:
                raise MalformedDocumentError("Office archive uncompressed size is too large")
            if "[Content_Types].xml" not in names:
                raise MalformedDocumentError("Office archive is missing [Content_Types].xml")
            _validate_office_subtype(suffix, names, archive.read("[Content_Types].xml"))
    except zipfile.BadZipFile as exc:
        raise MalformedDocumentError("Office document is not a valid ZIP archive") from exc


def _validate_office_subtype(suffix: str, names: set[str], content_types: bytes) -> None:
    if suffix == ".docx":
        if "word/document.xml" not in names:
            raise MalformedDocumentError("DOCX archive is missing word/document.xml")
    elif suffix in {".xlsx", ".xlsm"}:
        if "xl/workbook.xml" not in names:
            raise MalformedDocumentError("Workbook archive is missing xl/workbook.xml")
        decoded = content_types.decode("utf-8", errors="ignore")
        if suffix == ".xlsx" and "macroEnabled" in decoded:
            raise MalformedDocumentError("XLSM workbook was provided with .xlsx extension")
        if suffix == ".xlsm" and "macroEnabled" not in decoded:
            raise MalformedDocumentError("XLSM archive is missing macro-enabled workbook content type")
