from pathlib import Path

from docgun.pipeline.batch import ingest_many


def test_workers_preserve_order_and_report_duplicates(tmp_path, monkeypatch):
    first = tmp_path / "first.txt"
    duplicate = tmp_path / "duplicate.txt"
    second = tmp_path / "second.txt"
    first.write_text("same")
    duplicate.write_text("same")
    second.write_text("different")
    completed = []

    monkeypatch.setattr("docgun.pipeline.batch.ingest", lambda path, limits=None: path.name)
    results = ingest_many([first, duplicate, second], workers=2, on_complete=completed.append)

    assert [item.path for item in results] == [first, duplicate, second]
    assert results[0].state == "first.txt"
    assert results[1].duplicate_of == first
    assert results[2].state == "second.txt"
    assert len(completed) == 3


def test_workers_must_be_positive(tmp_path):
    try:
        ingest_many([], workers=0)
    except ValueError as exc:
        assert "positive" in str(exc)
    else:
        raise AssertionError("expected workers validation")
