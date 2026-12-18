# 6b. Runbook de incidencias (soporte)

Método que uso (lo aprendí en la NOC): **detectar → contener → diagnosticar → corregir → prevenir → comunicar**.

| Síntoma | Dónde mirar | Causa típica | Solución |
|---|---|---|---|
| El journey no envió hoy | Automation Studio → Activity history de `NW_Daily_Loyalty` | El import falló (archivo tarde o columnas cambiadas) | Re-ejecutar cuando llegue el archivo; validar el layout; avisar al cliente |
| Entraron 0 personas | Conteo de `Welcome_Entry`; Query Q2 | Formato de `JoinDate` distinto (texto vs fecha) | Corregir el tipo en el import o un CONVERT en la query |
| Emails con "Hi ," vacío | Preview con la fila afectada | Faltó el fallback o el campo se renombró | Agregar `IF EMPTY`; validar el nombre del campo |
| Cupones repetidos | `Coupon_Pool`, campo IsClaimed | Se usó Lookup en vez de ClaimRow | Cambiar a ClaimRow; auditar quién recibió duplicados |
| Error en la CloudPage | DE `Error_Log` | Cambió el nombre de la DE o un campo | Corregir; agregar prueba al plan de QA |
| Rebotes altos en un mercado | Tracking / `_Bounce` | Lista vieja o dominio con problemas | Pausar ese mercado; limpiar con Q4; revisar la reputación |

## Plantilla de comunicación al cliente (ejemplo ficticio)
> **Incident:** Welcome journey did not send on Dec 10 (US market).
> **Impact:** ~1,200 new members did not receive the email; no wrong emails were sent.
> **Cause:** The daily file arrived at 04:10 instead of 02:00, after the automation ran.
> **Fix:** Re-ran the automation at 04:30; all members received the email by 05:00.
> **Prevention:** Changed the trigger to File Drop (runs when the file arrives) and added an alert if no file by 03:00.
