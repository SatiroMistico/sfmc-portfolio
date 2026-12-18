# 4. Journey de bienvenida + automatización diaria

## Automation Studio: "NW_Daily_Loyalty" (todos los días, 02:30)
1. **Import Activity**: archivo SFTP `loyalty_YYYYMMDD.csv` → `Loyalty_Members_Staging` (Overwrite)
2. **Query Q4** (calidad de datos) → `DQ_Rejected_Today`
3. **Query Q1** (limpieza y dedupe) → `Loyalty_Members` (Update)
4. **Query Q2** (nuevos de 24 h) → `Welcome_Entry` (Overwrite)
5. **Verification Activity**: si `Welcome_Entry` tiene 0 filas o más de 50 000, detener y avisar por email al equipo (protege de un archivo vacío o duplicado)

## Journey Builder: "NW_Welcome"
```
[Entrada: Welcome_Entry, evaluar nuevos registros diario 03:00]
        │   Re-entry: no (cada persona entra una sola vez)
        ▼
[Email 1: Bienvenida + cupón (AMPscript)]
        ▼
[Wait: 3 días]
        ▼
[Engagement Split: ¿abrió Email 1?]
   ├── Sí ──▶ [Decision Split: ¿canjeó cupón? (Coupon_Pool_<Mercado>.Redeemed)]
   │              ├── Sí ──▶ [Salida: éxito]
   │              └── No ──▶ [Email 3: "Tu cupón vence en 7 días"] ──▶ Salida
   └── No ──▶ [Email 2: recordatorio con otro asunto] ──▶ [Wait 4 días] ──▶ Salida
```
- **Goal**: canje del cupón (las personas salen del journey cuando lo cumplen).
- **Exit criteria**: se dio de baja o `Preferences.Promotions = false`.
- **Envío respetando la zona horaria**: Send Time Optimization, o un Wait "hasta las 9:00" según `Market`.
