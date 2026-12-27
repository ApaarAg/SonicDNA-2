"""M12 baseline schema creation and pre-M12 column synchronization.

Revision ID: 0001_m12_baseline_schema
Revises:
Create Date: 2026-12-27 00:00:00.000000
"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

import app_database

# revision identifiers, used by Alembic.
revision: str = "0001_m12_baseline_schema"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# Legacy columns that may be missing on pre-M12 databases where tables already exist
_LEGACY_COLUMN_PATCHES: tuple[tuple[str, str, sa.types.TypeEngine, object], ...] = (
    ("users", "password_hash", sa.String(255), None),
    ("users", "token_version", sa.Integer(), sa.text("1")),
    ("assessment_sessions", "skipped_count", sa.Integer(), sa.text("0")),
    ("assessment_sessions", "completed_at", sa.DateTime(), None),
    ("assessment_events", "is_replay", sa.Boolean(), sa.text("false")),
    ("profile_versions", "region", sa.String(100), sa.text("'global_english'")),
    ("profile_versions", "is_active", sa.Boolean(), sa.text("true")),
    ("preference_feedback_events", "context_tag", sa.String(100), None),
    ("preference_feedback_events", "track_features_json", sa.Text(), None),
    ("generated_playlists", "updated_at", sa.DateTime(), None),
    ("generated_playlists", "source_type", sa.String(64), sa.text("'adaptive_dna'")),
    ("generated_playlists", "energy_curve", sa.String(64), sa.text("'steady'")),
    ("generated_playlists", "mood", sa.String(64), None),
    ("generated_playlists", "activity", sa.String(64), None),
    ("generated_playlists", "duration_minutes", sa.Float(), None),
    ("generated_playlists", "is_custom_edited", sa.Boolean(), sa.text("false")),
    ("generated_playlists", "prompt_summary", sa.Text(), None),
)


def upgrade() -> None:
    bind = op.get_bind()
    app_database._safe_import_module_tables()
    app_database.Base.metadata.create_all(bind=bind, checkfirst=True)

    inspector = inspect(bind)
    existing_tables = set(inspector.get_table_names())
    cols_cache: dict[str, set[str]] = {}
    for table_name, col_name, col_type, server_default in _LEGACY_COLUMN_PATCHES:
        if table_name not in existing_tables:
            continue
        if table_name not in cols_cache:
            cols_cache[table_name] = {c["name"] for c in inspector.get_columns(table_name)}
        if col_name not in cols_cache[table_name]:
            nullable = server_default is None
            op.add_column(
                table_name,
                sa.Column(
                    col_name,
                    col_type,
                    nullable=nullable if server_default is None else False,
                    server_default=server_default,
                ),
            )
            cols_cache[table_name].add(col_name)


def downgrade() -> None:
    bind = op.get_bind()
    app_database._safe_import_module_tables()
    app_database.Base.metadata.drop_all(bind=bind, checkfirst=True)
