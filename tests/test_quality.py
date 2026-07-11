from docgun.agents.quality import score_document
from docgun.domain.models import DocumentElement, IngestedDocument


def test_quality_scores_rectangular_table_highly():
    document = IngestedDocument(
        document_id="doc",
        source_name="test.csv",
        mime_type="text/csv",
        sha256="abc",
        metadata={"parser": "pyarrow"},
        elements=[
            DocumentElement(
                element_id="table-1",
                type="table",
                text="Sales",
                table=[["Region", "Jan"], ["North", 12]],
            )
        ],
    )

    report = score_document(document)

    assert report.table_score == 1.0
    assert report.confidence >= 0.8


def test_quality_penalizes_ragged_tables():
    document = IngestedDocument(
        document_id="doc",
        source_name="test.csv",
        mime_type="text/csv",
        sha256="abc",
        elements=[
            DocumentElement(
                element_id="table-1",
                type="table",
                text="Sales",
                table=[["Region", "Jan"], ["North"]],
            )
        ],
    )

    report = score_document(document)

    assert report.table_score == 0.0
    assert report.confidence < 0.8


def test_empty_document_has_zero_table_score():
    document = IngestedDocument(
        document_id="doc",
        source_name="empty.pdf",
        mime_type="application/pdf",
        sha256="abc",
        elements=[],
    )

    report = score_document(document)

    assert report.confidence == 0.0
    assert report.table_score == 0.0
