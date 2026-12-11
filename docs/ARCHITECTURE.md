# RestoLux — Architecture

## 1. System overview

```mermaid
flowchart LR
  subgraph Browser["Browser (desktop, tablet, phone)"]
    SPA["Single-page app<br/>ES modules · hash router<br/>role-based navigation"]
  end
  subgraph Server["Flask application (gunicorn)"]
    API["REST API /api/*<br/>11 blueprints"]
    SEC["security.py<br/>JWT · RBAC · validation<br/>throttling · audit"]
    ML["ml/<br/>forecast · recommender<br/>sentiment · segmentation"]
    DB[("SQLite (WAL)<br/>13 tables")]
  end
  SPA -- "JSON over HTTPS<br/>Bearer token" --> API
  API --> SEC
  API --> ML
  API --> DB
  ML --> DB
```

- **Presentation layer** — `frontend/`: a dependency-free SPA. `api.js` wraps `fetch` and the
  session; `ui.js` provides an auto-escaping HTML template tag, forms with server-side field errors,
  modals and toasts; `charts.js` draws SVG charts; one module per screen in `views/`.
- **Application layer** — `app/routes/`: one Flask blueprint per domain. Each handler validates
  input, enforces role and ownership rules, applies business rules, writes an audit entry and
  commits in one transaction (errors roll back).
- **Intelligence layer** — `app/ml/`: models read directly from the database, are cached by data
  version, and expose plain dictionaries to the API.
- **Data layer** — `app/db.py` + `schema.sql`: SQLite with foreign keys, CHECK constraints and
  indexes; parameterised queries only.

## 2. Request lifecycle

1. The SPA sends `Authorization: Bearer <JWT>`.
2. `@auth_required(roles…)` verifies the signature and expiry, loads the user from the database
   (so deactivation and role changes apply immediately) and checks the role.
3. `validate()` cleans the body against a schema (type, range, length, pattern, choices) and returns
   422 with per-field messages if anything is wrong.
4. The handler applies business rules (e.g. status transitions, stock, booking conflicts) and raises
   `ApiError(409, …)` on a rule violation; the error handler rolls back the transaction.
5. `audit()` records who did what; `commit()` persists everything atomically.
6. An `after_request` hook adds security headers.

## 3. Data model

```mermaid
erDiagram
  USERS ||--o{ ORDERS : "places (customer)"
  USERS ||--o{ ORDERS : "serves (waiter)"
  USERS ||--o{ RESERVATIONS : books
  USERS ||--o{ REVIEWS : writes
  USERS ||--o{ AUDIT_LOGS : performs
  USERS ||--o{ STOCK_MOVEMENTS : records
  CATEGORIES ||--o{ MENU_ITEMS : groups
  MENU_ITEMS ||--o{ RECIPE_ITEMS : "made of"
  INGREDIENTS ||--o{ RECIPE_ITEMS : "used in"
  INGREDIENTS ||--o{ STOCK_MOVEMENTS : tracks
  DINING_TABLES ||--o{ ORDERS : hosts
  DINING_TABLES ||--o{ RESERVATIONS : "assigned to"
  ORDERS ||--|{ ORDER_ITEMS : contains
  MENU_ITEMS ||--o{ ORDER_ITEMS : "ordered as"
  ORDERS ||--o| REVIEWS : "reviewed in"

  USERS {
    int id PK
    text email UK
    text role
    text password_hash
    int is_active
  }
  MENU_ITEMS {
    int id PK
    int category_id FK
    text name UK
    real price
    int is_available
    int is_deleted
  }
  INGREDIENTS {
    int id PK
    text name UK
    text unit
    real stock_qty
    real reorder_level
    real unit_cost
  }
  RECIPE_ITEMS {
    int menu_item_id PK
    int ingredient_id PK
    real quantity
  }
  ORDERS {
    int id PK
    text order_number UK
    text order_type
    text status
    text payment_status
    real total
    int stock_deducted
  }
  ORDER_ITEMS {
    int id PK
    int order_id FK
    int menu_item_id FK
    text item_name
    real unit_price
    int quantity
  }
  RESERVATIONS {
    int id PK
    int table_id FK
    text reserved_for
    int party_size
    text status
  }
  REVIEWS {
    int id PK
    int order_id FK
    int rating
    text sentiment_label
    real sentiment_score
    text aspects
  }
```

Design decisions:

- **Price and name snapshots** on `order_items` keep historical invoices correct after a dish is
  renamed or repriced.
- **Soft deletes** for menu items (and deactivation for users with history) preserve analytics.
- **`stock_deducted` flag** makes deduction idempotent: stock is consumed once, when cooking starts,
  and items added later to a cooking order are deducted immediately.
- **Settings table** (key/value) holds tax rate, currency, invoice details and booking hours, so they
  are editable without a redeploy.
- All timestamps are stored in the restaurant's configured local time zone.

## 4. Machine-learning pipeline

| Model | Input | Training | Evaluation shown in UI | Output |
|---|---|---|---|---|
| Demand forecast | Daily portions per dish (180 days) | One global gradient-boosting model, lag/rolling/weekday features | MAE vs seasonal-naive baseline on a 14-day hold-out; WAPE | Portions per dish per day, revenue forecast |
| Purchase plan | Forecast × recipes × stock | Deterministic | — | Days of cover, risk level, order quantity, cost |
| Recommender | Order baskets (180 days) | Cosine similarity + association rules | Support, confidence, lift | Cart suggestions, personal picks, combo ideas |
| Sentiment | Review text | TF-IDF + logistic regression, 200 labelled examples (EN + Roman Urdu) | 5-fold CV accuracy; agreement with star rating | Label, polarity, per-aspect sentiment |
| Segmentation | Recency, frequency, monetary per customer | Log + standardise + K-Means (k=4) | Silhouette score | Segment per customer, segment profiles and actions |

Caching: forecasts and basket models are cached for 10 minutes keyed on the latest order id, so new
orders invalidate them automatically. The sentiment model trains once at start-up (well under a second).

## 5. Security design

See README §6. Threats considered: credential stuffing (throttling, strong hashing), privilege
escalation (server-side RBAC, role re-read per request, self-registration fixed to *customer*),
insecure direct object references (ownership filters return 404), injection (parameterised SQL,
schema validation, CSV formula neutralisation), XSS (auto-escaping templates, CSP without inline
scripts, `https://` only image URLs), clickjacking (frame-ancestors none / X-Frame-Options).

## 6. Deployment

`Dockerfile` (python:3.13-slim, non-root user, health check) runs gunicorn with one worker and
eight threads; SQLite lives on a mounted volume (`/data`). One worker keeps the in-memory login
throttle and model cache consistent; scaling out would move those to Redis and the database to
PostgreSQL.
