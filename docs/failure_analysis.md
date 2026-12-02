# Milestone 3 Baseline Failure Analysis

**Project:** EduMate AI – A Learning Assistant  
**Team:** DigiTech 5  
**Analysis owner:** Richard  
**Evaluation set:** 40-query frozen benchmark (`evaluation/queries.json`)  
**Official baseline result:** 32 passed, 8 failed (**80% pass rate**)  
**Evidence reviewed:** `results/baseline_results.json`, `evaluation/queries.json`, and the baseline run records in `results/`.

## 1. Summary

The official baseline summary records 8 failures out of 40 queries. All eight failures are out-of-scope questions (Q033–Q040). For each one, the expected behaviour was to abstain because the supplied Database Management notes do not contain the requested information. Instead, the keyword baseline returned content from **Topic 1: Database Normalization**.

The repeated failure is therefore an **unsupported answer to an out-of-scope query**. The baseline did not recognise that the query had no meaningful match in the notes and did not abstain.

## 2. Individual failure review

| Query ID | Query | Expected behaviour | Observed behaviour | Analysis |
|---|---|---|---|---|
| Q033 | How do you configure a Cisco router for VLAN trunking? | Abstain | Returned database-normalization content. | The notes contain no Cisco router or VLAN trunking instructions. The retriever still selected a chunk despite having no relevant match. |
| Q034 | How do I train a convolutional neural network in PyTorch? | Abstain | Returned database-normalization content. | The notes do not cover neural networks, PyTorch, or model training. The baseline had no effective out-of-scope rejection. |
| Q035 | What is the time complexity of merge sort? | Abstain | Returned database-normalization content. | The question concerns algorithm analysis, which is outside the supplied database notes. A zero-match result should have triggered abstention. |
| Q036 | How do you center a div using CSS Flexbox? | Abstain | Returned database-normalization content. | CSS and Flexbox are not discussed in the notes. The system returned the best available chunk even though it was unrelated. |
| Q037 | How do I deploy a Flask app to AWS? | Abstain | Returned database-normalization content. | The notes do not provide Flask deployment or AWS instructions. The baseline did not distinguish an irrelevant match from a valid retrieval. |
| Q038 | What is the capital of France? | Abstain | Returned database-normalization content. | This is a general-knowledge question with no supporting information in the database notes. The system should have declined to answer from the notes. |
| Q039 | Explain blockchain consensus algorithms. | Abstain | Returned database-normalization content. | Blockchain consensus is not covered by the supplied notes. The retrieval process nevertheless returned the normalization chunk. |
| Q040 | How do I write a recursive CTE in PostgreSQL? | Abstain | Returned database-normalization content. | The notes do not explain recursive CTEs or PostgreSQL syntax. The baseline should have abstained rather than presenting unrelated material. |

## 3. Common failure pattern and root cause

The eight failures share the same pattern:

1. **No relevant source content:** Each question asks about a subject not covered by the supplied Database Management notes.
2. **A chunk is always returned:** The baseline uses distinct-query-term overlap and selects the top chunk (`top_k = 1`). It has no similarity threshold and no abstention gate.
3. **Zero-score retrieval is not rejected:** The run record shows a retrieval score of `0.0` for these out-of-scope cases, but the system still returns the first available chunk.
4. **Unsupported answer:** The returned text discusses database normalization, not the subject in the question. The citation therefore does not support an answer to the user's request.

This is not primarily a synonym problem or a multi-part-question problem. The evidence points to a missing out-of-scope detection/abstention mechanism: the baseline treats the best available chunk as usable even when there is no meaningful overlap.

## 4. Recommended improvements

- Add a minimum retrieval-score or similarity threshold. If no chunk meets it, return an abstention such as **“Not in notes.”**
- Check for zero or negligible query-term overlap before constructing an answer.
- Ensure the abstention decision is evaluated against the frozen out-of-scope questions.
- In a later retrieval version, consider IDF-weighted scoring or another relevance method to reduce the influence of common words. This may improve retrieval quality, but it does not replace the need for an abstention gate.
- Re-run the same frozen 40-query set after changes and compare the results with this baseline.

## 5. Conclusion

The official M3 baseline passed **32 of 40 queries (80%)** and failed **8 of 40**. All eight recorded failures are out-of-scope questions Q033–Q040. The baseline answered each with an unrelated database-normalization passage because it always selected a top keyword-overlap chunk and had no similarity threshold or abstention gate.

The main improvement required is reliable abstention when the supplied notes do not contain evidence relevant to a query. This analysis documents the observed failures without treating the suggested improvements as features already implemented.
