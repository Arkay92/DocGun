from docgun.domain.models import DocumentElement, IngestedDocument
from docgun.storage.vectors import vectorize_document

def test_vectorization_is_batched_and_preserves_provenance():
    document = IngestedDocument("doc", "a.txt", "text/plain", "hash", [
        DocumentElement("e1", "paragraph", "hello vector world", hierarchy=["Intro"])
    ])
    records = vectorize_document(document)
    assert len(records) == 1
    assert len(records[0].embedding) == 384
    assert records[0].metadata["document_id"] == "doc"
    assert records[0].metadata["element_ids"] == ["e1"]
