"""Lectura y administración de los catálogos demográficos.

La encuesta lee aquí las instituciones, municipios y opciones de lista; el
panel `/investigacion/gestion` los crea, edita, desactiva o elimina.

Reglas para no romper los datos ya recolectados:

* Si un registro ya aparece en alguna respuesta, **no se borra**: se
  desactiva (deja de mostrarse a nuevos estudiantes, pero sigue existiendo
  para exportaciones y filtros).
* Con respuestas asociadas tampoco se puede cambiar el código de una
  institución u opción, ni el nombre de un municipio (es lo que se guarda en
  cada sesión). El nombre visible de una institución y la etiqueta de una
  opción sí se pueden editar, porque la sesión guarda el código.
* Los registros protegidos no se pueden borrar ni cambiar de código.

Si la migración de catálogos aún no se ha aplicado, las funciones de lectura
usan los valores iniciales de `institution_catalog.py` para que la encuesta
siga funcionando.
"""

from __future__ import annotations

import re
import uuid
from typing import Any, Callable, TypeVar

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from app.extensions import db
from app.models import AssessmentSession, DemographicOption, Institution, Municipality
from app.services.institution_catalog import (
    DEFAULT_DEMOGRAPHIC_OPTIONS,
    DEFAULT_MUNICIPALITIES,
    TUMACO_INSTITUTIONS,
    TUMACO_MUNICIPALITY_CODE,
)

T = TypeVar("T")

OPTION_FIELDS: dict[str, dict[str, Any]] = {
    "gender_self_reported": {
        "label": "Género",
        "required": False,
        "allow_new": True,
        "help": "Campo opcional. Puedes agregar nuevas opciones.",
    },
    "zone": {
        "label": "Zona",
        "required": True,
        "allow_new": False,
        "help": (
            "Urbana/Rural están fijas en la base y en los análisis: solo se "
            "puede cambiar el texto visible y el orden."
        ),
    },
    "has_career_in_mind": {
        "label": "¿Tiene carrera en mente?",
        "required": True,
        "allow_new": False,
        "help": (
            "Sí/No/No estoy seguro están fijas en la base: solo se puede "
            "cambiar el texto visible y el orden."
        ),
    },
}

INSTITUTION_CODE_RE = re.compile(r"^[A-Z0-9_]{2,30}$")
MUNICIPALITY_CODE_RE = re.compile(r"^[A-Z0-9_]{2,30}$")
OPTION_CODE_RE = re.compile(r"^[a-z0-9_]{2,30}$")


class CatalogAdminError(ValueError):
    """Operación de administración no permitida o datos inválidos."""


# ---------------------------------------------------------------------------
# Utilidades
# ---------------------------------------------------------------------------


def _with_fallback(reader: Callable[[], T], fallback: Callable[[], T]) -> T:
    """Lee de la base; si las tablas no existen aún, usa los valores iniciales."""

    try:
        return reader()
    except SQLAlchemyError:
        db.session.rollback()
        return fallback()
    except RuntimeError:
        # Sin contexto de aplicación (p. ej. pruebas unitarias puras).
        return fallback()


def _clean(value: Any, *, max_length: int, field_label: str, required: bool = True) -> str:
    text = " ".join(str(value or "").split())
    if required and not text:
        raise CatalogAdminError(f"{field_label} es obligatorio.")
    if len(text) > max_length:
        raise CatalogAdminError(
            f"{field_label} admite máximo {max_length} caracteres."
        )
    return text


def _sort_order(value: Any) -> int:
    if value in (None, ""):
        return 100
    try:
        number = int(value)
    except (TypeError, ValueError) as exc:
        raise CatalogAdminError("El orden debe ser un número entero.") from exc
    if not 0 <= number <= 9999:
        raise CatalogAdminError("El orden debe estar entre 0 y 9999.")
    return number


def _as_uuid(value: Any) -> uuid.UUID:
    try:
        return uuid.UUID(str(value))
    except (TypeError, ValueError) as exc:
        raise CatalogAdminError("Registro no encontrado.") from exc


def _commit() -> None:
    try:
        db.session.commit()
    except IntegrityError as exc:
        db.session.rollback()
        raise CatalogAdminError(
            "Ya existe un registro con ese código o nombre."
        ) from exc


def _count_sessions(*conditions) -> int:
    return int(
        db.session.execute(
            select(func.count(AssessmentSession.id)).where(*conditions)
        ).scalar_one()
    )


# ---------------------------------------------------------------------------
# Siembra (idempotente)
# ---------------------------------------------------------------------------


def seed_demographic_catalogs(*, commit: bool = True) -> dict[str, int]:
    """Inserta los valores iniciales que falten; nunca sobrescribe cambios."""

    summary = {
        "institutions_created": 0,
        "municipalities_created": 0,
        "demographic_options_created": 0,
    }

    existing = set(db.session.execute(select(Institution.code)).scalars())
    for position, (code, name) in enumerate(TUMACO_INSTITUTIONS, start=1):
        if code not in existing:
            db.session.add(Institution(code=code, name=name, sort_order=position * 10))
            summary["institutions_created"] += 1

    existing = set(db.session.execute(select(Municipality.code)).scalars())
    for position, (code, name) in enumerate(DEFAULT_MUNICIPALITIES, start=1):
        if code not in existing:
            db.session.add(
                Municipality(
                    code=code,
                    name=name,
                    sort_order=position * 10,
                    is_protected=code == TUMACO_MUNICIPALITY_CODE,
                )
            )
            summary["municipalities_created"] += 1

    existing_options = {
        (row.field, row.code)
        for row in db.session.execute(
            select(DemographicOption.field, DemographicOption.code)
        )
    }
    counters: dict[str, int] = {}
    for field, code, label, protected in DEFAULT_DEMOGRAPHIC_OPTIONS:
        counters[field] = counters.get(field, 0) + 10
        if (field, code) not in existing_options:
            db.session.add(
                DemographicOption(
                    field=field,
                    code=code,
                    label=label,
                    sort_order=counters[field],
                    is_protected=protected,
                )
            )
            summary["demographic_options_created"] += 1

    if commit:
        db.session.commit()
    else:
        db.session.flush()
    return summary


# ---------------------------------------------------------------------------
# Lectura para la encuesta
# ---------------------------------------------------------------------------


def get_institution_options(*, active_only: bool = True) -> list[tuple[str, str]]:
    def reader() -> list[tuple[str, str]]:
        query = select(Institution.code, Institution.name)
        if active_only:
            query = query.where(Institution.is_active.is_(True))
        query = query.order_by(Institution.sort_order, Institution.name)
        return [(row.code, row.name) for row in db.session.execute(query)]

    return _with_fallback(reader, lambda: list(TUMACO_INSTITUTIONS))


def get_institution_names() -> dict[str, str]:
    """Todas las instituciones (activas o no), para mostrar nombres."""

    return dict(get_institution_options(active_only=False))


def selectable_institutions(
    collection_phase: str,
    authorized_codes: tuple[str, ...] | list[str] | set[str],
) -> list[tuple[str, str]]:
    """Instituciones del formulario; en fase final solo las autorizadas."""

    options = get_institution_options()
    if collection_phase == "final":
        authorized = {str(code).strip().upper() for code in authorized_codes}
        return [item for item in options if item[0] in authorized]
    return options


def get_municipality_options() -> list[tuple[str, str]]:
    def reader() -> list[tuple[str, str]]:
        rows = db.session.execute(
            select(Municipality.code, Municipality.name)
            .where(Municipality.is_active.is_(True))
            .order_by(Municipality.sort_order, Municipality.name)
        )
        return [(row.code, row.name) for row in rows]

    return _with_fallback(reader, lambda: list(DEFAULT_MUNICIPALITIES))


def municipality_name_for_code(code: str) -> str | None:
    wanted = (code or "").strip().upper()
    if not wanted:
        return None
    for option_code, name in get_municipality_options():
        if option_code.upper() == wanted:
            return name
    return None


def get_field_options(field: str) -> list[tuple[str, str]]:
    if field not in OPTION_FIELDS:
        raise KeyError(field)

    def reader() -> list[tuple[str, str]]:
        rows = db.session.execute(
            select(DemographicOption.code, DemographicOption.label)
            .where(
                DemographicOption.field == field,
                DemographicOption.is_active.is_(True),
            )
            .order_by(DemographicOption.sort_order, DemographicOption.label)
        )
        return [(row.code, row.label) for row in rows]

    def fallback() -> list[tuple[str, str]]:
        return [
            (code, label)
            for item_field, code, label, _ in DEFAULT_DEMOGRAPHIC_OPTIONS
            if item_field == field
        ]

    return _with_fallback(reader, fallback)


def get_demographic_form_options() -> dict[str, list[tuple[str, str]]]:
    return {field: get_field_options(field) for field in OPTION_FIELDS}


# ---------------------------------------------------------------------------
# Administración: instituciones
# ---------------------------------------------------------------------------


def _institution_usage(code: str) -> int:
    return _count_sessions(AssessmentSession.institution_code == code)


def _municipality_usage(name: str) -> int:
    return _count_sessions(AssessmentSession.municipality == name)


def _option_usage(field: str, code: str) -> int:
    column = getattr(AssessmentSession, field)
    return _count_sessions(column == code)


def list_institutions_admin() -> list[dict[str, Any]]:
    usage = dict(
        db.session.execute(
            select(AssessmentSession.institution_code, func.count())
            .group_by(AssessmentSession.institution_code)
        ).all()
    )
    rows = db.session.execute(
        select(Institution).order_by(Institution.sort_order, Institution.name)
    ).scalars()
    return [
        {"record": row, "usage": int(usage.get(row.code, 0))} for row in rows
    ]


def create_institution(form: dict[str, Any]) -> Institution:
    code = _clean(form.get("code"), max_length=30, field_label="El código").upper()
    if not INSTITUTION_CODE_RE.match(code):
        raise CatalogAdminError(
            "El código solo admite MAYÚSCULAS, números y guion bajo (2 a 30), "
            "por ejemplo IE_NUEVA_ESCUELA."
        )
    record = Institution(
        code=code,
        name=_clean(form.get("name"), max_length=200, field_label="El nombre"),
        sort_order=_sort_order(form.get("sort_order")),
        is_active=True,
    )
    db.session.add(record)
    _commit()
    return record


def _get(model, record_id: Any):
    record = db.session.get(model, _as_uuid(record_id))
    if record is None:
        raise CatalogAdminError("Registro no encontrado.")
    return record


def update_institution(record_id: Any, form: dict[str, Any]) -> Institution:
    record = _get(Institution, record_id)
    new_code = _clean(
        form.get("code") or record.code, max_length=30, field_label="El código"
    ).upper()
    if new_code != record.code:
        if not INSTITUTION_CODE_RE.match(new_code):
            raise CatalogAdminError(
                "El código solo admite MAYÚSCULAS, números y guion bajo (2 a 30)."
            )
        if _institution_usage(record.code):
            raise CatalogAdminError(
                "No se puede cambiar el código: ya hay respuestas con esta "
                "institución. Puedes cambiar el nombre visible."
            )
        record.code = new_code
    record.name = _clean(form.get("name"), max_length=200, field_label="El nombre")
    record.sort_order = _sort_order(form.get("sort_order"))
    record.is_active = form.get("is_active") in {"1", "on", "true", True}
    _commit()
    return record


def delete_institution(record_id: Any) -> str:
    record = _get(Institution, record_id)
    if _institution_usage(record.code):
        record.is_active = False
        _commit()
        return "deactivated"
    db.session.delete(record)
    _commit()
    return "deleted"


# ---------------------------------------------------------------------------
# Administración: municipios
# ---------------------------------------------------------------------------


def list_municipalities_admin() -> list[dict[str, Any]]:
    usage = dict(
        db.session.execute(
            select(AssessmentSession.municipality, func.count())
            .group_by(AssessmentSession.municipality)
        ).all()
    )
    rows = db.session.execute(
        select(Municipality).order_by(Municipality.sort_order, Municipality.name)
    ).scalars()
    return [
        {"record": row, "usage": int(usage.get(row.name, 0))} for row in rows
    ]


def create_municipality(form: dict[str, Any]) -> Municipality:
    name = _clean(form.get("name"), max_length=100, field_label="El nombre")
    if name.casefold() == "otro":
        raise CatalogAdminError("«Otro» ya existe como opción libre del formulario.")
    code = _clean(
        form.get("code") or _code_from_name(name),
        max_length=30,
        field_label="El código",
    ).upper()
    if not MUNICIPALITY_CODE_RE.match(code) or code == "OTRO":
        raise CatalogAdminError(
            "El código solo admite MAYÚSCULAS, números y guion bajo (2 a 30) "
            "y no puede ser OTRO."
        )
    record = Municipality(
        code=code,
        name=name,
        sort_order=_sort_order(form.get("sort_order")),
        is_active=True,
        is_protected=False,
    )
    db.session.add(record)
    _commit()
    return record


def update_municipality(record_id: Any, form: dict[str, Any]) -> Municipality:
    record = _get(Municipality, record_id)
    new_name = _clean(form.get("name"), max_length=100, field_label="El nombre")
    if new_name != record.name:
        if record.is_protected:
            raise CatalogAdminError(
                "San Andrés de Tumaco es el municipio de la muestra definitiva "
                "y su nombre no se puede cambiar."
            )
        if _municipality_usage(record.name):
            raise CatalogAdminError(
                "No se puede cambiar el nombre: ya hay respuestas con este "
                "municipio. Desactívalo y crea uno nuevo si es necesario."
            )
        record.name = new_name
    is_active = form.get("is_active") in {"1", "on", "true", True}
    if record.is_protected and not is_active:
        raise CatalogAdminError(
            "San Andrés de Tumaco no se puede desactivar: es el municipio de "
            "la muestra definitiva."
        )
    record.sort_order = _sort_order(form.get("sort_order"))
    record.is_active = is_active
    _commit()
    return record


def delete_municipality(record_id: Any) -> str:
    record = _get(Municipality, record_id)
    if record.is_protected:
        raise CatalogAdminError(
            "San Andrés de Tumaco no se puede eliminar: es el municipio de la "
            "muestra definitiva."
        )
    if _municipality_usage(record.name):
        record.is_active = False
        _commit()
        return "deactivated"
    db.session.delete(record)
    _commit()
    return "deleted"


def _code_from_name(name: str) -> str:
    import unicodedata

    ascii_name = (
        unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    )
    code = re.sub(r"[^A-Za-z0-9]+", "_", ascii_name).strip("_").upper()
    return code[:30]


# ---------------------------------------------------------------------------
# Administración: opciones de lista
# ---------------------------------------------------------------------------


def list_options_admin() -> dict[str, list[dict[str, Any]]]:
    result: dict[str, list[dict[str, Any]]] = {}
    for field in OPTION_FIELDS:
        column = getattr(AssessmentSession, field)
        usage = dict(
            db.session.execute(
                select(column, func.count()).where(column.is_not(None)).group_by(column)
            ).all()
        )
        rows = db.session.execute(
            select(DemographicOption)
            .where(DemographicOption.field == field)
            .order_by(DemographicOption.sort_order, DemographicOption.label)
        ).scalars()
        result[field] = [
            {"record": row, "usage": int(usage.get(row.code, 0))} for row in rows
        ]
    return result


def _check_required_field_keeps_option(field: str, excluding_id: uuid.UUID) -> None:
    if not OPTION_FIELDS[field]["required"]:
        return
    remaining = db.session.execute(
        select(func.count(DemographicOption.id)).where(
            DemographicOption.field == field,
            DemographicOption.is_active.is_(True),
            DemographicOption.id != excluding_id,
        )
    ).scalar_one()
    if not remaining:
        raise CatalogAdminError(
            f"{OPTION_FIELDS[field]['label']} es obligatorio: debe quedar al "
            "menos una opción activa."
        )


def create_option(field: str, form: dict[str, Any]) -> DemographicOption:
    if field not in OPTION_FIELDS:
        raise CatalogAdminError("Campo demográfico no administrable.")
    if not OPTION_FIELDS[field]["allow_new"]:
        raise CatalogAdminError(
            f"{OPTION_FIELDS[field]['label']} tiene opciones fijas; solo se "
            "puede editar su texto y orden."
        )
    label = _clean(form.get("label"), max_length=120, field_label="La etiqueta")
    code = _clean(
        form.get("code") or _code_from_name(label).lower(),
        max_length=30,
        field_label="El código",
    ).lower()
    if not OPTION_CODE_RE.match(code):
        raise CatalogAdminError(
            "El código solo admite minúsculas, números y guion bajo (2 a 30)."
        )
    record = DemographicOption(
        field=field,
        code=code,
        label=label,
        sort_order=_sort_order(form.get("sort_order")),
        is_active=True,
        is_protected=False,
    )
    db.session.add(record)
    _commit()
    return record


def update_option(record_id: Any, form: dict[str, Any]) -> DemographicOption:
    record = _get(DemographicOption, record_id)
    record.label = _clean(form.get("label"), max_length=120, field_label="La etiqueta")
    record.sort_order = _sort_order(form.get("sort_order"))
    is_active = form.get("is_active") in {"1", "on", "true", True}
    if not is_active and record.is_active:
        _check_required_field_keeps_option(record.field, record.id)
    record.is_active = is_active
    _commit()
    return record


def delete_option(record_id: Any) -> str:
    record = _get(DemographicOption, record_id)
    if record.is_protected:
        raise CatalogAdminError(
            "Esta opción está fija en la base de datos; solo se puede editar "
            "su texto, orden o desactivar."
        )
    if record.is_active:
        _check_required_field_keeps_option(record.field, record.id)
    if _option_usage(record.field, record.code):
        record.is_active = False
        _commit()
        return "deactivated"
    db.session.delete(record)
    _commit()
    return "deleted"
