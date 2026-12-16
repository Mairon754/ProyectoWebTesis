"""Gestión de la encuesta: catálogos demográficos sin tocar el código.

Solo el rol `data_manager` entra aquí. Desde este panel se agregan, editan,
desactivan o eliminan instituciones, municipios y opciones de lista del
formulario de datos generales. Las 60 preguntas O*NET y el cálculo RIASEC
no se administran desde aquí y siguen protegidos en el código.
"""

from __future__ import annotations

from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    url_for,
)
from sqlalchemy.exc import SQLAlchemyError

from app.extensions import db
from app.routes.research import (
    _audit_research_event,
    _csrf_token,
    _researcher_context,
    _validate_csrf,
    data_manager_required,
)
from app.services import demographic_catalog_service as catalogs

admin_bp = Blueprint(
    "admin",
    __name__,
    url_prefix="/investigacion/gestion",
)

SECTIONS = {
    "instituciones": "institution",
    "municipios": "municipality",
    "opciones": "demographic_option",
}

RESULT_MESSAGES = {
    "deleted": "{name} se eliminó.",
    "deactivated": (
        "{name} tiene respuestas asociadas: no se borró, se desactivó "
        "y ya no aparece en la encuesta."
    ),
}


@admin_bp.after_request
def private_cache_headers(response):
    response.headers["Cache-Control"] = "no-store, private"
    response.headers["Pragma"] = "no-cache"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


def _back(section: str):
    return redirect(url_for("admin.index", _anchor=section))


@admin_bp.get("")
@admin_bp.get("/")
@data_manager_required
def index():
    try:
        institutions = catalogs.list_institutions_admin()
        municipalities = catalogs.list_municipalities_admin()
        options = catalogs.list_options_admin()
    except SQLAlchemyError:
        db.session.rollback()
        current_app.logger.exception("Catálogos demográficos no disponibles.")
        return render_template(
            "admin_catalogs.html",
            researcher=_researcher_context(),
            csrf_token=_csrf_token(),
            migration_pending=True,
            institutions=[],
            municipalities=[],
            options={},
            option_fields=catalogs.OPTION_FIELDS,
            authorized_codes=set(),
            collection_phase=current_app.config.get("COLLECTION_PHASE", "pilot"),
        ), 503

    authorized = {
        str(code).strip().upper()
        for code in current_app.config.get("AUTHORIZED_INSTITUTION_CODES", ())
        if str(code).strip()
    }
    return render_template(
        "admin_catalogs.html",
        researcher=_researcher_context(),
        csrf_token=_csrf_token(),
        migration_pending=False,
        institutions=institutions,
        municipalities=municipalities,
        options=options,
        option_fields=catalogs.OPTION_FIELDS,
        authorized_codes=authorized,
        collection_phase=current_app.config.get("COLLECTION_PHASE", "pilot"),
    )


def _run(section: str, action: str, operation, *, label: str, resource_id: str | None = None):
    """Ejecuta una operación, audita y redirige con el mensaje adecuado."""

    _validate_csrf()
    try:
        result = operation()
    except catalogs.CatalogAdminError as exc:
        flash(str(exc), "error")
        return _back(section)

    outcome = result if isinstance(result, str) else action
    record_code = getattr(result, "code", None) or resource_id
    _audit_research_event(
        action=f"catalog_{outcome}"[:50],
        resource_type=SECTIONS[section],
        resource_id=str(record_code)[:100] if record_code else None,
        details=f"section={section}",
    )
    if isinstance(result, str):
        flash(RESULT_MESSAGES[result].format(name=label), "success")
    else:
        flash(f"{label} se guardó.", "success")
    return _back(section)


# ---------------------------------------------------------------- instituciones


@admin_bp.post("/instituciones")
@data_manager_required
def create_institution():
    return _run(
        "instituciones",
        "create",
        lambda: catalogs.create_institution(request.form),
        label="La institución",
    )


@admin_bp.post("/instituciones/<record_id>")
@data_manager_required
def update_institution(record_id: str):
    return _run(
        "instituciones",
        "update",
        lambda: catalogs.update_institution(record_id, request.form),
        label="La institución",
    )


@admin_bp.post("/instituciones/<record_id>/eliminar")
@data_manager_required
def delete_institution(record_id: str):
    return _run(
        "instituciones",
        "delete",
        lambda: catalogs.delete_institution(record_id),
        label="La institución",
        resource_id=record_id,
    )


# ------------------------------------------------------------------- municipios


@admin_bp.post("/municipios")
@data_manager_required
def create_municipality():
    return _run(
        "municipios",
        "create",
        lambda: catalogs.create_municipality(request.form),
        label="El municipio",
    )


@admin_bp.post("/municipios/<record_id>")
@data_manager_required
def update_municipality(record_id: str):
    return _run(
        "municipios",
        "update",
        lambda: catalogs.update_municipality(record_id, request.form),
        label="El municipio",
    )


@admin_bp.post("/municipios/<record_id>/eliminar")
@data_manager_required
def delete_municipality(record_id: str):
    return _run(
        "municipios",
        "delete",
        lambda: catalogs.delete_municipality(record_id),
        label="El municipio",
        resource_id=record_id,
    )


# --------------------------------------------------------------------- opciones


@admin_bp.post("/opciones/<field>")
@data_manager_required
def create_option(field: str):
    if field not in catalogs.OPTION_FIELDS:
        abort(404)
    return _run(
        "opciones",
        "create",
        lambda: catalogs.create_option(field, request.form),
        label="La opción",
    )


@admin_bp.post("/opciones/item/<record_id>")
@data_manager_required
def update_option(record_id: str):
    return _run(
        "opciones",
        "update",
        lambda: catalogs.update_option(record_id, request.form),
        label="La opción",
    )


@admin_bp.post("/opciones/item/<record_id>/eliminar")
@data_manager_required
def delete_option(record_id: str):
    return _run(
        "opciones",
        "delete",
        lambda: catalogs.delete_option(record_id),
        label="La opción",
        resource_id=record_id,
    )
