# RestoLux REST API

Base URL: `/api`. All request and response bodies are JSON. Authenticated endpoints need the header
`Authorization: Bearer <token>` (from `/auth/login` or `/auth/register`).

## Conventions

- **Errors** always look like `{"error": {"code": "...", "message": "...", "details": {...}}}`.
  `details` maps field names to messages for validation errors.
- **Status codes**: 200 OK, 201 Created, 400 bad request, 401 not signed in / expired,
  403 role not allowed, 404 not found (also returned for other customers' records),
  409 business-rule conflict (e.g. invalid status change, not enough stock, table already booked),
  422 validation failed, 429 too many failed logins.
- **Pagination** on list endpoints: `?page=1&per_page=20` → `{items, total, page, per_page}`.
- **Analytics** take `?days=1..365` and cover complete days ending yesterday; today is reported separately.
- Money values are in the configured currency (PKR by default); tax is applied after discount.

## Order lifecycle

```
pending ──► preparing ──► ready ──► served ──► completed
   │            │            └──────────────►┘ (takeaway, once paid)
   └────────────┴──► cancelled
```

| Target status | Allowed roles | Rule |
|---|---|---|
| preparing | admin, manager, chef | Deducts recipe ingredients from stock (409 if insufficient) |
| ready | admin, manager, chef | |
| served | admin, manager, waiter | |
| completed | admin, manager, waiter | Requires `payment_status = paid`; table set to *cleaning* |
| cancelled | admin, manager, waiter; customer while pending | Paid orders are marked refunded; table freed |

## Endpoints

| Method | Path | Access | Description |
|---|---|---|---|
| `GET` | `/api/ai/associations` | admin, manager | Association rules (support, confidence, lift) between dishes |
| `GET` | `/api/ai/forecast` | admin, manager | 7-day (`?days=1..14`) demand forecast per dish + model metrics |
| `GET` | `/api/ai/insights` | admin, manager | Plain-language insights combining all models |
| `GET` | `/api/ai/inventory-plan` | admin, manager, chef | Ingredient usage forecast, days of cover, reorder suggestions |
| `GET` | `/api/ai/recommendations` | Public | `?cart=1,2` cart suggestions; signed-in customer → personalised; otherwise popular |
| `GET` | `/api/ai/segments` | admin, manager | RFM + K-Means customer segments |
| `POST` | `/api/ai/sentiment` | admin, manager, waiter, chef | Analyse text `{text}` → label, polarity, aspects |
| `GET` | `/api/ai/sentiment/summary` | admin, manager | Model metrics, aspect breakdown, weekly trend |
| `GET` | `/api/analytics/categories` | admin, manager | Revenue by category (`?days=`) |
| `GET` | `/api/analytics/export` | admin, manager | Orders CSV for the period |
| `GET` | `/api/analytics/order-types` | admin, manager | Revenue by channel and payment method |
| `GET` | `/api/analytics/peak-hours` | admin, manager | Order counts by weekday × hour |
| `GET` | `/api/analytics/sales` | admin, manager | Daily revenue and orders series |
| `GET` | `/api/analytics/staff` | admin, manager | Waiter performance |
| `GET` | `/api/analytics/summary` | admin, manager | KPIs with change vs previous period, live status |
| `GET` | `/api/analytics/top-items` | admin, manager | Best-selling dishes (`?limit=`) |
| `GET` | `/api/audit-logs` | admin, manager | Paginated audit trail (`?entity=`) |
| `POST` | `/api/auth/change-password` | Any signed-in user | `{current_password, new_password}` |
| `POST` | `/api/auth/login` | Public | `{email, password}` → `{token, user}` (throttled) |
| `GET` | `/api/auth/me` | Any signed-in user | Current user / update own name and phone |
| `PATCH` | `/api/auth/me` | Any signed-in user | Current user / update own name and phone |
| `POST` | `/api/auth/register` | Public | Customer self-registration → `{token, user}` |
| `GET` | `/api/categories` | Public | List / create menu categories |
| `POST` | `/api/categories` | admin, manager | List / create menu categories |
| `DELETE` | `/api/categories/<int:cid>` | admin, manager | Update / delete (archived if referenced) |
| `PATCH` | `/api/categories/<int:cid>` | admin, manager | Update / delete (archived if referenced) |
| `GET` | `/api/health` | Public | Liveness + database check |
| `GET` | `/api/inventory` | admin, manager, chef | List ingredients (`?q=&low=1`) / create |
| `POST` | `/api/inventory` | admin, manager | List ingredients (`?q=&low=1`) / create |
| `DELETE` | `/api/inventory/<int:iid>` | admin, manager | Update details / delete (blocked if in a recipe) |
| `PATCH` | `/api/inventory/<int:iid>` | admin, manager | Update details / delete (blocked if in a recipe) |
| `POST` | `/api/inventory/<int:iid>/adjust` | admin, manager, chef | `{change_qty, reason, reference}` stock movement |
| `GET` | `/api/inventory/movements` | admin, manager, chef | Stock movement history |
| `GET` | `/api/menu` | Public | List dishes (`?available=1&category_id=&q=&veg=1`) / create with recipe |
| `POST` | `/api/menu` | admin, manager | List dishes (`?available=1&category_id=&q=&veg=1`) / create with recipe |
| `DELETE` | `/api/menu/<int:mid>` | admin, manager | Dish with recipe / update (chef: availability only) / soft delete |
| `GET` | `/api/menu/<int:mid>` | Public | Dish with recipe / update (chef: availability only) / soft delete |
| `PATCH` | `/api/menu/<int:mid>` | admin, manager, chef | Dish with recipe / update (chef: availability only) / soft delete |
| `GET` | `/api/orders` | Any signed-in user | List (customers: own only; `?open=1&status=&order_type=&date=&q=`) / create |
| `POST` | `/api/orders` | Any signed-in user | List (customers: own only; `?open=1&status=&order_type=&date=&q=`) / create |
| `GET` | `/api/orders/<int:oid>` | Any signed-in user | Order with items |
| `GET` | `/api/orders/<int:oid>/invoice` | Any signed-in user | Invoice data |
| `POST` | `/api/orders/<int:oid>/items` | admin, manager, waiter | Add items to an open unpaid order |
| `DELETE` | `/api/orders/<int:oid>/items/<int:line_id>` | admin, manager, waiter | Remove a line while pending |
| `POST` | `/api/orders/<int:oid>/pay` | admin, manager, waiter | `{payment_method, discount_percent, amount_received}` |
| `PATCH` | `/api/orders/<int:oid>/status` | Any signed-in user | `{status}` with role-checked transitions; `preparing` deducts stock |
| `GET` | `/api/orders/kitchen` | admin, manager, waiter, chef | Kitchen queue (pending / preparing / ready) |
| `GET` | `/api/reservations` | Any signed-in user | List (customers: own) / create with conflict check and auto table |
| `POST` | `/api/reservations` | Any signed-in user | List (customers: own) / create with conflict check and auto table |
| `PATCH` | `/api/reservations/<int:rid>` | Any signed-in user | Change status / table / notes (customers: cancel only) |
| `GET` | `/api/reservations/availability` | Any signed-in user | `?when=&party_size=` → `{available}` |
| `GET` | `/api/reviews` | Any signed-in user | List (customers: own) / create (customer, analysed by sentiment model) |
| `POST` | `/api/reviews` | customer | List (customers: own) / create (customer, analysed by sentiment model) |
| `DELETE` | `/api/reviews/<int:rid>` | admin, manager | Delete review |
| `PATCH` | `/api/reviews/<int:rid>/reply` | admin, manager, waiter, chef | Staff reply |
| `GET` | `/api/reviews/public` | Public | Recent 4–5★ reviews and rating stats |
| `GET` | `/api/settings` | Public | Restaurant settings / update (admin) |
| `PATCH` | `/api/settings` | admin | Restaurant settings / update (admin) |
| `GET` | `/api/tables` | admin, manager, waiter, chef | Floor status with open bills / create |
| `POST` | `/api/tables` | admin, manager | Floor status with open bills / create |
| `DELETE` | `/api/tables/<int:tid>` | admin, manager | Update (waiter/chef: status only) / delete |
| `PATCH` | `/api/tables/<int:tid>` | admin, manager, waiter, chef | Update (waiter/chef: status only) / delete |
| `GET` | `/api/users` | admin, manager | List (`?role=&q=`) / create staff or customer |
| `POST` | `/api/users` | admin | List (`?role=&q=`) / create staff or customer |
| `DELETE` | `/api/users/<int:uid>` | admin | Update role, status, password / delete (deactivates if history) |
| `PATCH` | `/api/users/<int:uid>` | admin | Update role, status, password / delete (deactivates if history) |

## Example: create and pay a dine-in order

```http
POST /api/orders
Authorization: Bearer <waiter token>

{"order_type": "dine_in", "table_id": 3, "notes": "less spicy",
 "items": [{"menu_item_id": 8, "quantity": 2}, {"menu_item_id": 18, "quantity": 1}]}
```

```http
POST /api/orders/4522/pay
{"payment_method": "cash", "discount_percent": 0, "amount_received": 2000}
→ 200 {..., "payment_status": "paid", "change_due": 352.8}
```
