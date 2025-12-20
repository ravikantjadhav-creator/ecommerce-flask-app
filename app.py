"""
ShopLocal Enhanced - E-commerce Platform
Features: Web App, REST API (Mobile), Admin Panel
"""

from flask import (
    Flask, render_template, request, jsonify,
    redirect, url_for, session
)
from flask_cors import CORS
from werkzeug.middleware.proxy_fix import ProxyFix
import pymysql
import os
import logging

# -----------------------------------------------------------------------------
# APP SETUP
# -----------------------------------------------------------------------------
app = Flask(__name__)

app.secret_key = os.environ.get(
    "SECRET_KEY",
    "SHOPLOCAL_SUPER_SECRET_KEY_CHANGE_IN_PROD"
)

app.wsgi_app = ProxyFix(app.wsgi_app, x_proto=1, x_host=1)

app.config.update(
    SESSION_COOKIE_SECURE=False,   # set True only if HTTPS
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
)

# -----------------------------------------------------------------------------
# LOGGING
# -----------------------------------------------------------------------------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s: %(message)s",
    handlers=[
        logging.FileHandler("error.log"),
        logging.StreamHandler()
    ]
)
app.logger.setLevel(logging.INFO)

CORS(app)

# -----------------------------------------------------------------------------
# DATABASE CONFIG
# -----------------------------------------------------------------------------
DB_CONFIG = {
    "host": os.environ.get(
        "DB_HOST",
        "ravi-localshop-db.ccbk0em46mmw.us-east-1.rds.amazonaws.com"
    ),
    "user": os.environ.get("DB_USER", "ravi"),
    "password": os.environ.get("DB_PASSWORD", "vecna321"),
    "database": os.environ.get("DB_NAME", "shoplocal"),
    "cursorclass": pymysql.cursors.DictCursor
}

def get_db_connection():
    return pymysql.connect(**DB_CONFIG)

# -----------------------------------------------------------------------------
# JINJA FILTERS
# -----------------------------------------------------------------------------
@app.template_filter("currency")
def currency_filter(value):
    try:
        return f"₹{float(value):,.2f}"
    except Exception:
        return value

# -----------------------------------------------------------------------------
# HEALTH
# -----------------------------------------------------------------------------
@app.route("/health")
def health():
    try:
        conn = get_db_connection()
        conn.close()
        return jsonify({"status": "healthy"}), 200
    except Exception as e:
        return jsonify({"status": "unhealthy", "error": str(e)}), 500

# -----------------------------------------------------------------------------
# PUBLIC ROUTES
# -----------------------------------------------------------------------------
@app.route("/")
def home():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM products WHERE status='active'")
    products = cursor.fetchall()
    conn.close()
    return render_template("home.html", products=products)

@app.route("/product/<int:product_id>")
def product_detail(product_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT * FROM products WHERE id=%s AND status='active'",
        (product_id,)
    )
    product = cursor.fetchone()
    conn.close()

    if not product:
        return render_template("404.html"), 404

    return render_template("product_detail.html", product=product)

# -----------------------------------------------------------------------------
# ADMIN AUTH
# -----------------------------------------------------------------------------
@app.route("/admin")
def admin_root():
    return redirect(url_for("admin_login"))

@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")

        if username == "admin" and password == "admin123":
            session.clear()
            session["admin_logged_in"] = True
            session["admin_username"] = username
            return redirect(url_for("admin_dashboard"))

        return render_template("admin/login.html", error="Invalid credentials")

    return render_template("admin/login.html")

@app.route("/admin/logout")
def admin_logout():
    session.clear()
    return redirect(url_for("admin_login"))

# -----------------------------------------------------------------------------
# ADMIN DASHBOARD
# -----------------------------------------------------------------------------
@app.route("/admin/dashboard")
def admin_dashboard():
    if not session.get("admin_logged_in"):
        return redirect(url_for("admin_login"))

    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT COUNT(*) AS total_products FROM products")
    total_products = cursor.fetchone()["total_products"]

    cursor.execute("SELECT COUNT(*) AS total_orders FROM orders")
    total_orders = cursor.fetchone()["total_orders"]

    cursor.execute("""
        SELECT COALESCE(SUM(total_amount), 0) AS total_revenue
        FROM orders WHERE payment_status='paid'
    """)
    total_revenue = cursor.fetchone()["total_revenue"]

    cursor.execute("SELECT COUNT(*) AS low_stock_count FROM products WHERE stock <= 5")
    low_stock_count = cursor.fetchone()["low_stock_count"]

    cursor.execute("""
        SELECT id, order_number, customer_name,
               total_amount, status, created_at
        FROM orders
        ORDER BY created_at DESC
        LIMIT 5
    """)
    recent_orders = cursor.fetchall()

    cursor.execute("""
        SELECT name, category, stock
        FROM products
        WHERE stock <= 5
        ORDER BY stock ASC
    """)
    low_stock_products = cursor.fetchall()

    conn.close()

    return render_template(
        "admin/dashboard.html",
        stats={
            "total_products": total_products,
            "total_orders": total_orders,
            "total_revenue": total_revenue,
            "low_stock_count": low_stock_count,
        },
        recent_orders=recent_orders,
        low_stock_products=low_stock_products
    )

# -----------------------------------------------------------------------------
# ADMIN PRODUCTS (FIXED)
# -----------------------------------------------------------------------------
@app.route("/admin/products")
def admin_products():
    if not session.get("admin_logged_in"):
        return redirect(url_for("admin_login"))

    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT id, name, category, price, stock,
               low_stock_threshold, status,
               views, purchases, image_url
        FROM products
        ORDER BY created_at DESC
    """)
    products = cursor.fetchall()
    conn.close()

    return render_template("admin/products.html", products=products)

# -----------------------------------------------------------------------------
# ADMIN PRODUCT ADD / EDIT (NEW – FIXES 500 ERROR)
# -----------------------------------------------------------------------------
@app.route("/admin/products/add", methods=["GET", "POST"])
def admin_add_product():
    if not session.get("admin_logged_in"):
        return redirect(url_for("admin_login"))

    if request.method == "POST":
        return "Add product logic (TODO)"

    return render_template("admin/product_form.html", product=None)

@app.route("/admin/products/edit/<int:product_id>", methods=["GET", "POST"])
def admin_edit_product(product_id):
    if not session.get("admin_logged_in"):
        return redirect(url_for("admin_login"))

    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT * FROM products WHERE id=%s", (product_id,))
    product = cursor.fetchone()

    conn.close()

    if not product:
        return render_template("404.html"), 404

    if request.method == "POST":
        return f"Edit product {product_id} logic (TODO)"

    return render_template("admin/product_form.html", product=product)

# -----------------------------------------------------------------------------
# ADMIN ORDERS
# -----------------------------------------------------------------------------
@app.route("/admin/orders")
def admin_orders():
    if not session.get("admin_logged_in"):
        return redirect(url_for("admin_login"))

    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT id, order_number, customer_name,
               customer_email, customer_phone,
               total_amount, status,
               payment_status, created_at
        FROM orders
        ORDER BY created_at DESC
    """)
    orders = cursor.fetchall()
    conn.close()

    return render_template("admin/orders.html", orders=orders)

@app.route("/admin/orders/<int:order_id>")
def admin_order_detail(order_id):
    if not session.get("admin_logged_in"):
        return redirect(url_for("admin_login"))

    return f"Order detail {order_id} (TODO)"

# -----------------------------------------------------------------------------
# API (MOBILE)
# -----------------------------------------------------------------------------
@app.route("/api/products")
def api_products():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM products WHERE status='active'")
    products = cursor.fetchall()
    conn.close()

    for p in products:
        p["price"] = float(p["price"])

    return jsonify({"success": True, "products": products})

# -----------------------------------------------------------------------------
# ERROR HANDLERS
# -----------------------------------------------------------------------------
@app.errorhandler(404)
def not_found(e):
    return render_template("404.html"), 404

@app.errorhandler(500)
def server_error(e):
    app.logger.exception("Internal Server Error")
    return render_template("500.html"), 500

# -----------------------------------------------------------------------------
# RUN
# -----------------------------------------------------------------------------
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080, debug=False)
