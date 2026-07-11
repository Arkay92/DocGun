class IngestionError(Exception):
    """Base exception for ingestion failures."""


class UnsupportedDocumentError(IngestionError):
    """Raised when no parser can handle the inspected document."""


class OptionalDependencyError(IngestionError):
    """Raised when a selected parser needs a dependency that is not installed."""


class MalformedDocumentError(IngestionError):
    """Raised when a file does not match the claimed document format."""


class EncryptedDocumentError(IngestionError):
    """Raised when a document requires a password before extraction."""


class DocumentLimitError(IngestionError):
    """Raised when a document exceeds configured ingestion limits."""


class PDFPageLimitExceeded(DocumentLimitError):
    """Raised when a PDF exceeds the configured page limit."""


class WorkbookSheetLimitExceeded(DocumentLimitError):
    """Raised when a workbook exceeds the configured sheet limit."""


class WorksheetCellLimitExceeded(DocumentLimitError):
    """Raised when a worksheet exceeds the configured cell limit."""
