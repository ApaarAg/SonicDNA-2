import json
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import app_database
import email_scheduler
from app_database import EmailQueue, GenomeSnapshot, User
from email_scheduler import trigger_recalibration_reminders
from genome_evolution import get_timeline


def _utcnow_naive() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def test_evolution_scheduler(tmp_path, monkeypatch):
    db_path = tmp_path / "test_evolution.db"
    test_engine = create_engine(
        f"sqlite:///{db_path.as_posix()}",
        connect_args={"check_same_thread": False},
        pool_pre_ping=True,
    )
    TestSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)

    monkeypatch.setattr(app_database, "engine", test_engine)
    monkeypatch.setattr(app_database, "SessionLocal", TestSessionLocal)
    monkeypatch.setattr(email_scheduler, "SessionLocal", TestSessionLocal)

    try:
        app_database.migrate_database()

        email = "listener@example.com"
        now = _utcnow_naive()

        with TestSessionLocal() as db:
            user = User(
                id="1001",
                email=email,
                display_name="Test Listener",
                archetype="Sonic Explorer",
                created_at=now - timedelta(days=60),
            )
            db.add(user)
            db.commit()
            db.refresh(user)

            for i in range(3):
                days_ago = 45 - (i * 15)
                snapshot = GenomeSnapshot(
                    id=str(uuid.uuid4()),
                    user_id=user.id,
                    taken_at=now - timedelta(days=days_ago),
                    genome=json.dumps({"energy": 0.5 + i * 0.1, "valence": 0.6 - i * 0.05}),
                    archetype_name="Sonic Explorer" if i == 0 else "Midnight Drifter",
                )
                db.add(snapshot)
            db.commit()

            user_id_str = str(user.id)

        from starlette.requests import Request
        import main

        token = main.make_session_token(user_id_str)
        fake_req = Request(
            {
                "type": "http",
                "method": "GET",
                "path": f"/evolution/timeline/{user_id_str}",
                "headers": [(b"authorization", f"Bearer {token}".encode("utf-8"))],
                "query_string": b"",
            }
        )

        with TestSessionLocal() as db:
            timeline = get_timeline(
                user_id_str,
                fake_req,
                since=None,
                until=None,
                downsample=None,
                db=db,
            )
            assert timeline.total_snapshots == 3

        result = trigger_recalibration_reminders(
            min_days_since_calibration=7,
            force=True,
            limit=5,
        )
        assert isinstance(result, dict)

        with TestSessionLocal() as db:
            emails = db.query(EmailQueue).filter(EmailQueue.user_id == user_id_str).all()
            assert len(emails) >= 1
    finally:
        test_engine.dispose()
