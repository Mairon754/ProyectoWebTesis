"""Panel de gestión de la encuesta: catálogos demográficos en la base."""

from __future__ import annotations

import pytest
from sqlalchemy import delete, select

from app.extensions import db
from app.models import DemographicOption, Institution, Municipality


@pytest.fixture()
def catalogs(db_context):
    """Restaura los catálogos sembrados después de cada prueba."""

    from app.services.demographic_catalog_service import seed_demographic_catalogs

    yield
    db.session.rollback()
    for model in (Institution, Municipality, DemographicOption):
        db.session.execute(delete(model))
    db.session.commit()
    seed_demographic_catalogs()


def _login(client, username="investigador"):
    client.get("/investigacion/login")
    with client.session_transaction() as flask_session:
        token = flask_session["research_csrf_token"]
    response = client.post(
        "/investigacion/login",
        data={
            "csrf_token": token,
            "username": username,
            "password": "ClavePrueba123!",
        },
    )
    assert response.status_code == 302
    with client.session_transaction() as flask_session:
        return flask_session["research_csrf_token"]


def _institution(code: str) -> Institution:
    return db.session.execute(
        select(Institution).where(Institution.code == code)
    ).scalar_one()


def test_seed_preserves_current_codes(catalogs):
    from app.services.institution_catalog import TUMACO_INSTITUTIONS

    codes = set(db.session.execute(select(Institution.code)).scalars())
    assert {code for code, _ in TUMACO_INSTITUTIONS} <= codes
    tumaco = db.session.execute(
        select(Municipality).where(Municipality.code == "TUMACO")
    ).scalar_one()
    assert tumaco.name == "San Andrés de Tumaco"
    assert tumaco.is_protected


def test_welcome_has_admin_access_button(client, catalogs):
    page = client.get("/")
    assert b"Acceso administrador" in page.data
    assert b'href="/investigacion/login"' in page.data


def test_login_error_is_shown_once(client, catalogs):
    client.get("/investigacion/login")
    with client.session_transaction() as flask_session:
        token = flask_session["research_csrf_token"]
    response = client.post(
        "/investigacion/login",
        data={"csrf_token": token, "username": "investigador", "password": "x"},
    )
    assert response.data.count("Usuario o contraseña incorrectos".encode()) == 1


def test_admin_panel_requires_data_manager(app, client, catalogs):
    from werkzeug.security import generate_password_hash

    assert client.get("/investigacion/gestion").status_code == 302

    previous = app.config["RESEARCHER_ACCOUNTS"]
    app.config["RESEARCHER_ACCOUNTS"] = [
        {
            "username": "lector",
            "display_name": "Lector",
            "password_hash": generate_password_hash("ClavePrueba123!"),
            "role": "viewer",
        }
    ]
    try:
        viewer = app.test_client()
        _login(viewer, "lector")
        assert viewer.get("/investigacion/gestion").status_code == 403
    finally:
        app.config["RESEARCHER_ACCOUNTS"] = previous


def test_create_edit_and_delete_unused_institution(client, catalogs):
    token = _login(client)
    page = client.get("/investigacion/gestion")
    assert page.status_code == 200
    assert b"Gesti\xc3\xb3n de la encuesta" in page.data

    response = client.post(
        "/investigacion/gestion/instituciones",
        data={"csrf_token": token, "code": "ie_prueba_nueva", "name": "IE Prueba"},
    )
    assert response.status_code == 302
    record = _institution("IE_PRUEBA_NUEVA")

    client.post(
        f"/investigacion/gestion/instituciones/{record.id}",
        data={
            "csrf_token": token,
            "code": "IE_PRUEBA_EDITADA",
            "name": "IE Prueba editada",
            "sort_order": "5",
            "is_active": "1",
        },
    )
    db.session.expire_all()
    record = _institution("IE_PRUEBA_EDITADA")
    assert record.name == "IE Prueba editada"

    client.post(
        f"/investigacion/gestion/instituciones/{record.id}/eliminar",
        data={"csrf_token": token},
    )
    db.session.expire_all()
    assert db.session.get(Institution, record.id) is None


def test_institution_with_responses_is_deactivated_not_deleted(
    client, catalogs, assessment_builder
):
    assessment_builder()  # usa IE_ITIN
    token = _login(client)
    record = _institution("IE_ITIN")

    changed_code = client.post(
        f"/investigacion/gestion/instituciones/{record.id}",
        data={
            "csrf_token": token,
            "code": "IE_OTRO_CODIGO",
            "name": record.name,
            "is_active": "1",
        },
        follow_redirects=True,
    )
    assert "No se puede cambiar el código".encode() in changed_code.data

    client.post(
        f"/investigacion/gestion/instituciones/{record.id}/eliminar",
        data={"csrf_token": token},
    )
    db.session.expire_all()
    record = _institution("IE_ITIN")
    assert record.is_active is False

    from app.services.demographic_catalog_service import (
        get_institution_names,
        get_institution_options,
    )

    assert "IE_ITIN" not in dict(get_institution_options())
    assert "IE_ITIN" in get_institution_names()


def test_deactivated_institution_is_rejected_for_new_sessions(
    catalogs, assessment_builder
):
    from app.services.assessment_service import AssessmentValidationError

    _institution("IE_ITIN").is_active = False
    db.session.commit()
    with pytest.raises(AssessmentValidationError):
        assessment_builder()


def test_new_institution_municipality_and_gender_reach_the_form(
    client, catalogs, assessment_builder, demographics
):
    token = _login(client)
    client.post(
        "/investigacion/gestion/instituciones",
        data={"csrf_token": token, "code": "IE_NUEVA_SEDE", "name": "IE Nueva Sede"},
    )
    client.post(
        "/investigacion/gestion/municipios",
        data={"csrf_token": token, "name": "Francisco Pizarro"},
    )
    client.post(
        "/investigacion/gestion/opciones/gender_self_reported",
        data={"csrf_token": token, "label": "Mujer trans"},
    )

    from app.routes.main import _municipality_from_form
    from werkzeug.datastructures import MultiDict

    assert (
        _municipality_from_form(MultiDict({"municipality_choice": "FRANCISCO_PIZARRO"}))
        == "Francisco Pizarro"
    )

    demographics.update(
        institution_code="IE_NUEVA_SEDE",
        municipality="Francisco Pizarro",
        gender_self_reported="mujer_trans",
    )
    assessment = assessment_builder()
    assert assessment.institution_code == "IE_NUEVA_SEDE"
    assert assessment.gender_self_reported == "mujer_trans"

    student = client.application.test_client()
    with student.session_transaction() as flask_session:
        flask_session["pending_consent"] = {"declared_age_group": "minor"}
    form = student.get("/demographics").data
    assert b"IE Nueva Sede" in form
    assert b"Francisco Pizarro" in form
    assert b"Mujer trans" in form


def test_protected_records_cannot_be_removed(client, catalogs):
    token = _login(client)
    tumaco = db.session.execute(
        select(Municipality).where(Municipality.code == "TUMACO")
    ).scalar_one()
    response = client.post(
        f"/investigacion/gestion/municipios/{tumaco.id}/eliminar",
        data={"csrf_token": token},
        follow_redirects=True,
    )
    assert "no se puede eliminar".encode() in response.data

    rural = db.session.execute(
        select(DemographicOption).where(
            DemographicOption.field == "zone", DemographicOption.code == "rural"
        )
    ).scalar_one()
    client.post(
        f"/investigacion/gestion/opciones/item/{rural.id}/eliminar",
        data={"csrf_token": token},
    )
    db.session.expire_all()
    assert db.session.get(DemographicOption, rural.id) is not None

    blocked = client.post(
        "/investigacion/gestion/opciones/zone",
        data={"csrf_token": token, "label": "Periurbana"},
        follow_redirects=True,
    )
    assert "opciones fijas".encode() in blocked.data


def test_required_field_keeps_one_active_option(client, catalogs):
    token = _login(client)
    zones = db.session.execute(
        select(DemographicOption).where(DemographicOption.field == "zone")
    ).scalars().all()
    for zone in zones:
        client.post(
            f"/investigacion/gestion/opciones/item/{zone.id}",
            data={"csrf_token": token, "label": zone.label, "sort_order": "10"},
        )
    db.session.expire_all()
    active = [
        zone
        for zone in db.session.execute(
            select(DemographicOption).where(DemographicOption.field == "zone")
        ).scalars()
        if zone.is_active
    ]
    assert len(active) == 1


def test_admin_actions_are_audited(client, catalogs):
    from app.models import ResearchAuditEvent

    token = _login(client)
    client.post(
        "/investigacion/gestion/instituciones",
        data={"csrf_token": token, "code": "IE_AUDITADA", "name": "IE Auditada"},
    )
    events = db.session.execute(
        select(ResearchAuditEvent).where(
            ResearchAuditEvent.action == "catalog_create"
        )
    ).scalars().all()
    assert any(event.resource_id == "IE_AUDITADA" for event in events)


def test_csrf_is_required(client, catalogs):
    _login(client)
    response = client.post(
        "/investigacion/gestion/instituciones",
        data={"code": "IE_SIN_TOKEN", "name": "Sin token"},
    )
    assert response.status_code == 400
