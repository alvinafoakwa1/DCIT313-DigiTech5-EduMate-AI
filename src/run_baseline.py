import json
from pathlib import Path
from src.data_loader import load_and_chunk_notes


def baseline_answer(query: str, chunks: list[str]) -> str:
    """Simple keyword-overlap baseline without similarity thresholding or abstention."""
    query_words = {w.lower().strip("?.,!\"'") for w in query.split() if len(w) > 2}
    best_chunk = chunks[0] if chunks else ""
    best_score = -1

    for chunk in chunks:
        chunk_words = {w.lower().strip("?.,!\"'") for w in chunk.split()}
        score = len(query_words & chunk_words)
        if score > best_score:
            best_score = score
            best_chunk = chunk

    return f"[BASELINE ANSWER] Based on notes: {best_chunk}"


def main() -> None:
    repo_root = Path(__file__).resolve().parent.parent
    notes_path = repo_root / "data" / "sample_db_notes.txt"
    queries_path = repo_root / "evaluation" / "queries_draft.json"
    results_dir = repo_root / "results"
    results_dir.mkdir(parents=True, exist_ok=True)

    chunks = load_and_chunk_notes(notes_path)
    with open(queries_path, "r", encoding="utf-8") as f:
        queries = json.load(f)

    records = []
    failures = []

    for item in queries:
        qid = item.get("id", "UNKNOWN")
        expected = item.get("expected_behavior", "answer")
        query_text = item.get("query", "")
        response = baseline_answer(query_text, chunks)

        # Flag cases where the query expects abstention ("abstain") since the
        # keyword baseline always returns a chunk instead of refusing.
        is_failure = expected == "abstain"
        failure_reason = (
            "Answered out-of-scope query instead of abstaining" if is_failure else None
        )

        record = {
            "id": qid,
            "query": query_text,
            "expected_behavior": expected,
            "response": response,
            "passed": not is_failure,
            "failure_reason": failure_reason,
        }
        records.append(record)

        if is_failure:
            failures.append(record)

        print(f"{qid} ({expected}): {query_text}")
        print(f"  -> {response}" + (" [FAILURE LOGGED]" if is_failure else ""))
        print()

    output_payload = {
        "total_queries": len(records),
        "passed_count": len(records) - len(failures),
        "failure_count": len(failures),
        "failures": failures,
        "results": records,
    }

    output_file = results_dir / "baseline_results.json"
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(output_payload, f, indent=2)

    print(f"Saved baseline results to: {output_file}")
    print(f"Summary: {output_payload['passed_count']}/{output_payload['total_queries']} passed, {output_payload['failure_count']} failures.")


if __name__ == "__main__":
    main()