"""Base data and realistic demo data generation.

Demo data is generated relative to today's date so the dashboards, forecasts and
kitchen queue always look current. Set SEED_DEMO_DATA=false for a clean production
database (only settings and the admin account are created).
"""
import json
import random
from collections import defaultdict
from datetime import date, datetime, timedelta

from .images import LEGACY_PREFIX, MANAGED_PREFIX, dish_photo
from .security import hash_password

DEFAULT_SETTINGS = {
    "restaurant_name": "Lazeez",
    "address": "Main Boulevard, Gulberg III, Lahore",
    "phone": "042-111-000-000",
    "ntn": "",
    "currency": "PKR",
    "tax_rate": "0.16",
    "open_hour": "12",
    "close_hour": "23",
}

STAFF = [
    ("Ayesha Khan", "manager@restolux.pk", "manager", "Manager@123"),
    ("Ali Raza", "waiter@restolux.pk", "waiter", "Waiter@123"),
    ("Bilal Ahmed", "bilal@restolux.pk", "waiter", "Waiter@123"),
    ("Hamza Tariq", "hamza@restolux.pk", "waiter", "Waiter@123"),
    ("Usman Ghani", "chef@restolux.pk", "chef", "Chef@123"),
]

CUSTOMER_NAMES = """Ahmed Hassan|Fatima Noor|Zainab Ali|Omar Farooq|Hira Saleem|Saad Malik|Maryam Iqbal|Usman Sheikh|
Sana Javed|Bilal Qureshi|Amna Riaz|Hassan Mirza|Iqra Shah|Fahad Butt|Nida Aslam|Talha Anwar|Mehwish Khan|
Kamran Akmal|Rabia Yousaf|Danish Ali|Areeba Tariq|Shoaib Akhtar|Laiba Imran|Waqas Ahmed|Komal Rizvi|Junaid Jamshed|
Mahnoor Baig|Faisal Qadir|Hina Pervaiz|Asad Shafiq|Zoya Nasir|Imran Haider|Sidra Batool|Raza Abbas|Ayesha Siddiqui|
Noman Ijaz|Kiran Waheed|Adeel Hussain|Saba Qamar|Arslan Naseer|Mariam Nawaz|Haris Sohail|Anum Fayyaz|Ali Zafar|Bushra Ansari""".replace("\n", "").split("|")

CATEGORIES = [
    ("Starters", "Soups and kebabs to begin"), ("BBQ & Karahi", "Charcoal grills and wok-cooked karahi"),
    ("Rice", "Biryani and pulao"), ("Fast Food", "Burgers and sandwiches"),
    ("Vegetarian", "Meat-free classics"), ("Breads", "Fresh from the tandoor"),
    ("Sides", "Raita and salads"), ("Drinks", "Hot and cold beverages"), ("Desserts", "Traditional sweets"),
]

INGREDIENTS = [  # name, unit, reorder_level, unit_cost, supplier
    ("Chicken", "kg", 15, 620, "Punjab Poultry"), ("Mutton", "kg", 6, 2400, "Al-Madina Meat"),
    ("Beef", "kg", 5, 1300, "Al-Madina Meat"), ("Basmati Rice", "kg", 15, 420, "Guard Rice Traders"),
    ("Wheat Flour", "kg", 20, 140, "Sunrise Mills"), ("Refined Flour", "kg", 10, 160, "Sunrise Mills"),
    ("Cooking Oil", "l", 15, 560, "Dalda Distributor"), ("Desi Ghee", "kg", 4, 2200, "Haleeb Foods"),
    ("Yogurt", "kg", 8, 260, "Haleeb Foods"), ("Tomatoes", "kg", 10, 180, "Sabzi Mandi"),
    ("Onions", "kg", 10, 150, "Sabzi Mandi"), ("Ginger Garlic Paste", "kg", 3, 700, "Sabzi Mandi"),
    ("Spice Mix", "kg", 2, 1800, "Shan Foods"), ("Potatoes", "kg", 10, 110, "Sabzi Mandi"),
    ("Lentils", "kg", 4, 380, "Guard Rice Traders"), ("Mixed Vegetables", "kg", 4, 220, "Sabzi Mandi"),
    ("Milk", "l", 10, 220, "Haleeb Foods"), ("Cream", "l", 3, 900, "Haleeb Foods"),
    ("Butter", "kg", 2, 2000, "Haleeb Foods"), ("Mint", "kg", 1, 400, "Sabzi Mandi"),
    ("Sugar", "kg", 5, 160, "Sunrise Mills"), ("Burger Buns", "pcs", 30, 45, "Bake Parlor"),
    ("Sandwich Bread", "pcs", 10, 180, "Bake Parlor"), ("Cheese", "kg", 2, 2400, "Adams Dairy"),
    ("Soft Drink Cans", "pcs", 48, 110, "Pepsi Distributor"), ("Tea Leaves", "kg", 1, 1600, "Tapal Traders"),
    ("Sweet Corn", "kg", 2, 600, "Metro Cash & Carry"), ("Eggs", "dozen", 4, 330, "Punjab Poultry"),
]

# name, category, price, veg, spice, prep, popularity weight, description, recipe {ingredient: qty}
MENU = [
    ("Chicken Corn Soup", "Starters", 450, 0, 1, 10, 4, "Silky soup with shredded chicken and sweet corn",
     {"Chicken": 0.05, "Sweet Corn": 0.04, "Eggs": 0.05, "Spice Mix": 0.003}),
    ("Chapli Kebab", "Starters", 650, 0, 2, 15, 6, "Peshawari beef kebabs, two pieces",
     {"Beef": 0.2, "Onions": 0.05, "Tomatoes": 0.04, "Spice Mix": 0.008, "Cooking Oil": 0.05}),
    ("Seekh Kebab", "Starters", 850, 0, 2, 18, 7, "Four charcoal-grilled minced beef skewers",
     {"Beef": 0.25, "Onions": 0.04, "Ginger Garlic Paste": 0.01, "Spice Mix": 0.008}),
    ("Chicken Karahi", "BBQ & Karahi", 1650, 0, 2, 25, 9, "Half kg chicken in tomato-ginger karahi gravy",
     {"Chicken": 0.5, "Tomatoes": 0.25, "Ginger Garlic Paste": 0.03, "Cooking Oil": 0.08, "Spice Mix": 0.01}),
    ("Mutton Karahi", "BBQ & Karahi", 2600, 0, 2, 35, 5, "Half kg tender mutton, Namak Mandi style",
     {"Mutton": 0.5, "Tomatoes": 0.25, "Desi Ghee": 0.06, "Ginger Garlic Paste": 0.03, "Spice Mix": 0.01}),
    ("Chicken Tikka", "BBQ & Karahi", 750, 0, 2, 20, 6, "Quarter chicken marinated and charcoal grilled",
     {"Chicken": 0.3, "Yogurt": 0.05, "Spice Mix": 0.008, "Ginger Garlic Paste": 0.01}),
    ("Malai Boti", "BBQ & Karahi", 950, 0, 1, 20, 5, "Creamy, mildly spiced boneless chicken cubes",
     {"Chicken": 0.25, "Cream": 0.05, "Yogurt": 0.04, "Spice Mix": 0.005}),
    ("Chicken Biryani", "Rice", 650, 0, 3, 15, 10, "Aromatic basmati layered with spicy chicken",
     {"Basmati Rice": 0.2, "Chicken": 0.18, "Yogurt": 0.04, "Onions": 0.05, "Cooking Oil": 0.04, "Spice Mix": 0.01}),
    ("Beef Pulao", "Rice", 750, 0, 1, 15, 4, "Yakhni pulao with tender beef",
     {"Basmati Rice": 0.2, "Beef": 0.15, "Onions": 0.05, "Desi Ghee": 0.03, "Spice Mix": 0.006}),
    ("Zinger Burger", "Fast Food", 690, 0, 1, 12, 7, "Crispy fried chicken fillet burger",
     {"Chicken": 0.15, "Burger Buns": 1, "Refined Flour": 0.05, "Cooking Oil": 0.08, "Cheese": 0.02}),
    ("Club Sandwich", "Fast Food", 750, 0, 0, 12, 4, "Triple-decker with chicken, egg and cheese",
     {"Chicken": 0.1, "Sandwich Bread": 0.2, "Eggs": 0.08, "Cheese": 0.03}),
    ("French Fries", "Fast Food", 350, 1, 0, 8, 6, "Golden crispy fries",
     {"Potatoes": 0.25, "Cooking Oil": 0.06}),
    ("Daal Makhni", "Vegetarian", 650, 1, 1, 15, 4, "Slow-cooked black lentils with butter and cream",
     {"Lentils": 0.12, "Butter": 0.02, "Cream": 0.03, "Tomatoes": 0.05, "Spice Mix": 0.004}),
    ("Mix Vegetable", "Vegetarian", 600, 1, 1, 15, 3, "Seasonal vegetables in light masala",
     {"Mixed Vegetables": 0.25, "Tomatoes": 0.05, "Onions": 0.04, "Cooking Oil": 0.04, "Spice Mix": 0.004}),
    ("Roti", "Breads", 40, 1, 0, 3, 8, "Whole-wheat tandoori roti", {"Wheat Flour": 0.08}),
    ("Garlic Naan", "Breads", 180, 1, 0, 5, 6, "Tandoori naan with garlic butter",
     {"Refined Flour": 0.12, "Butter": 0.01, "Ginger Garlic Paste": 0.005}),
    ("Butter Naan", "Breads", 120, 1, 0, 5, 6, "Soft naan brushed with butter", {"Refined Flour": 0.12, "Butter": 0.01}),
    ("Raita", "Sides", 120, 1, 0, 3, 7, "Yogurt with mint and cumin", {"Yogurt": 0.12, "Mint": 0.005}),
    ("Fresh Salad", "Sides", 200, 1, 0, 5, 5, "Cucumber, tomato, onion and lemon",
     {"Tomatoes": 0.08, "Onions": 0.05, "Mixed Vegetables": 0.05}),
    ("Mint Margarita", "Drinks", 380, 1, 0, 5, 6, "Frozen mint and lemon cooler", {"Mint": 0.01, "Sugar": 0.03}),
    ("Sweet Lassi", "Drinks", 320, 1, 0, 5, 4, "Chilled sweet yogurt drink", {"Yogurt": 0.2, "Sugar": 0.03}),
    ("Soft Drink", "Drinks", 150, 1, 0, 1, 8, "Chilled 345 ml can", {"Soft Drink Cans": 1}),
    ("Doodh Patti Chai", "Drinks", 180, 1, 0, 6, 5, "Strong milky tea", {"Milk": 0.15, "Tea Leaves": 0.008, "Sugar": 0.015}),
    ("Gulab Jamun", "Desserts", 350, 1, 0, 3, 4, "Two warm syrup-soaked dumplings",
     {"Milk": 0.1, "Sugar": 0.05, "Desi Ghee": 0.02}),
    ("Kheer", "Desserts", 380, 1, 0, 3, 4, "Creamy rice pudding with cardamom",
     {"Milk": 0.2, "Basmati Rice": 0.03, "Sugar": 0.04}),
]

# Items that tend to be ordered together: anchor -> [(item, probability)]
PAIRINGS = {
    "Chicken Biryani": [("Raita", 0.65), ("Soft Drink", 0.35), ("Fresh Salad", 0.2)],
    "Beef Pulao": [("Raita", 0.6), ("Fresh Salad", 0.3)],
    "Chicken Karahi": [("Garlic Naan", 0.55), ("Roti", 0.5), ("Fresh Salad", 0.35), ("Raita", 0.3), ("Soft Drink", 0.3)],
    "Mutton Karahi": [("Butter Naan", 0.6), ("Roti", 0.4), ("Fresh Salad", 0.35), ("Raita", 0.3)],
    "Seekh Kebab": [("Garlic Naan", 0.5), ("Mint Margarita", 0.35), ("Raita", 0.3)],
    "Chapli Kebab": [("Butter Naan", 0.45), ("Fresh Salad", 0.3), ("Soft Drink", 0.3)],
    "Chicken Tikka": [("Garlic Naan", 0.45), ("Raita", 0.3), ("Mint Margarita", 0.3)],
    "Malai Boti": [("Garlic Naan", 0.5), ("Mint Margarita", 0.4)],
    "Zinger Burger": [("French Fries", 0.7), ("Soft Drink", 0.6)],
    "Club Sandwich": [("French Fries", 0.6), ("Soft Drink", 0.4)],
    "Daal Makhni": [("Roti", 0.6), ("Butter Naan", 0.3)],
    "Mix Vegetable": [("Roti", 0.6), ("Raita", 0.3)],
    "Chicken Corn Soup": [("Chicken Tikka", 0.2)],
}
MAINS = ["Chicken Biryani", "Beef Pulao", "Chicken Karahi", "Mutton Karahi", "Seekh Kebab", "Chapli Kebab",
         "Chicken Tikka", "Malai Boti", "Zinger Burger", "Club Sandwich", "Daal Makhni", "Mix Vegetable",
         "Chicken Corn Soup"]

REVIEW_POS = ["The {dish} was really flavourful", "Loved the {dish}, cooked just right", "{dish} tasted amazing",
              "Staff were welcoming and quick", "Great hospitality from the team", "Service was fast even though it was busy",
              "Fair prices for the portion size", "Nice calm seating area", "Delivery came hot and quickly",
              "khana bohat acha tha", "{dish} bohat mazedar thi", "Will definitely visit again with family"]
REVIEW_NEG = ["The {dish} was cold when it arrived", "{dish} was too salty for us", "Service was very slow tonight",
              "Waiter was not attentive at all", "Too expensive for what we got", "Delivery was late by forty minutes",
              "The table was not clean", "khana thanda tha", "{dish} was dry and overcooked",
              "Our order was mixed up"]
REVIEW_NEU = ["The {dish} was okay", "Average evening overall", "Food was fine, nothing special",
              "Came for dinner with colleagues", "Service was alright", "Normal taste, decent place"]


def _now():
    return datetime.now().replace(microsecond=0)


def ensure_base_data(conn, config):
    cur = conn.cursor()
    for k, v in DEFAULT_SETTINGS.items():
        cur.execute("INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)", (k, v))
    if not cur.execute("SELECT 1 FROM users WHERE role = 'admin'").fetchone():
        cur.execute("INSERT INTO users (name, email, password_hash, role) VALUES (?,?,?, 'admin')",
                    ("Lazeez Admin", config["ADMIN_EMAIL"].lower(), hash_password(config["ADMIN_PASSWORD"])))
    # Give existing dishes without a picture their real photo (never overwrites a custom image).
    # Also refresh photos this app assigned earlier (custom images uploaded by staff are left alone).
    for (mid, name) in cur.execute(
            "SELECT id, name FROM menu_items WHERE image_url IS NULL OR image_url = '' OR image_url LIKE ? OR image_url LIKE ?",
            (MANAGED_PREFIX + "%", LEGACY_PREFIX + "%")).fetchall():
        if url := dish_photo(name):
            cur.execute("UPDATE menu_items SET image_url = ? WHERE id = ?", (url, mid))
    conn.commit()
    if config.get("SEED_DEMO_DATA") and not cur.execute("SELECT 1 FROM menu_items").fetchone():
        seed_demo(conn)
    # One-time rename of the restaurant brand.
    cur.execute("UPDATE settings SET value = 'Lazeez' WHERE key = 'restaurant_name' AND value = 'RestoLux'")
    cur.execute("UPDATE users SET name = 'Lazeez Admin' WHERE role = 'admin' AND name = 'RestoLux Admin'")
    if not config.get("DEMO_ACCOUNTS", True):
        disable_demo_accounts(conn)
    conn.commit()


DEMO_EMAILS = [s[1] for s in STAFF] + ["customer@restolux.pk"]


def disable_demo_accounts(conn):
    """Switch off the sample staff and customer logins (their past orders stay for reports).

    Runs once; afterwards an admin can re-activate any account from the Users page."""
    cur = conn.cursor()
    if cur.execute("SELECT 1 FROM settings WHERE key = 'demo_accounts_disabled'").fetchone():
        return
    marks = ",".join("?" * len(DEMO_EMAILS))
    cur.execute(f"UPDATE users SET is_active = 0 WHERE role != 'admin' AND (email IN ({marks}) OR email LIKE '%@example.com')",
                DEMO_EMAILS)
    cur.execute("INSERT INTO settings (key, value) VALUES ('demo_accounts_disabled', '1')")
    conn.commit()


def seed_demo(conn, days=120, rng_seed=42):
    rng = random.Random(rng_seed)
    cur = conn.cursor()
    now = _now()
    today = date.today()

    # ---- staff and customers
    hashes = {}
    staff_ids = defaultdict(list)
    for name, email, role, pwd in STAFF:
        hashes.setdefault(pwd, hash_password(pwd))
        cur.execute("INSERT OR IGNORE INTO users (name, email, password_hash, role, phone, created_at) "
                    "VALUES (?,?,?,?,?,?)", (name, email, hashes[pwd], role, f"0300-{rng.randint(1000000, 9999999)}",
                                             (now - timedelta(days=days + 30)).isoformat(" ")))
        staff_ids[role].append(cur.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()[0])
    cust_hash = hash_password("Customer@123")
    customers = []
    for i, name in enumerate(CUSTOMER_NAMES):
        email = "customer@restolux.pk" if i == 0 else name.lower().replace(" ", ".") + "@example.com"
        joined = now - timedelta(days=rng.randint(5, days + 20))
        cur.execute("INSERT OR IGNORE INTO users (name, email, password_hash, role, phone, created_at) "
                    "VALUES (?,?,?, 'customer', ?, ?)",
                    (name, email, cust_hash, f"03{rng.randint(0, 4)}{rng.randint(0, 9)}-{rng.randint(1000000, 9999999)}",
                     joined.isoformat(" ")))
        customers.append(cur.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()[0])
    # A loyalty skew: some customers order much more often than others.
    cust_weights = [min(rng.paretovariate(2.0), 6.0) for _ in customers]
    # Some customers stop ordering (churn) so the segmentation has an "At Risk" group.
    churn_day = {c: rng.randint(20, days - 30) if rng.random() < 0.25 else None for c in customers}

    # ---- categories, ingredients, menu, recipes
    cat_ids = {}
    for i, (name, desc) in enumerate(CATEGORIES):
        cur.execute("INSERT INTO categories (name, description, sort_order) VALUES (?,?,?)", (name, desc, i))
        cat_ids[name] = cur.lastrowid
    ing_ids, ing_unit = {}, {}
    for name, unit, reorder, cost, supplier in INGREDIENTS:
        cur.execute("INSERT INTO ingredients (name, unit, stock_qty, reorder_level, unit_cost, supplier) "
                    "VALUES (?,?,0,?,?,?)", (name, unit, reorder, cost, supplier))
        ing_ids[name], ing_unit[name] = cur.lastrowid, unit
    items = {}
    for name, cat, price, veg, spice, prep, weight, desc, recipe in MENU:
        cur.execute("INSERT INTO menu_items (category_id, name, description, price, is_veg, spice_level, prep_minutes, "
                    "image_url) VALUES (?,?,?,?,?,?,?,?)",
                    (cat_ids[cat], name, desc, price, veg, spice, prep, dish_photo(name)))
        mid = cur.lastrowid
        items[name] = {"id": mid, "price": price, "weight": weight, "recipe": recipe}
        for ing, qty in recipe.items():
            cur.execute("INSERT INTO recipe_items (menu_item_id, ingredient_id, quantity) VALUES (?,?,?)",
                        (mid, ing_ids[ing], qty))

    # ---- tables
    table_ids = []
    layout = [(2, "Window"), (2, "Window"), (4, "Main Hall"), (4, "Main Hall"), (4, "Main Hall"), (4, "Main Hall"),
              (6, "Main Hall"), (6, "Family Hall"), (8, "Family Hall"), (10, "Family Hall"), (4, "Rooftop"), (6, "Rooftop")]
    for n, (cap, loc) in enumerate(layout, start=1):
        cur.execute("INSERT INTO dining_tables (number, capacity, location) VALUES (?,?,?)", (n, cap, loc))
        table_ids.append((cur.lastrowid, cap))

    # ---- orders over the past `days` days
    dow_factor = {0: 0.8, 1: 0.78, 2: 0.82, 3: 0.9, 4: 1.15, 5: 1.45, 6: 1.35}  # Mon..Sun
    hour_weights = {12: 3, 13: 7, 14: 7, 15: 4, 16: 2, 17: 2, 18: 4, 19: 7, 20: 10, 21: 10, 22: 7}
    hours, hweights = list(hour_weights), list(hour_weights.values())
    main_names = MAINS
    seq = 0
    usage_by_day = defaultdict(lambda: defaultdict(float))
    completed_orders = []

    def item_weight(name, day_idx):
        w = items[name]["weight"]
        progress = day_idx / days
        if name == "Malai Boti":
            w *= 0.5 + 1.3 * progress  # growing favourite
        if name == "Club Sandwich":
            w *= 1.4 - 0.9 * progress  # fading item
        return w

    for d in range(days, -1, -1):
        day = today - timedelta(days=d)
        day_idx = days - d
        n_orders = int(rng.gauss(34, 4) * dow_factor[day.weekday()] * (1 + 0.18 * day_idx / days))
        if d == 0:
            n_orders = max(8, int(n_orders * min(1.0, max(0.25, (now.hour - 11) / 11))))
        for _ in range(max(5, n_orders)):
            hour = rng.choices(hours, hweights)[0]
            created = datetime(day.year, day.month, day.day, hour, rng.randint(0, 59), rng.randint(0, 59))
            if d == 0 and created > now:
                created = now - timedelta(minutes=rng.randint(3, 120))
            otype = rng.choices(["dine_in", "takeaway", "delivery"], [0.6, 0.24, 0.16])[0]
            cust = None
            if rng.random() < (0.3 if otype == "dine_in" else 0.55):
                c = rng.choices(customers, cust_weights)[0]
                if churn_day[c] is None or day_idx < churn_day[c]:
                    cust = c
            party = rng.choices([1, 2, 3, 4, 5, 6], [0.15, 0.32, 0.18, 0.2, 0.08, 0.07])[0]
            basket = defaultdict(int)
            for _p in range(max(1, (party + 1) // 2)):
                main = rng.choices(main_names, [item_weight(m, day_idx) for m in main_names])[0]
                basket[main] += 1
                for side, prob in PAIRINGS.get(main, []):
                    if rng.random() < prob:
                        basket[side] += 1 + (party > 3 and side in ("Roti", "Garlic Naan", "Butter Naan", "Soft Drink"))
            if rng.random() < 0.22:
                basket[rng.choice(["Gulab Jamun", "Kheer"])] += 1
            if rng.random() < 0.18:
                basket[rng.choice(["Doodh Patti Chai", "Sweet Lassi", "Mint Margarita"])] += 1
            seq += 1
            status, pay_status = "completed", "paid"
            if rng.random() < 0.03:
                status, pay_status = "cancelled", "unpaid"
            completed_at = created + timedelta(minutes=rng.randint(25, 80))
            if d == 0 and (now - created).total_seconds() < 50 * 60:
                status = rng.choice(["pending", "preparing", "ready", "served"] if otype == "dine_in"
                                    else ["pending", "preparing", "ready"])
                pay_status, completed_at = "unpaid", None
            table_id = None
            if otype == "dine_in":
                fitting = [t for t, cap in table_ids if cap >= party] or [table_ids[-1][0]]
                table_id = rng.choice(fitting)
            subtotal = sum(items[n]["price"] * q for n, q in basket.items())
            discount = round(subtotal * 0.1, 2) if rng.random() < 0.08 else 0
            tax = round((subtotal - discount) * 0.16, 2)
            total = round(subtotal - discount + tax, 2)
            waiter = rng.choice(staff_ids["waiter"]) if otype == "dine_in" else None
            method = rng.choices(["cash", "card", "wallet"], [0.55, 0.33, 0.12])[0] if pay_status == "paid" else None
            cur.execute(
                """INSERT INTO orders (order_number, order_type, table_id, customer_id, waiter_id, status, subtotal,
                   tax, discount, total, payment_status, payment_method, delivery_address, stock_deducted, created_at,
                   updated_at, completed_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (f"RL-{created:%y%m%d}-{seq:05d}", otype, table_id, cust, waiter, status, subtotal, tax, discount,
                 total, pay_status, method, "House 12, Street 4, Johar Town, Lahore" if otype == "delivery" else None,
                 1 if status not in ("pending", "cancelled") else 0, created.isoformat(" "),
                 (completed_at or created).isoformat(" "), completed_at.isoformat(" ") if completed_at else None))
            oid = cur.lastrowid
            for n, q in basket.items():
                cur.execute("INSERT INTO order_items (order_id, menu_item_id, item_name, unit_price, quantity) "
                            "VALUES (?,?,?,?,?)", (oid, items[n]["id"], n, items[n]["price"], q))
                if status != "cancelled":
                    for ing, qty in items[n]["recipe"].items():
                        usage_by_day[d][ing] += qty * q
            if status == "completed" and cust:
                completed_orders.append((oid, cust, created, list(basket)))
            if status not in ("completed", "cancelled") and table_id:
                cur.execute("UPDATE dining_tables SET status = 'occupied' WHERE id = ?", (table_id,))

    # ---- stock levels derived from recent usage, with a few deliberate shortages
    recent = defaultdict(float)
    for d in range(1, 29):
        for ing, q in usage_by_day[d].items():
            recent[ing] += q / 28
    cover_days = {"Mutton": 1.4, "Cream": 3.5, "Mint": 0.8, "Burger Buns": 2.5}
    for name, unit, reorder, cost, supplier in INGREDIENTS:
        daily = recent.get(name, 0.2)
        cover = cover_days.get(name, rng.uniform(6, 16))
        stock = round(daily * cover, 2 if unit in ("kg", "l") else 0)
        if name == "Mint":
            stock = round(daily * 0.8, 2)
        reorder_level = round(max(daily * 2.5, 1 if unit in ("kg", "l") else 6), 1)
        cur.execute("UPDATE ingredients SET stock_qty = ?, reorder_level = ? WHERE id = ?",
                    (stock, reorder_level, ing_ids[name]))
        for w in range(4, 0, -1):  # weekly purchase history
            cur.execute("INSERT INTO stock_movements (ingredient_id, change_qty, reason, reference, user_id, created_at) "
                        "VALUES (?,?, 'purchase', ?, ?, ?)",
                        (ing_ids[name], round(daily * 7, 2), f"PO-{today:%y%m}-{w:02d}", staff_ids["manager"][0],
                         (now - timedelta(days=w * 7, hours=rng.randint(0, 5))).isoformat(" ")))
    for name in ("Chicken", "Tomatoes"):
        cur.execute("INSERT INTO stock_movements (ingredient_id, change_qty, reason, reference, user_id, created_at) "
                    "VALUES (?,?, 'waste', 'Spoiled in cold storage', ?, ?)",
                    (ing_ids[name], -round(recent[name] * 0.2, 2), staff_ids["chef"][0],
                     (now - timedelta(days=3)).isoformat(" ")))

    # ---- reviews (sentiment is computed by the ML model, not hard-coded)
    from .ml import sentiment
    for oid, cust, created, basket in rng.sample(completed_orders, min(240, len(completed_orders))):
        dish = rng.choice(basket)
        mood = rng.choices(["pos", "neu", "neg"], [0.66, 0.16, 0.18])[0]
        pool = {"pos": REVIEW_POS, "neu": REVIEW_NEU, "neg": REVIEW_NEG}[mood]
        parts = rng.sample(pool, 2)
        comment = ". ".join(p.format(dish=dish) for p in parts) + "."
        comment = comment[0].upper() + comment[1:]
        rating = {"pos": rng.choice([4, 5, 5]), "neu": 3, "neg": rng.choice([1, 2, 2])}[mood]
        result = sentiment.analyze(comment)
        cur.execute("INSERT INTO reviews (customer_id, order_id, rating, comment, sentiment_label, sentiment_score, "
                    "aspects, created_at) VALUES (?,?,?,?,?,?,?,?)",
                    (cust, oid, rating, comment, result["label"], result["score"], json.dumps(result["aspects"]),
                     (created + timedelta(hours=rng.randint(2, 30))).isoformat(" ")))

    # ---- reservations: some past, some upcoming
    for _ in range(26):
        offset = rng.randint(-20, 7)
        when = datetime.combine(today + timedelta(days=offset), datetime.min.time()).replace(
            hour=rng.choice([13, 14, 19, 20, 21]), minute=rng.choice([0, 30]))
        party = rng.choice([2, 2, 4, 4, 6, 8])
        tid = rng.choice([t for t, cap in table_ids if cap >= party])
        cust = rng.choice(customers)
        cname, phone = cur.execute("SELECT name, phone FROM users WHERE id = ?", (cust,)).fetchone()
        if when < now:
            status = rng.choices(["completed", "no_show", "cancelled"], [0.8, 0.1, 0.1])[0]
        else:
            status = rng.choice(["pending", "confirmed", "confirmed"])
        clash = cur.execute("SELECT 1 FROM reservations WHERE table_id = ? AND reserved_for = ?",
                            (tid, when.strftime("%Y-%m-%d %H:%M"))).fetchone()
        if clash:
            continue
        cur.execute("INSERT INTO reservations (customer_id, customer_name, phone, party_size, table_id, reserved_for, "
                    "status, notes) VALUES (?,?,?,?,?,?,?,?)",
                    (cust, cname, phone, party, tid, when.strftime("%Y-%m-%d %H:%M"), status,
                     rng.choice([None, None, "Birthday celebration", "High chair needed", "Window seat please"])))
    conn.commit()
