"""
test_m11_2_api_integration.py — M11.2 Workstream B API, Playback & Recommendation Integration Tests.

All provider tests use a mocked/stubbed `music_providers` registry so offline CI
never depends on live YouTube or external network calls.
"""

from __future__ import annotations

import types
from fastapi.testclient import TestClient

import main
import nl_discovery
from app_database import SessionLocal
from playback_service import PlaybackService
from recommendations import RecRequest, RecommendationService, merge_and_score_provider_tracks


def _make_stub_music_providers():
    class StubRegistry:
        def list_capabilities(self):
            return {
                "providers": [
                    {
                        "id": "ytmusic_discovery",
                        "name": "YouTube Music Discovery",
                        "supports_embed": True,
                        "supports_charts": True,
                        "supports_moods": True,
                    },
                    {
                        "id": "internet_archive",
                        "name": "Internet Archive CC",
                        "supports_direct_audio": True,
                    },
                ]
            }

        def search(self, q: str, provider: str = "all", limit: int = 12, verify_embed: bool = False):
            return {
                "tracks": [
                    {
                        "track_id": "ytm:abc123def45",
                        "video_id": "abc123def45",
                        "track_name": "Midnight Rain (Instrumental)",
                        "artist_name": "Nils Frahm",
                        "genre": "ambient",
                        "provider": "ytmusic_discovery",
                        "source_id": "ytmusic_discovery",
                        "availability_state": "verified_playable",
                        "playback_mode": "youtube_embed",
                        "embed_url": "https://www.youtube-nocookie.com/embed/abc123def45",
                        "external_url": "https://music.youtube.com/watch?v=abc123def45",
                        "vocal_status": "instrumental",
                        "audio_features": {"energy": 0.35, "valence": 0.42, "tempo": 88},
                    },
                    # Duplicate by artist + title (should be deduplicated)
                    {
                        "track_id": "ytm:dup_abc123",
                        "video_id": "dup_abc123",
                        "track_name": "Midnight Rain (Instrumental)",
                        "artist_name": "Nils Frahm",
                        "genre": "ambient",
                        "provider": "ytmusic_discovery",
                        "availability_state": "metadata_only",
                        "playback_mode": "external_handoff",
                        "external_url": "https://music.youtube.com/watch?v=dup_abc123",
                    },
                    # Prohibited Spotify-contaminated entry (must be filtered)
                    {
                        "track_id": "spotify:track:999",
                        "track_name": "Blocked Track",
                        "artist_name": "Blocked Artist",
                        "provider": "spotify",
                        "external_url": "https://open.spotify.com/track/999",
                    },
                    {
                        "track_id": "ytm:voc987xyz12",
                        "video_id": "voc987xyz12",
                        "track_name": "Electric Sunrise",
                        "artist_name": "Vocal Collective",
                        "genre": "indie",
                        "provider": "ytmusic_discovery",
                        "availability_state": "verified_playable",
                        "playback_mode": "youtube_embed",
                        "embed_url": "https://www.youtube.com/embed/voc987xyz12",
                        "external_url": "https://music.youtube.com/watch?v=voc987xyz12",
                        "vocal_status": "vocal",
                        "audio_features": {"energy": 0.78, "valence": 0.72, "tempo": 122},
                    },
                ]
            }

        def get_charts(self, country: str = "ZZ"):
            return {
                "charts": [
                    {
                        "track_id": "ytm:chart1",
                        "track_name": "Global Pulse",
                        "artist_name": "Chart Artist",
                        "country": country,
                    }
                ]
            }

        def get_moods(self):
            return {
                "categories": [
                    {"title": "Focus", "params": "focus_01"},
                    {"title": "Chill", "params": "chill_01"},
                ]
            }

        def get_similar(self, video_id: str, limit: int = 10):
            return {
                "tracks": [
                    {
                        "track_id": f"ytm:sim_{video_id}",
                        "track_name": "Resonant Echoes",
                        "artist_name": "Similar Artist",
                        "playback_mode": "youtube_embed",
                        "embed_url": "https://www.youtube-nocookie.com/embed/sim12345678",
                    }
                ]
            }

        def get_artist(self, browse_id: str):
            return {
                "artist": {"name": "Nils Frahm", "browse_id": browse_id},
                "tracks": [{"track_id": "ytm:a1", "track_name": "Says"}],
                "albums": [{"title": "Spaces", "year": "2013"}],
            }

    mod = types.SimpleNamespace(
        ProviderRegistry=StubRegistry,
        get_provider_registry=lambda: StubRegistry(),
    )
    return mod


def test_providers_endpoints_mocked_and_fallback(monkeypatch):
    client = TestClient(main.app)

    # 1. Mocked provider registry
    stub_mod = _make_stub_music_providers()
    monkeypatch.setattr(main, "music_providers", stub_mod)

    cap_res = client.get("/providers/capabilities")
    assert cap_res.status_code == 200
    cap_data = cap_res.json()
    assert cap_data["available"] is True
    assert cap_data["degraded"] is False
    assert any(p["id"] == "ytmusic_discovery" for p in cap_data["providers"])

    search_res = client.get("/providers/search", params={"q": "ambient piano", "provider": "all", "limit": 12})
    assert search_res.status_code == 200
    search_data = search_res.json()
    assert search_data["available"] is True
    # Deduplicated (3 -> 2) and Spotify-contaminated track removed
    assert search_data["count"] == 2
    ids = [t["track_id"] for t in search_data["tracks"]]
    assert "ytm:abc123def45" in ids
    assert "ytm:voc987xyz12" in ids
    assert "spotify:track:999" not in ids

    charts_res = client.get("/providers/charts", params={"country": "US"})
    assert charts_res.status_code == 200
    assert charts_res.json()["country"] == "US"
    assert len(charts_res.json()["charts"]) == 1

    moods_res = client.get("/providers/moods")
    assert moods_res.status_code == 200
    assert len(moods_res.json()["categories"]) == 2

    sim_res = client.get("/providers/ytmusic/similar/abc123def45", params={"limit": 5})
    assert sim_res.status_code == 200
    assert sim_res.json()["video_id"] == "abc123def45"
    assert sim_res.json()["count"] == 1

    art_res = client.get("/providers/ytmusic/artist/UC_test_123")
    assert art_res.status_code == 200
    assert art_res.json()["browse_id"] == "UC_test_123"
    assert art_res.json()["artist"]["name"] == "Nils Frahm"

    # 2. Graceful fallback when music_providers is None
    monkeypatch.setattr(main, "music_providers", None)
    for path in (
        "/providers/capabilities",
        "/providers/search?q=ambient",
        "/providers/charts",
        "/providers/moods",
        "/providers/ytmusic/similar/abc123def45",
        "/providers/ytmusic/artist/UC_test_123",
    ):
        fb = client.get(path)
        assert fb.status_code == 200
        assert fb.json()["available"] is False
        assert fb.json()["degraded"] is True


def test_playback_resolve_youtube_embed_vs_external_handoff_and_ssrf_guards():
    client = TestClient(main.app)

    # 1. Valid youtube-nocookie embed
    res_embed = client.post(
        "/playback/resolve",
        json={
            "track": {
                "track_id": "ytm:abc123def45",
                "playback_mode": "youtube_embed",
                "embed_url": "https://www.youtube-nocookie.com/embed/abc123def45",
                "external_url": "https://music.youtube.com/watch?v=abc123def45",
            }
        },
    )
    assert res_embed.status_code == 200
    d_embed = res_embed.json()
    assert d_embed["playable"] is True
    assert d_embed["availability_state"] == "verified_playable"
    assert d_embed["playback_mode"] == "youtube_embed"
    assert d_embed["embed_url"] == "https://www.youtube-nocookie.com/embed/abc123def45"
    assert d_embed["external_url"] == "https://music.youtube.com/watch?v=abc123def45"
    # Must NOT pretend to be a direct .mp3/.wav audio_url
    assert d_embed["playback_url"] is None

    # 2. discovery_only external_handoff (no embed)
    res_handoff = client.post(
        "/playback/resolve",
        json={
            "track": {
                "track_id": "ytm:handoff_1",
                "availability_state": "discovery_only",
                "playback_mode": "external_handoff",
                "external_url": "https://music.youtube.com/watch?v=handoff_1",
            }
        },
    )
    assert res_handoff.status_code == 200
    d_handoff = res_handoff.json()
    assert d_handoff["playable"] is False
    assert d_handoff["availability_state"] == "metadata_only"
    assert d_handoff["playback_mode"] == "external_handoff"
    assert d_handoff["embed_url"] is None
    assert d_handoff["external_url"] == "https://music.youtube.com/watch?v=handoff_1"
    assert d_handoff["playback_url"] is None

    # 3. SSRF & Spotify guards remain 100% intact
    svc = PlaybackService(verify_disk_assets=False)
    ssrf_res = svc.resolve_playback(
        track={
            "track_id": "ssrf_test",
            "license_id": "CC-BY-4.0",
            "audio_url": "http://127.0.0.1:8000/secret.wav",
        }
    )
    assert ssrf_res.playable is False
    assert ssrf_res.availability_state == "quarantined"


def test_merge_and_score_provider_tracks_dedup_vocal_and_diversity():
    profile_dims = {"energy": 0.35, "acoustic_vs_electronic": 0.25, "vocal_vs_instrumental": 0.15}
    raw_tracks = [
        {
            "track_id": "ytm:inst_1",
            "track_name": "Quiet Dawn",
            "artist_name": "Artist A",
            "vocal_status": "instrumental",
            "playback_mode": "youtube_embed",
            "embed_url": "https://www.youtube-nocookie.com/embed/inst111111",
            "external_url": "https://music.youtube.com/watch?v=inst111111",
            "availability_state": "verified_playable",
            "audio_features": {"energy": 0.3, "acousticness": 0.8},
        },
        # Duplicate by name+artist (metadata_only should lose to youtube_embed)
        {
            "track_id": "ytm:inst_1_dup",
            "track_name": "Quiet Dawn",
            "artist_name": "Artist A",
            "vocal_status": "instrumental",
            "playback_mode": "external_handoff",
            "external_url": "https://music.youtube.com/watch?v=inst1_dup",
            "availability_state": "metadata_only",
        },
        {
            "track_id": "ytm:voc_1",
            "track_name": "Loud Chorus",
            "artist_name": "Artist B",
            "vocal_status": "vocal",
            "playback_mode": "youtube_embed",
            "embed_url": "https://www.youtube.com/embed/voc111111",
            "external_url": "https://music.youtube.com/watch?v=voc111111",
            "availability_state": "verified_playable",
            "audio_features": {"energy": 0.9},
        },
        {
            "track_id": "ytm:inst_2",
            "track_name": "Still Water",
            "artist_name": "Artist A",
            "vocal_status": "instrumental",
            "playback_mode": "external_handoff",
            "external_url": "https://music.youtube.com/watch?v=inst222222",
            "availability_state": "metadata_only",
        },
    ]

    inst_only = merge_and_score_provider_tracks(
        raw_tracks,
        profile_dims=profile_dims,
        vocal_preference="instrumental",
        limit=10,
    )
    assert len(inst_only) == 2
    assert all(t["vocal_status"] == "instrumental" for t in inst_only)
    assert inst_only[0]["track_id"] == "ytm:inst_1"
    assert inst_only[0]["playback_mode"] == "youtube_embed"
    assert inst_only[0]["embed_url"] == "https://www.youtube-nocookie.com/embed/inst111111"
    assert inst_only[0]["availability_state"] == "verified_playable"
    assert inst_only[1]["playback_mode"] == "external_handoff"
    assert inst_only[1]["external_url"] == "https://music.youtube.com/watch?v=inst222222"

    vocal_only = merge_and_score_provider_tracks(
        raw_tracks,
        profile_dims=profile_dims,
        vocal_preference="vocal",
        limit=10,
    )
    assert [t["track_id"] for t in vocal_only] == ["ytm:voc_1"]


def test_nl_discovery_include_external_discovery_and_strict_real_preservation(monkeypatch):
    stub_mod = _make_stub_music_providers()
    monkeypatch.setattr(nl_discovery, "music_providers", stub_mod)

    with SessionLocal() as db:
        # 1. Default include_external_discovery=False stays strictly real-catalog only
        res_default = nl_discovery.run_nl_discovery(
            db,
            user_id="m11_2_test_user",
            query="warm ambient instrumental for deep focus",
            limit=6,
            include_external_discovery=False,
        )
        assert res_default["include_external_discovery"] is False
        assert all(t.get("source") != "external_discovery" for t in res_default["tracks"])

        # 2. include_external_discovery=True enriches with ytmusic_discovery when needed
        res_ext = nl_discovery.run_nl_discovery(
            db,
            user_id="m11_2_test_user",
            query="warm ambient instrumental for deep focus",
            limit=50,
            include_external_discovery=True,
        )
        assert res_ext["include_external_discovery"] is True
        ext_tracks = [t for t in res_ext["tracks"] if t.get("source") == "external_discovery"]
        assert len(ext_tracks) >= 1
        assert all(t.get("vocal_status") == "instrumental" for t in ext_tracks)

        # 3. RecommendationService strict_real_only=True remains completely unchanged
        strict_res = RecommendationService(db).generate(
            RecRequest(user_id="m11_2_test_user", strict_real_only=True, limit=5, use_cache=False),
            allow_neutral_fallback=True,
        )
        assert len(strict_res["tracks"]) > 0
        assert all(t.get("source") != "external_discovery" for t in strict_res["tracks"])


def test_real_default_registry_capabilities_and_provider_track_scoring():
    """Verify real unmocked registry wiring, ProviderTrack normalization, and embed domain pinning."""
    from fastapi.testclient import TestClient
    import main
    import music_providers
    from recommendations import merge_and_score_provider_tracks

    client = TestClient(main.app)
    caps_res = client.get("/providers/capabilities")
    assert caps_res.status_code == 200
    caps_data = caps_res.json()
    pids = {p["provider_id"]: p for p in caps_data["providers"]}
    assert {"local_catalog", "ytmusic_discovery", "youtube_embed", "jamendo"}.issubset(pids.keys())
    assert pids["ytmusic_discovery"]["direct_playback"] is False
    assert pids["youtube_embed"]["embedded_playback"] is True

    real_track = music_providers.ProviderTrack(
        provider_id="ytmusic_discovery",
        external_id="dC9QIUKviJU",
        track_name="Blank Space",
        artist_name="Taylor Swift",
        embed_url="https://www.youtube-nocookie.com/embed/dC9QIUKviJU",
        external_url="https://music.youtube.com/watch?v=dC9QIUKviJU",
        playback_mode="youtube_embed",
        availability_state="embedded_playback_candidate",
    )
    evil_embed = {
        "provider_id": "ytmusic_discovery",
        "external_id": "evil123456",
        "track_name": "Evil Embed Track",
        "artist_name": "Attacker",
        "embed_url": "https://evil.example.com/embed/evil123456",
        "playback_mode": "youtube_embed",
    }
    scored = merge_and_score_provider_tracks([real_track.to_dict(), evil_embed], profile_dims=None, limit=10)
    by_name = {t["track_name"]: t for t in scored}
    assert by_name["Blank Space"]["track_id"] == "ytmusic_discovery:dC9QIUKviJU"
    assert by_name["Blank Space"]["embed_url"] == "https://www.youtube-nocookie.com/embed/dC9QIUKviJU"
    assert by_name["Evil Embed Track"]["embed_url"] is None
    assert by_name["Evil Embed Track"]["playback_mode"] == "external_handoff"
