#!/usr/bin/env python3
"""
Demo local del caso Northwind Coffee: simula SFMC con datos de ejemplo.
- Las Data Extensions son tablas SQLite.
- Las Query Activities se ejecutan con su equivalente en SQLite (mismas reglas; cambian solo las funciones de fecha/texto).
- El email AMPscript se reproduce en Python con la misma lógica (Lookup, ClaimRow, fallbacks) para cada caso de prueba.
- El journey se simula contacto por contacto.
Genera demo/index.html y lo abre en el navegador. Solo usa la librería estándar de Python.
"""
import html, json, os, sqlite3, webbrowser
from datetime import datetime, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
NOW = datetime.now()
def ago(**kw): return (NOW - timedelta(**kw)).strftime('%Y-%m-%d %H:%M:%S')

db = sqlite3.connect(':memory:')
q = db.execute

# ------------------------------------------------------------------ Data Extensions (datos de ejemplo)
q('CREATE TABLE Loyalty_Members_Staging (SubscriberKey TEXT, Email TEXT, FirstName TEXT, Market TEXT, JoinDate TEXT, OptIn INT)')
staging = [
    ('C001', ' John@Example.com ', 'John', 'us', ago(hours=3), 1),
    ('C001', 'john@example.com', 'John', 'US', ago(hours=30), 1),      # duplicado viejo -> se descarta
    ('C002', 'lucia@example.es', 'lucía', 'ES', ago(hours=5), 1),
    ('C003', 'maria@example.cr', '', 'CR', ago(hours=8), 1),            # sin nombre
    ('C004', 'bad-email', 'Pedro', 'CR', ago(hours=2), 1),              # email inválido
    ('C005', 'ana@example.mx', 'Ana', 'MX', ago(hours=4), 1),           # mercado desconocido
    ('C006', 'leo@example.cr', 'Leo', 'CR', ago(hours=6), 0),           # sin consentimiento
    ('C007', 'old@example.com', 'Olga', 'US', ago(days=10), 1),         # alta vieja (no entra a bienvenida)
    ('C008', 'unsub@example.com', 'Uma', 'US', ago(hours=1), 1),        # dado de baja
    (None, 'nokey@example.com', 'X', 'US', ago(hours=1), 1),            # sin SubscriberKey
]
db.executemany('INSERT INTO Loyalty_Members_Staging VALUES (?,?,?,?,?,?)', staging)
q('CREATE TABLE _Subscribers (SubscriberKey TEXT, Status TEXT)')
db.executemany('INSERT INTO _Subscribers VALUES (?,?)', [('C001', 'active'), ('C002', 'active'), ('C008', 'unsubscribed')])
q('CREATE TABLE Purchases (SubscriberKey TEXT, PurchaseDate TEXT, Amount REAL)')
db.executemany('INSERT INTO Purchases VALUES (?,?,?)', [('C001', ago(days=5), 4.5), ('C002', ago(days=40), 3.2), ('C007', ago(days=120), 6.0), ('C003', ago(days=2), 2500)])
q('CREATE TABLE Preferences (SubscriberKey TEXT PRIMARY KEY, Promotions INT, Products INT, Rewards INT, UpdatedAt TEXT)')
db.executemany('INSERT INTO Preferences VALUES (?,?,?,?,?)', [('C002', 0, 1, 1, ago(days=1))])
q('CREATE TABLE Content_By_Market (Market TEXT PRIMARY KEY, Lang TEXT, Subject TEXT, Greeting TEXT, CTA_Text TEXT, Currency TEXT)')
db.executemany('INSERT INTO Content_By_Market VALUES (?,?,?,?,?,?)', [
    ('US', 'en', 'Welcome to Northwind Rewards', 'Welcome', 'Discover your rewards', 'USD'),
    ('ES', 'es', 'Bienvenido a Northwind Rewards', 'Bienvenido', 'Descubre tus recompensas', 'EUR'),
    ('CR', 'es', '¡Pura vida! Bienvenido a Northwind', '¡Pura vida', 'Descubrí tus recompensas', 'CRC'),
])
pools = {'US': ['US-7Q2K', 'US-9M4T'], 'ES': ['ES-3H8P'], 'CR': []}   # CR agotado a propósito
for m, codes in pools.items():
    q(f'CREATE TABLE Coupon_Pool_{m} (CouponCode TEXT PRIMARY KEY, IsClaimed INT DEFAULT 0, SubscriberKey TEXT, ClaimedDate TEXT, Redeemed INT DEFAULT 0)')
    db.executemany(f'INSERT INTO Coupon_Pool_{m} (CouponCode) VALUES (?)', [(c,) for c in codes])

# ------------------------------------------------------------------ Query Activities (equivalente SQLite de queries.sql)
QUERIES = [
    ('Q4 · Calidad de datos → DQ_Rejected_Today', 'DQ_Rejected_Today', """
SELECT s.SubscriberKey, s.Email, s.Market,
  CASE WHEN s.SubscriberKey IS NULL THEN 'Missing SubscriberKey'
       WHEN TRIM(s.Email) NOT LIKE '%_@_%._%' THEN 'Invalid email'
       WHEN s.OptIn <> 1 OR s.OptIn IS NULL THEN 'No consent'
       WHEN UPPER(s.Market) NOT IN ('US','ES','CR') THEN 'Unknown market' END AS Reason
FROM Loyalty_Members_Staging s
WHERE s.SubscriberKey IS NULL OR TRIM(s.Email) NOT LIKE '%_@_%._%' OR s.OptIn <> 1 OR s.OptIn IS NULL
   OR UPPER(s.Market) NOT IN ('US','ES','CR')"""),
    ('Q1 · Limpieza + dedupe → Loyalty_Members', 'Loyalty_Members', """
SELECT SubscriberKey, Email, FirstName, Market, JoinDate, OptIn FROM (
  SELECT TRIM(s.SubscriberKey) AS SubscriberKey, LOWER(TRIM(s.Email)) AS Email,
         IFNULL(NULLIF(TRIM(s.FirstName), ''), '') AS FirstName, UPPER(s.Market) AS Market, s.JoinDate, s.OptIn,
         ROW_NUMBER() OVER (PARTITION BY s.SubscriberKey ORDER BY s.JoinDate DESC) AS rn
  FROM Loyalty_Members_Staging s
  WHERE s.SubscriberKey IS NOT NULL AND TRIM(s.Email) LIKE '%_@_%._%' AND TRIM(s.Email) NOT LIKE '% %'
    AND s.OptIn = 1 AND UPPER(s.Market) IN ('US','ES','CR')
) x WHERE x.rn = 1"""),
    ('Q2 · Nuevos de 24 h → Welcome_Entry (sendable)', 'Welcome_Entry', """
SELECT m.SubscriberKey, m.Email, m.FirstName, m.Market, m.JoinDate
FROM Loyalty_Members m LEFT JOIN _Subscribers sub ON sub.SubscriberKey = m.SubscriberKey
WHERE m.JoinDate >= datetime('now', 'localtime', '-24 hours') AND (sub.Status IS NULL OR sub.Status = 'active')"""),
    ('Q3 · Activos 90 días que aceptan promos → Promo_Active_90d', 'Promo_Active_90d', """
SELECT m.SubscriberKey, m.Email, m.FirstName, m.Market, MAX(p.PurchaseDate) AS LastPurchase
FROM Loyalty_Members m INNER JOIN Purchases p ON p.SubscriberKey = m.SubscriberKey
LEFT JOIN Preferences pr ON pr.SubscriberKey = m.SubscriberKey
WHERE p.PurchaseDate >= datetime('now', 'localtime', '-90 days') AND IFNULL(pr.Promotions, 1) = 1
GROUP BY m.SubscriberKey, m.Email, m.FirstName, m.Market"""),
]
query_results = []
for title, target, sql in QUERIES:
    cur = db.execute(sql)
    cols = [d[0] for d in cur.description]
    rows = cur.fetchall()
    db.execute(f'CREATE TABLE {target} AS {sql}')
    query_results.append((title, sql.strip(), cols, rows))

# ------------------------------------------------------------------ Email AMPscript (misma lógica en Python)
def lookup(table, field, key_field, key):
    r = db.execute(f'SELECT {field} FROM {table} WHERE {key_field} = ?', (key,)).fetchone()
    return r[0] if r else ''

def claim_row(market, sub_key):
    t = f'Coupon_Pool_{market}'
    try:
        r = db.execute(f'SELECT CouponCode FROM {t} WHERE IsClaimed = 1 AND SubscriberKey = ?', (sub_key,)).fetchone()
    except sqlite3.OperationalError:
        return ''  # no existe pool para ese mercado
    if r: return r[0]                                  # reenvío: mismo cupón
    r = db.execute(f'SELECT CouponCode FROM {t} WHERE IsClaimed = 0 LIMIT 1').fetchone()
    if not r: return ''                                # pool agotado
    db.execute(f"UPDATE {t} SET IsClaimed = 1, SubscriberKey = ?, ClaimedDate = datetime('now') WHERE CouponCode = ?", (sub_key, r[0]))
    return r[0]

def render_email(sub_key, market, name):
    market = market or 'US'
    greeting = lookup('Content_By_Market', 'Greeting', 'Market', market)
    cta = lookup('Content_By_Market', 'CTA_Text', 'Market', market)
    lang = lookup('Content_By_Market', 'Lang', 'Market', market)
    subject = lookup('Content_By_Market', 'Subject', 'Market', market)
    if not greeting:
        greeting, cta, lang, subject = 'Welcome', 'Discover your rewards', 'en', 'Welcome to Northwind Rewards'
    if not name:
        name = 'amigo' if lang == 'es' else 'there'
    coupon = claim_row(market, sub_key)
    es = lang == 'es'
    body = f"""<div class="mail"><div class="subj">✉️ {html.escape(subject)}</div>
<h2>{html.escape(greeting)}, {html.escape(name.title())}!</h2>
<p>{'Gracias por unirte a Northwind Rewards.' if es else 'Thanks for joining Northwind Rewards.'}</p>
{f'<p class="coupon">{"Tu cupón:" if es else "Your coupon:"} <b>{coupon}</b></p>' if coupon else f'<p class="nocoupon">{"Tu regalo de bienvenida te espera en la app." if es else "Your welcome gift is waiting in the app."}</p>'}
<p><a href="#">{html.escape(cta)}</a></p>
<p class="foot">{'Elegí qué emails recibir' if es else 'Choose which emails you get'}</p></div>"""
    return body, coupon

TESTS = [  # plan-de-pruebas.md
    ('Normal US', 'T001', 'US', 'John', 'Inglés, cupón US'),
    ('Normal ES', 'T002', 'ES', 'lucía', 'Español, "Lucía", cupón ES'),
    ('Sin nombre', 'T003', 'CR', '', 'Saludo "amigo"'),
    ('Mercado inválido', 'T004', 'MX', 'Ana', 'Cae a inglés (fallback), no rompe'),
    ('Pool agotado', 'T005', 'CR', 'Leo', 'Mensaje sin cupón'),
    ('Reenvío', 'T001', 'US', 'John', 'Mismo cupón que la 1.ª vez'),
]
emails = []
for label, key, market, name, expected in TESTS:
    body, coupon = render_email(key, market, name)
    emails.append((label, key, market, expected, body, coupon))
first_t001 = emails[0][5]
resend_ok = emails[5][5] == first_t001 and first_t001 != ''

# ------------------------------------------------------------------ Journey (simulación)
behavior = {'C001': (True, True), 'C002': (True, False), 'C003': (False, False)}   # (abrió, canjeó)
journey = []
for (sk, email, fname, market, _) in db.execute('SELECT * FROM Welcome_Entry ORDER BY SubscriberKey').fetchall():
    opened, redeemed = behavior.get(sk, (False, False))
    path = ['Entrada (Welcome_Entry)', 'Email 1: bienvenida + cupón', 'Wait 3 días']
    if opened:
        path.append('Engagement split: abrió ✔')
        path += ['Decision split: canjeó ✔', 'Salida: goal cumplido 🎯'] if redeemed else ['Decision split: no canjeó', 'Email 3: "tu cupón vence en 7 días"', 'Salida']
    else:
        path += ['Engagement split: no abrió', 'Email 2: recordatorio (otro asunto)', 'Wait 4 días', 'Salida']
    journey.append((sk, fname or '(sin nombre)', market, path))

# ------------------------------------------------------------------ HTML
def table(cols, rows):
    head = ''.join(f'<th>{html.escape(str(c))}</th>' for c in cols)
    body = ''.join('<tr>' + ''.join(f'<td>{html.escape("" if v is None else str(v))}</td>' for v in r) + '</tr>' for r in rows)
    return f'<table><tr>{head}</tr>{body or "<tr><td colspan=99><i>sin filas</i></td></tr>"}</table>'

staging_cols = ['SubscriberKey', 'Email', 'FirstName', 'Market', 'JoinDate', 'OptIn']
sections = []
sections.append(f"""<section id="datos"><h2>0 · Datos de entrada (archivo diario)</h2>
<p>10 filas con problemas a propósito: duplicado, email inválido, sin consentimiento, mercado desconocido, dado de baja, sin clave.</p>
{table(staging_cols, staging)}</section>""")
qs = ''
for title, sql, cols, rows in query_results:
    qs += f'<h3>{html.escape(title)} <span class="n">{len(rows)} filas</span></h3><details><summary>Ver SQL</summary><pre>{html.escape(sql)}</pre></details>{table(cols, rows)}'
sections.append(f'<section id="sql"><h2>1 · Query Activities (Automation Studio)</h2>{qs}</section>')
cards = ''
for label, key, market, expected, body, coupon in emails:
    cards += f'<div class="card"><div class="ct"><b>{label}</b> · {key} · {market}</div><div class="exp">Esperado: {html.escape(expected)}</div>{body}</div>'
sections.append(f"""<section id="email"><h2>2 · Email AMPscript para cada caso de prueba</h2>
<p class="{'ok' if resend_ok else 'bad'}">{'✔' if resend_ok else '✘'} Reenvío de T001 recibe el mismo cupón ({first_t001 or '—'}) gracias a ClaimRow.</p>
<div class="grid">{cards}</div></section>""")
js = ''.join(f'<div class="jr"><b>{sk} · {html.escape(n)} ({m})</b><div class="path">' + ''.join(f'<span>{html.escape(p)}</span>' for p in path) + '</div></div>' for sk, n, m, path in journey)
sections.append(f'<section id="journey"><h2>3 · Journey de bienvenida (simulado)</h2><p>Comportamiento simulado: C001 abre y canjea, C002 abre sin canjear, C003 no abre.</p>{js}</section>')
prefs = db.execute('SELECT * FROM Preferences').fetchall()
sections.append(f"""<section id="prefs"><h2>4 · Centro de preferencias (SSJS → UpsertData)</h2>
<p>Marcá opciones y guardá: simula el upsert en la Data Extension <code>Preferences</code> para el suscriptor <b>C001</b>.</p>
<form id="pf" class="pf"><label><input type="checkbox" name="Promotions" checked> Promotions</label>
<label><input type="checkbox" name="Products" checked> Product news</label>
<label><input type="checkbox" name="Rewards" checked> Rewards</label><button>Save</button> <span id="saved"></span></form>
<div id="ptable"></div></section>""")

page = f"""<!doctype html><html lang="es"><head><meta charset="utf-8"><title>Northwind Coffee · Demo SFMC</title>
<style>
body{{font:14px/1.5 -apple-system,BlinkMacSystemFont,sans-serif;margin:0;background:#f5f5f7;color:#1d1d1f}}
header{{background:linear-gradient(135deg,#5e5ce6,#0a84ff);color:#fff;padding:28px 40px}} header h1{{margin:0;font-size:26px}}
nav{{display:flex;gap:6px;padding:10px 40px;background:#fff;border-bottom:1px solid #ddd;position:sticky;top:0}} nav a{{color:#0a84ff;text-decoration:none;padding:4px 10px;border-radius:8px}} nav a:hover{{background:#eef4ff}}
section{{background:#fff;margin:18px 40px;padding:18px 22px;border-radius:14px;box-shadow:0 1px 3px rgba(0,0,0,.06)}}
table{{border-collapse:collapse;width:100%;font-size:12.5px;margin:8px 0}} th,td{{border-bottom:1px solid #eee;padding:5px 8px;text-align:left}} th{{background:#fafafa}}
pre{{background:#1d1d1f;color:#e6e6e6;padding:12px;border-radius:10px;overflow:auto;font-size:12px}}
.n{{font-size:12px;color:#0a84ff;background:#eef4ff;padding:2px 8px;border-radius:99px;margin-left:6px}}
.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:12px}} .card{{border:1px solid #e5e5e5;border-radius:12px;padding:10px}}
.ct{{font-size:13px}} .exp{{font-size:12px;color:#6e6e73;margin-bottom:6px}}
.mail{{background:#fffdf8;border:1px solid #eadfcf;border-radius:10px;padding:10px 14px}} .mail h2{{margin:6px 0;color:#6b3e1d}} .subj{{font-size:12px;color:#6e6e73}}
.coupon{{font-size:18px;background:#fff3e0;padding:6px 10px;border-radius:8px}} .nocoupon{{color:#a15c00}} .foot{{font-size:11px;color:#999}}
.ok{{color:#1e8e3e;font-weight:600}} .bad{{color:#c00;font-weight:600}}
.jr{{margin:10px 0}} .path{{display:flex;flex-wrap:wrap;gap:6px;margin-top:4px}} .path span{{background:#eef4ff;color:#0a4fb4;padding:3px 9px;border-radius:99px;font-size:12px}} .path span+span:before{{content:"→ ";color:#999}}
.pf label{{margin-right:14px}} .pf button{{background:#0a84ff;color:#fff;border:0;border-radius:8px;padding:5px 14px}}
</style></head><body>
<header><h1>☕ Northwind Coffee · Demo local de SFMC</h1><div>Simulación con datos de ejemplo · generado {NOW.strftime('%d/%m/%Y %H:%M')}</div></header>
<nav><a href="#datos">Datos</a><a href="#sql">SQL</a><a href="#email">Email</a><a href="#journey">Journey</a><a href="#prefs">Preferencias</a></nav>
{''.join(sections)}
<script>
const rows = {json.dumps([dict(zip(['SubscriberKey','Promotions','Products','Rewards','UpdatedAt'], r)) for r in prefs])};
function draw(){{ const h=['SubscriberKey','Promotions','Products','Rewards','UpdatedAt'];
 document.getElementById('ptable').innerHTML='<table><tr>'+h.map(x=>'<th>'+x+'</th>').join('')+'</tr>'+rows.map(r=>'<tr>'+h.map(x=>'<td>'+r[x]+'</td>').join('')+'</tr>').join('')+'</table>'; }}
document.getElementById('pf').onsubmit=e=>{{e.preventDefault(); const f=new FormData(e.target);
 const row={{SubscriberKey:'C001',Promotions:f.has('Promotions')?1:0,Products:f.has('Products')?1:0,Rewards:f.has('Rewards')?1:0,UpdatedAt:new Date().toLocaleString()}};
 const i=rows.findIndex(r=>r.SubscriberKey==='C001'); i>=0?rows[i]=row:rows.push(row); draw();
 document.getElementById('saved').textContent=i>=0?'✔ Actualizado (UpdateAdd)':'✔ Insertado (UpdateAdd)';}};
draw();
</script></body></html>"""

out = os.path.join(HERE, 'index.html')
with open(out, 'w', encoding='utf-8') as f:
    f.write(page)
print('Demo generada:', out)
for title, _, _, rows in query_results:
    print(f'  {title}: {len(rows)} filas')
print('  Reenvío mismo cupón:', 'OK' if resend_ok else 'FALLA')
if os.environ.get('NO_OPEN') != '1':
    webbrowser.open('file://' + out)
