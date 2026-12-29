"""Tests for M11.9 real album artwork engine (`backend/artwork_engine.py`)."""

from __future__ import annotations

import threading

import pytest

from artwork_engine import (
    ALLOWED_ARTWORK_HOSTS,
    ArtworkCache,
    build_youtube_thumbnail_url,
    canonical_track_cache_key,
    enrich_tracks_artwork,
    is_valid_artwork_url,
    is_valid_youtube_video_id,
    merge_track_artwork,
    resolve_track_artwork,
    validate_artwork_url,
)


class TestYouTubeVideoIdAndThumbnail:
    def test_valid_11_char_video_id_derives_thumbnail(self) -> None:
        vid = "dQw4w9WgXcQ"
        assert is_valid_youtube_video_id(vid) is True
        assert build_youtube_thumbnail_url(vid) == f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg"

        resolved = resolve_track_artwork({"video_id": vid, "title": "Track", "artist": "Artist"}, use_cache=False)
        assert resolved == {
            "artwork_url": f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg",
            "artwork_source": "youtube_thumbnail",
            "artwork_verified": True,
            "artwork_fallback_used": False,
            "artwork_aspect_ratio": "1:1",
        }

    def test_youtube_video_id_alias_supported(self) -> None:
        vid = "AbCdEf_12-3"
        resolved = resolve_track_artwork(
            {"youtube_video_id": vid, "title": "Track", "artist": "Artist"},
            use_cache=False,
        )
        assert resolved["artwork_url"] == f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg"
        assert resolved["artwork_source"] == "youtube_thumbnail"
        assert resolved["artwork_verified"] is True
        assert resolved["artwork_fallback_used"] is False

    @pytest.mark.parametrize(
        "bad_id",
        [
            None,
            "",
            "short",
            "dQw4w9WgXc",  # 10 chars
            "dQw4w9WgXcQQ",  # 12 chars
            "../etc/pass",
            "abc/def/ghi",
            "abc\\def\\ghi",
            "dQw4w9WgXcQ\n",
            "dQw4w9WgX?Q",
            "dQw4w9WgX Q",
            12345678901,
        ],
    )
    def test_invalid_short_or_traversal_video_ids_rejected(self, bad_id: object) -> None:
        assert is_valid_youtube_video_id(bad_id) is False
        assert build_youtube_thumbnail_url(bad_id) is None

        resolved = resolve_track_artwork(
            {"video_id": bad_id, "title": "Unknown", "artist": "Unknown"},
            use_cache=False,
        )
        assert resolved == {
            "artwork_url": None,
            "artwork_source": "none",
            "artwork_verified": False,
            "artwork_fallback_used": True,
            "artwork_aspect_ratio": "1:1",
        }

    def test_invalid_thumbnail_variant_rejected(self) -> None:
        assert build_youtube_thumbnail_url("dQw4w9WgXcQ", variant="evil/../../x") is None


class TestProviderArtworkValidation:
    @pytest.mark.parametrize(
        "url",
        [
            "https://i.ytimg.com/vi/dQw4w9WgXcQ/hqdefault.jpg",
            "https://img.youtube.com/vi/dQw4w9WgXcQ/0.jpg",
            "https://i9.ytimg.com/vi/dQw4w9WgXcQ/mqdefault.jpg",
            "https://lh3.googleusercontent.com/abc123=w544-h544-l90-rj",
            "https://yt3.ggpht.com/abc123=s512",
            "https://usercontent.jamendo.com?type=album&id=1234&width=300",
            "https://storage.jamendo.com/albums/1/covers/1.400.jpg",
            "https://imgjam.com/albums/1/covers/1.200.jpg",
            "https://archive.org/services/img/sample-item",
            "https://ia800101.us.archive.org/12/items/sample/cover.jpg",
            "https://is1-ssl.mzstatic.com/image/thumb/Music/cover.jpg",
            "https://coverartarchive.org/release/1234/front-500",
            "https://cdn.coverartarchive.org/release/1234/front-250",
            "/real-audio/covers/track-1.jpg",
            "/static/art/local-cover.png",
        ],
    )
    def test_allowed_https_hosts_and_safe_local_paths_pass(self, url: str) -> None:
        assert is_valid_artwork_url(url) is True
        assert validate_artwork_url(url) == url

    @pytest.mark.parametrize(
        "url",
        [
            None,
            "",
            "   ",
            "javascript:alert(1)",
            "JAVASCRIPT:alert(1)",
            "data:image/svg+xml;base64,PHN2Zz4=",
            "file:///etc/passwd",
            "http://i.ytimg.com/vi/dQw4w9WgXcQ/hqdefault.jpg",
            "http://127.0.0.1/cover.jpg",
            "https://127.0.0.1/cover.jpg",
            "https://10.0.0.1/cover.jpg",
            "https://192.168.1.50/cover.jpg",
            "https://[::1]/cover.jpg",
            "https://localhost/cover.jpg",
            "https://evil.example.com/cover.jpg",
            "https://evil-archive.org/cover.jpg",
            "https://archive.org.evil.com/cover.jpg",
            "https://user:pass@i.ytimg.com/vi/dQw4w9WgXcQ/hqdefault.jpg",
            "https://token@lh3.googleusercontent.com/abc",
            "https://i.ytimg.com:8443/vi/dQw4w9WgXcQ/hqdefault.jpg",
            "//i.ytimg.com/vi/dQw4w9WgXcQ/hqdefault.jpg",
            "/real-audio/../secret.png",
            "/static/..\\secret.png",
            "/other/path/cover.jpg",
            "https://i.ytimg.com/vi/bad\nheader.jpg",
        ],
    )
    def test_unsafe_or_untrusted_urls_rejected(self, url: object) -> None:
        assert is_valid_artwork_url(url) is False
        assert validate_artwork_url(url) is None

    def test_allowed_artwork_hosts_contains_required_entries(self) -> None:
        expected = {
            "i.ytimg.com",
            "img.youtube.com",
            "i9.ytimg.com",
            "lh3.googleusercontent.com",
            "yt3.ggpht.com",
            "usercontent.jamendo.com",
            "storage.jamendo.com",
            "imgjam.com",
            "archive.org",
            "*.archive.org",
            "is1-ssl.mzstatic.com",
            "coverartarchive.org",
            "*.coverartarchive.org",
        }
        assert expected.issubset(ALLOWED_ARTWORK_HOSTS)

    def test_provider_artwork_takes_priority_over_youtube_thumbnail(self) -> None:
        track = {
            "video_id": "dQw4w9WgXcQ",
            "artwork_url": "https://lh3.googleusercontent.com/real-art=w544-h544",
            "title": "Song",
            "artist": "Artist",
        }
        resolved = resolve_track_artwork(track, use_cache=False)
        assert resolved["artwork_url"] == "https://lh3.googleusercontent.com/real-art=w544-h544"
        assert resolved["artwork_source"] == "ytmusic_thumbnail"
        assert resolved["artwork_verified"] is True
        assert resolved["artwork_fallback_used"] is False
        assert resolved["artwork_aspect_ratio"] == "1:1"

    def test_thumbnails_list_picks_highest_resolution_valid_candidate(self) -> None:
        track = {
            "title": "Song",
            "artist": "Artist",
            "thumbnails": [
                {"url": "https://evil.example.com/huge.jpg", "width": 2000, "height": 2000},
                {"url": "https://lh3.googleusercontent.com/small", "width": 60, "height": 60},
                {"url": "https://lh3.googleusercontent.com/large", "width": 544, "height": 544},
            ],
        }
        resolved = resolve_track_artwork(track, use_cache=False)
        assert resolved["artwork_url"] == "https://lh3.googleusercontent.com/large"
        assert resolved["artwork_verified"] is True


class TestMergeAndEnrichment:
    def test_merge_preserves_verified_artwork_and_never_overwrites_with_none(self) -> None:
        primary = {
            "title": "Midnight Rain",
            "artist": "Real Artist",
            "artwork_url": "https://usercontent.jamendo.com?type=album&id=42&width=500",
        }
        secondary = {
            "title": "Midnight Rain",
            "artist": "Real Artist",
            "artwork_url": None,
        }
        merged = merge_track_artwork(primary, secondary)
        assert merged["artwork_url"] == primary["artwork_url"]
        assert merged["artwork_verified"] is True
        assert merged["artwork_fallback_used"] is False
        assert merged["artwork_source"] == "jamendo_cover"
        assert merged["artwork_aspect_ratio"] == "1:1"

    def test_merge_adopts_secondary_verified_artwork_when_primary_missing(self) -> None:
        primary = {"title": "Dawn Song", "artist": "Real Artist", "artwork_url": None}
        secondary = {"title": "Dawn Song", "artist": "Real Artist", "video_id": "dQw4w9WgXcQ"}
        merged = merge_track_artwork(primary, secondary)
        assert merged["artwork_url"] == "https://i.ytimg.com/vi/dQw4w9WgXcQ/hqdefault.jpg"
        assert merged["artwork_source"] == "youtube_thumbnail"
        assert merged["artwork_verified"] is True
        assert merged["artwork_fallback_used"] is False

    def test_enrich_tracks_artwork_deduplicate_preserves_verified_artwork(self) -> None:
        tracks = [
            {"title": "Echo", "artist": "Artist A", "album": "LP", "artwork_url": None},
            {
                "title": "echo",
                "artist": "artist a",
                "album": "lp",
                "cover_url": "https://coverartarchive.org/release/abc/front-500",
            },
            {"title": "No Art", "artist": "Artist B"},
        ]
        enriched = enrich_tracks_artwork(tracks, use_cache=False, deduplicate=True)
        assert len(enriched) == 2
        assert enriched[0]["artwork_url"] == "https://coverartarchive.org/release/abc/front-500"
        assert enriched[0]["artwork_source"] == "coverartarchive"
        assert enriched[0]["artwork_verified"] is True
        assert enriched[1]["artwork_url"] is None
        assert enriched[1]["artwork_source"] == "none"
        assert enriched[1]["artwork_fallback_used"] is True

    def test_enrich_tracks_artwork_does_not_mutate_input(self) -> None:
        original = {"title": "Quiet", "artist": "Artist C"}
        enriched = enrich_tracks_artwork([original], use_cache=False)
        assert "artwork_url" not in original
        assert enriched[0]["artwork_url"] is None
        assert enriched[0]["artwork_fallback_used"] is True


class TestArtworkCacheAndFallback:
    def test_cache_hit_miss_and_ttl_expiry(self) -> None:
        now = [100.0]
        cache = ArtworkCache(max_size=2, ttl_seconds=10.0, clock=lambda: now[0])
        track = {"video_id": "dQw4w9WgXcQ", "title": "Song", "artist": "Artist"}

        first = resolve_track_artwork(track, cache=cache)
        assert first["artwork_verified"] is True
        assert cache.stats()["misses"] == 1
        assert cache.stats()["hits"] == 0

        now[0] = 105.0
        second = resolve_track_artwork(track, cache=cache)
        assert second == first
        assert cache.stats()["hits"] == 1

        # Advance past TTL -> entry expires and causes a miss.
        now[0] = 110.0
        third = resolve_track_artwork(track, cache=cache)
        assert third == first
        assert cache.stats()["misses"] == 2

    def test_cache_evicts_oldest_when_bounded_size_exceeded(self) -> None:
        cache = ArtworkCache(max_size=2, ttl_seconds=60.0)
        cache.set("k1", {"artwork_url": None})
        cache.set("k2", {"artwork_url": None})
        # Touch k1 so k2 becomes least recently used.
        assert cache.get("k1") is not None
        cache.set("k3", {"artwork_url": None})

        stats = cache.stats()
        assert stats["size"] == 2
        assert stats["evictions"] == 1
        assert cache.get("k2") is None
        assert cache.get("k1") is not None
        assert cache.get("k3") is not None

    def test_canonical_cache_key_prefers_video_id_then_normalized_metadata(self) -> None:
        assert canonical_track_cache_key({"video_id": "dQw4w9WgXcQ", "artist": "A", "title": "T"}) == "yt:dQw4w9WgXcQ"
        assert (
            canonical_track_cache_key({"artist": "  A.R.  Rahman ", "title": "Roja  Jaaneman", "album": "Roja"})
            == "meta:a.r. rahman::roja jaaneman::roja"
        )
        assert canonical_track_cache_key({}) is None

    def test_neutral_fallback_never_fabricates_covers(self) -> None:
        resolved = resolve_track_artwork(
            {
                "title": "Untitled Instrumental",
                "artist": "Unknown",
                "artwork_url": "javascript:alert(1)",
                "thumbnail_url": "https://untrusted.example.com/fake.jpg",
                "video_id": "invalid",
            },
            use_cache=False,
        )
        assert resolved == {
            "artwork_url": None,
            "artwork_source": "none",
            "artwork_verified": False,
            "artwork_fallback_used": True,
            "artwork_aspect_ratio": "1:1",
        }

    def test_cache_thread_safety_smoke(self) -> None:
        cache = ArtworkCache(max_size=64, ttl_seconds=60.0)
        errors: list[Exception] = []

        def worker(idx: int) -> None:
            try:
                for j in range(50):
                    key = f"meta:artist{idx}::track{j}::"
                    cache.set(key, {"artwork_url": None, "artwork_verified": False})
                    cache.get(key)
            except Exception as exc:  # pragma: no cover
                errors.append(exc)

        threads = [threading.Thread(target=worker, args=(i,)) for i in range(4)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        assert not errors
        assert cache.stats()["size"] <= 64
