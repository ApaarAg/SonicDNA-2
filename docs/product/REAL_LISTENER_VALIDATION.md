# SonicDNA-2 M8 — Real Listener Validation System

**Implementation:** `backend/listener_validation.py` (mounted live at `/validation/...` in `backend/main.py`)  
**Verification:** `backend/test_m8_listener_validation.py` (`6 passed`)

---

## 1. Current Real-Participant Status

Live endpoint check (`GET http://127.0.0.1:8000/validation/summary`):
- **`status`:** `"awaiting_real_participants"`
- **`participant_count`:** `0`
- **`rating_count`:** `0`
- **No synthetic or fabricated participant records are stored in `backend/data/listener_validation.jsonl`.**

---

## 2. Privacy-Safe Experiment Design

- **Explicit Consent:** `POST /validation/enroll` requires `consent_given: true` (rejects `false` with HTTP `400`). `POST /validation/rate-slate` rejects unenrolled participants with HTTP `400`.
- **Anonymization & PII Stripping:** Computes `participant_id = sha256(salt + participant_seed)[:16]`. Recursively strips `email`, `name`, `phone`, `ip`, and related variants before writing atomically via `tempfile.mkstemp` + `fsync` + `os.replace`.
- **Blinded Strategy Comparison:** Server-side counterbalanced assignment maps `baseline_popularity -> "A"`, `m6_v1 -> "B"`, `m7_v2 -> "C"`. Raw algorithm names are never returned or persisted in JSONL records.
- **Two-Phase Paired Protocol:**
  1. Round 1 initial preference survey + blinded slate ratings (`satisfaction`, `track_relevance`, `discovery_satisfaction`, `familiarity_rating`, `novelty_rating`, `context_fit`, optional `assessment_feedback`).
  2. Profile update -> Round 2 post-update slate ratings -> `GET /validation/summary` computes paired Round 1 -> Round 2 deltas and tie-safe blinded strategy win counts once real opt-in listeners enroll.
