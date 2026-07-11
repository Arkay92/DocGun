from docgun.chunking.hierarchical import chunk_by_hierarchy
from docgun.domain.models import DocumentElement, IngestedDocument


def test_chunk_by_hierarchy_splits_when_heading_changes():
    document = IngestedDocument(
        document_id="doc",
        source_name="doc.docx",
        mime_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        sha256="abc",
        elements=[
            DocumentElement("h1", "heading", "Intro", hierarchy=["Intro"]),
            DocumentElement("p1", "paragraph", "Body", hierarchy=["Intro"]),
            DocumentElement("h2", "heading", "Terms", hierarchy=["Terms"]),
        ],
    )

    chunks = chunk_by_hierarchy(document)

    assert len(chunks) == 2
    assert chunks[0].hierarchy == ("Intro",)
    assert chunks[1].hierarchy == ("Terms",)
