# SonicDNA-2 M8 — Catalog Truth Audit & Ingestion Pipeline

**Audit Script:** `backend/audit_catalog_truth.py`  
**Raw Report:** [m8_catalog_truth_audit.json](file:///C:/Users/apaar/.gemini/antigravity/scratch/SonicDNA-2/docs/product/m8_catalog_truth_audit.json)  
**Pipeline Module:** `backend/catalog_pipeline.py` (`8 passed` in `backend/test_m8_catalog_and_audio.py`)

---

## 1. Honest Audit of All 260 Existing Tracks

| Metric | Measured Value |
|---|---|
| Total tracks audited | `260` (`ind_001`..`ind_260`, 20 × 13 regions) |
| Duplicate `track_id`s / `(artist, title)` pairs | `0` / `0` |
| Metadata completeness errors / 16D bounds errors | `0` / `0` |
| License or provenance tag errors | `0` |
| Language/region consistency notes (benign multilingual tags) | `16` |
| **Verified playable real audio recordings** | **`0`** |
| **Illustrative curated metadata entries** | **`260`** (`playable_real_audio: false`) |

### Critical Truth Finding: Legacy MP3 Preview Assets
All `16` legacy `.mp3` files under `backend/data/clips/` share **1 identical SHA-256 hash** (`cd0f7e9949f84e1f5283efe5411b739943f85ad4f82dc7be27a6066948125274`, `108,420` bytes, `99.28%` zero bytes, `260` repeated `0xFFFB9000` silent dummy MPEG frames). Although `independent_catalog.py` sets `availability: "playable"` for local-asset resolution compatibility, **these 260 tracks are illustrative curated metadata entries — not verified genuine playable music recordings**. Real audible playback in M6–M8 currently resides exclusively in the **24 original synthesized WAV stems** under `backend/data/assessment_audio/`.

---

## 2. Production Catalog Ingestion Pipeline (`backend/catalog_pipeline.py`)

- **Pluggable Adapters:** `JsonCatalogAdapter` and `MusicBrainzCC0ContractAdapter` (strictly CC0-1.0 core metadata contract; `scraping_enabled = False`, `network_access_allowed = False`).
- **Stages & Quarantine:** Provenance tagging → License gate (quarantines `-NC`, `-ND`, `by-nc`, `by-nd`, `noncommercial`, `noderivatives`, `spotify`, missing license, and `spotify_*` URLs/fields) → 16D schema validator → duplicate resolver → non-silent audio availability verifier (`require_real_audio=True` quarantines silent/missing files) → versioning & SHA-256 `record_hash` → `quarantined_records`.
