# AI Use Disclosure Log

| Date | Task | Tool Used | What Was Generated / Assisted | How Team Verified Output |
| :--- | :--- | :--- | :--- | :--- |
| 2026-11-30 | M3 frozen 40-query evaluation set | Kilo AI | Drafted the 40 queries (20 normal, 12 ambiguous, 8 out-of-scope) and reformatted `data/notes/sample_db_notes.txt` so headings are standalone paragraphs for the baseline chunker. | Reviewed every query against `data/sample_db_notes.txt` for factual accuracy and gold-keyword presence; ran `src/baseline.py --check-frozen` (passed) and the full baseline run; verified `n_queries=40`, unique IDs, and all required schema fields. |

- 2026-11-30 | Edward Amoah Junior | Claude | Drafted src/baseline.py (keyword baseline, metrics, failure log). I reviewed the code and ran it on smoke-test data.