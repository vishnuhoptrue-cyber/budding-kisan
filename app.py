import sqlite3
import requests
from flask import Flask, jsonify, request, send_from_directory

DB_PATH = "kissan.db"
SORTABLE = ("id", "product", "quantity_kg", "price_per_kg")
FX_URL = "https://api.frankfurter.dev/v1/latest"
FX_BACKUP_URL = "https://open.er-api.com/v6/latest"


def get_db(path):
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    return conn


def init_db(path):
    conn = get_db(path)
    conn.execute(
        """CREATE TABLE IF NOT EXISTS listings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            farmer TEXT NOT NULL,
            product TEXT NOT NULL,
            quantity_kg REAL NOT NULL,
            price_per_kg REAL NOT NULL,
            country TEXT NOT NULL
        )"""
    )
    conn.commit()
    conn.close()


def validate(data):
    for field in ("farmer", "product", "country"):
        if not str(data.get(field, "")).strip():
            return f"{field} is required"
    for field in ("quantity_kg", "price_per_kg"):
        try:
            if float(data.get(field)) <= 0:
                return f"{field} must be greater than 0"
        except (TypeError, ValueError):
            return f"{field} must be a number"
    return None


class FxError(Exception):
    """Raised when no exchange-rate service could be reached."""


def get_rate(target, base="EUR"):
    """Ask an external API for today's exchange rate (tries two free services)."""
    problems = []

    # Service 1: Frankfurter (European Central Bank rates)
    try:
        resp = requests.get(FX_URL, params={"base": base, "symbols": target}, timeout=5)
        resp.raise_for_status()
        return resp.json()["rates"][target]
    except (requests.RequestException, KeyError, ValueError) as err:
        problems.append(f"Frankfurter: {type(err).__name__} {err}")

    # Service 2 (backup): open.er-api.com
    try:
        resp = requests.get(f"{FX_BACKUP_URL}/{base}", timeout=5)
        resp.raise_for_status()
        return resp.json()["rates"][target]
    except (requests.RequestException, KeyError, ValueError) as err:
        problems.append(f"Backup: {type(err).__name__} {err}")

    raise FxError(" | ".join(problems))


def create_app(db_path=DB_PATH):
    app = Flask(__name__, static_folder="static", static_url_path="/static")
    init_db(db_path)

    @app.get("/")
    def index():
        return send_from_directory("static", "index.html")

    @app.get("/api/listings")
    def read_listings():
        search = request.args.get("search", "").strip()
        sort = request.args.get("sort", "id")
        if sort not in SORTABLE:
            sort = "id"
        conn = get_db(db_path)
        rows = conn.execute(
            f"SELECT * FROM listings WHERE product LIKE ? ORDER BY {sort}",
            (f"%{search}%",),
        ).fetchall()
        conn.close()
        return jsonify([dict(r) for r in rows])

    @app.post("/api/listings")
    def create_listing():
        data = request.get_json(silent=True) or {}
        error = validate(data)
        if error:
            return jsonify({"error": error}), 400
        conn = get_db(db_path)
        cur = conn.execute(
            "INSERT INTO listings (farmer, product, quantity_kg, price_per_kg, country) "
            "VALUES (?, ?, ?, ?, ?)",
            (data["farmer"].strip(), data["product"].strip(),
             float(data["quantity_kg"]), float(data["price_per_kg"]),
             data["country"].strip()),
        )
        conn.commit()
        new_id = cur.lastrowid
        conn.close()
        return jsonify({"id": new_id}), 201

    @app.put("/api/listings/<int:listing_id>")
    def update_listing(listing_id):
        data = request.get_json(silent=True) or {}
        error = validate(data)
        if error:
            return jsonify({"error": error}), 400
        conn = get_db(db_path)
        cur = conn.execute(
            "UPDATE listings SET farmer=?, product=?, quantity_kg=?, price_per_kg=?, country=? "
            "WHERE id=?",
            (data["farmer"].strip(), data["product"].strip(),
             float(data["quantity_kg"]), float(data["price_per_kg"]),
             data["country"].strip(), listing_id),
        )
        conn.commit()
        conn.close()
        if cur.rowcount == 0:
            return jsonify({"error": "not found"}), 404
        return jsonify({"updated": listing_id})

    @app.delete("/api/listings/<int:listing_id>")
    def delete_listing(listing_id):
        conn = get_db(db_path)
        cur = conn.execute("DELETE FROM listings WHERE id=?", (listing_id,))
        conn.commit()
        conn.close()
        if cur.rowcount == 0:
            return jsonify({"error": "not found"}), 404
        return jsonify({"deleted": listing_id})

    @app.get("/api/listings/<int:listing_id>/convert")
    def convert_listing(listing_id):
        target = request.args.get("to", "INR").upper()
        conn = get_db(db_path)
        row = conn.execute("SELECT * FROM listings WHERE id=?", (listing_id,)).fetchone()
        conn.close()
        if row is None:
            return jsonify({"error": "not found"}), 404
        try:
            rate = get_rate(target)
        except (FxError, requests.RequestException) as err:
            return jsonify({"error": f"exchange rate unavailable ({err})"}), 502
        return jsonify({
            "id": row["id"],
            "product": row["product"],
            "currency": target,
            "rate": rate,
            "price_per_kg": round(row["price_per_kg"] * rate, 2),
            "total_stock_value": round(row["price_per_kg"] * row["quantity_kg"] * rate, 2),
        })

    # EXTERNAL API: current exchange rate from EUR to the chosen currency
    @app.get("/api/rate")
    def read_rate():
        target = request.args.get("to", "EUR").upper()
        if target == "EUR":
            return jsonify({"currency": "EUR", "rate": 1.0})
        try:
            rate = get_rate(target)
        except (FxError, requests.RequestException) as err:
            return jsonify({"error": f"exchange rate unavailable ({err})"}), 502
        return jsonify({"currency": target, "rate": rate})

    return app


if __name__ == "__main__":
    create_app().run(debug=True)