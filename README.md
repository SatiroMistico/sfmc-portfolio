# SFMC Practice Case: Northwind Coffee Loyalty Program

End-to-end **Salesforce Marketing Cloud** practice case for a fictional global coffee brand with a loyalty program in three markets
(US, ES, CR). It follows the full Application Consultant workflow:
**client brief → technical spec → data model → SQL → AMPscript / SSJS → journey → QA → incident support.**

> Northwind Coffee is a fictional brand. This is a self-directed practice project; the code follows SFMC syntax but was not run
> against a live account.

| Area | Folder |
|---|---|
| Requirements → technical spec and data model (Data Extensions, Contact Builder) | [`01-requerimientos-a-spec`](01-requerimientos-a-spec/brief-y-spec.md) |
| SQL Query Activities: cleanup and dedupe, journey entry, segmentation, data quality, KPIs | [`02-sql-segmentacion`](02-sql-segmentacion/queries.sql) |
| AMPscript: localized email, unique coupon with `ClaimRow`, fallbacks | [`03-ampscript-email`](03-ampscript-email/welcome-email.html) |
| Automation Studio + Journey Builder: daily automation and welcome journey | [`04-journey`](04-journey/journey-bienvenida.md) |
| SSJS CloudPage: preference center with upsert and error logging | [`05-ssjs-centro-preferencias`](05-ssjs-centro-preferencias/cloudpage.html) |
| QA test plan and incident runbook | [`06-qa-e-incidencias`](06-qa-e-incidencias/) |

## Run the local demo

`python3 demo/run_demo.py` simulates the case with sample data (SQLite for the Data Extensions and queries, the AMPscript logic per
test case, the journey paths and the preference center) and opens an HTML report. Standard library only.

**Author:** Alejandro Chacón Gómez · Systems Engineer (Costa Rica)
