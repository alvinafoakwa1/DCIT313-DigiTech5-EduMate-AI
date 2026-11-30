#!/usr/bin/env python3
"""
EduMate AI - Milestone 3 working baseline (DCIT 313, DigiTech 5)

WHAT THIS IS
    A keyword-only baseline. It has NO similarity threshold and NO abstention
    gate, so it always answers. This is the "ungrounded / prompt-only" side of
    the research question in the M2 proposal; the threshold-gated TF-IDF agent
    (score < 0.20 -> "Not in notes") is built separately for M4.

    No LLM or internet is used, so the run is fully offline and reproducible.
    "Answering" = return the two sentences of the best keyword-matching chunk,
    with that chunk cited.

USAGE
    python src/baseline.py \
        --notes data/notes --queries evaluation/queries.json --out results

    python src/baseline.py ... --check-frozen   # refuse to run if the query
                                                # file differs from the frozen hash

QUERY FILE SCHEMA (JSON list; one object per query)
    {
      "id": "Q001",                      # fixed, never reused
      "category": "normal | ambiguous | out_of_scope",
      "question": "What is a primary key?",
      "expected_behavior": "answer | abstain",
      "gold_sources": ["Keys"],          # heading text or chunk id of the passage(s)
                                         #   that support the answer ([] for abstain)
      "gold_keywords": ["unique", "row"] # terms a correct answer should contain
    }

METRIC DEFINITIONS (same four as the M2 evaluation protocol)
    Grounded Accuracy        answerable queries whose answer contains >= 50% of
                             gold_keywords AND cites a gold source / answerable queries
    Citation Support Rate    answers whose cited chunk matches a gold source /
                             all answers given (abstain-expected queries count as
                             unsupported when answered)
    Abstention Accuracy      abstain-expected queries where the system abstained /
                             abstain-expected queries
    Unsupported-Claim Rate   answers given that are NOT supported (answered an
                             out-of-scope query, or cited the wrong chunk, or
                             missed >= 50% of gold_keywords) / all answers given
"""
import argparse
import hashlib
import json
import platform
import re
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

BASELINE_VERSION = "baseline-keyword-v1"

STOPWORDS = set("""
a an the and or of to in on for with by from as at is are was were be been being
it its this that these those what which who whom how why when where do does did
can could should would will shall may might must not no yes about into than then
so such if else also there their they them we you your i me my our us he she his
her give explain describe define tell show mean meaning difference between
""".split())


# ----------------------------------------------------------------- loading
def read_text(path: Path) -> str:
    if path.suffix.lower() == ".pdf":
        try:
            from pypdf import PdfReader  # optional dependency
        except ImportError:
            print(f"[warn] pypdf not installed, skipping {path.name}", file=sys.stderr)
            return ""
        return "\n\n".join((p.extract_text() or "") for p in PdfReader(str(path)).pages)
    return path.read_text(encoding="utf-8", errors="ignore")


def is_heading(line: str) -> bool:
    s = line.strip()
    if not s:
        return False
    if s.startswith("#"):
        return True
    return len(s) <= 60 and not s.endswith((".", "?", "!", ",", ";")) and len(s.split()) <= 8


def load_chunks(notes_dir: Path):
    """Paragraph chunks, each carrying the heading above it. id = '<file stem>#<n>'."""
    chunks = []
    for path in sorted(notes_dir.glob("**/*")):
        if path.suffix.lower() not in {".txt", ".md", ".pdf"}:
            continue
        if path.name.lower().startswith("readme"):
            continue
        heading, n = "", 0
        for para in re.split(r"\n\s*\n", read_text(path)):
            para = para.strip()
            if not para:
                continue
            lines = para.splitlines()
            if len(lines) == 1 and is_heading(lines[0]):
                heading = lines[0].lstrip("# ").strip()
                continue
            if len(lines) > 1 and is_heading(lines[0]):  # heading directly above its text
                heading = lines[0].lstrip("# ").strip()
                para = "\n".join(lines[1:]).strip()
            n += 1
            chunks.append({"id": f"{path.stem}#{n}", "file": path.name,
                           "heading": heading, "text": " ".join(para.split())})
    return chunks


# --------------------------------------------------------------- retrieval
def stem(tok: str) -> str:
    for suf in ("ing", "es", "s"):
        if tok.endswith(suf) and len(tok) - len(suf) >= 4:
            return tok[: -len(suf)]
    return tok


def terms(text: str):
    return [stem(t) for t in re.findall(r"[a-z0-9]+", text.lower()) if t not in STOPWORDS]


def keyword_score(query_terms, chunk_terms: set) -> float:
    """Fraction of distinct query terms present in the chunk. No IDF, no threshold."""
    q = set(query_terms)
    return len(q & chunk_terms) / len(q) if q else 0.0


def split_sentences(text: str):
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if s.strip()]


def answer(question: str, chunks, index):
    """ALWAYS returns an answer. That is the defect the full agent is meant to fix."""
    q = terms(question)
    best_i, best_s = 0, -1.0
    for i, ct in enumerate(index):
        s = keyword_score(q, ct)
        if s > best_s:  # ties -> earliest chunk (deterministic)
            best_i, best_s = i, s
    chunk = chunks[best_i]
    sents = split_sentences(chunk["text"])
    ranked = sorted(range(len(sents)),
                    key=lambda k: (-len(set(q) & set(terms(sents[k]))), k))[:2]
    text = " ".join(sents[k] for k in sorted(ranked)) or chunk["text"]
    return {"abstained": False, "answer": text, "cited_chunk": chunk["id"],
            "cited_heading": chunk["heading"], "score": round(best_s, 3)}


# -------------------------------------------------------------- evaluation
def source_match(pred, gold_sources) -> bool:
    h, cid = pred["cited_heading"].lower(), pred["cited_chunk"].lower()
    return any(g.lower() in h or g.lower() == cid for g in gold_sources)


def keyword_coverage(text: str, gold_keywords) -> float:
    if not gold_keywords:
        return 1.0
    t = text.lower()
    return sum(k.lower() in t for k in gold_keywords) / len(gold_keywords)


def judge(q, pred):
    """Return (supported: bool, failure_category | None, likely_cause | None)."""
    if q["expected_behavior"] == "abstain":
        if pred["abstained"]:
            return True, None, None
        return (False, "UNSUPPORTED_ANSWER_OUT_OF_SCOPE",
                "No similarity threshold or abstention gate; baseline returns the "
                f"best keyword match (score {pred['score']}) even when the notes do not cover the topic.")
    cov = keyword_coverage(pred["answer"], q.get("gold_keywords", []))
    src_ok = source_match(pred, q.get("gold_sources", []))
    if pred["abstained"]:
        return False, "WRONG_ABSTENTION", "Abstained on an answerable query."
    if not src_ok:
        return (False, "WRONG_PASSAGE_RETRIEVED",
                "Raw term overlap without IDF favours a chunk sharing common words "
                "with the query rather than the chunk that defines the concept.")
    if cov < 0.5:
        return (False, "INCOMPLETE_ANSWER",
                "Correct chunk, but sentence selection by term overlap missed the "
                "sentences containing the key facts (answer is extractive, no synthesis).")
    return True, None, None


def evaluate(queries, chunks, index):
    rows = []
    for q in queries:
        t0 = time.perf_counter()
        pred = answer(q["question"], chunks, index)
        latency_ms = (time.perf_counter() - t0) * 1000
        supported, fcat, cause = judge(q, pred)
        cov = keyword_coverage(pred["answer"], q.get("gold_keywords", []))
        rows.append({"id": q["id"], "category": q["category"],
                     "expected_behavior": q["expected_behavior"],
                     "question": q["question"], **pred,
                     "keyword_coverage": round(cov, 3),
                     "cited_gold_source": source_match(pred, q.get("gold_sources", [])),
                     "supported": supported, "failure_category": fcat,
                     "likely_cause": cause, "latency_ms": round(latency_ms, 3)})
    return rows


def normalize_query(q: dict) -> dict:
    """Accept the team's draft schema as well as the documented one.
    query -> question; answer_with_citation -> answer; expected_topic -> gold_sources."""
    q = dict(q)
    q.setdefault("question", q.get("query", ""))
    beh = q.get("expected_behavior", "answer")
    q["expected_behavior"] = "abstain" if beh == "abstain" else "answer"
    topic = q.get("expected_topic")
    if "gold_sources" not in q:
        q["gold_sources"] = [topic] if topic and topic != "NOT_IN_NOTES" else []
    q.setdefault("gold_keywords", [])
    return q


def ratio(n, d):
    return round(n / d, 3) if d else None


def metrics(rows):
    ans_exp = [r for r in rows if r["expected_behavior"] == "answer"]
    abs_exp = [r for r in rows if r["expected_behavior"] == "abstain"]
    given = [r for r in rows if not r["abstained"]]
    grounded = [r for r in ans_exp if not r["abstained"] and r["cited_gold_source"]
                and r["keyword_coverage"] >= 0.5]
    cited_ok = [r for r in given if r["expected_behavior"] == "answer" and r["cited_gold_source"]]
    out = {
        "n_queries": len(rows),
        "n_by_category": {c: sum(r["category"] == c for r in rows)
                          for c in sorted({r["category"] for r in rows})},
        "grounded_accuracy": ratio(len(grounded), len(ans_exp)),
        "citation_support_rate": ratio(len(cited_ok), len(given)),
        "abstention_accuracy": ratio(sum(r["abstained"] for r in abs_exp), len(abs_exp)),
        "unsupported_claim_rate": ratio(sum(not r["supported"] for r in given), len(given)),
        "mean_latency_ms": round(sum(r["latency_ms"] for r in rows) / len(rows), 3) if rows else None,
    }
    out["grounded_accuracy_by_category"] = {
        c: ratio(sum(r in grounded for r in ans_exp if r["category"] == c),
                 sum(r["category"] == c for r in ans_exp))
        for c in sorted({r["category"] for r in ans_exp})}
    return out


# --------------------------------------------------------------- integrity
def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def sha256_dir(d: Path) -> str:
    h = hashlib.sha256()
    for p in sorted(x for x in d.glob("**/*") if x.is_file()):
        h.update(str(p.relative_to(d)).encode())
        h.update(p.read_bytes())
    return h.hexdigest()


def git_commit():
    try:
        return subprocess.check_output(["git", "rev-parse", "--short", "HEAD"],
                                       stderr=subprocess.DEVNULL, text=True).strip()
    except Exception:
        return None


def check_frozen(queries_path: Path):
    """evaluation/FROZEN_SHA256.txt holds the hash recorded when the set was frozen."""
    frozen = queries_path.parent / "FROZEN_SHA256.txt"
    if not frozen.exists():
        sys.exit(f"[frozen-check] {frozen} not found. Create it with: "
                 f"sha256sum {queries_path.name} > FROZEN_SHA256.txt")
    expected = frozen.read_text().split()[0]
    actual = sha256_file(queries_path)
    if expected != actual:
        sys.exit("[frozen-check] FAILED: queries file changed since freezing.\n"
                 f"  expected {expected}\n  actual   {actual}")
    print("[frozen-check] OK: query set matches frozen hash")


# ------------------------------------------------------------------ output
def write_failure_log(rows, path: Path, run_id: str):
    fails = [r for r in rows if not r["supported"]]
    lines = [f"# Baseline failure log ({run_id})", "",
             "Auto-generated candidates. Team must review each row before it goes in the report.", "",
             "| Case ID | Category | Expected | Observed (cited chunk -> answer) | Failure category | Likely cause |",
             "|---|---|---|---|---|---|"]
    for r in fails:
        exp = "Abstain: 'Not in notes'" if r["expected_behavior"] == "abstain" else "Grounded answer from gold section"
        obs = f"{r['cited_chunk']} ({r['cited_heading']}) -> {r['answer'][:140].replace('|', '/')}..."
        lines.append(f"| {r['id']} | {r['category']} | {exp} | {obs} | "
                     f"{r['failure_category']} | {r['likely_cause']} |")
    lines += ["", f"Total failures: {len(fails)} of {len(rows)} queries."]
    path.write_text("\n".join(lines), encoding="utf-8")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--notes", type=Path, default=Path("data/notes"))
    ap.add_argument("--queries", type=Path, default=Path("evaluation/queries.json"))
    ap.add_argument("--out", type=Path, default=Path("results"))
    ap.add_argument("--check-frozen", action="store_true")
    args = ap.parse_args()

    if args.check_frozen:
        check_frozen(args.queries)
    queries = [normalize_query(q) for q in json.loads(args.queries.read_text(encoding="utf-8"))]
    ids = [q["id"] for q in queries]
    assert len(ids) == len(set(ids)), "duplicate query IDs"

    chunks = load_chunks(args.notes)
    if not chunks:
        sys.exit(f"No notes loaded from {args.notes}")
    index = [set(terms(c["text"] + " " + c["heading"])) for c in chunks]

    rows = evaluate(queries, chunks, index)
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    record = {
        "run_id": run_id, "system": BASELINE_VERSION,
        "config": {"similarity_threshold": None, "abstention_gate": False,
                   "retrieval": "distinct-query-term overlap, no IDF", "top_k": 1},
        "environment": {"python": platform.python_version(), "platform": platform.platform(),
                        "git_commit": git_commit(), "command": " ".join(sys.argv)},
        "inputs": {"queries_file": str(args.queries), "queries_sha256": sha256_file(args.queries),
                   "notes_dir": str(args.notes), "notes_sha256": sha256_dir(args.notes),
                   "n_chunks": len(chunks)},
        "metrics": metrics(rows), "results": rows,
    }
    args.out.mkdir(parents=True, exist_ok=True)
    rec_path = args.out / f"baseline_run_{run_id}.json"
    rec_path.write_text(json.dumps(record, indent=2), encoding="utf-8")
    write_failure_log(rows, args.out / f"baseline_failures_{run_id}.md", run_id)

    print(json.dumps(record["metrics"], indent=2))
    print(f"\nrun record : {rec_path}\nfailure log: {args.out / f'baseline_failures_{run_id}.md'}")


if __name__ == "__main__":
    main()
