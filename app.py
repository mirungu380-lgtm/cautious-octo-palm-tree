from flask import Flask, render_template, request, redirect, url_for, session
import sqlite3
from pathlib import Path

app = Flask(__name__)
app.secret_key = "change-this-secret-key"

DATABASE = Path(app.root_path) / "coffee_shop.db"

MENU = [
    ("Latte", "Smooth espresso with steamed milk", 250),
    ("Cappuccino", "Espresso topped with a rich milk foam", 250),
    ("White Tea", "Light tea served hot", 150),
    ("Black Tea", "Strong traditional tea", 120),
    ("Samosa", "Golden pastry filled with savoury ingredients", 100),
]


def get_db():
    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row
    return connection


def init_db():
    with get_db() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS menu (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE,
                description TEXT NOT NULL,
                price INTEGER NOT NULL
            )
        """)
        db.execute("""
            CREATE TABLE IF NOT EXISTS orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                customer_name TEXT NOT NULL,
                total INTEGER NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        db.execute("""
            CREATE TABLE IF NOT EXISTS order_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                order_id INTEGER NOT NULL,
                menu_name TEXT NOT NULL,
                quantity INTEGER NOT NULL,
                price INTEGER NOT NOT NULL,
                FOREIGN KEY(order_id) REFERENCES orders(id)
            )
        """)
        count = db.execute("SELECT COUNT(*) FROM menu").fetchone()[0]
        if count == 0:
            db.executemany("INSERT INTO menu (name, description, price) VALUES (?, ?, ?)", MENU)


@app.route("/")
def index():
    with get_db() as db:
        menu = db.execute("SELECT * FROM menu ORDER BY id").fetchall()
    return render_template("index.html", menu=menu)


@app.route("/cart", methods=["POST"])
def add_to_cart():
    item_id = request.form["item_id"]
    cart = session.get("cart", {})
    cart[item_id] = cart.get(item_id, 0) + 1
    session["cart"] = cart
    return redirect(url_for("index"))


@app.route("/cart")
def cart():
    cart = session.get("cart", {})
    items = []
    total = 0
    with get_db() as db:
        for item_id, quantity in cart.items():
            item = db.execute("SELECT * FROM menu WHERE id = ?", (item_id,)).fetchone()
            if item:
                subtotal = item["price"] * quantity
                total += subtotal
                items.append({"id": item_id, "name": item["name"], "price": item["price"], "quantity": quantity, "subtotal": subtotal})
    return render_template("cart.html", items=items, total=total)


@app.route("/cart/remove", methods=["POST"])
def remove_from_cart():
    item_id = request.form["item_id"]
    cart = session.get("cart", {})
    if item_id in cart:
        del cart[item_id]
    session["cart"] = cart
    return redirect(url_for("cart"))


@app.route("/checkout", methods=["POST"])
def checkout():
    customer_name = request.form["customer_name"].strip()
    cart = session.get("cart", {})
    if not customer_name or not cart:
        return redirect(url_for("cart"))

    total = 0
    order_items = []
    with get_db() as db:
        for item_id, quantity in cart.items():
            item = db.execute("SELECT * FROM menu WHERE id = ?", (item_id,)).fetchone()
            if item:
                total += item["price"] * quantity
                order_items.append((item["name"], quantity, item["price"]))

        cursor = db.execute("INSERT INTO orders (customer_name, total) VALUES (?, ?)", (customer_name, total))
        order_id = cursor.lastrowid
        db.executemany(
            "INSERT INTO order_items (order_id, menu_name, quantity, price) VALUES (?, ?, ?, ?)",
            [(order_id, name, quantity, price) for name, quantity, price in order_items],
        )

    session.pop("cart", None)
    return render_template("success.html", customer_name=customer_name, order_id=order_id, total=total)


@app.route("/sales")
def sales():
    with get_db() as db:
        orders = db.execute("SELECT * FROM orders ORDER BY created_at DESC").fetchall()
        summary = db.execute("SELECT COUNT(*) AS count, COALESCE(SUM(total), 0) AS total FROM orders").fetchone()
    return render_template("sales.html", orders=orders, summary=summary)


if __name__ == "__main__":
    init_db()
    app.run(debug=True)
