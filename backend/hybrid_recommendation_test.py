import os
import sys
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

sys.path.insert(0, os.path.dirname(__file__))

import main
from app_database import Base, get_db
from genome_evolution import GenomeSnapshot, User
from independent_catalog import PROVENANCE_TAG as INDEPENDENT_PROVENANCE_TAG
from models.recommendation_models import LocalModelConfig

from sqlalchemy.ext.compiler import compiles

try:
    from sqlalchemy.dialects.mssql import UNIQUEIDENTIFIER

    @compiles(UNIQUEIDENTIFIER, "sqlite")
    def compile_uniqueidentifier(element, compiler, **kw):
        return "VARCHAR(36)"

    def safe_bind_processor(self, dialect):
        def process(value):
            if value is None:
                return None
            if hasattr(value, "hex"):
                return str(value)
            return str(value)

        return process

    UNIQUEIDENTIFIER.bind_processor = safe_bind_processor

    def safe_result_processor(self, dialect, coltype):
        def process(value):
            if value is None:
                return None
            try:
                import uuid

                return uuid.UUID(value)
            except ValueError:
                return str(value)

        return process

    UNIQUEIDENTIFIER.result_processor = safe_result_processor
except ImportError:
    pass


TEST_DB_URL = "sqlite:///:memory:"
engine = create_engine(
    TEST_DB_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture(scope="module", autouse=True)
def setup_db():
    mp = pytest.MonkeyPatch()
    mp.setattr(main, "get_user_by_id", lambda uid: {"id": uid} if uid == "test-user-id" else None)
    main.app.dependency_overrides[get_db] = override_get_db
    Base.metadata.create_all(bind=engine)

    db = TestingSessionLocal()
    user = User(id="test-user-id", username="Test User", email="test@example.com")
    db.add(user)
    db.commit()

    snapshot = GenomeSnapshot(
        id="test-snapshot-id",
        user_id="test-user-id",
        archetype="curator",
        shadow_archetype="rebel",
        genome_data='{"danceability": 0.8, "energy": 0.7, "valence": 0.6, "acousticness": 0.2, "instrumentalness": 0.1, "speechiness": 0.05, "tempo": 120.0}',
    )
    db.add(snapshot)

    db.add(LocalModelConfig(task_name="archetype", model_name="llama3.1:8b", temperature=0.7, max_tokens=768))
    db.add(LocalModelConfig(task_name="candidates", model_name="qwen2.5:8b", temperature=0.85, max_tokens=1024))
    db.add(LocalModelConfig(task_name="narrative", model_name="llama3.1:8b", temperature=0.7, max_tokens=768))

    db.commit()
    db.close()

    try:
        yield
    finally:
        main.app.dependency_overrides.clear()
        mp.undo()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_generate_recommendations_workflow():
    client = TestClient(main.app)
    token = main.make_session_token("test-user-id")

    payload = {
        "user_id": "test-user-id",
        "session_token": token,
        "mood": "chill",
        "intent": "discovery",
        "discovery_ratio": 0.7,
        "exploration_ratio": 0.1,
        "use_cache": True,
    }

    resp = client.post("/recommendations/generate", json=payload)
    assert resp.status_code == 200
    data = resp.json()

    assert data["user_id"] == "test-user-id"
    assert data["archetype"] == "curator"
    assert len(data["tracks"]) > 0
    assert not data["cached"]
    rec_id = data["recommendation_id"]

    # Second call hits DB RecommendationCache
    resp2 = client.post("/recommendations/generate", json=payload)
    assert resp2.status_code == 200
    data2 = resp2.json()
    assert data2["cached"]
    assert data2["recommendation_id"] == rec_id


def test_recommendation_cache_clear():
    client = TestClient(main.app)
    token = main.make_session_token("test-user-id")

    payload = {
        "user_id": "test-user-id",
        "session_token": token,
        "mood": "chill",
        "intent": "discovery",
        "use_cache": True,
    }

    client.post("/recommendations/generate", json=payload)

    clear_resp = client.delete(
        "/recommendations/cache/test-user-id",
        params={"session_token": token},
    )
    assert clear_resp.status_code == 200
    assert clear_resp.json()["deleted_count"] > 0

    resp = client.post("/recommendations/generate", json=payload)
    assert resp.status_code == 200
    data = resp.json()
    assert not data["cached"]


def test_m6_independent_catalog_provenance_and_zero_spotify_leakage():
    client = TestClient(main.app)
    token = main.make_session_token("test-user-id")

    resp = client.post(
        "/recommendations/generate",
        json={
            "user_id": "test-user-id",
            "session_token": token,
            "mood": "deep-focus",
            "mode": "adjacent_discovery",
            "use_cache": False,
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["mode"] == "adjacent_discovery"
    tracks = data["tracks"]
    assert len(tracks) >= 8

    allowed_provenances = {
        INDEPENDENT_PROVENANCE_TAG,
        "internet_archive_verified_cc",
        "sonicdna_original_catalog_v2",
        "playlist_generator_regional_pool",
        "archetype_offline_pool",
        "sonicdna_curated_pool",
    }

    for track in tracks:
        assert track.get("provenance") in allowed_provenances, f"Unexpected provenance: {track.get('provenance')}"
        serialized = str(track).lower()
        assert "spotify.com" not in serialized
        assert "spotify:track:" not in serialized
        assert not str(track.get("spotify_uri") or "").lower().startswith("spotify:track:")
        assert track.get("spotify_url") is None
