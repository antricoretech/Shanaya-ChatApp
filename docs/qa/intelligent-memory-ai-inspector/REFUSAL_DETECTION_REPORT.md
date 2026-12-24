# Automatic Refusal & Response Issue Detection Report

## 1. Deterministic Fixture Evaluation (Part 7)
Evaluated 14 labeled fixture responses in `apps/api/tests/unit/test_qa_detector_export_security_perf.py`:
- **Confusion Matrix Results:** `TP=8`, `TN=6`, `FP=0`, `FN=0`
- **Precision:** `1.000` (`8 / 8`)
- **Recall:** `1.000` (`8 / 8`)
- **Invariants Verified:**
  - Zero automatic modifications to user-visible replies by the detector.
  - Zero automatic bypasses of provider safeguards.
  - Legitimate refusals of unsupported/disallowed requests are distinguished from unexpected refusals.
  - Detection runs asynchronously outside the critical streaming path (`record_response_issues_async`).

## 2. Issue Lifecycle & Deduplication Defect (Part 8)
- **Observed Defect (`BUG-004`, Low):** In `apps/api/src/shanaya_api/ai_inspector/detector.py`, `_make_signature` hashes `category|mode|snippet` without `owner_id`. Consequently, identical refusal/fallback snippets from two different users merge into a single `ResponseIssue` record (`occurrence_count` increments across users) rather than scoping incidents per user or preserving user isolation.
