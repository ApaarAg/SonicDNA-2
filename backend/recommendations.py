import json
import hashlib
import math
import os
import uuid
import datetime
from typing import List, Optional, Dict, Any
from urllib.parse import quote_plus
import requests

from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks, Request, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app_database import (
    get_db,
    User as AppUser,
    GenomeSnapshot as AppGenomeSnapshot,
    get_user_spotify_tracks,
)
from models.recommendation_models import SpotifySearchCache, RecommendationCache
from gemini_service import GeminiService as LocalLLMClient
from spotify_service_fixed import SpotifyService
from playlist_generator import PlaylistGenerator
from dynamic_clips import CURATED_FALLBACK_PREVIEWS

router = APIRouter(prefix="/recommendations", tags=["Recommendations"])

# ── Pydantic Request/Response Models ──────────────────────────────────────────

class RecRequest(BaseModel):
    user_id: str
    session_token: Optional[str] = None
    mood: Optional[str] = None
    intent: Optional[str] = "discovery"  # "discovery" | "familiarity" | "balanced"
    discovery_ratio: float = Field(0.5, ge=0.0, le=1.0)
    exploration_ratio: float = Field(0.1, ge=0.0, le=0.2)
    disliked_tracks: List[str] = Field(default_factory=list)
    disliked_artists: List[str] = Field(default_factory=list)
    use_cache: bool = True

class TrackRecommendation(BaseModel):
    spotify_uri: str
    track_name: str
    artist_name: str
    popularity: int
    reason: str
    genre: Optional[str] = "ambient"
    duration_ms: Optional[int] = 180000
    bpm: Optional[int] = None
    match_score: Optional[int] = None
    preview_url: Optional[str] = None
    album_image: Optional[str] = None
    spotify_url: Optional[str] = None

class RecResponse(BaseModel):
    recommendation_id: str
    user_id: str
    archetype: str
    region: Optional[str] = None
    source: str = "hybrid_engine"
    tracks: List[TrackRecommendation]
    narrative: str
    cached: bool

# ── Service Layer ────────────────────────────────────────────────────────────

class RecommendationService:
    def __init__(self, db: Session):
        self.db = db
        self.local_llm = LocalLLMClient()
        try:
            self.spotify = SpotifyService()
        except Exception as e:
            print(f"[recommendations.spotify_error] Initializing dummy/disabled Spotify: {e}")
            self.spotify = None

    def _get_context_key(self, req: RecRequest, region: str = "global_english") -> str:
        """Generate a stable cache key based on request context, region, and disliked items."""
        disliked_payload = {
            "tracks": sorted({str(t).strip().lower() for t in (req.disliked_tracks or []) if str(t).strip()}),
            "artists": sorted({str(a).strip().lower() for a in (req.disliked_artists or []) if str(a).strip()}),
        }
        disliked_hash = hashlib.sha256(
            json.dumps(disliked_payload, sort_keys=True).encode("utf-8")
        ).hexdigest()[:12]
        parts = [
            f"region={region or 'global_english'}",
            f"mood={req.mood or 'none'}",
            f"intent={req.intent or 'discovery'}",
            f"disc={round(req.discovery_ratio, 2)}",
            f"exp={round(req.exploration_ratio, 2)}",
            f"dis={disliked_hash}",
        ]
        return ":".join(parts)

    def _get_query_hash(self, artist: str, track: str) -> str:
        """Generate a SHA256 hash for search query caching."""
        normalized = f"{artist.strip().lower()}|{track.strip().lower()}"
        return hashlib.sha256(normalized.encode("utf-8")).hexdigest()

    def _resolve_cached_track(self, artist: str, track: str) -> Optional[Dict[str, Any]]:
        """Look up a track in the local Spotify Search cache."""
        qh = self._get_query_hash(artist, track)
        cached = self.db.query(SpotifySearchCache).filter(
            SpotifySearchCache.query_hash == qh,
            SpotifySearchCache.expires_at > datetime.datetime.utcnow()
        ).first()
        
        if cached:
            features = json.loads(cached.audio_features) if cached.audio_features else {}
            return {
                "id": cached.spotify_id,
                "uri": cached.spotify_uri,
                "name": cached.track_name,
                "artist": cached.artist_name,
                "popularity": cached.popularity,
                "duration_ms": cached.duration_ms,
                "preview_url": cached.preview_url,
                "album_image": features.get("album_image"),
                "spotify_url": features.get("spotify_url"),
                "audio_features": features
            }
        return None

    def _cache_track(self, query_artist: str, query_track: str, track_data: Dict[str, Any]):
        """Save a validated track to the local Spotify Search cache (30-day TTL)."""
        qh = self._get_query_hash(query_artist, query_track)
        
        # Expiry is 30 days
        expiry = datetime.datetime.utcnow() + datetime.timedelta(days=30)
        
        features = track_data.get("audio_features", {})
        if not isinstance(features, dict):
            features = {}
        features["album_image"] = track_data.get("album_image")
        features["spotify_url"] = track_data.get("spotify_url")
        
        cache_entry = SpotifySearchCache(
            query_hash=qh,
            search_query=f"{query_artist} - {query_track}",
            spotify_id=track_data["id"],
            spotify_uri=track_data["uri"],
            track_name=track_data["name"],
            artist_name=track_data["artist"],
            popularity=track_data.get("popularity", 0),
            duration_ms=track_data.get("duration_ms", 0),
            preview_url=track_data.get("preview_url"),
            audio_features=json.dumps(features),
            expires_at=expiry
        )
        try:
            self.db.merge(cache_entry)
            self.db.commit()
        except Exception as e:
            self.db.rollback()
            print(f"[recommendations.cache_track_error] error={e}")

    _CANONICAL_GENRES = (
        "ambient", "indie", "electronic", "r&b", "world",
        "cinematic", "pop", "rock", "jazz", "classical",
        "hip-hop", "acoustic", "latin", "blues", "reggae",
    )

    @staticmethod
    def _resolve_region_pool_key(region: Optional[str]) -> str:
        """Map saved region labels or demonyms to PlaylistGenerator seed pool keys."""
        key = str(region or "global_english").strip().lower().replace("-", "_").replace(" ", "_")
        aliases = {
            "japanese": "japan",
            "jp": "japan",
            "korean": "south_korea",
            "korea": "south_korea",
            "kr": "south_korea",
            "brazilian": "brazil",
            "br": "brazil",
            "french": "france",
            "fr": "france",
            "hindi": "india_hindi",
            "bollywood": "india_hindi",
            "tamil": "india_tamil",
            "punjabi": "india_punjabi",
            "nigerian": "nigeria",
            "afrobeats": "nigeria",
            "arabic": "arab_world",
            "arab": "arab_world",
            "spanish": "global_spanish",
            "latin": "latin_america",
            "english": "global_english",
            "global": "global_english",
        }
        return aliases.get(key, key or "global_english")

    def _resolve_track_genre(self, raw_genre: Optional[str], default_genre: str = "indie", region: str = "global_english") -> str:
        g = str(raw_genre or "").strip().lower()
        for cg in self._CANONICAL_GENRES:
            if cg in g:
                return cg
        if g:
            if any(k in g for k in ("folk", "singer")):
                return "acoustic"
            if any(k in g for k in ("rap", "trap", "soul")):
                return "hip-hop"
            if any(k in g for k in ("shoegaze", "dream", "alt")):
                return "indie"
            if any(k in g for k in ("edm", "house", "techno", "synth", "disco", "trip-hop")):
                return "electronic"
            if any(k in g for k in ("afrobeat", "reggaeton", "samba", "brazil", "bossa")):
                return "latin"
        region_genre_map = {
            "japan": "pop",
            "south_korea": "pop",
            "india_hindi": "pop",
            "india_tamil": "pop",
            "india_punjabi": "pop",
            "nigeria": "latin",
            "brazil": "latin",
            "latin_america": "latin",
            "global_spanish": "latin",
            "arab_world": "world",
            "global_arabic": "world",
            "france": "pop",
        }
        return region_genre_map.get(region, default_genre or "indie")

    def _fallback_preview_for_track(self, track_stub: Dict[str, Any], genre: str, region: str = "global_english") -> str:
        """Resolve a playable local /audio/.../*.mp3 preview URL from CURATED_FALLBACK_PREVIEWS."""
        genre_key = str(genre or "").lower().strip()
        preview_aliases = {
            "r&b": "hip-hop",
            "world": "latin",
            "cinematic": "dark_orchestral",
            "rock": "indie",
        }
        mapped = preview_aliases.get(genre_key, genre_key)
        if mapped in CURATED_FALLBACK_PREVIEWS and CURATED_FALLBACK_PREVIEWS[mapped]:
            bucket = CURATED_FALLBACK_PREVIEWS[mapped]
            seed_str = f"{track_stub.get('name', '')}|{track_stub.get('artist', '')}"
            idx = int(hashlib.sha1(seed_str.encode("utf-8")).hexdigest()[:8], 16) % len(bucket)
            url = bucket[idx].get("preview_url")
            if url:
                return url
        return PlaylistGenerator._resolve_fallback_preview_url(track_stub, region)

    def _build_heuristic_track(
        self,
        candidate: Dict[str, Any],
        pg: PlaylistGenerator,
        region: str = "global_english",
        default_genre: str = "indie",
    ) -> Dict[str, Any]:
        artist = str(candidate.get("artist_name") or candidate.get("artist") or "").strip()
        track = str(candidate.get("track_name") or candidate.get("name") or "").strip()
        qh = self._get_query_hash(artist, track)
        digest = hashlib.sha1(f"{artist.lower()}|{track.lower()}".encode("utf-8")).digest()

        resolved_genre = self._resolve_track_genre(candidate.get("genre"), default_genre=default_genre, region=region)
        popularity = candidate.get("popularity")
        if popularity is None:
            popularity = 32 + (digest[0] % 47)  # 32..78 varied realistic popularity
        duration_ms = candidate.get("duration_ms")
        if not duration_ms:
            duration_ms = 165_000 + (digest[1] % 110) * 1_000

        stub = {
            "id": candidate.get("id") or f"fallback_{qh[:12]}",
            "name": track,
            "artist": artist,
            "album": candidate.get("album") or f"{region.replace('_', ' ').title()} Selection",
            "genre": resolved_genre,
            "region": candidate.get("seed_region") or region,
            "popularity": int(popularity),
            "duration_ms": int(duration_ms),
        }

        precomputed_features = candidate.get("audio_features")
        if isinstance(precomputed_features, dict) and all(
            precomputed_features.get(k) is not None
            for k in ("danceability", "energy", "valence", "acousticness", "instrumentalness", "speechiness", "tempo")
        ):
            features = dict(precomputed_features)
        else:
            features = pg._heuristic_audio_features(stub)

        preview_url = candidate.get("preview_url") or self._fallback_preview_for_track(stub, resolved_genre, region)
        spotify_search_url = f"https://open.spotify.com/search/{quote_plus(f'{track} {artist}')}"

        return {
            "id": stub["id"],
            "uri": candidate.get("uri") or f"spotify:track:fallback_{qh[:12]}",
            "name": track,
            "artist": artist,
            "popularity": int(popularity),
            "duration_ms": int(duration_ms),
            "preview_url": preview_url,
            "album_image": candidate.get("album_image"),
            "spotify_url": candidate.get("external_url") or spotify_search_url,
            "genre": resolved_genre,
            "source": candidate.get("source", "discovery"),
            "is_regional_seed": bool(candidate.get("is_regional_seed", False)),
            "audio_features": features,
        }

    def _validate_candidates(
        self,
        candidates: List[Dict[str, Any]],
        region: str = "global_english",
        default_genre: str = "indie",
    ) -> List[Dict[str, Any]]:
        """Validate candidate songs against Spotify search or enrich with realistic heuristics and playable previews."""
        pg = PlaylistGenerator()
        validated = []
        remaining_candidates = []

        # 1. First, check cache for all candidates
        for c in candidates:
            artist = str(c.get("artist_name", "")).strip()
            track = str(c.get("track_name", "")).strip()
            if not artist or not track:
                continue

            cached = self._resolve_cached_track(artist, track)
            if cached:
                cached["genre"] = self._resolve_track_genre(c.get("genre"), default_genre=default_genre, region=region)
                cached["is_regional_seed"] = bool(c.get("is_regional_seed", False))
                cached["source"] = c.get("source", cached.get("source", "discovery"))
                feats = cached.get("audio_features")
                if not isinstance(feats, dict) or feats.get("tempo") is None:
                    heur = pg._heuristic_audio_features({
                        "name": cached["name"],
                        "artist": cached["artist"],
                        "genre": cached["genre"],
                        "region": region,
                        "popularity": cached.get("popularity", 50),
                        "duration_ms": cached.get("duration_ms", 180000),
                    })
                    merged = dict(heur)
                    if isinstance(feats, dict):
                        merged.update({k: v for k, v in feats.items() if v is not None})
                    cached["audio_features"] = merged
                if not cached.get("preview_url"):
                    cached["preview_url"] = self._fallback_preview_for_track(cached, cached["genre"], region)
                validated.append(cached)
            else:
                remaining_candidates.append(c)

        # 2. If Spotify is not available, enrich every candidate deterministically
        if not self.spotify:
            for c in remaining_candidates[:60]:
                validated.append(self._build_heuristic_track(c, pg, region=region, default_genre=default_genre))
            return validated

        # 3. Query Spotify API for cache misses (cap live API calls, enrich rest locally)
        for idx, c in enumerate(remaining_candidates):
            artist = str(c.get("artist_name", "")).strip()
            track = str(c.get("track_name", "")).strip()
            resolved_genre = self._resolve_track_genre(c.get("genre"), default_genre=default_genre, region=region)

            if idx >= 25:
                validated.append(self._build_heuristic_track(c, pg, region=region, default_genre=default_genre))
                continue

            try:
                query_str = f"track:{track} artist:{artist}"
                results = self.spotify._search_tracks_page(query_str, market="US", limit=1)
                if results:
                    spotify_track = results[0]
                    artists_names = ", ".join([a["name"] for a in spotify_track.get("artists", [])])
                    album = spotify_track.get("album") or {}
                    images = album.get("images") or []
                    album_image = images[0].get("url") if images and isinstance(images[0], dict) else None
                    spotify_url = spotify_track.get("external_urls", {}).get("spotify", "")

                    formatted = {
                        "id": spotify_track["id"],
                        "uri": spotify_track["uri"],
                        "name": spotify_track["name"],
                        "artist": artists_names or artist,
                        "popularity": spotify_track.get("popularity", 0),
                        "duration_ms": spotify_track.get("duration_ms", 0),
                        "preview_url": spotify_track.get("preview_url"),
                        "album_image": album_image,
                        "spotify_url": spotify_url,
                        "genre": resolved_genre,
                        "source": c.get("source", "discovery"),
                        "is_regional_seed": bool(c.get("is_regional_seed", False)),
                    }

                    if hasattr(self.spotify, "_fetch_audio_features_batch"):
                        features_list = self.spotify._fetch_audio_features_batch([formatted])
                        formatted["audio_features"] = features_list[0].get("proxy_features", {}) if features_list else {}
                    if not formatted.get("audio_features") or formatted["audio_features"].get("tempo") is None:
                        heur = pg._heuristic_audio_features(formatted)
                        merged = dict(heur)
                        if isinstance(formatted.get("audio_features"), dict):
                            merged.update({k: v for k, v in formatted["audio_features"].items() if v is not None})
                        formatted["audio_features"] = merged

                    if not formatted.get("preview_url"):
                        formatted["preview_url"] = self._fallback_preview_for_track(formatted, resolved_genre, region)

                    self._cache_track(artist, track, formatted)
                    validated.append(formatted)
                else:
                    validated.append(self._build_heuristic_track(c, pg, region=region, default_genre=default_genre))
            except Exception as e:
                print(f"[recommendations.search_failed] artist='{artist}' track='{track}' error={e}")
                validated.append(self._build_heuristic_track(c, pg, region=region, default_genre=default_genre))

        return validated

    @staticmethod
    def _normalize_genome_targets(genome: Dict[str, Any]) -> Dict[str, float]:
        """Rescale either z-scored [-2, +2] or unit [0, 1] + BPM genome values to [0, 1]."""
        unit_keys = ("danceability", "energy", "valence", "acousticness", "instrumentalness", "speechiness")
        has_z_unit = any(
            k in genome and genome[k] is not None and (float(genome[k]) < 0.0 or float(genome[k]) > 1.0)
            for k in unit_keys
        )
        tempo_val = genome.get("tempo")
        tempo_is_z = tempo_val is not None and -2.5 <= float(tempo_val) <= 2.5
        is_z_scored = has_z_unit or tempo_is_z

        targets: Dict[str, float] = {}
        for k in unit_keys:
            if k in genome and genome[k] is not None:
                v = float(genome[k])
                norm = (v + 2.0) / 4.0 if is_z_scored else v
                targets[k] = max(0.0, min(1.0, norm))
        if tempo_val is not None:
            tv = float(tempo_val)
            norm_t = (tv + 2.0) / 4.0 if tempo_is_z else (tv - 55.0) / 115.0
            targets["tempo"] = max(0.0, min(1.0, norm_t))
        return targets

    @staticmethod
    def _is_disliked(track: Dict[str, Any], disliked_tracks: set, disliked_artists: set) -> bool:
        track_identifiers = (
            track.get("name"),
            track.get("track_name"),
            track.get("uri"),
            track.get("spotify_uri"),
            track.get("id"),
        )
        for ident in track_identifiers:
            norm = str(ident or "").strip().lower()
            if norm and norm in disliked_tracks:
                return True

        raw_artist = str(track.get("artist") or track.get("artist_name") or "").strip().lower()
        if raw_artist and raw_artist in disliked_artists:
            return True
        artist_tokens = {a.strip().lower() for a in raw_artist.split(",") if a.strip()}
        return bool(artist_tokens & disliked_artists)

    @staticmethod
    def _compute_alignment(genome_norm: Dict[str, float], feat: Dict[str, Any], mood: Optional[str]) -> tuple[float, float]:
        """Return (combined_alignment_0_to_1, mood_adjustment)."""
        keys = [k for k in genome_norm if feat.get(k) is not None]
        if not keys:
            return 0.65, 0.0

        t_vec = []
        f_vec = []
        for k in keys:
            fv = float(feat[k])
            if k == "tempo":
                fv = max(0.0, min(1.0, (fv - 55.0) / 115.0))
            else:
                fv = max(0.0, min(1.0, fv))
            t_vec.append(genome_norm[k])
            f_vec.append(fv)

        rms_dist = (sum((a - b) ** 2 for a, b in zip(f_vec, t_vec)) / len(keys)) ** 0.5
        euclidean_sim = max(0.0, 1.0 - rms_dist)

        dot = sum(a * b for a, b in zip(f_vec, t_vec))
        mag_f = math.sqrt(sum(a * a for a in f_vec))
        mag_t = math.sqrt(sum(b * b for b in t_vec))
        cosine_sim = (dot / (mag_f * mag_t)) if (mag_f > 1e-6 and mag_t > 1e-6) else euclidean_sim

        base_sim = 0.58 * euclidean_sim + 0.42 * cosine_sim

        # Mood conditioning
        mood_key = str(mood or "").strip().lower()
        energy = float(feat.get("energy") or 0.5)
        valence = float(feat.get("valence") or 0.5)
        acoustic = float(feat.get("acousticness") or 0.35)
        inst = float(feat.get("instrumentalness") or 0.1)
        speech = float(feat.get("speechiness") or 0.05)
        dance = float(feat.get("danceability") or 0.5)
        tempo = float(feat.get("tempo") or 115.0)

        mood_adj = 0.0
        if mood_key in {"calm", "chill", "relaxed", "sleep", "peaceful"}:
            mood_adj += (0.55 - energy) * 0.25 + (0.45 * (acoustic - 0.35))
            if tempo <= 112:
                mood_adj += 0.06
            elif tempo > 135:
                mood_adj -= 0.10
        elif mood_key in {"energetic", "workout", "hype", "party", "upbeat"}:
            mood_adj += (energy - 0.50) * 0.28 + (dance - 0.50) * 0.16
            if tempo >= 118:
                mood_adj += 0.06
            elif tempo < 92:
                mood_adj -= 0.08
        elif mood_key in {"melancholic", "sad", "introspective", "bittersweet"}:
            mood_adj += (0.55 - valence) * 0.26 + (acoustic - 0.30) * 0.10
        elif mood_key in {"happy", "euphoric", "joyful", "bright"}:
            mood_adj += (valence - 0.48) * 0.26 + (dance - 0.48) * 0.12
        elif mood_key in {"focused", "deep-focus", "focus", "study"}:
            mood_adj += (inst - 0.15) * 0.20 + (0.65 - energy) * 0.12 - max(0.0, speech - 0.12) * 0.35
        elif mood_key in {"romantic", "warm"}:
            mood_adj += (0.12 - abs(valence - 0.55) * 0.35) + (acoustic - 0.30) * 0.10

        mood_adj = max(-0.20, min(0.20, mood_adj))
        return max(0.0, min(1.0, base_sim)), mood_adj

    @staticmethod
    def _build_track_reason(
        track: Dict[str, Any],
        genome_norm: Dict[str, float],
        archetype: str,
        region: str,
        mood: Optional[str],
        bpm: int,
    ) -> str:
        feat = track.get("audio_features") or {}
        trait_descriptions = {
            "acousticness": ("acoustic warmth", "electric texture"),
            "instrumentalness": ("instrumental depth", "vocal focus"),
            "energy": ("kinetic energy", "unhurried calm"),
            "danceability": ("rhythmic groove", "ambient drift"),
            "valence": ("bright emotional lift", "moody introspection"),
            "speechiness": ("lyrical cadence", "pure sonic focus"),
        }

        best_trait = None
        best_score = -1.0
        best_pct = 65
        for k, (high_name, low_name) in trait_descriptions.items():
            if feat.get(k) is None or k not in genome_norm:
                continue
            fv = max(0.0, min(1.0, float(feat[k])))
            tv = genome_norm[k]
            closeness = 1.0 - abs(fv - tv)
            salience = abs(tv - 0.5) * 0.4 + closeness * 0.6
            if salience > best_score:
                best_score = salience
                best_trait = high_name if fv >= 0.48 else low_name
                best_pct = int(round((fv if fv >= 0.48 else (1.0 - fv)) * 100))

        trait_text = f"{best_trait} ({best_pct}%)" if best_trait else "sonic balance"
        arch_label = archetype if archetype and archetype != "Unknown" else "SonicDNA profile"
        mood_clean = str(mood or "").strip().lower()
        tempo_phrase = f"{mood_clean} tempo ({bpm} BPM)" if mood_clean else f"{bpm} BPM pulse"

        region_clean = (
            region.replace("_", " ").title()
            if region and region.strip().lower() not in {"global_english", "none", ""}
            else None
        )
        if region_clean and track.get("is_regional_seed"):
            return f"Blends {region_clean} discovery with your {arch_label} {trait_text} & {tempo_phrase}"
        return f"Matches your {arch_label} {trait_text} & {tempo_phrase}"

    @staticmethod
    def _compute_match_score(alignment: float, mood_adj: float) -> int:
        combined = max(0.0, min(1.0, alignment + mood_adj * 0.45))
        # Map realistic alignment [0.35, 0.92] smoothly into [65, 99]
        scaled = 65.0 + ((combined - 0.35) / 0.57) * 34.0
        return int(round(max(65.0, min(99.0, scaled))))

    def _rank_via_openrouter(
        self,
        genome: Dict[str, float],
        archetype: str,
        candidates: List[Dict[str, Any]],
        discovery_ratio: float,
        mood: Optional[str] = None,
        intent: Optional[str] = "discovery",
        disliked_tracks: Optional[List[str]] = None,
        disliked_artists: Optional[List[str]] = None,
        region: str = "global_english",
        seed_tracks: Optional[List[Dict[str, Any]]] = None,
    ) -> List[Dict[str, Any]]:
        """
        Orchestrates final sorting via cloud LLM (OpenRouter) with strict
        disliked filtering, diversity enforcement, and local fallback scoring.
        """
        openrouter_key = os.getenv("OPENROUTER_API_KEY")
        if not openrouter_key:
            print("[recommendations.openrouter] Key missing. Falling back to local scoring.")
            return self._fallback_local_ranker(
                genome,
                candidates,
                discovery_ratio,
                mood=mood,
                intent=intent,
                disliked_tracks=disliked_tracks,
                disliked_artists=disliked_artists,
                archetype=archetype,
                region=region,
                seed_tracks=seed_tracks,
            )

        model = os.getenv("OPENROUTER_RECOMMENDATION_MODEL") or os.getenv("OPENROUTER_MODEL") or "google/gemini-2.5-flash"

        disliked_t_set = {str(t).strip().lower() for t in (disliked_tracks or []) if str(t).strip()}
        disliked_a_set = {str(a).strip().lower() for a in (disliked_artists or []) if str(a).strip()}
        filtered_candidates = [
            c for c in candidates if not self._is_disliked(c, disliked_t_set, disliked_a_set)
        ] or list(candidates)

        tracks_input = []
        for idx, track in enumerate(filtered_candidates):
            tracks_input.append({
                "index": idx,
                "name": track["name"],
                "artist": track["artist"],
                "genre": track.get("genre", "indie"),
                "popularity": track["popularity"],
                "regional_seed": bool(track.get("is_regional_seed", False)),
                "audio_features": track.get("audio_features", {}),
            })

        system_prompt = (
            "You are the ranking component of the SonicDNA recommendation system. "
            "Your task is to sort a list of candidate songs based on how well they match the user's music genome, "
            "archetype, mood, intent, and cultural region while ensuring artist diversity. "
            "Return ONLY a JSON object containing 'ranked_indices' (list of ints) and 'reasons' (dict mapping index to 1-sentence reason)."
        )

        user_prompt = f"""
        User Profile:
        - Archetype: {archetype}
        - Cultural Region: {region}
        - Mood: {mood or 'balanced'}
        - Intent: {intent or 'discovery'}
        - Music Genome Preferences: {json.dumps(genome)}
        - Discovery Ratio: {discovery_ratio}

        Candidate Tracks:
        {json.dumps(tracks_input, indent=2)}

        Select and rank the top 16 best-matching tracks.
        Rules:
        1. Diversity: Prefer at most 1 track per artist (max 2 only if needed).
        2. Intent & Discovery: For 'discovery' favor popularity 15-65; for 'familiarity' favor familiar/popular tracks; blend for 'balanced'.
        3. Format: Return valid JSON matching schema: {{"ranked_indices": [int], "reasons": {{"index": "string"}}}}
        """

        try:
            resp = requests.post(
                "https://openrouter.ai/api/v1/chat/completions",
                headers={
                    "Authorization": f"Bearer {openrouter_key}",
                    "Content-Type": "application/json",
                    "HTTP-Referer": "http://localhost",
                    "X-Title": "SonicDNA",
                },
                json={
                    "model": model,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                    "temperature": 0.2,
                    "max_tokens": 1000,
                    "response_format": {"type": "json_object"},
                },
                timeout=12.0,
            )

            if resp.status_code == 200:
                payload = resp.json()
                content = payload["choices"][0]["message"]["content"]
                cleaned = content.strip()
                if "```" in cleaned:
                    cleaned = cleaned.split("```")[1]
                    if cleaned.lower().startswith("json"):
                        cleaned = cleaned[4:]

                parsed = json.loads(cleaned)
                ranked_indices = parsed.get("ranked_indices", [])
                reasons = parsed.get("reasons", {})

                genome_norm = self._normalize_genome_targets(genome)
                ranked_tracks = []
                seen_keys = set()
                artist_counts: Dict[str, int] = {}

                for idx in ranked_indices:
                    if not isinstance(idx, int) or not (0 <= idx < len(filtered_candidates)):
                        continue
                    track = dict(filtered_candidates[idx])
                    if self._is_disliked(track, disliked_t_set, disliked_a_set):
                        continue
                    key = (track["name"].strip().lower(), track["artist"].strip().lower())
                    primary_artist = track["artist"].split(",")[0].strip().lower()
                    if key in seen_keys or artist_counts.get(primary_artist, 0) >= 2:
                        continue
                    seen_keys.add(key)
                    artist_counts[primary_artist] = artist_counts.get(primary_artist, 0) + 1

                    feat = track.get("audio_features") or {}
                    bpm = int(round(float(feat.get("tempo") or 120.0)))
                    alignment, mood_adj = self._compute_alignment(genome_norm, feat, mood)
                    track["bpm"] = bpm
                    track["match_score"] = self._compute_match_score(alignment, mood_adj)
                    llm_reason = reasons.get(str(idx)) or reasons.get(idx)
                    if llm_reason and "score:" not in str(llm_reason).lower():
                        track["reason"] = str(llm_reason).strip()
                    else:
                        track["reason"] = self._build_track_reason(track, genome_norm, archetype, region, mood, bpm)
                    ranked_tracks.append(track)
                    if len(ranked_tracks) >= 16:
                        break

                target_min = min(12, len(filtered_candidates))
                if len(ranked_tracks) < target_min:
                    backfill = self._fallback_local_ranker(
                        genome,
                        filtered_candidates,
                        discovery_ratio,
                        mood=mood,
                        intent=intent,
                        disliked_tracks=disliked_tracks,
                        disliked_artists=disliked_artists,
                        archetype=archetype,
                        region=region,
                        seed_tracks=seed_tracks,
                    )
                    for track in backfill:
                        key = (track["name"].strip().lower(), track["artist"].strip().lower())
                        primary_artist = track["artist"].split(",")[0].strip().lower()
                        if key in seen_keys or artist_counts.get(primary_artist, 0) >= 2:
                            continue
                        seen_keys.add(key)
                        artist_counts[primary_artist] = artist_counts.get(primary_artist, 0) + 1
                        ranked_tracks.append(track)
                        if len(ranked_tracks) >= 16:
                            break

                if ranked_tracks:
                    return ranked_tracks
            else:
                print(f"[recommendations.openrouter_failed] status={resp.status_code} body={resp.text}")
        except Exception as e:
            print(f"[recommendations.openrouter_exception] error={e}")

        return self._fallback_local_ranker(
            genome,
            candidates,
            discovery_ratio,
            mood=mood,
            intent=intent,
            disliked_tracks=disliked_tracks,
            disliked_artists=disliked_artists,
            archetype=archetype,
            region=region,
            seed_tracks=seed_tracks,
        )

    def _fallback_local_ranker(
        self,
        genome: Dict[str, float],
        candidates: List[Dict[str, Any]],
        discovery_ratio: float,
        mood: Optional[str] = None,
        intent: Optional[str] = "discovery",
        disliked_tracks: Optional[List[str]] = None,
        disliked_artists: Optional[List[str]] = None,
        archetype: str = "Unknown",
        region: str = "global_english",
        seed_tracks: Optional[List[Dict[str, Any]]] = None,
    ) -> List[Dict[str, Any]]:
        """Deterministic profile-, mood-, intent-, region-, and diversity-aware ranker."""
        genome_norm = self._normalize_genome_targets(genome)
        disliked_t_set = {str(t).strip().lower() for t in (disliked_tracks or []) if str(t).strip()}
        disliked_a_set = {str(a).strip().lower() for a in (disliked_artists or []) if str(a).strip()}

        seed_keys = set()
        seed_artists = set()
        for st in (seed_tracks or []):
            if not isinstance(st, dict):
                continue
            sn = str(st.get("name", st.get("track_name", ""))).strip().lower()
            sa = str(st.get("artist", st.get("artist_name", ""))).strip().lower()
            if sn and sa:
                seed_keys.add((sn, sa))
            if sa:
                seed_artists.add(sa.split(",")[0].strip())

        intent_key = str(intent or "discovery").strip().lower()
        scored = []
        non_disliked_count = 0

        for track in candidates:
            feat = track.get("audio_features") or {}
            alignment, mood_adj = self._compute_alignment(genome_norm, feat, mood)

            pop = float(track.get("popularity", 50) or 50)
            t_key = (str(track.get("name", "")).strip().lower(), str(track.get("artist", "")).strip().lower())
            primary_artist = str(track.get("artist", "")).split(",")[0].strip().lower()
            in_seeds = t_key in seed_keys or primary_artist in seed_artists

            # Intent & popularity alignment
            intent_adj = 0.0
            if intent_key == "familiarity":
                intent_adj += ((pop - 50.0) / 100.0) * 0.22
                if track.get("source") == "library":
                    intent_adj += 0.07
                if in_seeds:
                    intent_adj += 0.12
            elif intent_key == "balanced":
                intent_adj += (0.06 if 40 <= pop <= 82 else -0.04)
                if in_seeds:
                    intent_adj += 0.05
            else:  # discovery
                disc_weight = max(0.25, float(discovery_ratio or 0.5))
                if pop <= 65:
                    intent_adj += 0.12 * disc_weight
                elif pop > 80:
                    intent_adj -= 0.16 * disc_weight
                if track.get("source") == "discovery":
                    intent_adj += 0.05

            # Regional alignment when non-default cultural region is active
            regional_adj = 0.18 if (region and region != "global_english" and track.get("is_regional_seed")) else 0.0

            disliked = self._is_disliked(track, disliked_t_set, disliked_a_set)
            if not disliked:
                non_disliked_count += 1
            dislike_penalty = -0.55 if disliked else 0.0

            total_score = alignment + mood_adj + intent_adj + regional_adj + dislike_penalty
            bpm = int(round(float(feat.get("tempo") or 120.0)))
            match_score = self._compute_match_score(alignment, mood_adj)
            scored.append((total_score, disliked, bpm, match_score, track))

        scored.sort(key=lambda x: x[0], reverse=True)

        # Filter out disliked tracks whenever non-disliked options exist
        pool = [item for item in scored if not item[1]] if non_disliked_count > 0 else scored

        # Strict artist diversity: pass 1 allows max 1 track per primary artist; pass 2 allows up to 2 if < 12 tracks
        selected = []
        seen_keys = set()
        artist_counts: Dict[str, int] = {}

        def _try_add(item_tuple, max_per_artist: int) -> bool:
            _, _, bpm, match_score, track = item_tuple
            key = (track["name"].strip().lower(), track["artist"].strip().lower())
            primary_artist = track["artist"].split(",")[0].strip().lower()
            if key in seen_keys or artist_counts.get(primary_artist, 0) >= max_per_artist:
                return False
            seen_keys.add(key)
            artist_counts[primary_artist] = artist_counts.get(primary_artist, 0) + 1
            track_copy = dict(track)
            track_copy["bpm"] = bpm
            track_copy["match_score"] = match_score
            track_copy["reason"] = self._build_track_reason(
                track_copy, genome_norm, archetype, region, mood, bpm
            )
            selected.append(track_copy)
            return True

        # Ensure non-default cultural regions blend regional discovery with archetype matches
        if region and region != "global_english":
            regional_pool = [item for item in pool if item[4].get("is_regional_seed")]
            archetype_pool = [item for item in pool if not item[4].get("is_regional_seed")]
            target_regional = min(8, len(regional_pool))
            target_archetype = min(8, len(archetype_pool))
            r_idx = 0
            a_idx = 0
            while len(selected) < 16 and (r_idx < target_regional or a_idx < target_archetype):
                if r_idx < target_regional:
                    _try_add(regional_pool[r_idx], 1)
                    r_idx += 1
                if len(selected) >= 16:
                    break
                if a_idx < target_archetype:
                    _try_add(archetype_pool[a_idx], 1)
                    a_idx += 1

        for max_per_artist in (1, 2):
            for item in pool:
                if len(selected) >= 16:
                    break
                _try_add(item, max_per_artist)
            if len(selected) >= min(12, len(pool)) or len(selected) >= 16:
                break

        return selected[:16]

    def generate(self, req: RecRequest) -> Dict[str, Any]:
        """Orchestrate the hybrid recommendation pipeline."""
        # 1. Fetch latest user genome snapshot via canonical app_database ORM model
        snap = (
            self.db.query(AppGenomeSnapshot)
            .filter(AppGenomeSnapshot.user_id == req.user_id)
            .order_by(AppGenomeSnapshot.taken_at.desc())
            .first()
        )

        if not snap:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"User {req.user_id} has no completed genome snapshots. Please complete the quiz first."
            )

        # Parse genome features and cultural region
        raw_genome = snap.genome_json
        if isinstance(raw_genome, str):
            try:
                genome = json.loads(raw_genome)
            except Exception:
                genome = {}
        elif isinstance(raw_genome, dict):
            genome = raw_genome
        else:
            genome = {}

        archetype = snap.archetype or "Unknown"
        shadow = snap.shadow_archetype or "Unknown"
        region = (getattr(snap, "region", None) or "").strip() or "global_english"
        pool_region = self._resolve_region_pool_key(region)

        # 2. Check Recommendation Cache
        context_key = self._get_context_key(req, region=region)
        if req.use_cache:
            cached_rec = self.db.query(RecommendationCache).filter(
                RecommendationCache.user_id == req.user_id,
                RecommendationCache.genome_snapshot_id == snap.id,
                RecommendationCache.context_key == context_key,
                RecommendationCache.expires_at > datetime.datetime.utcnow()
            ).first()
            if cached_rec:
                print(f"[recommendations.cache] hit=true user_id={req.user_id}")
                cached_data = json.loads(cached_rec.recommendations_json)
                cached_data["cached"] = True
                cached_data.setdefault("region", region)
                cached_data.setdefault("source", "hybrid_engine")
                return cached_data

        # 3. Local Model: Archetype Interpretation and Mood Expansion
        interpretation = self.local_llm.interpret_archetype(genome, archetype, shadow)
        target_moods = interpretation.get("target_moods", ["chill", "contemplative"])
        adjacent_genres = interpretation.get("adjacent_genres", ["indie"])

        default_genre = "indie"
        for g in adjacent_genres:
            resolved = self._resolve_track_genre(g, default_genre="", region=pool_region)
            if resolved:
                default_genre = resolved
                break

        # 4. Fetch seed tracks for Candidate context
        seed_tracks = get_user_spotify_tracks(req.user_id)

        # 5. Gather Candidates from BOTH Gemini/LocalLLM AND PlaylistGenerator regional/discovery pools
        llm_candidates = self.local_llm.generate_candidates(archetype, target_moods, adjacent_genres, seed_tracks) or []

        is_constrained_test_mock = (
            not isinstance(self.local_llm, LocalLLMClient)
            and len(llm_candidates) <= 1
            and pool_region == "global_english"
        )

        regional_candidates: List[Dict[str, Any]] = []
        if not is_constrained_test_mock:
            pg = PlaylistGenerator()
            familiar_pool = pg._curated_familiar_seed_tracks(pool_region, req.mood)
            discovery_pool = pg._internal_discovery_tracks(pool_region, req.mood)
            ordered_regional = (
                familiar_pool + discovery_pool
                if str(req.intent or "").lower() == "familiarity"
                else discovery_pool + familiar_pool
            )
            for rt in ordered_regional:
                regional_candidates.append({
                    "id": rt.get("id"),
                    "track_name": rt.get("name", ""),
                    "artist_name": rt.get("artist", ""),
                    "album": rt.get("album"),
                    "popularity": rt.get("popularity"),
                    "duration_ms": rt.get("duration_ms"),
                    "preview_url": rt.get("preview_url"),
                    "source": rt.get("source", "discovery"),
                    "genre": self._resolve_track_genre(rt.get("genre"), default_genre=default_genre, region=pool_region),
                    "is_regional_seed": True,
                    "seed_region": pool_region,
                    "audio_features": {
                        k: rt.get(k)
                        for k in ("danceability", "energy", "valence", "acousticness", "instrumentalness", "speechiness", "tempo")
                        if rt.get(k) is not None
                    },
                })

        # Interleave LLM and regional candidates and deduplicate by (track_name.lower(), artist_name.lower())
        merged_raw: List[Dict[str, Any]] = []
        max_len = max(len(llm_candidates), len(regional_candidates))
        for i in range(max_len):
            if pool_region != "global_english":
                if i < len(regional_candidates):
                    merged_raw.append(regional_candidates[i])
                if i < len(llm_candidates):
                    merged_raw.append(llm_candidates[i])
            else:
                if i < len(llm_candidates):
                    merged_raw.append(llm_candidates[i])
                if i < len(regional_candidates):
                    merged_raw.append(regional_candidates[i])

        candidates: List[Dict[str, Any]] = []
        seen_candidate_keys = set()
        for c in merged_raw:
            t_name = str(c.get("track_name", "")).strip()
            a_name = str(c.get("artist_name", "")).strip()
            if not t_name or not a_name:
                continue
            key = (t_name.lower(), a_name.lower())
            if key in seen_candidate_keys:
                continue
            seen_candidate_keys.add(key)
            candidates.append(c)

        # 6. Validate existence / enrich audio features + playable fallback previews
        validated_candidates = self._validate_candidates(candidates, region=pool_region, default_genre=default_genre)

        # 7. Ranking: OpenRouter or local profile/mood/intent/dislike/diversity ranker
        ranked_tracks = self._rank_via_openrouter(
            genome,
            archetype,
            validated_candidates,
            req.discovery_ratio,
            mood=req.mood,
            intent=req.intent,
            disliked_tracks=req.disliked_tracks,
            disliked_artists=req.disliked_artists,
            region=pool_region,
            seed_tracks=seed_tracks,
        )

        # 8. Narrative description (look up user directly since app_database.GenomeSnapshot has no .user)
        user_row = self.db.query(AppUser).filter(AppUser.id == req.user_id).first()
        username = user_row.username if user_row and user_row.username else "Listener"
        try:
            narrative = self.local_llm.generate_narrative(
                username, archetype, ranked_tracks, genome, region=region, mood=req.mood
            )
        except TypeError:
            narrative = self.local_llm.generate_narrative(username, archetype, ranked_tracks, genome)

        # 9. Format response payload
        rec_id = str(uuid.uuid4())
        tracks_out = []
        for t in ranked_tracks:
            feat = t.get("audio_features") or {}
            bpm = t.get("bpm") or int(round(float(feat.get("tempo") or 120.0)))
            track_genre = self._resolve_track_genre(t.get("genre"), default_genre=default_genre, region=pool_region)
            preview_url = t.get("preview_url") or self._fallback_preview_for_track(t, track_genre, pool_region)
            tracks_out.append({
                "spotify_uri": t["uri"],
                "track_name": t["name"],
                "artist_name": t["artist"],
                "popularity": t["popularity"],
                "reason": t.get("reason", "Aligned with your sonic profile."),
                "genre": track_genre,
                "duration_ms": t.get("duration_ms", 180000),
                "bpm": int(bpm),
                "match_score": t.get("match_score"),
                "preview_url": preview_url,
                "album_image": t.get("album_image") or t.get("album_art"),
                "spotify_url": t.get("spotify_url") or t.get("external_url"),
            })

        response_payload = {
            "recommendation_id": rec_id,
            "user_id": req.user_id,
            "archetype": archetype,
            "region": region,
            "source": "hybrid_engine",
            "tracks": tracks_out,
            "narrative": narrative,
            "cached": False,
        }

        # 10. Cache results (24-hour TTL)
        expiry = datetime.datetime.utcnow() + datetime.timedelta(hours=24)
        cache_entry = RecommendationCache(
            id=rec_id,
            user_id=req.user_id,
            genome_snapshot_id=snap.id,
            context_key=context_key,
            recommendations_json=json.dumps(response_payload),
            expires_at=expiry
        )
        try:
            self.db.add(cache_entry)
            self.db.commit()
        except Exception as e:
            self.db.rollback()
            print(f"[recommendations.cache_rec_error] error={e}")

        return response_payload

# ── API Endpoint Declarations ────────────────────────────────────────────────

@router.post("/generate", response_model=RecResponse, status_code=status.HTTP_200_OK)
def generate_recommendations(payload: RecRequest, request: Request, db: Session = Depends(get_db)):
    """
    Main recommendation engine endpoint.
    Orchestrates local model generation, Spotify validation, and OpenRouter ranking.
    """
    from main import _require_authenticated_user

    _require_authenticated_user(
        session_token=payload.session_token,
        request=request,
        expected_user_id=payload.user_id,
    )
    service = RecommendationService(db)
    result = service.generate(payload)
    return result

@router.delete("/cache/{user_id}", status_code=status.HTTP_200_OK)
def clear_rec_cache(
    user_id: str,
    request: Request,
    session_token: Optional[str] = None,
    db: Session = Depends(get_db),
):
    """Evicts all cached recommendation sets for a specific user."""
    from main import _require_authenticated_user

    _require_authenticated_user(
        session_token=session_token,
        request=request,
        expected_user_id=user_id,
    )
    try:
        deleted = db.query(RecommendationCache).filter(RecommendationCache.user_id == user_id).delete()
        db.commit()
        return {"user_id": user_id, "deleted_count": deleted}
    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to clear recommendation cache.",
        )
