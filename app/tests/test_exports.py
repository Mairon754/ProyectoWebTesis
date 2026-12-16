"""Exportación CSV/XLSX del módulo de investigación."""

from __future__ import annotations

from io import BytesIO

import pytest
from openpyxl import load_workbook

from app.services.dataset_service import review_session_quality

KINDS = ("results", "ml", "transformer", "master", "quality")


def _login(client) -> None:
    client.get("/investigacion/login")
    with client.session_transaction() as flask_session:
        token = flask_session["research_csrf_token"]
    client.post(
        "/investigacion/login",
        data={
            "csrf_token": token,
            "username": "investigador",
            "password": "ClavePrueba123!",
        },
    )


@pytest.mark.parametrize("kind", KINDS)
def test_every_dataset_exports_valid_xlsx(client, assessment_builder, kind):
    """Regresión: "NLP / Transformers" rompía el nombre de la hoja (500)."""

    assessment = assessment_builder(fill=True, finalize=True, onet_raw=4)
    review_session_quality(
        assessment,
        quality_status="valid",
        included_ml=True,
        dataset_version="RIASEC_TEST_V1",
    )
    _login(client)

    response = client.get(f"/investigacion/datasets/export/{kind}/xlsx")

    assert response.status_code == 200
    workbook = load_workbook(BytesIO(response.data))
    sheet = workbook.active
    assert "/" not in sheet.title
    assert sheet.max_row >= 2


def test_empty_csv_explains_why_instead_of_blank_file(client, db_context):
    _login(client)

    response = client.get("/investigacion/datasets/export/ml/csv")

    assert response.status_code == 200
    text = response.data.decode("utf-8-sig")
    assert text.startswith("sin_registros")
    assert "válidas" in text


def test_csv_excel_variant_uses_semicolons(client, assessment_builder):
    assessment_builder(fill=True, finalize=True, onet_raw=4)
    _login(client)

    response = client.get("/investigacion/datasets/export/results/csv-excel")

    assert response.status_code == 200
    header = response.data.decode("utf-8-sig").splitlines()[0]
    assert ";" in header
    assert "," not in header
    assert response.headers["Content-Disposition"].endswith('.csv"')
