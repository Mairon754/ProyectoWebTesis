"""data: demographic catalogs managed from the admin panel

Crea las tablas de catálogos demográficos (instituciones, municipios y
opciones de lista), las siembra con los mismos códigos que ya usaba la
encuesta y quita el CHECK fijo de género para que sus opciones se
administren desde el panel. Los 60 ítems O*NET y el cálculo RIASEC no se
tocan.

Las instituciones que ya aparecen en respuestas pero no están en la lista
inicial se agregan desactivadas (nombre = código) para que ningún registro
existente quede huérfano.

Revision ID: e1b3c5d7f9a2
Revises: c9d1e3f5a7b9
Create Date: 2026-12-16
"""

import uuid
from datetime import datetime, timezone

from alembic import op
import sqlalchemy as sa


revision = "e1b3c5d7f9a2"
down_revision = "c9d1e3f5a7b9"
branch_labels = None
depends_on = None

# Copia congelada de app/services/institution_catalog.py al 16 dic 2026.
INSTITUTIONS = (
    ('IE_GENERAL_SANTANDER', 'Institución Educativa General Santander'),
    ('IE_NUEVA_FLORIDA', 'Institución Educativa Nueva Florida'),
    ('IE_LICEO_MAX_SEIDEL', 'Institución Educativa Liceo Nacional Max Seidel'),
    ('IE_INTEGRADA_CHILVI', 'Institución Educativa Integrada de Chilví'),
    ('IE_AGRO_SAN_LUIS_ROBLES', 'Institución Educativa Agroindustrial San Luis Robles'),
    ('IE_ITIN', 'Institución Educativa Instituto Técnico Industrial Nacional (ITIN)'),
    ('IE_ITPC', 'Institución Educativa Instituto Técnico Popular de la Costa (ITPC)'),
    ('IE_RM_BISCHOFF', 'Institución Educativa Roberto Mario Bischoff (R.M. Bischoff)'),
    ('IE_MISIONAL_STA_TERESITA', 'Institución Educativa Misional Santa Teresita'),
    ('INST_VIGOTSKY', 'Instituto Vigotsky'),
    ('COL_RAFAEL_POMBO', 'Colegio Rafael Pombo'),
    ('IE_IBERIA', 'Institución Educativa Iberia'),
    ('IE_CIUDADELA_EDU_TUMACO', 'Institución Educativa Ciudadela Educativa Tumaco'),
    ('IE_CIUDADELA_MIXTA_COLOMBIA', 'Institución Educativa Ciudadela Mixta Colombia'),
    ('IE_LICEO_SAN_ANDRES_TUMACO', 'Institución Educativa Liceo San Andrés de Tumaco'),
    ('IE_FCO_JOSE_CALDAS_BUCHELI', 'Institución Educativa Francisco José de Caldas (Bucheli)'),
)

MUNICIPALITIES = (("TUMACO", "San Andrés de Tumaco", True),)

# (campo, código, etiqueta, protegido)
OPTIONS = (
    ('zone', 'urbana', 'Urbana', True),
    ('zone', 'rural', 'Rural', True),
    ('gender_self_reported', 'mujer', 'Mujer', False),
    ('gender_self_reported', 'hombre', 'Hombre', False),
    ('gender_self_reported', 'no_binario', 'No binario', False),
    ('gender_self_reported', 'otro', 'Otro', False),
    ('gender_self_reported', 'prefiero_no_responder', 'Prefiero no responder', False),
    ('has_career_in_mind', 'si', 'Sí', True),
    ('has_career_in_mind', 'no', 'No', True),
    ('has_career_in_mind', 'no_estoy_seguro', 'No estoy seguro', True),
)

TABLES = (
    "catalog_institutions",
    "catalog_municipalities",
    "catalog_demographic_options",
)


def _timestamps():
    return (
        sa.Column("sort_order", sa.SmallInteger(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )


def upgrade():
    institutions = op.create_table(
        "catalog_institutions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("code", sa.String(length=30), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        *_timestamps(),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("code"),
    )
    municipalities = op.create_table(
        "catalog_municipalities",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("code", sa.String(length=30), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("is_protected", sa.Boolean(), nullable=False),
        *_timestamps(),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("code"),
        sa.UniqueConstraint("name"),
    )
    options = op.create_table(
        "catalog_demographic_options",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("field", sa.String(length=40), nullable=False),
        sa.Column("code", sa.String(length=30), nullable=False),
        sa.Column("label", sa.String(length=120), nullable=False),
        sa.Column("is_protected", sa.Boolean(), nullable=False),
        *_timestamps(),
        sa.CheckConstraint(
            "field IN ('gender_self_reported', 'zone', 'has_career_in_mind')",
            name="ck_catalog_demographic_options_field",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "field", "code", name="uq_catalog_demographic_options_field_code"
        ),
    )
    op.create_index(
        op.f("ix_catalog_demographic_options_field"),
        "catalog_demographic_options",
        ["field"],
        unique=False,
    )

    now = datetime.now(timezone.utc)
    bind = op.get_bind()
    known_codes = {code for code, _ in INSTITUTIONS}
    used_codes = [
        row[0]
        for row in bind.execute(
            sa.text(
                "SELECT DISTINCT institution_code FROM assessment_sessions "
                "ORDER BY institution_code"
            )
        )
        if row[0] and row[0] not in known_codes
    ]

    op.bulk_insert(
        institutions,
        [
            dict(
                id=uuid.uuid4(),
                code=code,
                name=name,
                sort_order=position * 10,
                is_active=True,
                created_at=now,
                updated_at=now,
            )
            for position, (code, name) in enumerate(INSTITUTIONS, start=1)
        ]
        + [
            dict(
                id=uuid.uuid4(),
                code=code,
                name=code,
                sort_order=900,
                is_active=False,
                created_at=now,
                updated_at=now,
            )
            for code in used_codes
        ],
    )
    op.bulk_insert(
        municipalities,
        [
            dict(
                id=uuid.uuid4(),
                code=code,
                name=name,
                is_protected=protected,
                sort_order=position * 10,
                is_active=True,
                created_at=now,
                updated_at=now,
            )
            for position, (code, name, protected) in enumerate(
                MUNICIPALITIES, start=1
            )
        ],
    )
    counters = {}
    rows = []
    for field, code, label, protected in OPTIONS:
        counters[field] = counters.get(field, 0) + 10
        rows.append(
            dict(
                id=uuid.uuid4(),
                field=field,
                code=code,
                label=label,
                is_protected=protected,
                sort_order=counters[field],
                is_active=True,
                created_at=now,
                updated_at=now,
            )
        )
    op.bulk_insert(options, rows)

    # Las opciones de género pasan a administrarse desde el catálogo.
    op.drop_constraint(
        "ck_assessment_sessions_gender",
        "assessment_sessions",
        type_="check",
    )

    # Supabase expone el esquema public por su API: igual que el resto de
    # tablas, se activa RLS sin políticas. La app entra como dueño de las
    # tablas, así que no la afecta.
    if bind.dialect.name == "postgresql":
        for table in TABLES:
            op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")


def downgrade():
    # Solo es posible volver al CHECK fijo si no hay géneros nuevos en uso.
    op.create_check_constraint(
        "ck_assessment_sessions_gender",
        "assessment_sessions",
        "gender_self_reported IS NULL OR gender_self_reported IN "
        "('mujer', 'hombre', 'no_binario', 'otro', 'prefiero_no_responder')",
    )
    op.drop_index(
        op.f("ix_catalog_demographic_options_field"),
        table_name="catalog_demographic_options",
    )
    for table in reversed(TABLES):
        op.drop_table(table)
