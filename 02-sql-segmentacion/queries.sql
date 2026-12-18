/* =====================================================================
   Northwind Coffee: Query Activities (SFMC usa un subconjunto de T-SQL:
   solo SELECT, sin variables, sin tablas temporales; ROW_NUMBER sí funciona)
   ===================================================================== */

/* Q1. Limpieza + dedupe del archivo diario
   Destino: Loyalty_Members · Acción: Update (upsert por SubscriberKey)
   - Quita emails inválidos y filas sin consentimiento
   - Si un miembro viene repetido, se queda la fila más reciente           */
SELECT SubscriberKey, Email, FirstName, Market, JoinDate, OptIn
FROM (
    SELECT
        LTRIM(RTRIM(s.SubscriberKey))      AS SubscriberKey,
        LOWER(LTRIM(RTRIM(s.Email)))       AS Email,
        ISNULL(NULLIF(LTRIM(RTRIM(s.FirstName)), ''), '') AS FirstName,
        UPPER(s.Market)                    AS Market,
        s.JoinDate,
        s.OptIn,
        ROW_NUMBER() OVER (PARTITION BY s.SubscriberKey ORDER BY s.JoinDate DESC) AS rn
    FROM Loyalty_Members_Staging s
    WHERE s.SubscriberKey IS NOT NULL
      AND LTRIM(RTRIM(s.Email)) LIKE '%_@_%._%'      -- validar DESPUÉS de quitar espacios
      AND LTRIM(RTRIM(s.Email)) NOT LIKE '% %'
      AND s.OptIn = 1
      AND UPPER(s.Market) IN ('US', 'ES', 'CR')
) x
WHERE x.rn = 1


/* Q2. Entrada del journey de bienvenida: altas de las últimas 24 h
   Destino: Welcome_Entry (sendable) · Acción: Overwrite
   - Excluye a quien ya se dio de baja (All Subscribers) o rebotó          */
SELECT m.SubscriberKey, m.Email, m.FirstName, m.Market, m.JoinDate
FROM Loyalty_Members m
LEFT JOIN _Subscribers sub ON sub.SubscriberKey = m.SubscriberKey
WHERE m.JoinDate >= DATEADD(HOUR, -24, GETDATE())
  AND (sub.Status IS NULL OR sub.Status = 'active')


/* Q3. Segmento de campaña: clientes activos (compraron en 90 días) que aceptan promociones
   Destino: Promo_Active_90d · Acción: Overwrite                          */
SELECT m.SubscriberKey, m.Email, m.FirstName, m.Market, MAX(p.PurchaseDate) AS LastPurchase
FROM Loyalty_Members m
INNER JOIN Purchases p   ON p.SubscriberKey = m.SubscriberKey
LEFT JOIN Preferences pr ON pr.SubscriberKey = m.SubscriberKey
WHERE p.PurchaseDate >= DATEADD(DAY, -90, GETDATE())
  AND ISNULL(pr.Promotions, 1) = 1          -- sin registro de preferencias = acepta (opt-in inicial)
GROUP BY m.SubscriberKey, m.Email, m.FirstName, m.Market


/* Q4. Calidad de datos: reporte de filas rechazadas para devolver al cliente
   Destino: DQ_Rejected_Today · Acción: Overwrite                         */
SELECT s.SubscriberKey, s.Email, s.Market,
    CASE
        WHEN s.SubscriberKey IS NULL                 THEN 'Missing SubscriberKey'
        WHEN LTRIM(RTRIM(s.Email)) NOT LIKE '%_@_%._%' THEN 'Invalid email'
        WHEN s.OptIn <> 1 OR s.OptIn IS NULL         THEN 'No consent'
        WHEN UPPER(s.Market) NOT IN ('US','ES','CR') THEN 'Unknown market'
    END AS Reason
FROM Loyalty_Members_Staging s
WHERE s.SubscriberKey IS NULL
   OR LTRIM(RTRIM(s.Email)) NOT LIKE '%_@_%._%'
   OR s.OptIn <> 1 OR s.OptIn IS NULL
   OR UPPER(s.Market) NOT IN ('US','ES','CR')


/* Q5. KPI: canje de cupones de bienvenida por mercado (para el reporte al cliente)
   Usa la vista de sistema _Open                                           */
SELECT c.Market,
       COUNT(*)                                             AS Claimed,
       SUM(CASE WHEN o.SubscriberKey IS NOT NULL THEN 1 ELSE 0 END) AS OpenedWelcome
FROM Coupon_Pool_All c   -- vista unificada: Query que une Coupon_Pool_US/ES/CR con su Market
LEFT JOIN (SELECT DISTINCT SubscriberKey FROM _Open WHERE EventDate >= DATEADD(DAY, -30, GETDATE())) o
       ON o.SubscriberKey = c.SubscriberKey
WHERE c.IsClaimed = 1
GROUP BY c.Market
