"""Valores iniciales de los catálogos demográficos.

Desde dic 2026 las instituciones, municipios y opciones demográficas se
administran en la base de datos (panel `/investigacion/gestion`). Este módulo
conserva los valores con los que se siembran esas tablas y sirve de respaldo
si la migración todavía no se ha aplicado.

El código de institución (máx. 30 caracteres) es lo que se guarda en
`assessment_sessions.institution_code`; el nombre solo se muestra en la
interfaz. Para la recolección final, `AUTHORIZED_INSTITUTION_CODES` debe usar
estos mismos códigos.
"""

from __future__ import annotations

TUMACO_MUNICIPALITY = "San Andrés de Tumaco"
TUMACO_MUNICIPALITY_CODE = "TUMACO"

DEFAULT_MUNICIPALITIES: tuple[tuple[str, str], ...] = (
    (TUMACO_MUNICIPALITY_CODE, TUMACO_MUNICIPALITY),
)

# (campo, código, etiqueta, protegido). Los códigos protegidos están ligados a
# restricciones de la base o a análisis ya definidos y no se pueden borrar.
DEFAULT_DEMOGRAPHIC_OPTIONS: tuple[tuple[str, str, str, bool], ...] = (
    ("zone", "urbana", "Urbana", True),
    ("zone", "rural", "Rural", True),
    ("gender_self_reported", "mujer", "Mujer", False),
    ("gender_self_reported", "hombre", "Hombre", False),
    ("gender_self_reported", "no_binario", "No binario", False),
    ("gender_self_reported", "otro", "Otro", False),
    (
        "gender_self_reported",
        "prefiero_no_responder",
        "Prefiero no responder",
        False,
    ),
    ("has_career_in_mind", "si", "Sí", True),
    ("has_career_in_mind", "no", "No", True),
    ("has_career_in_mind", "no_estoy_seguro", "No estoy seguro", True),
)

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

