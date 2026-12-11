# RestoLux — Smart Restaurant Management Platform

RestoLux is a full-stack restaurant management system built as a Final Year Project. It brings
together point-of-sale ordering, a kitchen display, table and reservation management, recipe-based
inventory, customer online ordering and reviews, business analytics and four machine-learning
services in one application with a real database and role-based security.

| | |
|---|---|
| **Backend** | Python 3.13, Flask 3 REST API, SQLite (WAL mode), PyJWT, Werkzeug PBKDF2 password hashing |
| **AI / ML** | scikit-learn (Gradient Boosting, Logistic Regression + TF-IDF, K-Means), pandas, NumPy |
| **Frontend** | Single-page app in plain ES modules (no build step), hand-written SVG charts, responsive down to phone width |
| **Testing** | pytest: 50 automated API, security and ML tests |
| **Deployment** | Dockerfile + gunicorn, Railway config, health check endpoint |

---

## 1. Features

### Roles

| Role | What they can do |
|---|---|
| **Admin** | Everything, plus user and role management, restaurant settings and the audit log |
| **Manager** | Menu, recipes, inventory, tables, orders, reservations, reviews, analytics, AI insights; discounts up to 100% |
| **Waiter** | POS ordering, adding/removing items, payments (discounts up to 10%), tables, reservations, serving |
| **Chef** | Kitchen display (start / ready), dish availability, stock waste and adjustments |
| **Customer** | Self-registration, online takeaway/delivery orders, live order tracking, table booking, reviews |

Roles are checked on **every API request on the server** (the token's role is re-read from the
database, so deactivating a user or changing their role takes effect immediately). The UI only hides
what a role cannot use; it is not the security boundary.

### Public website

Visitors land on a dark, cinematic restaurant website (`#/home`) before signing in: a hero with
the signature dish, **Chef's Picks** ranked live from real orders, the full menu with category
filters and dish photos, the restaurant story, recent 4–5★ reviews, an order/booking banner and a
footer with address and opening hours taken from Settings. Hover effects include lifting cards,
zooming photos, a light sweep across buttons, a pointer-following glow on Chef's Picks, animated
nav underlines and scroll-reveal animations (all switched off for users who prefer reduced motion).
"Order Online" and "Book a Table" lead to registration or straight into the app when signed in.

**Photos** are real food photographs from Wikimedia Commons (free Creative Commons / public-domain
licences), mapped per dish in `app/images.py` and loaded from Wikimedia. The website's *Photo
credits* link lists each source page with its author and licence. Managers can replace any dish
photo with their own `https://` image in **Menu → Edit**. If a photo cannot load (e.g. offline),
a styled placeholder is shown instead.

### Modules

- **POS ordering** — dine-in, takeaway and delivery; menu grid with category tabs and search; live
  totals with tax; AI "goes well with" suggestions as the cart changes.
- **Order lifecycle** — `pending → preparing → ready → served → completed` (or `cancelled`), with
  per-role transition rules. An order cannot be completed until it is paid.
- **Kitchen display (KDS)** — three columns, oldest tickets first, colour-coded by age, auto-refresh.
- **Payments & invoices** — cash/card/wallet, change calculation, role-limited discounts, printable receipt.
- **Tables** — live floor view (available / occupied / reserved / cleaning), open bill per table.
- **Reservations** — opening-hours and 60-day window checks, overlap detection per table,
  best-fit automatic table assignment, status workflow.
- **Menu & recipes** — categories, dishes, prices, spice level, veg flag, availability, and a recipe
  (ingredients per portion) for each dish.
- **Inventory** — stock levels, reorder levels, suppliers, stock value; **stock is deducted
  automatically from recipes when the kitchen starts an order**; orders that would exceed stock are
  refused; full stock-movement history (purchase / usage / waste / adjustment).
- **Reviews** — customers review completed orders; every review is scored by the sentiment model.
- **Analytics** — KPIs with period-over-period change, revenue trend, orders per day, top dishes,
  category revenue, weekday × hour heatmap, channels, payment methods, waiter performance, CSV export.
- **Administration** — user management, restaurant/invoice/tax settings, audit log of every change.

### AI / ML services

| Service | Technique | Where it is used |
|---|---|---|
| **Demand forecasting** | Global `GradientBoostingRegressor` over every dish's daily sales. Features: day of week, last week's value, 7- and 28-day means, long-run mean, weekend flag. Evaluated on a 14-day hold-out against a seasonal-naive baseline (same weekday last week), then refit and rolled forward day by day. | AI Insights → Demand forecast; dashboard insights |
| **Inventory purchase planning** | Forecast portions × recipe quantities → ingredient usage → days of cover → suggested order with a 20% safety buffer and cost estimate. | Inventory → AI reorder plan; dashboard "Stock at risk" |
| **Recommendations** | Item-to-item cosine similarity on order baskets + association rules (support, confidence, lift). Personalised "order again" and "you may like" for customers. | POS / customer cart suggestions; AI Insights → Menu pairings |
| **Review sentiment** | TF-IDF (word 1–2-grams + character 2–5-grams, negation-aware) + Logistic Regression, trained on 200 labelled restaurant reviews in English and Roman Urdu; 5-fold cross-validated. Aspect detection (food, service, price, ambience, delivery) scores each aspect on the clause that mentions it. | Every new review; Reviews page tester; AI Insights → Review sentiment |
| **Customer segmentation** | RFM features (recency, frequency, monetary), log-scaled and standardised, clustered with K-Means (k=4); silhouette score reported. Segments: Champions, Loyal Regulars, Needs Attention, At Risk, each with a suggested action. | AI Insights → Customer segments; churn insight |

Models are trained on the restaurant's own data and cached; they retrain automatically when new
orders arrive (the cache key is the latest order id). Model metrics are shown in the UI so results
can be judged honestly — for example, on the demo data the forecaster beats the seasonal-naive
baseline by roughly 15–20% MAE, and the sentiment model's cross-validated accuracy is about 75%.

---

## 2. Run it locally

Requirements: Python 3.11+ (3.13 tested).

```bash
cd restolux
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
python run.py
```

Open <http://127.0.0.1:5000>. On first start the database is created in `instance/restolux.db`
and filled with **120 days of realistic demo data** (≈4,500 orders, 45 customers, 25 dishes,
28 ingredients, reviews and reservations), generated relative to today's date.

To start again from fresh demo data, stop the server and delete `instance/restolux.db`.

### Demo accounts

| Role | Email | Password |
|---|---|---|
| Admin | admin@restolux.pk | Admin@123 |
| Manager | manager@restolux.pk | Manager@123 |
| Waiter | waiter@restolux.pk | Waiter@123 |
| Chef | chef@restolux.pk | Chef@123 |
| Customer | customer@restolux.pk | Customer@123 |

The sign-in page has one-tap buttons that fill these in.

### Suggested demo script (≈5 minutes)

1. **Waiter** → *New Order*: pick a table, add Chicken Biryani — note the AI suggestions (Raita, Soft
   Drink) — and send to kitchen.
2. **Chef** → *Kitchen Display*: press *Start* (stock is deducted; see *Inventory → Movements*), then *Ready*.
3. **Waiter** → *Orders*: mark served, take payment (cash with change), print the invoice; the table moves to *cleaning*.
4. **Customer** → *Order Food*: personalised picks, place a delivery order, then write a review in Roman Urdu.
5. **Manager** → *Dashboard*, *Analytics* and *AI Insights* (forecast chart, purchase plan, segments, pairings, sentiment).

---

## 3. Run the tests

```bash
python -m pytest -q
```

50 tests cover authentication (registration, login throttling, forged tokens, deactivation,
password change), role-based access, menu/recipe/inventory CRUD and validation, the complete order
lifecycle including stock deduction, payments, discounts and privacy between customers,
reservation conflicts and rules, every ML service, analytics, CSV formula-injection protection,
security headers, SQL-injection resistance and the audit log. Each test runs against its own copy
of a seeded database.

---

## 4. Configuration

All settings are environment variables (see `.env.example`):

| Variable | Default | Purpose |
|---|---|---|
| `RESTOLUX_ENV` | `development` | `production` enables HSTS and refuses to start without a strong `SECRET_KEY` |
| `SECRET_KEY` | random per start | Signs login tokens. **Required (32+ chars) in production** |
| `DATABASE_PATH` | `instance/restolux.db` | SQLite file location (use a persistent volume in the cloud) |
| `TIMEZONE` | `Asia/Karachi` | Time zone for timestamps, reports and booking hours |
| `JWT_EXPIRES_MINUTES` | `480` | Session length |
| `ADMIN_EMAIL` / `ADMIN_PASSWORD` | demo values | Admin account created on first start |
| `SEED_DEMO_DATA` | `true` | `false` creates a clean database (settings + admin only) |

Tax rate, currency, restaurant name/address/NTN for invoices and booking hours are edited in the app
under **Settings & Audit**.

---

## 5. Deploy (Railway, via GitHub)

1. Push this folder to a GitHub repository.
2. In Railway: **New Project → Deploy from GitHub repo**. The included `Dockerfile` and
   `railway.json` are picked up automatically (health check: `/api/health`).
3. Add a **Volume** to the service mounted at `/data` so the SQLite database survives redeploys.
4. Set variables: `RESTOLUX_ENV=production`, `SECRET_KEY=<long random string>`,
   `ADMIN_PASSWORD=<your password>`, and `SEED_DEMO_DATA=true` for a demo or `false` for real use.
5. Generate a public domain under **Settings → Networking**.

Any Docker host works the same way: `docker build -t restolux . && docker run -p 8000:8000 -v restolux-data:/data -e SECRET_KEY=... restolux`.

---

## 6. Security measures

- Passwords hashed with PBKDF2-SHA256 (600,000 iterations, random salt); password strength rules.
- Signed JWT bearer tokens with expiry; user and role re-checked from the database on every request.
- Server-side role checks on every endpoint, plus ownership checks (customers only ever see their own
  orders, reservations and reviews — other records return 404).
- Login throttling: repeated failures per email + IP are blocked for 15 minutes.
- All SQL uses bound parameters; column names in dynamic `UPDATE`s come only from validated schemas.
- Every request body is validated (types, ranges, lengths, formats, allowed values) with per-field errors.
- Frontend escapes every interpolated value by default (tagged-template helper); no inline scripts.
- Headers: Content-Security-Policy, X-Frame-Options DENY, nosniff, Referrer-Policy, Permissions-Policy, HSTS in production.
- CSV export neutralises spreadsheet formula injection.
- Request size limit (1 MB), JSON error responses without stack traces, audit log of all changes.
- Soft deletes keep order history and analytics consistent.

---

## 7. Project structure

```
restolux/
├── app/
│   ├── __init__.py          # app factory, error handling, security headers, SPA serving
│   ├── config.py            # environment-based configuration
│   ├── schema.sql           # 13 tables, constraints and indexes
│   ├── db.py                # SQLite helpers (parameterised queries, pagination)
│   ├── security.py          # JWT, password hashing, RBAC decorator, validation, throttling, audit
│   ├── seed.py              # base data + realistic demo data generator
│   ├── ml/                  # forecast.py, recommender.py, sentiment.py, segmentation.py
│   └── routes/              # auth, users, menu, inventory, tables, reservations, orders,
│                            # reviews, analytics, ai, admin
├── frontend/
│   ├── index.html, css/app.css, img/logo.svg
│   └── js/                  # app.js (router/shell), api.js, ui.js, charts.js, views/*.js
├── tests/                   # pytest suite (50 tests)
├── docs/                    # ARCHITECTURE.md, API.md
├── Dockerfile, Procfile, railway.json, wsgi.py, run.py
└── requirements.txt, requirements-dev.txt, .env.example
```

See `docs/ARCHITECTURE.md` for the design and data model, and `docs/API.md` for every endpoint.

---

## 8. Known limitations and future work

- SQLite suits a single restaurant on one server. A multi-branch version would move to PostgreSQL
  and run several workers; the login throttle and model cache would then move to Redis.
- The kitchen display polls every 15 s; WebSockets would make updates instant.
- Card and wallet payments are recorded, not processed — integrating a payment gateway (e.g.
  JazzCash, Easypaisa or a card processor) would be the next step.
- The sentiment model is trained on a small hand-labelled corpus; accuracy would improve with real,
  labelled reviews collected by the system over time.
- Demo data is synthetic (generated with realistic weekly patterns, pairings and trends) and is
  labelled as such; forecasts on a real restaurant need a few weeks of real orders first.
