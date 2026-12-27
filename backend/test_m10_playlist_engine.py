"""
test_m10_playlist_engine.py — Comprehensive tests for M10 Playlist Intelligence Engine
and Ownership-Safe Persistent Playlist CRUD Layer.
"""

from __future__ import annotations

import json
import sqlite3
import tempfile
import uuid
from pathlib import Path

import pytest
from sqlalchemy import create_engine, inspect

import app_database
from app_database import (
    GeneratedPlaylist,
    add_track_to_playlist,
    delete_generated_playlist,
    duplicate_generated_playlist,
    get_or_create_user,
    get_playlist_for_owner,
    get_user_playlist_by_id,
    get_user_playlists,
    migrate_database,
    remove_track_from_playlist,
    rename_or_update_playlist,
    reorder_playlist_tracks,
    sanitize_playlist_for_persistence,
    save_generated_playlist,
)
from playlist_generator import PlaylistGenerator
from real_catalog import load_real_catalog


def _make_real_track(
    track_id: str,
    *,
    name: str,
    artist: str,
    genre: str = "ambient",
    subgenre: str = "ambient",
    language: str = "Instrumental",
    energy: float = 0.5,
    valence: float = 0.5,
    tempo_bpm: float = 110.0,
    duration_sec: float = 15.0,
    novelty_score: float = 0.5,
    popularity: int = 50,
    availability_state: str = "verified_playable",
    playback_url: str | None = None,
    is_preview: bool = True,
    full_duration_sec: float | None = None,
    mood_tags: list[str] | None = None,
    atmospheric: float = 0.5,
    acoustic_vs_electronic: float = 0.5,
    vocal_vs_instrumental: float = 0.2,
) -> dict:
    url = playback_url if playback_url is not None else f"/real-audio/{track_id}.wav"
    rec = {
        "track_id": track_id,
        "track_name": name,
        "artist_name": artist,
        "album": "M10 Test Album",
        "genre": genre,
        "subgenre": subgenre,
        "language": language,
        "mood_tags": mood_tags or [genre],
        "duration_sec": duration_sec,
        "tempo_bpm": tempo_bpm,
        "playback_url": url,
        "availability_state": availability_state,
        "asset_class": "verified_real_recording" if availability_state in {"verified_playable", "verified_preview_only"} else "illustrative_metadata",
        "license_id": "CC-BY-4.0",
        "license_url": "https://creativecommons.org/licenses/by/4.0/",
        "attribution": f"{name} by {artist} (CC-BY-4.0)",
        "source_id": "internet_archive",
        "source_url": f"https://archive.org/details/{track_id}",
        "is_preview": is_preview,
        "novelty_score": novelty_score,
        "popularity": popularity,
        "dimensions": {
            "energy": energy,
            "emotional_valence": valence,
            "acoustic_vs_electronic": acoustic_vs_electronic,
            "vocal_vs_instrumental": vocal_vs_instrumental,
            "rhythmic_complexity": energy,
            "melodic_complexity": 0.6,
            "instrumentation": 0.5,
            "timbre": 0.45,
            "production_density": energy,
            "tempo_preference": max(0.0, min(1.0, (tempo_bpm - 60.0) / 110.0)),
            "lyrical_importance": 0.1 if language == "Instrumental" else 0.7,
            "familiarity_preference": 1.0 - novelty_score,
            "cultural_openness": 0.5,
            "language_preference": 0.5,
            "novelty_tolerance": novelty_score,
            "atmospheric_preference": atmospheric,
        },
        "feature_confidence": {
            "energy": 0.9,
            "emotional_valence": 0.6,
            "acoustic_vs_electronic": 0.85,
            "vocal_vs_instrumental": 0.8,
            "rhythmic_complexity": 0.85,
            "melodic_complexity": 0.75,
            "instrumentation": 0.7,
            "timbre": 0.85,
            "production_density": 0.8,
            "tempo_preference": 0.85,
            "lyrical_importance": 0.0,
            "familiarity_preference": 0.0,
            "cultural_openness": 0.0,
            "language_preference": 0.0,
            "novelty_tolerance": 0.4,
            "atmospheric_preference": 0.85,
        },
        "dsp_metrics": {
            "spectral_centroid_hz": 900.0 + energy * 1800.0,
            "is_silent": False,
        },
    }
    if full_duration_sec is not None:
        rec["full_duration_sec"] = full_duration_sec
    return rec


def test_sqlite_schema_migration_and_sanitizer_preserves_real_catalog_fields():
    # 1. Verify sanitizer preserves all verified M10 real-catalog fields and strips secrets/transient fields
    raw_track = _make_real_track("real_san_1", name="Verified Piece", artist="Real Artist")
    raw_track["reason"] = "Matches calm mood"
    raw_track["position"] = 1
    raw_track["bpm"] = 110
    raw_track["duration_ms"] = 15000
    # Inject transient + sensitive fields that MUST be stripped
    raw_track["recommendation_trace"] = {"score": 0.99}
    raw_track["graph_flow_bonus"] = 0.08
    raw_track["raw_embedding"] = [0.1, 0.2, 0.3]
    raw_track["access_token"] = "spotify-secret-access-token"
    raw_track["refresh_token"] = "spotify-secret-refresh-token"
    raw_track["password_hash"] = "$2b$12$secret"
    raw_track["session_token"] = "user-session-secret"

    sanitized = sanitize_playlist_for_persistence([raw_track])
    assert len(sanitized) == 1
    t = sanitized[0]

    for key in (
        "track_id",
        "track_name",
        "artist_name",
        "album",
        "genre",
        "subgenre",
        "bpm",
        "duration_sec",
        "duration_ms",
        "playback_url",
        "availability_state",
        "asset_class",
        "license_id",
        "license_url",
        "attribution",
        "source_id",
        "source_url",
        "is_preview",
        "reason",
        "position",
        "dimensions",
    ):
        assert key in t and t[key] is not None, f"Expected M10 field {key} to survive sanitization"

    for secret_key in (
        "recommendation_trace",
        "graph_flow_bonus",
        "raw_embedding",
        "access_token",
        "refresh_token",
        "password_hash",
        "session_token",
    ):
        assert secret_key not in t, f"Sensitive/transient key {secret_key} leaked into persisted track"

    # 1b. URL value & query-token sanitization + SQL identifier hardening
    unsafe_url_track = _make_real_track("real_san_urls", name="URL Test", artist="URL Artist")
    unsafe_url_track.update({
        "playback_url": "/real-audio/real_cat_01.wav?access_token=abc&refresh_token=xyz",
        "preview_url": "/audio/clip.mp3?token=1",
        "audio_url": "javascript:alert(1)",
        "local_audio_url": "/real-audio/../secret.wav",
        "source_audio_url": "file:///etc/passwd",
        "external_url": "http://127.0.0.1/x.mp3",
        "image_url": "http://169.254.169.254/latest/meta-data/",
        "source_url": "https://archive.org/details/item1?client_secret=sec&view=1",
        "license_url": "data:text/html,<script>alert(1)</script>",
    })
    san_urls = sanitize_playlist_for_persistence([unsafe_url_track])[0]
    assert san_urls["playback_url"] == "/real-audio/real_cat_01.wav"
    assert san_urls["preview_url"] is None
    assert san_urls["audio_url"] is None
    assert san_urls["local_audio_url"] is None
    assert san_urls["source_audio_url"] is None
    assert san_urls["external_url"] is None
    assert san_urls["image_url"] is None
    assert san_urls["source_url"] == "https://archive.org/details/item1?view=1"
    assert san_urls["license_url"] is None

    with pytest.raises(ValueError, match="Invalid SQL identifier"):
        app_database._ensure_column(None, "generated_playlists; DROP TABLE users", "bad_col", "TEXT")
    with pytest.raises(ValueError, match="Invalid SQL identifier"):
        app_database._ensure_column(None, "generated_playlists", "bad col", "TEXT")

    # 2. Verify idempotent ALTER TABLE migration on a legacy pre-M10 generated_playlists table
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "legacy_m9.db"
        conn = sqlite3.connect(str(db_path))
        conn.execute(
            """
            CREATE TABLE generated_playlists (
                id VARCHAR(36) PRIMARY KEY,
                user_id VARCHAR(36) NOT NULL,
                playlist_name VARCHAR(255) NOT NULL,
                playlist_type VARCHAR(100),
                description TEXT,
                tracks TEXT,
                genome_snapshot_id VARCHAR(36),
                spotify_playlist_id VARCHAR(255),
                created_at TIMESTAMP
            )
            """
        )
        conn.commit()
        conn.close()

        tmp_engine = create_engine(f"sqlite:///{db_path.as_posix()}")
        inspector = inspect(tmp_engine)
        orig_engine = app_database.engine
        try:
            app_database.engine = tmp_engine
            # Run twice to confirm idempotency
            migrate_database()
            migrate_database()
            cols = {c["name"] for c in inspect(tmp_engine).get_columns("generated_playlists")}
            for expected_col in (
                "updated_at",
                "source_type",
                "energy_curve",
                "mood",
                "activity",
                "duration_minutes",
                "is_custom_edited",
                "prompt_summary",
            ):
                assert expected_col in cols, f"Expected migrated column {expected_col}"
        finally:
            app_database.engine = orig_engine
            tmp_engine.dispose()


def test_playlist_crud_and_ownership_isolation_in_sqlite():
    owner = get_or_create_user(f"m10_owner_{uuid.uuid4().hex[:8]}@example.com", "M10 Owner")
    other = get_or_create_user(f"m10_other_{uuid.uuid4().hex[:8]}@example.com", "M10 Intruder")
    owner_id = owner["id"]
    other_id = other["id"]

    t1 = _make_real_track("crud_t1", name="Dawn Prelude", artist="Artist A", energy=0.25)
    t1.update({"bpm": 88, "duration_ms": 15000, "reason": "Opening calm track"})
    t2 = _make_real_track("crud_t2", name="Midday Pulse", artist="Artist B", energy=0.55)
    t2.update({"bpm": 112, "duration_ms": 15000, "reason": "Steady transition"})
    t3 = _make_real_track("crud_t3", name="Night Peak", artist="Artist C", energy=0.82)
    t3.update({"bpm": 128, "duration_ms": 15000, "reason": "Peak lift"})

    # Save with M10 metadata
    pl_id = save_generated_playlist(
        user_id=owner_id,
        playlist_name="Late Night Build",
        tracks=[t1, t2],
        playlist_type="intelligent",
        description="Gradual build playlist",
        source_type="natural_language",
        energy_curve="gradual_build",
        mood="dark",
        activity="relaxation",
        duration_minutes=0.5,
        prompt_summary="late night atmospheric build",
    )
    assert pl_id

    # Owner load checks
    loaded = get_user_playlist_by_id(pl_id, owner_id)
    assert loaded is not None
    assert loaded["name"] == "Late Night Build"
    assert loaded["source_type"] == "natural_language"
    assert loaded["energy_curve"] == "gradual_build"
    assert loaded["mood"] == "dark"
    assert loaded["activity"] == "relaxation"
    assert loaded["duration_minutes"] == 0.5
    assert loaded["is_custom_edited"] is False
    assert [tr["position"] for tr in loaded["tracks"]] == [1, 2]
    assert loaded["tracks"][0]["license_id"] == "CC-BY-4.0"

    # Non-owner gets None on get_user_playlist_by_id and PermissionError on strict operations
    assert get_user_playlist_by_id(pl_id, other_id) is None
    with pytest.raises(PermissionError):
        get_playlist_for_owner(pl_id, other_id)
    with pytest.raises(PermissionError):
        rename_or_update_playlist(pl_id, other_id, playlist_name="Hijacked")
    with pytest.raises(PermissionError):
        add_track_to_playlist(pl_id, other_id, t3)
    with pytest.raises(PermissionError):
        remove_track_from_playlist(pl_id, other_id, track_id="crud_t1")
    with pytest.raises(PermissionError):
        reorder_playlist_tracks(pl_id, other_id, ["crud_t2", "crud_t1"])
    with pytest.raises(PermissionError):
        duplicate_generated_playlist(pl_id, other_id)
    with pytest.raises(PermissionError):
        delete_generated_playlist(pl_id, other_id)

    # Missing ID raises LookupError
    missing_id = str(uuid.uuid4())
    with pytest.raises(LookupError):
        get_playlist_for_owner(missing_id, owner_id)

    # Rename & update metadata
    renamed = rename_or_update_playlist(
        pl_id,
        owner_id,
        playlist_name="Nocturnal Journey",
        description="Updated description",
        energy_curve="peak_wave",
    )
    assert renamed["name"] == "Nocturnal Journey"
    assert renamed["energy_curve"] == "peak_wave"
    assert renamed["is_custom_edited"] is True

    with pytest.raises(ValueError):
        rename_or_update_playlist(pl_id, owner_id, playlist_name="   ")

    # Add track & duplicate prevention
    with pytest.raises(ValueError, match="Duplicate"):
        add_track_to_playlist(pl_id, owner_id, t1)

    added = add_track_to_playlist(pl_id, owner_id, t3)
    assert added["track_count"] == 3
    assert [tr["track_id"] for tr in added["tracks"]] == ["crud_t1", "crud_t2", "crud_t3"]
    assert [tr["position"] for tr in added["tracks"]] == [1, 2, 3]

    # Reorder validation (rejects missing/duplicate IDs without mutating playlist)
    with pytest.raises(ValueError):
        reorder_playlist_tracks(pl_id, owner_id, ["crud_t1", "crud_t2"])
    with pytest.raises(ValueError):
        reorder_playlist_tracks(pl_id, owner_id, ["crud_t1", "crud_t1", "crud_t3"])

    reordered = reorder_playlist_tracks(pl_id, owner_id, ["crud_t3", "crud_t1", "crud_t2"])
    assert [tr["track_id"] for tr in reordered["tracks"]] == ["crud_t3", "crud_t1", "crud_t2"]
    assert [tr["position"] for tr in reordered["tracks"]] == [1, 2, 3]

    # Remove by position then by track_id
    after_pos_remove = remove_track_from_playlist(pl_id, owner_id, position=2)
    assert [tr["track_id"] for tr in after_pos_remove["tracks"]] == ["crud_t3", "crud_t2"]
    assert [tr["position"] for tr in after_pos_remove["tracks"]] == [1, 2]

    after_id_remove = remove_track_from_playlist(pl_id, owner_id, track_id="crud_t3")
    assert [tr["track_id"] for tr in after_id_remove["tracks"]] == ["crud_t2"]
    assert [tr["position"] for tr in after_id_remove["tracks"]] == [1]

    # Duplicate playlist
    cloned = duplicate_generated_playlist(pl_id, owner_id, new_name="Nocturnal Journey v2")
    assert cloned["id"] != pl_id
    assert cloned["name"] == "Nocturnal Journey v2"
    assert [tr["track_id"] for tr in cloned["tracks"]] == ["crud_t2"]

    all_owner_playlists = get_user_playlists(owner_id)
    owner_pl_ids = {p["id"] for p in all_owner_playlists}
    assert pl_id in owner_pl_ids and cloned["id"] in owner_pl_ids

    # Delete
    assert delete_generated_playlist(pl_id, owner_id) is True
    assert get_user_playlist_by_id(pl_id, owner_id) is None
    assert delete_generated_playlist(pl_id, owner_id) is False
    assert delete_generated_playlist(cloned["id"], owner_id) is True


def test_intelligent_playlist_scenarios_on_real_catalog():
    pg = PlaylistGenerator()
    catalog_tracks = load_real_catalog(include_invalid=False)["tracks"]
    assert len(catalog_tracks) >= 20

    # 1. Late-night atmospheric gradual build
    late_night = pg.generate_intelligent_playlist(
        candidate_tracks=catalog_tracks,
        mood="dark",
        context_tag="late_night_unwind",
        energy_progression="gradual_build",
        max_tracks=8,
    )
    assert late_night["size"] == 8
    ln_energies = late_night["flow_summary"]["energies"]
    assert ln_energies == sorted(ln_energies), f"Expected monotonic gradual_build energies, got {ln_energies}"
    assert ln_energies[-1] > ln_energies[0]
    assert len(late_night["transition_scores"]) == 7
    assert late_night["flow_summary"]["avg_transition_smoothness"] > 0.5

    # 2. High-energy workout vs 3. Relaxing instrumental
    workout = pg.generate_intelligent_playlist(
        candidate_tracks=catalog_tracks,
        activity="workout",
        mood="energetic",
        energy_target=0.85,
        max_tracks=8,
    )
    relaxing = pg.generate_intelligent_playlist(
        candidate_tracks=catalog_tracks,
        mood="calm",
        activity="relaxation",
        language="Instrumental",
        energy_progression="cooldown",
        max_tracks=8,
    )
    assert workout["size"] == 8
    assert relaxing["size"] == 8
    avg_workout_e = sum(workout["flow_summary"]["energies"]) / workout["size"]
    avg_relax_e = sum(relaxing["flow_summary"]["energies"]) / relaxing["size"]
    assert avg_workout_e > avg_relax_e + 0.12, (
        f"Expected workout avg energy ({avg_workout_e:.3f}) > relaxing ({avg_relax_e:.3f})"
    )
    # Language filter honored strictly: zero English vocal tracks in relaxing instrumental
    for tr in relaxing["tracks"]:
        assert str(tr.get("language") or "").lower() == "instrumental"

    # Cooldown energy arc descends monotonically
    rel_energies = relaxing["flow_summary"]["energies"]
    assert rel_energies == sorted(rel_energies, reverse=True), f"Expected cooldown descending, got {rel_energies}"

    # 4. Peak-wave energy arc
    peak_wave = pg.generate_intelligent_playlist(
        candidate_tracks=catalog_tracks,
        energy_progression="peak_wave",
        max_tracks=9,
    )
    pw_energies = peak_wave["flow_summary"]["energies"]
    peak_idx = pw_energies.index(max(pw_energies))
    assert 3 <= peak_idx <= 7, f"Expected peak around 60-70% of 9 tracks, got idx={peak_idx} ({pw_energies})"
    assert pw_energies[0] < pw_energies[peak_idx] and pw_energies[-1] < pw_energies[peak_idx]

    # 5. Unfamiliar discovery vs familiar comfort
    uncertain_profile = {
        "dimensions": {d: 0.5 for d in pg._M10_DIMENSIONS},
        "dim_uncertainty": {d: 0.45 for d in pg._M10_DIMENSIONS},
    }
    unfamiliar = pg.generate_intelligent_playlist(
        candidate_tracks=catalog_tracks,
        profile_16d=uncertain_profile,
        familiarity_mode="unfamiliar",
        novelty_target=0.88,
        max_tracks=8,
    )
    familiar = pg.generate_intelligent_playlist(
        candidate_tracks=catalog_tracks,
        profile_16d=uncertain_profile,
        familiarity_mode="familiar",
        novelty_target=0.15,
        max_tracks=8,
    )
    avg_nov_unfam = sum(t.get("novelty_score", 0.5) for t in unfamiliar["tracks"]) / unfamiliar["size"]
    avg_nov_fam = sum(t.get("novelty_score", 0.5) for t in familiar["tracks"]) / familiar["size"]
    assert avg_nov_unfam >= avg_nov_fam, (
        f"Expected unfamiliar novelty ({avg_nov_unfam:.3f}) >= familiar ({avg_nov_fam:.3f})"
    )

    # 6. Artist diversity cap (Kevin MacLeod has 9 tracks in real catalog, must cap <= 2)
    artist_counts: dict[str, int] = {}
    for tr in peak_wave["tracks"]:
        a = tr["artist_name"].split(",")[0].strip().lower()
        artist_counts[a] = artist_counts.get(a, 0) + 1
    assert max(artist_counts.values()) <= 2, f"Artist diversity cap violated: {artist_counts}"

    # Zero duplicate track IDs
    ids = [t["track_id"] for t in peak_wave["tracks"]]
    assert len(ids) == len(set(ids))


def test_similarity_duration_shortfall_and_eligibility_guards():
    pg = PlaylistGenerator()
    catalog_tracks = load_real_catalog(include_invalid=False)["tracks"]

    # 1. Saved-tracks similarity excludes seeds and prefers same sonic neighborhood
    seed = [t for t in catalog_tracks if t["track_id"] == "real_cat_01"][0]
    sim_list = pg.find_similar_tracks(seed, catalog_tracks, limit=5)
    assert len(sim_list) == 5
    assert all(t["track_id"] != "real_cat_01" for t in sim_list)
    assert all(0.0 <= t["similarity_score"] <= 1.0 for t in sim_list)

    sim_playlist = pg.generate_intelligent_playlist(
        candidate_tracks=catalog_tracks,
        seed_tracks=[seed],
        max_tracks=6,
    )
    assert sim_playlist["size"] == 6
    assert all(t["track_id"] != "real_cat_01" for t in sim_playlist["tracks"])

    # 2. Honest duration budgeting using real 15s preview clips (target_minutes=2 -> 120s -> 8 tracks)
    core_preview_tracks = load_real_catalog(include_invalid=False, include_extended=False)["tracks"]
    two_min = pg.generate_intelligent_playlist(
        candidate_tracks=core_preview_tracks,
        target_minutes=2,
        max_tracks=12,
    )
    assert two_min["size"] == 8
    assert two_min["estimated_total_seconds"] == pytest.approx(120.0)
    assert two_min["preview_total_seconds"] == pytest.approx(120.0)
    assert two_min["duration_target_met"] is True
    assert two_min["duration_basis"] == "preview_clip_durations"

    # Full-duration tracks honor target_minutes without inventing 3:30
    full_tracks = [
        _make_real_track(f"full_{i}", name=f"Track {i}", artist=f"Artist {i}", duration_sec=240.0, is_preview=False)
        for i in range(1, 8)
    ]
    ten_min = pg.generate_intelligent_playlist(
        candidate_tracks=full_tracks,
        target_minutes=12,
        max_tracks=10,
    )
    assert ten_min["size"] == 3
    assert ten_min["estimated_total_seconds"] == pytest.approx(720.0)
    assert ten_min["preview_total_seconds"] == pytest.approx(0.0)
    assert ten_min["duration_basis"] == "full_track_durations"

    # 3. Honest shortfall when strict genre filter matches fewer than max_tracks
    classical_only = pg.generate_intelligent_playlist(
        candidate_tracks=catalog_tracks,
        genres=["classical"],
        max_tracks=12,
    )
    assert 0 < classical_only["size"] < 12
    assert classical_only["shortfall"] is True
    assert all("classical" in (t["genre"] + " " + t["subgenre"]).lower() for t in classical_only["tracks"])

    # Zero matching tracks returns empty playlist cleanly (never pads with fake tracks)
    empty_res = pg.generate_intelligent_playlist(
        candidate_tracks=catalog_tracks,
        genres=["nonexistent_cyber_polka"],
        max_tracks=10,
    )
    assert empty_res["size"] == 0
    assert empty_res["tracks"] == []
    assert empty_res["shortfall"] is True

    # 3b. Duration-only shortfall: 15s clips cannot fill target_minutes=20 even when max_tracks=12
    twenty_min_attempt = pg.generate_intelligent_playlist(
        candidate_tracks=core_preview_tracks,
        target_minutes=20,
        max_tracks=12,
    )
    assert twenty_min_attempt["size"] == 12
    assert twenty_min_attempt["estimated_total_seconds"] == pytest.approx(180.0)
    assert twenty_min_attempt["duration_target_met"] is False
    assert twenty_min_attempt["shortfall"] is True

    # 4. Eligibility filter: excludes quarantined, rights_unverified, silent /audio/*.mp3,
    #    blocked spaced/hyphenated licenses, spotify provenance/URIs, SSRF/dangerous URLs, and dislikes
    dirty_pool = [
        _make_real_track("bad_quar", name="Bad Quarantined", artist="Bad 1", availability_state="quarantined"),
        _make_real_track("bad_unver", name="Bad Unverified", artist="Bad 2", availability_state="rights_unverified"),
        _make_real_track("bad_mp3", name="Silent Placeholder", artist="Bad 3", playback_url="/audio/fake_clip.mp3"),
        _make_real_track("bad_mp3_qs", name="Silent Query", artist="Bad 3b", playback_url="/audio/clip.mp3?token=1"),
        _make_real_track("bad_js", name="JS URI", artist="Bad 4a", playback_url="javascript:alert(1)"),
        _make_real_track("bad_loop", name="Loopback URL", artist="Bad 4b", playback_url="http://127.0.0.1/x.mp3"),
        _make_real_track("bad_meta", name="Metadata URL", artist="Bad 4c", playback_url="http://169.254.169.254/latest"),
        {**_make_real_track("bad_nc_space", name="NC Spaced", artist="Bad 5a"), "license_id": "CC BY NC 4.0", "license": "CC BY NC 4.0"},
        {**_make_real_track("bad_noncomm", name="NonComm", artist="Bad 5b"), "license_id": "NON-COMMERCIAL", "license": "NON-COMMERCIAL"},
        {**_make_real_track("bad_noderiv", name="NoDeriv", artist="Bad 5c"), "license_id": "NO DERIVATIVES", "license": "NO DERIVATIVES"},
        {**_make_real_track("bad_spot_src", name="SpotSrc", artist="Bad 6a"), "source_id": "spotify"},
        {**_make_real_track("bad_spot_uri", name="SpotUri", artist="Bad 6b"), "uri": "spotify:track:1"},
        _make_real_track("bad_disliked_t", name="Disliked Song", artist="Good Artist"),
        _make_real_track("bad_disliked_a", name="Good Song", artist="Banned Artist"),
        _make_real_track("good_real", name="Clean Real Song", artist="Clean Artist"),
    ]
    filtered = pg.generate_intelligent_playlist(
        candidate_tracks=dirty_pool,
        disliked_tracks=["bad_disliked_t"],
        disliked_artists=["Banned Artist"],
        max_tracks=10,
    )
    assert [t["track_id"] for t in filtered["tracks"]] == ["good_real"]
