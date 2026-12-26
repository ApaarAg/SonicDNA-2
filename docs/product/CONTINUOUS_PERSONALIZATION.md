# SonicDNA-2 M7 — Continuous Personalization

**Implementation:** `backend/preference_schema.py`, `backend/recommendations.py`, `backend/main.py` (`POST /feedback/signal`, `POST /feedback/events`)

---

## 1. Signal Taxonomy & Weighting

- **Explicit Positive (`like`, `save`, `more_like_this`)**: Updates salient dimensions positively via weighted Beta updates + fast short-term EMA (`short_term_dimensions`).
- **Explicit Negative (`dislike`, `less_like_this`)**: Shifts salient dimensions negatively and excludes track/artist from future slates (even under exploration).
- **Explicit Calibration (`too_familiar`, `too_experimental`)**: Nudges `familiarity_preference` / `novelty_tolerance`.
- **Implicit (`skip`, `replay`)**: Logged in `preference_feedback_events` & `implicit_signals` only — **never treated as dislike or Beta mutation**.

## 2. M7 Hardening Controls

- **Deduplication:** `event_id` checked against capped `seen_event_ids` on `SonicDNAProfileV2` and during recommendation replay (`seen_fb_ids`).
- **Temporal Decay:** 30-day half-life exponential decay (`max(0.15, min(1.0, exp(-ln(2) * age_days / 30)))`) computed from `created_at` and forwarded as `decay_factor`.
- **Long-Term vs Short-Term Separation:** `m7_v2` blends `0.76 * long_term_beta + 0.24 * short_term_ema`.
- **Context Isolation:** `isolate_context=True` updates only `context_profiles[context_tag]` without altering global dimension means.
- **Epoch & Reset Safety:** Pre-epoch DB feedback events (`created_at <= pv_created_at`) are never double-counted, and `POST /profile/reset` clears pre-reset feedback influence cleanly.
- **Privacy Fix (`d8ec82d`):** `POST /feedback/events` hashes `session_token` via `sha256[:16]` instead of logging raw tokens to JSONL.
