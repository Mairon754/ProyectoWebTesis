"""Instituciones educativas participantes de San Andrés de Tumaco.

El código (máx. 30 caracteres) es lo que se guarda en
`assessment_sessions.institution_code`; el nombre solo se muestra en la
interfaz. Para la recolección final, `AUTHORIZED_INSTITUTION_CODES` debe usar
estos mismos códigos.
"""

from __future__ import annotations

TUMACO_MUNICIPALITY = "San Andrés de Tumaco"

TUMACO_INSTITUTIONS: tuple[tuple[str, str], ...] = (
    ("IE_GENERAL_SANTANDER", "Institución Educativa General Santander"),
    ("IE_NUEVA_FLORIDA", "Institución Educativa Nueva Florida"),
    ("IE_LICEO_MAX_SEIDEL", "Institución Educativa Liceo Nacional Max Seidel"),
    ("IE_INTEGRADA_CHILVI", "Institución Educativa Integrada de Chilví"),
    (
        "IE_AGRO_SAN_LUIS_ROBLES",
        "Institución Educativa Agroindustrial San Luis Robles",
    ),
    (
        "IE_ITIN",
        "Institución Educativa Instituto Técnico Industrial Nacional (ITIN)",
    ),
    (
        "IE_ITPC",
        "Institución Educativa Instituto Técnico Popular de la Costa (ITPC)",
    ),
    (
        "IE_RM_BISCHOFF",
        "Institución Educativa Roberto Mario Bischoff (R.M. Bischoff)",
    ),
    ("IE_MISIONAL_STA_TERESITA", "Institución Educativa Misional Santa Teresita"),
    ("INST_VIGOTSKY", "Instituto Vigotsky"),
    ("COL_RAFAEL_POMBO", "Colegio Rafael Pombo"),
    ("IE_IBERIA", "Institución Educativa Iberia"),
    (
        "IE_CIUDADELA_EDU_TUMACO",
        "Institución Educativa Ciudadela Educativa Tumaco",
    ),
    (
        "IE_CIUDADELA_MIXTA_COLOMBIA",
        "Institución Educativa Ciudadela Mixta Colombia",
    ),
    (
        "IE_LICEO_SAN_ANDRES_TUMACO",
        "Institución Educativa Liceo San Andrés de Tumaco",
    ),
    (
        "IE_FCO_JOSE_CALDAS_BUCHELI",
        "Institución Educativa Francisco José de Caldas (Bucheli)",
    ),
)

INSTITUTION_NAMES: dict[str, str] = dict(TUMACO_INSTITUTIONS)


def selectable_institutions(
    collection_phase: str,
    authorized_codes: tuple[str, ...] | list[str] | set[str],
) -> list[tuple[str, str]]:
    """Lista mostrada en el formulario.

    En fase final solo aparecen las instituciones autorizadas por
    configuración; en piloto aparecen todas las instituciones del catálogo.
    """

    if collection_phase == "final":
        authorized = {code.strip().upper() for code in authorized_codes}
        return [item for item in TUMACO_INSTITUTIONS if item[0] in authorized]
    return list(TUMACO_INSTITUTIONS)
