from corpus.fileio import append_journal, recover_journal
import json
import pytest

def test_new_line_on_append(tmp_path):
    journal_path = tmp_path / "journal.json"
    json_record = {'accession_no': 1234}
    append_journal(str(journal_path), json_record)

    assert journal_path.exists()

    journal_bytes = journal_path.read_bytes()
    assert journal_bytes.endswith(b"\n")

    journal_recs = journal_bytes.splitlines()
    assert len(journal_recs) == 1

    assert json.loads(journal_recs[0].decode("utf-8")) == json_record


def test_special_characters_round_trip(tmp_path):
    journal_path = tmp_path / "journal.json"

    json_record = {
        "accession_no": 1234,
        "removed_text": 'First line\nSecond line with "quotes" and café'
    }

    append_journal(str(journal_path), json_record)

    journal_bytes = journal_path.read_bytes()

    assert journal_bytes.endswith(b"\n")

    journal_recs = journal_bytes.splitlines()
    assert len(journal_recs) == 1

    recovered_record = json.loads(journal_recs[0].decode("utf-8"))
    assert recovered_record == json_record


def test_ordered_append(tmp_path):
    journal_path = tmp_path / "journal.json"
    json_records = [{'accession_no': 1234}, {'accession_no': 1345}]

    for record in json_records:
        append_journal(str(journal_path), record)

    journal_bytes = journal_path.read_bytes()
    
    assert journal_bytes.endswith(b"\n")
    
    journal_recs = journal_bytes.splitlines()
    assert len(journal_recs) == len(json_records)

    for rec, json_rec in zip(json_records, journal_recs):
        assert rec == json.loads(json_rec.decode("utf-8"))


def test_missing_journal_returns_empty_list(tmp_path):
    journal_path = tmp_path / "missing.json"

    assert not journal_path.exists()

    records = recover_journal(str(journal_path))

    assert records == []
    assert not journal_path.exists()


def test_clean_journal_unchanged(tmp_path):
    journal_path = tmp_path / "journal.json"

    records = [
        {"accession": "001"},
        {"accession": "002"}
    ]

    for record in records:
        append_journal(str(journal_path), record)

    original_bytes = journal_path.read_bytes()

    recovered = recover_journal(str(journal_path))

    assert recovered == records
    assert journal_path.read_bytes() == original_bytes


def test_incomplete_final_line_is_truncated(tmp_path):
    journal_path = tmp_path / "journal.json"

    records = [
        {"accession": "001"},
        {"accession": "002"}
    ]

    for record in records:
        append_journal(str(journal_path), record)

    valid_bytes = journal_path.read_bytes()

    with open(journal_path, "ab") as f:
        f.write(b'{"accession": "00')

    recovered = recover_journal(str(journal_path))

    assert recovered == records
    assert journal_path.read_bytes() == valid_bytes
    assert journal_path.read_bytes().endswith(b"\n")


def test_invalid_middle_line_raises_value_error(tmp_path):
    journal_path = tmp_path / "journal.json"

    first = json.dumps({"accession": "001"}).encode("utf-8")
    last = json.dumps({"accession": "003"}).encode("utf-8")

    journal_bytes = first + b"\n" + b"garbage" + b"\n" + last + b"\n"

    journal_path.write_bytes(journal_bytes)

    with pytest.raises(ValueError):
        recover_journal(str(journal_path))


def test_append_after_recovery(tmp_path):
    journal_path = tmp_path / "journal.json"

    records = [
        {"accession": "001"},
        {"accession": "002"}
    ]

    for record in records:
        append_journal(str(journal_path), record)

    # Simulate an interrupted append
    with open(journal_path, "ab") as f:
        f.write(b'{"accession": "00')

    # First recovery
    recovered = recover_journal(str(journal_path))

    assert recovered == records

    # Append a new valid record
    third_record = {"accession": "003"}
    append_journal(str(journal_path), third_record)

    # Second recovery
    recovered_again = recover_journal(str(journal_path))

    assert recovered_again == records + [third_record]