"""add_app_and_symptom_assessment_tables

Task: MVS-3 WP 5 (closes DI-03 / OI-07).

Creates the core application tables (``users``, ``pets``, ``health_records``,
``vaccinations``, ``medications``) when upgrading an empty database, and adds
the new ``symptom_assessments`` table (T-08). Checking table existence keeps
the migration safe for staging databases previously bootstrapped with
``Base.metadata.create_all()``.

Revision ID: d7e2b4a1c908
Revises: f3a9c2d1b045
Create Date: 2026-12-15 00:00:00.000000
"""

from __future__ import annotations

import sqlalchemy as sa

from alembic import op

revision = "d7e2b4a1c908"
down_revision = "f3a9c2d1b045"
branch_labels = None
depends_on = None


def _existing_tables() -> set[str]:
    return set(sa.inspect(op.get_bind()).get_table_names())


def upgrade() -> None:
    existing = _existing_tables()

    if "users" not in existing:
        op.create_table(
            "users",
            sa.Column("id", sa.String(length=36), primary_key=True),
            sa.Column("name", sa.String(length=120), nullable=False),
            sa.Column("email", sa.String(length=255), nullable=False),
            sa.Column("password_hash", sa.String(length=255), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_users_email", "users", ["email"], unique=True)

    if "pets" not in existing:
        op.create_table(
            "pets",
            sa.Column("id", sa.String(length=36), primary_key=True),
            sa.Column("user_id", sa.String(length=36), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("name", sa.String(length=80), nullable=False),
            sa.Column("species", sa.Enum("dog", "cat", "bird", name="species"), nullable=False),
            sa.Column("breed", sa.String(length=120), nullable=True),
            sa.Column("sex", sa.Enum("male", "female", "unknown", name="petsex"), nullable=False),
            sa.Column("date_of_birth", sa.Date(), nullable=True),
            sa.Column("weight_kg", sa.Numeric(precision=5, scale=2), nullable=True),
            sa.Column("allergies", sa.Text(), nullable=True),
            sa.Column("medical_history", sa.Text(), nullable=True),
            sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_pets_user_id", "pets", ["user_id"])

    if "health_records" not in existing:
        op.create_table(
            "health_records",
            sa.Column("id", sa.String(length=36), primary_key=True),
            sa.Column("pet_id", sa.String(length=36), sa.ForeignKey("pets.id", ondelete="CASCADE"), nullable=False),
            sa.Column("type", sa.Enum("visit", "weight_log", "note", name="healthrecordtype"), nullable=False),
            sa.Column("description", sa.Text(), nullable=True),
            sa.Column("weight_kg", sa.Numeric(precision=5, scale=2), nullable=True),
            sa.Column("date", sa.Date(), nullable=False),
            sa.Column("attachment_url", sa.String(length=500), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_health_records_pet_id", "health_records", ["pet_id"])

    if "vaccinations" not in existing:
        op.create_table(
            "vaccinations",
            sa.Column("id", sa.String(length=36), primary_key=True),
            sa.Column("pet_id", sa.String(length=36), sa.ForeignKey("pets.id", ondelete="CASCADE"), nullable=False),
            sa.Column("vaccine_name", sa.String(length=120), nullable=False),
            sa.Column("administered_date", sa.Date(), nullable=True),
            sa.Column("next_due_date", sa.Date(), nullable=True),
            sa.Column("notes", sa.Text(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_vaccinations_pet_id", "vaccinations", ["pet_id"])

    if "medications" not in existing:
        op.create_table(
            "medications",
            sa.Column("id", sa.String(length=36), primary_key=True),
            sa.Column("pet_id", sa.String(length=36), sa.ForeignKey("pets.id", ondelete="CASCADE"), nullable=False),
            sa.Column("name", sa.String(length=120), nullable=False),
            sa.Column("dosage", sa.String(length=120), nullable=True),
            sa.Column("frequency", sa.String(length=120), nullable=True),
            sa.Column("start_date", sa.Date(), nullable=True),
            sa.Column("end_date", sa.Date(), nullable=True),
            sa.Column("notes", sa.Text(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_medications_pet_id", "medications", ["pet_id"])

    if "symptom_assessments" not in existing:
        op.create_table(
            "symptom_assessments",
            sa.Column("id", sa.String(length=36), primary_key=True),
            sa.Column("pet_id", sa.String(length=36), sa.ForeignKey("pets.id", ondelete="CASCADE"), nullable=False),
            sa.Column("input_text", sa.Text(), nullable=False),
            sa.Column("structured_inputs", sa.JSON(), nullable=True),
            sa.Column("extracted_symptoms", sa.JSON(), nullable=False),
            sa.Column("predicted_concerns", sa.JSON(), nullable=False),
            sa.Column(
                "urgency",
                sa.Enum("home_care", "routine", "urgent", "emergency", name="urgencylevel"),
                nullable=False,
            ),
            sa.Column("confidence", sa.Float(), nullable=False),
            sa.Column("basis", sa.String(length=120), nullable=False),
            sa.Column("model_urgency", sa.String(length=20), nullable=False),
            sa.Column("red_flag_ids", sa.JSON(), nullable=False),
            sa.Column("uncertainty", sa.Boolean(), nullable=False),
            sa.Column("uncertainty_statement", sa.Text(), nullable=True),
            sa.Column("when_to_see_vet", sa.Text(), nullable=False),
            sa.Column("disclaimers", sa.JSON(), nullable=False),
            sa.Column("rule_set_version", sa.String(length=20), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_symptom_assessments_pet_id", "symptom_assessments", ["pet_id"])
        op.create_index("ix_symptom_assessments_urgency", "symptom_assessments", ["urgency"])
        op.create_index("ix_symptom_assessments_pet_created", "symptom_assessments", ["pet_id", "created_at"])


def downgrade() -> None:
    existing = _existing_tables()
    if "symptom_assessments" in existing:
        op.drop_index("ix_symptom_assessments_pet_created", table_name="symptom_assessments")
        op.drop_index("ix_symptom_assessments_urgency", table_name="symptom_assessments")
        op.drop_index("ix_symptom_assessments_pet_id", table_name="symptom_assessments")
        op.drop_table("symptom_assessments")
