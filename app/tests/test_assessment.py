"""Pruebas de creación, respuestas, progreso y finalización."""

from __future__ import annotations

import pytest

from app.services.assessment_service import (
    AssessmentConflictError,
    AssessmentValidationError,
    get_progress,
    get_questions,
    register_onet_response,
    replace_activity_selections,
    replace_subject_selections,
)
from app.services.dataset_service import (
    build_research_dataset,
    review_session_quality,
)


def test_create_assessment_starts_anonymous_session(assessment_builder):
    assessment = assessment_builder()

    assert assessment.status == "in_progress"
    assert assessment.current_stage == "onet"
    assert assessment.current_item_index == 1
    assert assessment.participant.participant_code.startswith("RIA-")
    assert assessment.consent_record.consent_accepted is True


def test_response_upsert_updates_changed_count_and_progress(assessment_builder):
    assessment = assessment_builder()
    question = get_questions(assessment.id)[0]

    first = register_onet_response(
        session_id=assessment.id,
        item_id=question["id"],
        response_raw=3,
        response_time_ms=1500,
        tts_used=False,
    )
    second = register_onet_response(
        session_id=assessment.id,
        item_id=question["id"],
        response_raw=5,
        response_time_ms=1700,
        tts_used=True,
    )
    progress = get_progress(assessment.id)

    assert first.id == second.id
    assert second.response_raw == 5
    assert second.response_score == 4
    assert second.changed_count == 1
    assert second.tts_used is True
    assert progress["answered_items"] == 1
    assert progress["missing_items"] == 59


def test_selection_validations_are_enforced(assessment_builder):
    assessment = assessment_builder()

    with pytest.raises(AssessmentValidationError):
        replace_subject_selections(
            session_id=assessment.id,
            subject_codes=[
                "matematicas",
                "biologia",
                "fisica",
                "ingles",
            ],
        )

    with pytest.raises(AssessmentValidationError):
        replace_activity_selections(
            session_id=assessment.id,
            activity_codes=["ninguna", "programacion_tecnologia"],
        )


def test_finalize_requires_complete_flow(assessment_builder):
    from app.services.assessment_service import finalize_assessment

    assessment = assessment_builder()
    with pytest.raises(AssessmentValidationError):
        finalize_assessment(assessment.id)


def test_finalize_materializes_result_and_locks_responses(assessment_builder):
    assessment = assessment_builder(fill=True, finalize=True, onet_raw=4)
    progress = get_progress(assessment.id)

    assert assessment.status == "completed"
    assert assessment.current_stage == "completed"
    assert assessment.riasec_result is not None
    assert progress["onet_complete"] is True
    assert assessment.riasec_result.score_r == 30
    assert assessment.riasec_result.score_c == 30
    assert assessment.riasec_result.tie_top1 is True

    question = get_questions(assessment.id)[0]
    with pytest.raises(AssessmentConflictError):
        register_onet_response(
            session_id=assessment.id,
            item_id=question["id"],
            response_raw=5,
        )


def test_research_dataset_excludes_onet_items_from_ml_predictors(assessment_builder):
    assessment = assessment_builder(fill=True, finalize=True, onet_raw=4)
    review_session_quality(
        assessment,
        quality_status="valid",
        included_ml=True,
        dataset_version="RIASEC_TEST_V1",
    )

    rows = build_research_dataset("ml", {})

    assert len(rows) == 1
    assert rows[0]["participant_code"] == assessment.participant.participant_code
    assert "session_id" not in rows[0]
    assert not any(key.lower().startswith("ip") for key in rows[0])
    assert "score_r" in rows[0]
    assert "g01" in rows[0]



def test_minor_requires_guardian_consent(db_context, demographics):
    from app.services.assessment_service import (
        CURRENT_CONSENT_VERSION,
        create_assessment,
    )

    with pytest.raises(
        AssessmentValidationError,
        match="menores de edad requieren consentimiento",
    ):
        create_assessment(
            demographics=demographics,
            consent_version=CURRENT_CONSENT_VERSION,
            consent_accepted=True,
            assent_accepted=True,
            guardian_consent_required=False,
        )


def test_minor_requires_own_assent(db_context, demographics):
    from app.services.assessment_service import (
        CURRENT_CONSENT_VERSION,
        create_assessment,
    )

    with pytest.raises(
        AssessmentValidationError,
        match="requieren asentimiento propio",
    ):
        create_assessment(
            demographics=demographics,
            consent_version=CURRENT_CONSENT_VERSION,
            consent_accepted=True,
            assent_accepted=False,
            guardian_consent_required=True,
            guardian_consent_reference="GUARD-TEST-002",
            collection_method="institutional",
        )


def test_final_collection_rejects_grade_10(app, db_context, demographics):
    from app.services.assessment_service import (
        CURRENT_CONSENT_VERSION,
        create_assessment,
    )

    previous_phase = app.config.get("COLLECTION_PHASE")
    previous_codes = app.config.get("AUTHORIZED_INSTITUTION_CODES")
    app.config["COLLECTION_PHASE"] = "final"
    app.config["AUTHORIZED_INSTITUTION_CODES"] = ("IE_ITIN",)

    grade_10 = dict(demographics)
    grade_10["grade"] = 10

    try:
        with pytest.raises(
            AssessmentValidationError,
            match="restringida a estudiantes de grado 11",
        ):
            create_assessment(
                demographics=grade_10,
                consent_version=CURRENT_CONSENT_VERSION,
                consent_accepted=True,
                assent_accepted=True,
                guardian_consent_required=True,
                guardian_consent_reference="GUARD-TEST-003",
                collection_method="institutional",
            )
    finally:
        app.config["COLLECTION_PHASE"] = previous_phase
        app.config["AUTHORIZED_INSTITUTION_CODES"] = previous_codes


def test_final_collection_rejects_unauthorized_institution(
    app,
    db_context,
    demographics,
):
    from app.services.assessment_service import (
        CURRENT_CONSENT_VERSION,
        create_assessment,
    )

    previous_phase = app.config.get("COLLECTION_PHASE")
    previous_codes = app.config.get("AUTHORIZED_INSTITUTION_CODES")
    app.config["COLLECTION_PHASE"] = "final"
    app.config["AUTHORIZED_INSTITUTION_CODES"] = ("OTHER_INST",)

    try:
        with pytest.raises(
            AssessmentValidationError,
            match="institución no está autorizada",
        ):
            create_assessment(
                demographics=demographics,
                consent_version=CURRENT_CONSENT_VERSION,
                consent_accepted=True,
                assent_accepted=True,
                guardian_consent_required=True,
                guardian_consent_reference="GUARD-TEST-004",
                collection_method="institutional",
            )
    finally:
        app.config["COLLECTION_PHASE"] = previous_phase
        app.config["AUTHORIZED_INSTITUTION_CODES"] = previous_codes



def test_guardian_reference_rejects_personal_text(db_context, demographics):
    from app.services.assessment_service import (
        CURRENT_CONSENT_VERSION,
        create_assessment,
    )

    with pytest.raises(
        AssessmentValidationError,
        match="solo letras, números, guion o guion bajo",
    ):
        create_assessment(
            demographics=demographics,
            consent_version=CURRENT_CONSENT_VERSION,
            consent_accepted=True,
            assent_accepted=True,
            guardian_consent_required=True,
            guardian_consent_reference="Nombre Apellido 123",
            collection_method="institutional",
        )


def test_adult_does_not_require_guardian_reference(db_context, demographics):
    from app.services.assessment_service import (
        CURRENT_CONSENT_VERSION,
        create_assessment,
    )

    adult = dict(demographics)
    adult["age"] = 18

    assessment = create_assessment(
        demographics=adult,
        consent_version=CURRENT_CONSENT_VERSION,
        consent_accepted=True,
        assent_accepted=None,
        guardian_consent_required=False,
        guardian_consent_reference=None,
        collection_method="digital",
    )

    assert assessment.consent_record.guardian_consent_required is False
    assert assessment.consent_record.guardian_consent_reference is None



def test_final_collection_is_blocked_until_instrument_is_verified(
    app,
    db_context,
    demographics,
):
    from app.services.assessment_service import (
        CURRENT_CONSENT_VERSION,
        AssessmentConflictError,
        create_assessment,
    )

    previous_phase = app.config.get("COLLECTION_PHASE")
    previous_codes = app.config.get("AUTHORIZED_INSTITUTION_CODES")
    app.config["COLLECTION_PHASE"] = "final"
    app.config["AUTHORIZED_INSTITUTION_CODES"] = ("IE_ITIN",)

    try:
        with pytest.raises(
            AssessmentConflictError,
            match="verificación científica documentada",
        ):
            create_assessment(
                demographics=demographics,
                consent_version=CURRENT_CONSENT_VERSION,
                consent_accepted=True,
                assent_accepted=True,
                guardian_consent_required=True,
                guardian_consent_reference="GUARD-TEST-005",
                collection_method="institutional",
            )
    finally:
        app.config["COLLECTION_PHASE"] = previous_phase
        app.config["AUTHORIZED_INSTITUTION_CODES"] = previous_codes


def test_seeded_instrument_has_local_hash_but_remains_unverified(
    app,
    db_context,
):
    from sqlalchemy import select

    from app.extensions import db
    from app.models import InstrumentVersion
    from app.services.catalog_service import INSTRUMENT_VERSION_CODE
    from app.services.riasec_protocol import SCORING_SPEC_SHA256

    version = db.session.execute(
        select(InstrumentVersion).where(
            InstrumentVersion.code == INSTRUMENT_VERSION_CODE
        )
    ).scalar_one()

    assert version.source_hash_sha256
    assert version.local_content_hash_sha256
    assert len(version.local_content_hash_sha256) == 64
    assert version.source_hash_sha256 == version.local_content_hash_sha256
    assert version.scoring_spec_sha256 == SCORING_SPEC_SHA256
    assert version.instrument.license_name == "O*NET Tools Developer License"
    assert version.verification_status == "unverified"



def test_csv_export_neutralizes_formula_like_text():
    from app.services.dataset_service import export_records_to_csv

    content = export_records_to_csv(
        [
            {
                "participant_code": "RIA-TEST",
                "t01_actividad_libre": '=HYPERLINK("http://example.test","x")',
            }
        ]
    )

    assert "'=HYPERLINK" in content



def test_participant_purge_cascades_from_active_database(assessment_builder):
    from sqlalchemy import select

    from app.extensions import db
    from app.models import Participant
    from app.services.assessment_service import purge_participant_data

    assessment = assessment_builder(fill=True, finalize=True)
    code = assessment.participant.participant_code

    result = purge_participant_data(code)

    assert result["assessment_sessions_deleted"] == 1
    assert result["consent_records_deleted"] == 1
    assert db.session.execute(
        select(Participant).where(Participant.participant_code == code)
    ).scalar_one_or_none() is None


def test_institution_must_come_from_tumaco_catalog(app, db_context, demographics):
    from app.services.assessment_service import (
        CURRENT_CONSENT_VERSION,
        create_assessment,
    )

    with pytest.raises(AssessmentValidationError):
        create_assessment(
            demographics={**demographics, "institution_code": "OTRA_IE"},
            consent_version=CURRENT_CONSENT_VERSION,
            consent_accepted=True,
            assent_accepted=True,
            guardian_consent_required=True,
            guardian_consent_reference="GUARD-TEST-001",
            collection_method="institutional",
        )


def test_municipality_select_maps_tumaco_and_other():
    from werkzeug.datastructures import MultiDict

    from app.routes.main import _municipality_from_form

    assert (
        _municipality_from_form(MultiDict({"municipality_choice": "tumaco"}))
        == "San Andrés de Tumaco"
    )
    assert (
        _municipality_from_form(
            MultiDict(
                {"municipality_choice": "otro", "municipality_other": " Pasto "}
            )
        )
        == "Pasto"
    )
    assert (
        _municipality_from_form(
            MultiDict({"municipality_choice": "otro", "municipality_other": ""})
        )
        is None
    )


def test_participating_schools_are_in_catalog():
    from app.services.institution_catalog import INSTITUTION_NAMES

    for code in ("IE_LICEO_MAX_SEIDEL", "IE_ITPC", "IE_FCO_JOSE_CALDAS_BUCHELI"):
        assert code in INSTITUTION_NAMES
