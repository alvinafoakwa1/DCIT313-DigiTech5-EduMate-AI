# EduMate AI: M3 baseline (Edward Amoah Junior, AI integration)

## What it is
`src/baseline.py` is the keyword-only baseline from the M2 plan: no similarity threshold, no abstention gate, no LLM, no internet. It always answers with the two best-matching sentences of the top keyword-overlap chunk and cites that chunk. It is deterministic, so anyone can re-run it and get the same numbers.

## Run it (Python 3.8+, standard library only; `pypdf` optional for PDFs)
```
python src/baseline.py --notes data/notes --queries evaluation/queries.json --out results
python src/baseline.py --notes data/notes --queries evaluation/queries.json --out results --check-frozen
```
Each run writes to `results/`:
- `baseline_run_<UTC time>.json`: the reproducible execution record (config, SHA-256 of the query file and notes, git commit, python version, exact command, per-query outputs, metrics)
- `baseline_failures_<UTC time>.md`: auto-generated failure candidates (needs human review before going into the report)

## Hand-off needed from teammates
- Paa: `evaluation/queries.json` in the schema documented at the top of `baseline.py`, and the notes in `data/notes/` (.txt/.md/.pdf). After freezing run `cd evaluation && sha256sum queries.json > FROZEN_SHA256.txt` and commit it.
- Richard: the leakage-check notes and the final choice of the >=5 failures from the failure log.
- Alvin: wrap this as a CLI/script runner if wanted; the entry point is `main()`.

## Smoke test
`tests/fixtures/` holds a tiny made-up notes file and 9 queries only to prove the script runs. Those numbers are NOT project results.
