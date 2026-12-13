import sqlite3
from flask import Flask, jsonify, request, send_from_directory

DB_PATH = "kissan.db"
SORTABLE = ("id", "product", "quantity_kg", "price_per_kg")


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
    """Return an error message, or None if the data is valid."""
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


def create_app(db_path=DB_PATH):
    app = Flask(__name__, static_folder="static", static_url_path="/static")
    init_db(db_path)

    @app.get("/")
    def index():
        return send_from_directory("static", "index.html")

    # READ (with search and sort)
    @app.get("/api/listings")
    def read_listings():
        search = request.args.get("search", "").strip()
        sort = request.args.get("sort", "id")
        if sort not in SORTABLE:  # whitelist, prevents SQL injection
            sort = "id"
        conn = get_db(db_path)
        rows = conn.execute(
            f"SELECT * FROM listings WHERE product LIKE ? ORDER BY {sort}",
            (f"%{search}%",),
        ).fetchall()
        conn.close()

        return jsonify([dict(r) for r in rows])

    # CREATE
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

    # UPDATE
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

    # DELETE
    @app.delete("/api/listings/<int:listing_id>")
    def delete_listing(listing_id):
        conn = get_db(db_path)
        cur = conn.execute("DELETE FROM listings WHERE id=?", (listing_id,))
        conn.commit()
        conn.close()
        if cur.rowcount == 0:
            return jsonify({"error": "not found"}), 404
        return jsonify({"deleted": listing_id})

    return app


if __name__ == "__main__":
    create_app().run(debug=True)