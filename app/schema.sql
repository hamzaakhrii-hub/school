-- RestoLux database schema (SQLite). Foreign keys are enforced per connection.

CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    name          TEXT NOT NULL,
    email         TEXT NOT NULL UNIQUE COLLATE NOCASE,
    phone         TEXT,
    password_hash TEXT NOT NULL,
    role          TEXT NOT NULL CHECK (role IN ('admin','manager','waiter','chef','customer')),
    is_active     INTEGER NOT NULL DEFAULT 1,
    created_at    TEXT NOT NULL DEFAULT (datetime('now','localtime')),
    last_login    TEXT
);

CREATE TABLE IF NOT EXISTS categories (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT NOT NULL UNIQUE COLLATE NOCASE,
    description TEXT,
    sort_order  INTEGER NOT NULL DEFAULT 0,
    is_active   INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS menu_items (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    category_id  INTEGER NOT NULL REFERENCES categories(id) ON DELETE RESTRICT,
    name         TEXT NOT NULL UNIQUE COLLATE NOCASE,
    description  TEXT,
    price        REAL NOT NULL CHECK (price >= 0),
    image_url    TEXT,
    is_available INTEGER NOT NULL DEFAULT 1,
    is_veg       INTEGER NOT NULL DEFAULT 0,
    spice_level  INTEGER NOT NULL DEFAULT 0 CHECK (spice_level BETWEEN 0 AND 3),
    prep_minutes INTEGER NOT NULL DEFAULT 15,
    is_deleted   INTEGER NOT NULL DEFAULT 0,
    created_at   TEXT NOT NULL DEFAULT (datetime('now','localtime')),
    updated_at   TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);

CREATE TABLE IF NOT EXISTS ingredients (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    name          TEXT NOT NULL UNIQUE COLLATE NOCASE,
    unit          TEXT NOT NULL,
    stock_qty     REAL NOT NULL DEFAULT 0,
    reorder_level REAL NOT NULL DEFAULT 0 CHECK (reorder_level >= 0),
    unit_cost     REAL NOT NULL DEFAULT 0 CHECK (unit_cost >= 0),
    supplier      TEXT,
    updated_at    TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);

CREATE TABLE IF NOT EXISTS recipe_items (
    menu_item_id  INTEGER NOT NULL REFERENCES menu_items(id) ON DELETE CASCADE,
    ingredient_id INTEGER NOT NULL REFERENCES ingredients(id) ON DELETE RESTRICT,
    quantity      REAL NOT NULL CHECK (quantity > 0),
    PRIMARY KEY (menu_item_id, ingredient_id)
);

CREATE TABLE IF NOT EXISTS stock_movements (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    ingredient_id INTEGER NOT NULL REFERENCES ingredients(id) ON DELETE CASCADE,
    change_qty    REAL NOT NULL,
    reason        TEXT NOT NULL CHECK (reason IN ('purchase','usage','waste','adjustment')),
    reference     TEXT,
    user_id       INTEGER REFERENCES users(id) ON DELETE SET NULL,
    created_at    TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);

CREATE TABLE IF NOT EXISTS dining_tables (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    number   INTEGER NOT NULL UNIQUE CHECK (number > 0),
    capacity INTEGER NOT NULL CHECK (capacity BETWEEN 1 AND 30),
    location TEXT NOT NULL DEFAULT 'Main Hall',
    status   TEXT NOT NULL DEFAULT 'available'
             CHECK (status IN ('available','occupied','reserved','cleaning'))
);

CREATE TABLE IF NOT EXISTS reservations (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    customer_id      INTEGER REFERENCES users(id) ON DELETE SET NULL,
    customer_name    TEXT NOT NULL,
    phone            TEXT NOT NULL,
    party_size       INTEGER NOT NULL CHECK (party_size BETWEEN 1 AND 30),
    table_id         INTEGER REFERENCES dining_tables(id) ON DELETE SET NULL,
    reserved_for     TEXT NOT NULL,
    duration_minutes INTEGER NOT NULL DEFAULT 90,
    status           TEXT NOT NULL DEFAULT 'pending'
                     CHECK (status IN ('pending','confirmed','seated','completed','cancelled','no_show')),
    notes            TEXT,
    created_at       TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);

CREATE TABLE IF NOT EXISTS orders (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    order_number   TEXT NOT NULL UNIQUE,
    order_type     TEXT NOT NULL CHECK (order_type IN ('dine_in','takeaway','delivery')),
    table_id       INTEGER REFERENCES dining_tables(id) ON DELETE SET NULL,
    customer_id    INTEGER REFERENCES users(id) ON DELETE SET NULL,
    waiter_id      INTEGER REFERENCES users(id) ON DELETE SET NULL,
    status         TEXT NOT NULL DEFAULT 'pending'
                   CHECK (status IN ('pending','preparing','ready','served','completed','cancelled')),
    subtotal       REAL NOT NULL DEFAULT 0,
    tax            REAL NOT NULL DEFAULT 0,
    discount       REAL NOT NULL DEFAULT 0,
    total          REAL NOT NULL DEFAULT 0,
    payment_status TEXT NOT NULL DEFAULT 'unpaid' CHECK (payment_status IN ('unpaid','paid','refunded')),
    payment_method TEXT CHECK (payment_method IN ('cash','card','wallet') OR payment_method IS NULL),
    delivery_address TEXT,
    notes          TEXT,
    stock_deducted INTEGER NOT NULL DEFAULT 0,
    created_at     TEXT NOT NULL DEFAULT (datetime('now','localtime')),
    updated_at     TEXT NOT NULL DEFAULT (datetime('now','localtime')),
    completed_at   TEXT
);

CREATE TABLE IF NOT EXISTS order_items (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id     INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
    menu_item_id INTEGER REFERENCES menu_items(id) ON DELETE SET NULL,
    item_name    TEXT NOT NULL,
    unit_price   REAL NOT NULL,
    quantity     INTEGER NOT NULL CHECK (quantity BETWEEN 1 AND 50),
    notes        TEXT
);

CREATE TABLE IF NOT EXISTS reviews (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    customer_id     INTEGER REFERENCES users(id) ON DELETE SET NULL,
    order_id        INTEGER REFERENCES orders(id) ON DELETE SET NULL,
    rating          INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 5),
    comment         TEXT NOT NULL,
    sentiment_label TEXT,
    sentiment_score REAL,
    aspects         TEXT,
    staff_reply     TEXT,
    created_at      TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);

CREATE TABLE IF NOT EXISTS audit_logs (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER REFERENCES users(id) ON DELETE SET NULL,
    action     TEXT NOT NULL,
    entity     TEXT NOT NULL,
    entity_id  INTEGER,
    details    TEXT,
    ip         TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);

CREATE TABLE IF NOT EXISTS settings (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_orders_created   ON orders(created_at);
CREATE INDEX IF NOT EXISTS idx_orders_status    ON orders(status);
CREATE INDEX IF NOT EXISTS idx_orders_customer  ON orders(customer_id);
CREATE INDEX IF NOT EXISTS idx_order_items_order ON order_items(order_id);
CREATE INDEX IF NOT EXISTS idx_order_items_item  ON order_items(menu_item_id);
CREATE INDEX IF NOT EXISTS idx_reservations_time ON reservations(reserved_for);
CREATE INDEX IF NOT EXISTS idx_stock_ingredient  ON stock_movements(ingredient_id);
CREATE INDEX IF NOT EXISTS idx_audit_created     ON audit_logs(created_at);
