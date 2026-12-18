# 1. Del brief del cliente a la especificación técnica

## Brief del cliente (tal como llega, ambiguo a propósito)
> "Queremos darle la bienvenida a los nuevos miembros del programa de lealtad en cada país, en su idioma, y que reciban
> un cupón. Si no abren, recordarles. Y que puedan elegir qué emails reciben."

## Preguntas que hago antes de construir (clarificación)
1. ¿Qué cuenta como "nuevo miembro"? → Alta en el programa en las últimas 24 h, con email válido y consentimiento.
2. ¿Idiomas por mercado? → US: inglés · ES: español · CR: español (tono distinto, moneda CRC).
3. ¿El cupón es único por persona o genérico? → Único, de un pool cargado por el cliente.
4. ¿Cuántos recordatorios y cada cuánto? → 1 recordatorio a los 3 días si no abrió.
5. ¿Qué categorías puede elegir el usuario? → Promociones, Novedades de producto, Recompensas.
6. ¿De dónde vienen los datos y con qué frecuencia? → Archivo diario por SFTP a las 02:00 (CSV, UTF-8).
7. ¿KPIs? → Tasa de apertura, canje de cupón, bajas.

## Especificación técnica (resumen)
| Requisito | Solución SFMC |
|---|---|
| Ingesta diaria | Automation Studio: File Drop/Schedule 02:30 → Import Activity → `Loyalty_Members_Staging` |
| Limpieza y calidad | Query Activity: dedupe por `SubscriberKey`, email válido, consentimiento → `Loyalty_Members` |
| Nuevos miembros | Query Activity → `Welcome_Entry` (sendable), entrada del journey |
| Cupón único | `ClaimRow()` sobre `Coupon_Pool_<Mercado>` en el email (AMPscript) |
| Idioma y moneda | Contenido dinámico por `Market` + `Lookup` a `Content_By_Market` |
| Recordatorio | Journey Builder: Wait 3 días → Engagement Split (opened) |
| Preferencias | CloudPage con SSJS → `Preferences` (upsert) |
| Supresión | Excluir bajas y `Preferences.Promotions = false` |

## Modelo de datos (Data Extensions)
| Data Extension | Campos clave | Sendable | Relación |
|---|---|---|---|
| `Loyalty_Members_Staging` | SubscriberKey, Email, FirstName, Market, JoinDate, OptIn | No | Import crudo |
| `Loyalty_Members` | **SubscriberKey (PK)**, Email, FirstName, Market, JoinDate, OptIn, Tier | No | Fuente maestra |
| `Welcome_Entry` | **SubscriberKey (PK)**, Email, FirstName, Market, JoinDate | **Sí** (SubscriberKey → Subscriber Key) | Entrada del journey |
| `Coupon_Pool_US` / `_ES` / `_CR` | **CouponCode (PK)**, IsClaimed, SubscriberKey, ClaimedDate (default: fecha actual), Redeemed | No | ClaimRow |
| `Content_By_Market` | **Market (PK)**, Lang, Subject, Greeting, CTA_Text, Currency | No | Lookup |
| `Preferences` | **SubscriberKey (PK)**, Promotions, Products, Rewards, UpdatedAt | No | 1:1 con Loyalty_Members |

En Contact Builder, `Loyalty_Members.SubscriberKey` se relaciona 1:1 con Contact Key, y `Preferences` también 1:1.
