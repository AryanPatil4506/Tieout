from pathlib import Path

CUTOFF = "2025-03-31"
PROJECT_ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = PROJECT_ROOT / "frozen"
EXPECTED_PAIRS = {"HUBS": 10, "MDB": 11, "NET": 10, "DDOG": 10, "ESTC": 10, "ZS": 10}
EXPECTED_SPLIT_DOCS = {"train": 66, "eval": 56}
JOURNAL_PATH = str(PROJECT_ROOT / "journal.jsonl")