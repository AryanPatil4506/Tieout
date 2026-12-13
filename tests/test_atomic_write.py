from pathlib import Path
from corpus.fileio import write_atomic

def test_writes_exact_bytes(tmp_path):
    path = tmp_path / "document.html"

    payload = b"Hello\nWorld\xff"

    write_atomic(str(path), payload)

    assert path.exists()
    assert path.read_bytes() == payload
    assert not Path(str(path) + ".tmp").exists()


def test_leftover_tmp_leak_prevent(tmp_path):
    path = tmp_path / "document.html"
    tmp_path_file = Path(str(path) + ".tmp")

    tmp_path_file.write_bytes(b"JUNK FROM PREVIOUS CRASH")

    payload = b"Fresh document\n\xff"

    write_atomic(str(path), payload)

    assert path.read_bytes() == payload
    assert not tmp_path_file.exists()


def test_overwriting_long_file_leave_short_payload(tmp_path):
    path = tmp_path / "document.html"

    path.write_bytes(b"A" * 1000)
    payload = b"Short"

    write_atomic(str(path), payload)

    assert path.read_bytes() == payload
    assert path.stat().st_size == len(payload)