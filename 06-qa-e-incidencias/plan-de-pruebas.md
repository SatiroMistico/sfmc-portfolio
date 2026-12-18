# 6a. Plan de pruebas (QA) antes de activar

## Datos de prueba (Data Extension `Welcome_Entry_TEST`)
| Caso | SubscriberKey | Market | FirstName | Esperado |
|---|---|---|---|---|
| Normal US | T001 | US | John | Inglés, "Welcome, John!", cupón US |
| Normal ES | T002 | ES | lucía | Español, "Lucía" (ProperCase), cupón ES |
| Sin nombre | T003 | CR | (vacío) | "amigo" como saludo |
| Mercado inválido | T004 | MX | Ana | Cae a US (fallback), no rompe el envío |
| Pool agotado | T005 | CR | Leo | Mensaje alternativo sin cupón |
| Reenvío | T001 | US | John | Mismo cupón que la primera vez (ClaimRow) |

## Checklist
- [ ] **Preview & Test** de Content Builder con cada fila de prueba (las 6)
- [ ] Envío de prueba a **seed list** (Gmail, Outlook, móvil); revisar render y modo oscuro
- [ ] Links: todos con alias y seguimiento; el de preferencias abre la CloudPage correcta
- [ ] Queries: correr Q1–Q4 sobre datos de prueba y contar filas esperadas
- [ ] Journey: **Test mode** con 2 contactos (uno abre, otro no) y revisar cada rama
- [ ] Verificar exclusiones: un contacto dado de baja NO entra al journey
- [ ] Revisar zona horaria y hora de envío por mercado
- [ ] Aprobación del cliente (capturas + lista de casos) antes de activar
