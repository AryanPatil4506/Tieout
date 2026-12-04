# Tieout

> Working name. A study with a working implementation, not a product.

## Research question

**When does a specialized small model beat a frontier API at structured extraction from SEC filings, by how much, and at what break-even volume?**

A second question runs alongside it: **does XBRL work as a distant supervision source that generalizes to documents that carry no XBRL?**

The project answers both with a measured comparison ladder (not a single model), reporting quality, latency and cost for every rung.

## Why this setup

10-Q filings ship with inline XBRL, so every reported number has a machine-verifiable label. That gives free, auto-gradeable ground truth. The transfer test is the point of the project: earnings press releases (Exhibit 99.1 of an 8-K, Item 2.02) have no XBRL requirement, so a model trained with XBRL supervision has to generalize to text where that supervision does not exist.

Fields are split into two tiers:

- **Tier A:** GAAP fields that XBRL can grade automatically, in both document types.
- **Tier B:** press-release-only fields (guidance, non-GAAP metrics, SaaS KPIs), labeled by hand.

## Scope

- 20 fields, one sector (Software/SaaS), six companies: DDOG, HUBS, MDB, ESTC, ZS, NET.
- One pair per quarter: the 10-Q and its earnings-release 8-K exhibit.
- Original 10-Qs only (no amendments). Q4 releases (paired with a 10-K) are dropped for v1.
- Single-segment companies only. Segment-KPI extraction is an explicit, documented limitation.
- Base model: April 2025 Qwen3 series (1.7B / 3B) with LoRA.

## Pipeline

`corpus freeze` → `document prep` → `segmentation` → `alignment` → `retrieval` → `per-table extraction` → `validation + routing` → `evaluation harness`

Design decisions so far:

- **Oracle and model branches never mix.** Inline XBRL is stripped from model input, enforced by an assertion that no `us-gaap`, `ix:` or `contextRef` string survives.
- **Tables** are flattened to composite column labels in deterministic code, then serialized as pipe tables.
- **Extraction is per table**, not per field, so the model sees row-label context and can check cross-field consistency.
- **Alignment** produces three spans per fact (number, row, table), used for provenance, retrieval grading and extractive labels.
- **Abstention is supervised.** Training includes near-miss chunks labeled null.
- **Confidence:** deterministic validation is a hard gate, and token logprobs rank within the flagged set.
- **Plain Python orchestration**, deliberately no LangGraph: the project is about the layer below orchestration.

## Comparison ladder

Rung 0 is an off-the-shelf parser (LlamaParse or Docling) plus a frontier API, as a control for the custom serializer. Planned rungs after that: a frontier API on the project's own serialization, base small models, LoRA-fine-tuned Qwen3 1.7B/3B, and quantized variants (AWQ/GGUF) served with vLLM.

## Evaluation

- Risk-coverage curves and a calibration comparison (raw logprobs, temperature scaling, isotonic).
- Cost-quality-latency Pareto frontier.
- Break-even reported as a formula with API price as a free parameter, plotted across a price range.
- Failure-taxonomy counters and structured run records in every run.
- A benchmark CLI that emits JSON plus a human-readable report.
- Target: a full eval in under 20 minutes.

## Current phase: corpus freeze

**Selection** (done, verified on all six tickers): 61 10-Q pairs kept, 20 Q4 pairs dropped, 1 unmatched 8-K. An 8-K enters the corpus only if its filing index lists an EX-99.1.

**Split** (done, verified): deterministic and temporal. Filings with period end on or after 2025-03-31 go to eval, giving 33 train / 28 eval. The split raises on an empty side and raises if the latest train 8-K filing date is not before the earliest eval 8-K filing date.

**Freeze design** (settled):

- Both train and eval are frozen. One manifest entry per file, keyed by accession number plus document name; `pair_id` is the 10-Q accession number.
- SHA-256 of the stored text per file; the cleaned text is stored on disk.
- Fetch to a temp file, validate, rename, then append to an append-only journal.
- If a refetch hash differs from the baseline: keep the baseline, quarantine the new file, stop.
- The manifest is built from the journal and written atomically. A verify pass re-checks hashes and re-runs the leakage check from the manifest's dates. The manifest is committed to git.

### Finding: an injected script tag in downloaded filings

Documents fetched from sec.gov Archives paths carry an extra `<script type="text/javascript" src="/...">` tag just before `</body>` that the filing index's `doc_size` does not count. Observations:

- The tag's length changed between runs (106 bytes in one, 112 in another), so a fixed size offset is unsafe.
- Raw response length minus the tag equals the index `doc_size` exactly, for every EX-99.1 and 10-Q tested so far (MDB only).
- The origin of the tag is not investigated (CDN, proxy, or the path to the server).

How the freeze handles it: strip the tag with a pattern (case-insensitive, at most one match, immediately before `</body>`), then require `len(cleaned) == doc_size`. A pattern that is too strict or too loose fails the size check, so the failure is loud. The hash covers the cleaned content, so a changing tag cannot trigger a false drift alarm. The journal records the bytes removed and the removed tag text.

Format expectations are enforced by document type: an EX-99.1 response must have the `<DOCUMENT>`/`<TEXT>` wrapper, a 10-Q main document must not, and a violation rejects the file.

## Status

- [x] Project brief, scope, schema tiers, pilot tickers
- [x] EDGAR client (ticker to CIK, submissions, filing index parsing, atomic cache writes)
- [x] Pair selection and temporal split
- [x] Injected-tag investigation; strip function verified on all MDB EX-99.1 and 10-Q documents
- [ ] Verify the strip and size check on the other five tickers (both document types)
- [ ] `validate_download`, fetch-to-temp, journal, manifest, verify pass
- [ ] Document prep, segmentation, alignment, retrieval
- [ ] Baselines and first numbers
- [ ] Fine-tuning, calibration, serving, benchmark report

No results yet. This README will be updated as numbers exist.

## Setup

```
cp .env.example .env     # set USER_NAME and USER_EMAIL
pip install -r requirements.txt
```

SEC requires a descriptive User-Agent (built from those two variables) and enforces a limit of 10 requests per second per IP. Pause between requests when downloading in bulk.

## Not in scope

A product or hosted service, a learned router, shadow or canary deployment, a pluggable multi-domain architecture, and multi-segment KPI extraction.

## License and contact

TBD
