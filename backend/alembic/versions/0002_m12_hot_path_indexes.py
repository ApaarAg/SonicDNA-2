"""M12 hot-path composite indexes for core user queries.

Revision ID: 0002_m12_hot_path_indexes
Revises: 0001_m12_baseline_schema
Create Date: 2026-12-27 00:01:00.000000
"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
from sqlalchemy import inspect

# revision identifiers, used by Alembic.
revision: str = "0002_m12_hot_path_indexes"
down_revision: Union[str, Sequence[str], None] = "0001_m12_baseline_schema"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_HOT_PATH_INDEXES: tuple[tuple[str, str, list[str]], ...] = (
    ("ix_genome_snapshots_user_created", "genome_snapshots", ["user_id", "created_at"]),
    ("ix_feedback_events_user_created", "preference_feedback_events", ["user_id", "created_at"]),
    ("ix_assessment_sessions_user_status", "assessment_sessions", ["user_id", "status"]),
    ("ix_generated_playlists_user_updated", "generated_playlists", ["user_id", "updated_at"]),
    ("ix_profile_versions_user_active", "profile_versions", ["user_id", "is_active"]),
    ("ix_taste_drift_user_recorded", "taste_drift_snapshots", ["user_id", "recorded_at"]),
)


def _existing_indexes(inspector, table_name: str) -> set[str]:
    if not inspector.has_table(table_name):
        return set()
    return {idx["name"] for idx in inspector.get_indexes(table_name) if idx.get("name")}


def upgrade() -> None:
    bind = op.get_bind()
    inspector = inspect(bind)
    for index_name, table_name, columns in _HOT_PATH_INDEXES:
        if not inspector.has_table(table_name):
            continue
        table_cols = {c["name"] for c in inspector.get_columns(table_name)}
        if not set(columns).issubset(table_cols):
            continue
        if index_name not in _existing_indexes(inspector, table_name):
            op.create_index(index_name, table_name, columns, unique=False)


def downgrade() -> None:
    bind = op.get_bind()
    inspector = inspect(bind)
    for index_name, table_name, _columns in reversed(_HOT_PATH_INDEXES):
        if index_name in _existing_indexes(inspector, table_name):
            op.drop_index(index_name, table_name=table_name)
