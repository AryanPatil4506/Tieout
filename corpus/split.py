from corpus.select_findings import DATA_DIR, select, make_index_getter, Filing

def split(pairs: list[tuple[Filing, Filing]], cutoff: str):
    train = [(fin, e) for fin, e in pairs if fin.report_date < cutoff]
    eval_ = [(fin, e) for fin, e in pairs if fin.report_date >= cutoff]

    if not train:
        raise ValueError(f"train is empty for cutoff {cutoff}")
    if not eval_:
        raise ValueError(f"eval is empty for cutoff {cutoff}")

    latest_train = max(e.filing_date for _, e in train)
    earliest_eval = min(e.filing_date for _, e in eval_)

    if latest_train >= earliest_eval:
        raise ValueError(
            f"leakage: latest train 8-K {latest_train} "
            f">= earliest eval 8-K {earliest_eval}"
        )

    return train, eval_


if __name__ == "__main__":
    pairs = []
    for path in sorted(DATA_DIR.glob("*.json")):
        index_of = make_index_getter(str(int(path.stem)))
        pairs.extend(select(path, index_of)["kept"])

    train, eval_ = split(pairs, "2025-03-31")
    print(len(train), len(eval_))


    def fake(form, filing_date, report_date):
        return Filing(form, filing_date, report_date, "x", "x", frozenset())

    leak = [
        (fake("10-Q", "2025-06-15", "2025-01-31"), fake("8-K", "2025-03-01", "2025-03-01")),
        (fake("10-Q", "2025-05-10", "2025-03-31"), fake("8-K", "2025-05-05", "2025-05-05")),
    ]

    train, eval_ = split(leak, "2025-03-01")
    print(len(train), len(eval_))