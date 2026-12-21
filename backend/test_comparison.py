import uuid
import json
from app_database import SessionLocal, User, GenomeSnapshot, GenomeComparison, migrate_database


def test_comparison():
    migrate_database()
    u1_id = str(uuid.uuid4())
    u2_id = str(uuid.uuid4())
    snap1_id = str(uuid.uuid4())
    snap2_id = str(uuid.uuid4())

    try:
        with SessionLocal() as db:
            u1 = User(id=u1_id, display_name="Test User A")
            db.add(u1)
            snap1 = GenomeSnapshot(
                id=snap1_id,
                user_id=u1_id,
                genome=json.dumps({"energy": 0.8, "valence": 0.8}),
                archetype_name="Neon Dreamer",
            )
            db.add(snap1)

            u2 = User(id=u2_id, display_name="Test User B")
            db.add(u2)
            snap2 = GenomeSnapshot(
                id=snap2_id,
                user_id=u2_id,
                genome=json.dumps({"energy": 0.9, "valence": 0.7}),
                archetype_name="Sonic Explorer",
            )
            db.add(snap2)

            db.commit()

        from main import compare_internal

        result = compare_internal(u1_id, u2_id)

        assert isinstance(result, dict)
        assert isinstance(result["score"], (int, float))
        assert 0 <= result["score"] <= 100
        assert isinstance(result["tier"], dict) and result["tier"].get("tier")
        assert isinstance(result["genome_similarity"], (int, float))
        assert 0 <= result["genome_similarity"] <= 100
        assert isinstance(result["archetype_chemistry"], (int, float))
        assert 0 <= result["archetype_chemistry"] <= 100
        assert isinstance(result["pairing"], dict)
        assert result["pairing"].get("user_a") == "Neon Dreamer"
        assert result["pairing"].get("user_b") == "Sonic Explorer"
        assert isinstance(result["users"], dict)
        assert result["users"].get("user_a") == "Test User A"
        assert result["users"].get("user_b") == "Test User B"
    finally:
        with SessionLocal() as db:
            db.query(GenomeComparison).filter(
                (GenomeComparison.user_a_id.in_([u1_id, u2_id]))
                | (GenomeComparison.user_b_id.in_([u1_id, u2_id]))
            ).delete(synchronize_session=False)
            db.query(GenomeSnapshot).filter(
                GenomeSnapshot.id.in_([snap1_id, snap2_id])
            ).delete(synchronize_session=False)
            db.query(User).filter(
                User.id.in_([u1_id, u2_id])
            ).delete(synchronize_session=False)
            db.commit()

if __name__ == "__main__":
    test_comparison()
