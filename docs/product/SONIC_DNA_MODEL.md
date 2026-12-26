# SonicDNA-2 M6 — Sonic DNA Profile Model (`v2.0`)

**Implementation:** `backend/preference_schema.py`, `backend/app_database.py` (`ProfileVersion`, `AssessmentSession`, `AssessmentEvent`, `PreferenceFeedbackEvent`)

---

## 1. Multidimensional Identity Output (`SonicDNAProfileV2`)

Generated deterministically by `build_assessment_profile(state)` / `build_profile_v2(...)` — never by LLM scoring or Spotify listening data:

- `schema_version`: `"2.0"`
- `dimensions`: 16 `DimensionEstimate` objects (`value`, `confidence`, `uncertainty`, `evidence_count`, `alpha`, `beta`, `last_updated`)
- `dominant_characteristics` / `secondary_preferences`
- `emotional_tendencies`, `instrumentation_preferences`, `rhythmic_preferences`
- `genre_affinities`: derived deterministically from the 16D vector
- `novelty_tolerance` & `discovery_boundaries`
- `contradictions`: list of `ContradictionRecord` (`dimension`, `stated_preference`, `observed_preference`, `severity`, `hypothesis`, `description`, `resolved`, `resolution_question_id`)
- `context_profiles`: map of `ContextPreferenceProfile` (`focus_study`, `exercise_high_energy`, `late_night_unwind`, `commute_social`) separating situation-specific preferences instead of blindly averaging conflicts
- `archetype_blend`: softmax probability distribution (`temperature=3.5`) summing to `1.0` over all 7 canonical archetypes (`ARCHETYPES`/`CLUSTER_CENTROIDS` in `backend/engine.py`)
- `primary_archetype` & `secondary_archetype`
- `explanations`: grounded per-dimension explanation strings citing confidence and observed signals
- `implicit_signals`: isolated counters for `skip` and `replay` (never altering preference weights)

---

## 2. Profile Versioning, Correction & Reset

Stored immutably in `profile_versions` (`ProfileVersion` ORM table):
- `GET /profile/versions`: returns version history ordered by `version_number` plus active `profile_v2`
- `POST /profile/correct`: applies user override (`corrected_value` `[0.0, 1.0]`) creating a new `ProfileVersion(source="user_correction")`
- `POST /profile/reset`: resets to a clean baseline `ProfileVersion(source="reset")` while preserving selected `region`; recommendation loader skips pre-reset DB feedback events (`created_at <= pv_created_at`)
- Session merges (`attach_email_to_session_user`) re-index `version_number` monotonically and maintain a single `is_active` row.

---

## 3. Continuous Personalization (`POST /feedback/signal`)

| Signal Kind | Class | Posterior Effect |
|---|---|---|
| `like`, `save`, `more_like_this` | Explicit Positive | Updates Beta posteriors on salient track dimensions & persists new `ProfileVersion(source="feedback_update")` |
| `dislike`, `less_like_this` | Explicit Negative | Updates Beta posteriors away from salient traits, excludes track from recs, persists new `ProfileVersion` |
| `too_familiar`, `too_experimental` | Explicit Calibration | Nudges `familiarity_preference` / `novelty_tolerance` cleanly |
| `skip`, `replay` | Implicit | Logged in `preference_feedback_events` & `implicit_signals` ONLY — **never treated as dislike or Beta mutation** |

Feedback epoch isolation ensures DB `PreferenceFeedbackEvent` rows created at or before `pv_row.created_at` are never double-counted onto `profile_v2`.
