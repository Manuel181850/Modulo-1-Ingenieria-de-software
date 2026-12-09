# Reporte de Pruebas — Módulo Chatbots (Equipo 10)

- **Rama de trabajo:** `docs/e10-manuales-pruebas` (a partir de `main` actualizado tras fusión de PR #29)
- **Directorio:** `/workspaces/Modulo-1-Ingenieria-de-software/chatbots`
- **Entorno:** Linux — Python `3.14.2`, `pytest` `9.2.0`
- **Comando ejecutado:** `cd chatbots && pytest -v`
- **Resultado:** **18 passed in 0.08s**

## 1. Pruebas automatizadas ejecutadas (`tests/test_chatbot.py`)

### Normalización de folios y consultas básicas
- `test_normalizar_folio[UDINT-2026-0001]` — **PASSED**
- `test_normalizar_folio[UDint-2026-0001]` — **PASSED**
- `test_normalizar_folio[udint 2026 0001]` — **PASSED**
- `test_normalizar_folio[2026-0001]` — **PASSED**
- `test_folio_vacio_y_caso_inexistente` — **PASSED**
- `test_listar_casos_filtra_por_usuario_y_limite` — **PASSED**

### Flujo de vinculación, seguridad y desvinculación
- `test_flujo_feliz` — **PASSED**
- `test_codigo_tolera_minusculas_y_espacios` — **PASSED**
- `test_codigo_se_consume_y_no_se_vincula_dos_veces` — **PASSED**
- `test_argumento_invalido_y_sin_solicitud_previa` — **PASSED**
- `test_codigo_expirado` — **PASSED**
- `test_se_revoca_tras_demasiados_intentos` — **PASSED**
- `test_consultas_rechazadas_sin_vincular` — **PASSED**
- `test_desvincular_bloquea_consultas` — **PASSED**

### Consulta de casos y resiliencia ante fallos
- `test_consultar_caso_vinculado` — **PASSED**
- `test_caso_inexistente_o_folio_vacio` — **PASSED**
- `test_miscasos_lista_solo_los_asignados` — **PASSED**
- `test_api_caida_devuelve_mensaje_amable` — **PASSED**

## 2. Evidencia de ejecución
![Evidencia pytest - 18 passed](./Pruebas.png)

## 3. Pendientes externos para cierre v1.0
- Homologación de `backend/app/auth_jwt.py` (validación de usuarios activos/sesiones y respuestas `401/403` en `requerir_api_key`), consulta delegada con Equipo 4 y pruebas integradas finales en espera del **Equipo 2**.