"""Catálogos demográficos administrables desde el panel privado.

Instituciones, municipios y opciones de los campos demográficos dejan de
estar fijos en el código: se guardan en la base y el rol `data_manager` los
gestiona desde `/investigacion/gestion`.

Reglas de consistencia con los datos ya recolectados:

* `assessment_sessions` guarda el **código** de la institución y de las
  opciones, y el **nombre** del municipio. Por eso un código (o el nombre del
  municipio) no se puede cambiar ni borrar si ya hay respuestas que lo usan;
  en ese caso el registro solo se desactiva (deja de mostrarse en la encuesta).
* Los registros marcados `is_protected` sostienen reglas metodológicas
  (p. ej. San Andrés de Tumaco en la fase final) y no se pueden borrar.

Los 60 ítems O*NET y el cálculo RIASEC no pasan por estos catálogos.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from app.extensions import db


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class _CatalogMixin:
    sort_order = db.Column(db.SmallInteger, nullable=False, default=100)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
    )


class Institution(_CatalogMixin, db.Model):
    """Institución educativa que aparece en el formulario demográfico."""

    __tablename__ = "catalog_institutions"

    id = db.Column(db.Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    code = db.Column(db.String(30), nullable=False, unique=True)
    name = db.Column(db.String(200), nullable=False)

    def __repr__(self) -> str:
        return f"<Institution {self.code}>"


class Municipality(_CatalogMixin, db.Model):
    """Municipio seleccionable (además de la opción libre «Otro»)."""

    __tablename__ = "catalog_municipalities"

    id = db.Column(db.Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    code = db.Column(db.String(30), nullable=False, unique=True)
    name = db.Column(db.String(100), nullable=False, unique=True)
    is_protected = db.Column(db.Boolean, nullable=False, default=False)

    def __repr__(self) -> str:
        return f"<Municipality {self.code}>"


class DemographicOption(_CatalogMixin, db.Model):
    """Opción de un campo demográfico de lista (género, zona, carrera)."""

    __tablename__ = "catalog_demographic_options"

    id = db.Column(db.Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    field = db.Column(db.String(40), nullable=False, index=True)
    code = db.Column(db.String(30), nullable=False)
    label = db.Column(db.String(120), nullable=False)
    is_protected = db.Column(db.Boolean, nullable=False, default=False)

    __table_args__ = (
        db.UniqueConstraint(
            "field",
            "code",
            name="uq_catalog_demographic_options_field_code",
        ),
        db.CheckConstraint(
            "field IN ('gender_self_reported', 'zone', 'has_career_in_mind')",
            name="ck_catalog_demographic_options_field",
        ),
    )

    def __repr__(self) -> str:
        return f"<DemographicOption {self.field}:{self.code}>"
