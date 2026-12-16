# Bitácora de versiones del dataset

## Estado actual

Todavía no existe un release definitivo v1.0 de datos reales. La infraestructura de versionado y congelación se implementó en la Fase 5.

## 2026-12-11 — orden de recolección V3 (mismo contrato V2)

Los gustos G01–G12, materias y actividades se recogen ahora **después de T01–T03 y antes de los 60 ítems O*NET**, y se bloquean al responder el primer ítem. Flujo: consentimiento → demografía → T01–T03 → gustos/materias/actividades → 60 ítems O*NET → resultado. La evaluación se finaliza al responder el ítem 60. Objetivo: que ninguna respuesta complementaria quede influida por el instrumento que genera Y. Los datos recogidos con órdenes anteriores no deben mezclarse en un mismo release.

## 2026-12-10 — contrato VOC_RIASEC_TEXT_X_V2

Cambios metodológicos respecto a V1:

1. **Orden de recolección.** Las preguntas abiertas T01–T03 se recogen inmediatamente después de los datos demográficos y **antes** de los 60 ítems O*NET y de G01–G12. Al responder el primer ítem O*NET, T01–T03 quedan bloqueadas. Objetivo: que el texto libre (X) no esté influido por las actividades que el estudiante acaba de leer en el instrumento que genera Y. Flujo: consentimiento → demografía → T01–T03 → 60 ítems O*NET → gustos/materias/actividades → resultado.
2. **Código Holland con desempate explícito.** Se añaden `holland_code_resolved` y `tie_break_level` (protocolo `HOLLAND_TIE_BREAK_V1`, `target_protocol_version = RIASEC_TARGETS_V2_SIX_SCORES_PRIMARY_TIEBREAK`). Con puntajes enteros 0–40 los empates en las tres primeras posiciones son frecuentes (≈38 % en una estimación exploratoria con datos externos de 60 ítems), por lo que `holland_code` estricto quedaría nulo para muchos estudiantes. Regla jerárquica: (1) puntaje; (2) número de respuestas 5; (3) número de respuestas 4–5; (4) orden fijo R‑I‑A‑S‑E‑C. `tie_break_level` = 0 sin empate, 1–2 resuelto por intensidad, 3 resuelto por orden fijo. `holland_code` estricto se conserva sin cambios.

Recomendación de análisis: usar `holland_code_resolved` como etiqueta principal y reportar sensibilidad excluyendo `tie_break_level = 3`.

Los datos piloto recogidos con el orden V1 no deben mezclarse con datos V2 en un mismo release. Los resultados calculados antes de la migración `c9d1e3f5a7b9` tienen `holland_code_resolved` nulo hasta recalcularse.

## 2026-10-13 — contrato VOC_RIASEC_TEXT_X_V1

Se define el contrato primario para comparación de arquitecturas:

- X común: `texto_combinado`;
- Y primaria: seis puntajes RIASEC;
- targets derivados conservados para análisis;
- separación determinista a nivel participante;
- proporciones de train/validation/test obligatoriamente explícitas;
- snapshots y hashes SHA-256 por registro y por release;
- diccionario de datos y manifiesto generables;
- release final bloqueado mientras la validación profesional/local del instrumento siga pendiente.

## Regla de versionado

Cada cambio en variables, reglas de limpieza, definición de X/Y, protocolo de split, instrumento o scoring exige una nueva versión del release y debe conservarse en esta bitácora.

No se sustituye silenciosamente un dataset ya utilizado en experimentos.
