"""SQLite setup for the shopping agent: schema, seed catalog, and query helpers."""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "shop.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS products (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    name         TEXT    NOT NULL,
    brand        TEXT    NOT NULL,
    category     TEXT    NOT NULL,
    description  TEXT    NOT NULL,
    price        REAL    NOT NULL,
    rating       REAL    NOT NULL,
    review_count INTEGER NOT NULL,
    stock        INTEGER NOT NULL,
    is_organic   INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS orders (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id       INTEGER NOT NULL REFERENCES products(id),
    product_name     TEXT    NOT NULL,
    quantity         INTEGER NOT NULL,
    unit_price       REAL    NOT NULL,
    total_price      REAL    NOT NULL,
    customer_name    TEXT    NOT NULL,
    shipping_address TEXT    NOT NULL,
    status           TEXT    NOT NULL DEFAULT 'PLACED',
    created_at       TEXT    NOT NULL DEFAULT (datetime('now'))
);
"""

# (name, brand, category, description, price, rating, review_count, stock, is_organic)
SEED_PRODUCTS = [
    # Honey
    ("Raw Organic Wildflower Honey 16oz", "Nature Nate's", "honey", "Raw, unfiltered organic wildflower honey.", 12.99, 4.7, 8421, 120, 1),
    ("Organic Manuka Honey MGO 100+ 8.8oz", "Manuka Health", "honey", "Certified organic New Zealand manuka honey.", 27.50, 4.6, 3120, 40, 1),
    ("Organic Raw Clover Honey 12oz", "Wholesome", "honey", "USDA organic raw clover honey, squeeze bottle.", 8.49, 4.5, 5210, 200, 1),
    ("Organic Acacia Honey 17.6oz", "Bee Pure", "honey", "Light, mild organic acacia honey.", 18.75, 4.8, 1290, 35, 1),
    ("Organic Raw Honey Comb 12oz", "Nate's Hive", "honey", "Organic raw honey with edible comb.", 22.99, 4.4, 640, 25, 1),
    ("Organic Buckwheat Honey 16oz", "GloryBee", "honey", "Dark, robust organic buckwheat honey.", 15.25, 4.3, 980, 60, 1),
    ("Pure Clover Honey 24oz", "Sue Bee", "honey", "Classic pure clover honey.", 7.99, 4.6, 12030, 300, 0),
    ("Organic Orange Blossom Honey 12oz", "Wedderspoon", "honey", "Citrusy organic orange blossom honey.", 19.49, 4.6, 2210, 50, 1),
    # Coffee & tea
    ("Organic Whole Bean Coffee Medium Roast 2lb", "Kicking Horse", "coffee", "Fair trade organic medium roast beans.", 24.99, 4.6, 15400, 80, 1),
    ("Colombian Ground Coffee 12oz", "Peet's", "coffee", "Medium roast Colombian ground coffee.", 9.99, 4.5, 9800, 150, 0),
    ("Organic Green Tea 100 bags", "Bigelow", "tea", "Organic green tea bags.", 11.49, 4.7, 6100, 110, 1),
    ("Organic Chamomile Tea 20 bags", "Traditional Medicinals", "tea", "Caffeine-free organic chamomile.", 5.99, 4.8, 7350, 90, 1),
    # Pantry
    ("Organic Extra Virgin Olive Oil 1L", "California Olive Ranch", "pantry", "Cold-pressed organic EVOO.", 16.99, 4.7, 4300, 70, 1),
    ("Organic Maple Syrup Grade A 12oz", "Coombs Family Farms", "pantry", "Pure organic dark maple syrup.", 13.49, 4.8, 3900, 65, 1),
    ("Organic Peanut Butter Creamy 16oz", "Santa Cruz", "pantry", "Organic creamy peanut butter, no added sugar.", 6.49, 4.5, 5400, 140, 1),
    ("Almond Butter Crunchy 12oz", "Justin's", "pantry", "Crunchy almond butter.", 10.99, 4.4, 2100, 95, 0),
    ("Organic Rolled Oats 32oz", "Bob's Red Mill", "pantry", "Organic old-fashioned rolled oats.", 7.29, 4.8, 11200, 180, 1),
    ("Organic Quinoa 4lb", "Kirkland Signature", "pantry", "Organic white quinoa.", 14.99, 4.6, 6700, 60, 1),
    # Snacks
    ("Organic Dark Chocolate 85% Bar", "Alter Eco", "snacks", "Fair trade organic dark chocolate.", 4.29, 4.6, 3300, 200, 1),
    ("Mixed Nuts Lightly Salted 30oz", "Planters", "snacks", "Lightly salted mixed nuts.", 15.49, 4.5, 8800, 75, 0),
    # Personal care
    ("Organic Coconut Oil 15oz", "Viva Naturals", "personal care", "Cold-pressed organic virgin coconut oil.", 11.99, 4.7, 21000, 130, 1),
    ("Natural Bamboo Toothbrush 4-pack", "Greenzla", "personal care", "Biodegradable bamboo toothbrushes.", 8.99, 4.4, 4700, 220, 0),
]


@contextmanager
def get_connection():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db() -> None:
    """Create tables and seed the product catalog on first run."""
    with get_connection() as conn:
        conn.executescript(SCHEMA)
        (count,) = conn.execute("SELECT COUNT(*) FROM products").fetchone()
        if count == 0:
            conn.executemany(
                "INSERT INTO products (name, brand, category, description, price, rating,"
                " review_count, stock, is_organic) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                SEED_PRODUCTS,
            )


def search_products(
    query: str | None = None,
    category: str | None = None,
    max_price: float | None = None,
    min_price: float | None = None,
    min_rating: float | None = None,
    organic_only: bool = False,
    limit: int = 10,
) -> list[dict]:
    sql = "SELECT * FROM products WHERE 1=1"
    params: list = []
    if query:
        # Match every keyword against name/description/brand/category.
        for word in query.lower().split():
            if word == "organic":
                organic_only = True
                continue
            sql += (
                " AND (LOWER(name) LIKE ? OR LOWER(description) LIKE ?"
                " OR LOWER(brand) LIKE ? OR LOWER(category) LIKE ?)"
            )
            params += [f"%{word}%"] * 4
    if category:
        sql += " AND LOWER(category) = ?"
        params.append(category.lower())
    if max_price is not None:
        sql += " AND price <= ?"
        params.append(max_price)
    if min_price is not None:
        sql += " AND price >= ?"
        params.append(min_price)
    if min_rating is not None:
        sql += " AND rating >= ?"
        params.append(min_rating)
    if organic_only:
        sql += " AND is_organic = 1"
    sql += " ORDER BY rating DESC, review_count DESC LIMIT ?"
    params.append(limit)
    with get_connection() as conn:
        return [dict(r) for r in conn.execute(sql, params).fetchall()]


def get_product(product_id: int) -> dict | None:
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()
        return dict(row) if row else None


def create_order(
    product_id: int, quantity: int, customer_name: str, shipping_address: str
) -> dict:
    """Insert an order row and decrement stock. Raises ValueError on bad input."""
    if quantity < 1:
        raise ValueError("Quantity must be at least 1.")
    with get_connection() as conn:
        product = conn.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()
        if product is None:
            raise ValueError(f"No product with id {product_id}.")
        if product["stock"] < quantity:
            raise ValueError(f"Only {product['stock']} units of '{product['name']}' in stock.")
        total = round(product["price"] * quantity, 2)
        cur = conn.execute(
            "INSERT INTO orders (product_id, product_name, quantity, unit_price, total_price,"
            " customer_name, shipping_address) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (product_id, product["name"], quantity, product["price"], total,
             customer_name, shipping_address),
        )
        conn.execute("UPDATE products SET stock = stock - ? WHERE id = ?", (quantity, product_id))
        order = conn.execute("SELECT * FROM orders WHERE id = ?", (cur.lastrowid,)).fetchone()
        return dict(order)


def list_orders(limit: int = 20) -> list[dict]:
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM orders ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
        return [dict(r) for r in rows]


if __name__ == "__main__":
    init_db()
    print(f"Database ready at {DB_PATH}")
