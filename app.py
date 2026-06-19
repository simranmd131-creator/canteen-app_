import os
import random
import string
from datetime import datetime
from functools import wraps

from flask import (
    Flask, render_template, request, redirect, url_for,
    session, flash, jsonify
)
from sqlalchemy import func

from models import db, User, MenuItem, Order, OrderItem

# ---------------------------------------------------------------
# App configuration
# ---------------------------------------------------------------
BASE_DIR = os.path.abspath(os.path.dirname(__file__))

os.makedirs(os.path.join(BASE_DIR, "instance"), exist_ok=True)

app = Flask(__name__)
app.config["SECRET_KEY"] = "hostel-canteen-secret-key-change-in-production"
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///" + os.path.join(BASE_DIR, "instance", "database.db")
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db.init_app(app)
# ---------------------------------------------------------------
# Razorpay Setup
# ---------------------------------------------------------------

import razorpay

RAZORPAY_KEY_ID = "rzp_test_yourkey"
RAZORPAY_KEY_SECRET = "your_secret"

client = razorpay.Client(
    auth=(RAZORPAY_KEY_ID, RAZORPAY_KEY_SECRET)
)


# ---------------------------------------------------------------
# Helpers / Decorators
# ---------------------------------------------------------------
def login_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            flash("Please log in to continue.", "warning")
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return wrapper


def admin_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if "user_id" not in session or session.get("role") != "admin":
            flash("Admin access required.", "danger")
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return wrapper


def student_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if "user_id" not in session or session.get("role") != "student":
            flash("Student access required.", "danger")
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return wrapper


def generate_token_number():
    """Generate a unique token like TKN-2026-7G4K."""
    while True:
        suffix = "".join(random.choices(string.ascii_uppercase + string.digits, k=4))
        token = f"TKN-{datetime.now().strftime('%y%m%d')}-{suffix}"
        if not Order.query.filter_by(token_number=token).first():
            return token


STATUS_FLOW = ["Pending", "Preparing", "Ready", "Delivered"]


# ---------------------------------------------------------------
# Public routes
# ---------------------------------------------------------------
@app.route("/")
def index():
    featured = MenuItem.query.filter_by(availability=True).limit(6).all()
    return render_template("index.html", featured=featured)


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        if not name or not email or not password:
            flash("All fields are required.", "danger")
            return redirect(url_for("register"))

        if len(password) < 6:
            flash("Password must be at least 6 characters long.", "danger")
            return redirect(url_for("register"))

        if password != confirm_password:
            flash("Passwords do not match.", "danger")
            return redirect(url_for("register"))

        if User.query.filter_by(email=email).first():
            flash("An account with this email already exists.", "danger")
            return redirect(url_for("register"))

        user = User(name=name, email=email, role="student")
        user.set_password(password)
        db.session.add(user)
        db.session.commit()

        flash("Registration successful! Please log in.", "success")
        return redirect(url_for("login"))

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        login_as = request.form.get("login_as", "student")

        user = User.query.filter_by(email=email).first()

        if not user or not user.check_password(password):
            flash("Invalid email or password.", "danger")
            return redirect(url_for("login"))

        if user.role != login_as:
            flash(f"This account is not registered as {login_as}.", "danger")
            return redirect(url_for("login"))

        session["user_id"] = user.id
        session["name"] = user.name
        session["role"] = user.role

        flash(f"Welcome back, {user.name}!", "success")

        if user.role == "admin":
            return redirect(url_for("admin_dashboard"))
        return redirect(url_for("dashboard"))

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("index"))


# ---------------------------------------------------------------
# Student routes
# ---------------------------------------------------------------
@app.route("/dashboard")
@student_required
def dashboard():
    user_id = session["user_id"]

    total_orders = Order.query.filter_by(user_id=user_id).count()
    pending_orders = Order.query.filter_by(user_id=user_id).filter(
        Order.order_status.in_(["Pending", "Preparing", "Ready"])
    ).count()
    total_spent = db.session.query(func.sum(Order.total_amount)).filter_by(user_id=user_id).scalar() or 0

    recent_orders = Order.query.filter_by(user_id=user_id).order_by(Order.created_at.desc()).limit(5).all()
    today_offers = MenuItem.query.filter_by(availability=True).limit(4).all()

    return render_template(
        "dashboard.html",
        total_orders=total_orders,
        pending_orders=pending_orders,
        total_spent=total_spent,
        recent_orders=recent_orders,
        today_offers=today_offers,
    )


@app.route("/menu")
@student_required
def menu():
    category = request.args.get("category", "All")
    search = request.args.get("search", "").strip()

    query = MenuItem.query.filter_by(availability=True)

    if category and category != "All":
        query = query.filter_by(category=category)

    if search:
        query = query.filter(MenuItem.food_name.ilike(f"%{search}%"))

    items = query.all()
    categories = ["All"] + sorted({m.category for m in MenuItem.query.all()})

    return render_template("menu.html", items=items, categories=categories,
                            current_category=category, search=search)


@app.route("/cart")
@student_required
def cart():
    return render_template("cart.html")


@app.route("/api/place-order", methods=["POST"])
@student_required
def place_order():
    data = request.get_json()
    cart_items = data.get("items", [])

    if not cart_items:
        return jsonify({"success": False, "message": "Cart is empty."}), 400

    order = Order(
        user_id=session["user_id"],
        token_number=generate_token_number(),
        total_amount=0,
        order_status="Pending",
    )
    db.session.add(order)
    db.session.flush()  # get order.id before commit

    total = 0
    for ci in cart_items:
        menu_item = MenuItem.query.get(ci.get("id"))
        if not menu_item or not menu_item.availability:
            continue
        qty = max(1, int(ci.get("quantity", 1)))
        subtotal = menu_item.price * qty
        total += subtotal

        order_item = OrderItem(
            order_id=order.id,
            menu_item_id=menu_item.id,
            quantity=qty,
            subtotal=subtotal,
        )
        db.session.add(order_item)

    if total == 0:
        db.session.rollback()
        return jsonify({"success": False, "message": "No valid items in cart."}), 400

    order.total_amount = total
    db.session.commit()

    return jsonify({
        "success": True,
        "token_number": order.token_number,
        "total_amount": total,
        "order_id": order.id,
    })


@app.route("/orders")
@student_required
def orders():
    user_orders = Order.query.filter_by(user_id=session["user_id"]).order_by(Order.created_at.desc()).all()
    return render_template("orders.html", orders=user_orders, status_flow=STATUS_FLOW)


@app.route("/api/order-status/<int:order_id>")
@student_required
def api_order_status(order_id):
    order = Order.query.filter_by(id=order_id, user_id=session["user_id"]).first()
    if not order:
        return jsonify({"success": False}), 404
    return jsonify({"success": True, "status": order.order_status})


# ---------------------------------------------------------------
# Admin routes
# ---------------------------------------------------------------
@app.route("/admin/dashboard")
@admin_required
def admin_dashboard():
    total_orders = Order.query.count()
    total_revenue = db.session.query(func.sum(Order.total_amount)).scalar() or 0
    pending_orders = Order.query.filter(Order.order_status.in_(["Pending", "Preparing"])).count()

    popular_item_row = (
        db.session.query(MenuItem.food_name, func.sum(OrderItem.quantity).label("qty"))
        .join(OrderItem, OrderItem.menu_item_id == MenuItem.id)
        .group_by(MenuItem.id)
        .order_by(func.sum(OrderItem.quantity).desc())
        .first()
    )
    popular_item = popular_item_row[0] if popular_item_row else "N/A"

    recent_orders = Order.query.order_by(Order.created_at.desc()).limit(8).all()

    return render_template(
        "admin_dashboard.html",
        total_orders=total_orders,
        total_revenue=total_revenue,
        pending_orders=pending_orders,
        popular_item=popular_item,
        recent_orders=recent_orders,
    )


@app.route("/admin/food", methods=["GET", "POST"])
@admin_required
def manage_food():
    if request.method == "POST":
        action = request.form.get("action")

        if action == "add":
            item = MenuItem(
                food_name=request.form.get("food_name", "").strip(),
                category=request.form.get("category", "").strip(),
                price=float(request.form.get("price", 0)),
                image_url=request.form.get("image_url", "").strip(),
                description=request.form.get("description", "").strip(),
                availability=True,
            )
            db.session.add(item)
            db.session.commit()
            flash(f'"{item.food_name}" added to menu.', "success")

        elif action == "edit":
            item_id = request.form.get("item_id")
            item = MenuItem.query.get(item_id)
            if item:
                item.food_name = request.form.get("food_name", "").strip()
                item.category = request.form.get("category", "").strip()
                item.price = float(request.form.get("price", 0))
                item.image_url = request.form.get("image_url", "").strip()
                item.description = request.form.get("description", "").strip()
                item.availability = request.form.get("availability") == "on"
                db.session.commit()
                flash(f'"{item.food_name}" updated.', "success")

        elif action == "delete":
            item_id = request.form.get("item_id")
            item = MenuItem.query.get(item_id)
            if item:
                OrderItem.query.filter_by(menu_item_id=item.id).delete()
                db.session.delete(item)
                db.session.commit()
                flash("Food item deleted.", "info")

        return redirect(url_for("manage_food"))

    items = MenuItem.query.order_by(MenuItem.category, MenuItem.food_name).all()
    return render_template("manage_food.html", items=items)


@app.route("/admin/orders")
@admin_required
def manage_orders():
    status_filter = request.args.get("status", "All")
    search = request.args.get("search", "").strip()

    query = Order.query

    if status_filter != "All":
        query = query.filter_by(order_status=status_filter)

    if search:
        query = query.join(User).filter(
            (Order.token_number.ilike(f"%{search}%")) | (User.name.ilike(f"%{search}%"))
        )

    all_orders = query.order_by(Order.created_at.desc()).all()
    return render_template(
        "manage_orders.html",
        orders=all_orders,
        status_flow=STATUS_FLOW,
        status_filter=status_filter,
        search=search,
    )


@app.route("/admin/orders/update-status", methods=["POST"])
@admin_required
def update_order_status():
    order_id = request.form.get("order_id")
    new_status = request.form.get("status")

    order = Order.query.get(order_id)
    if order and new_status in STATUS_FLOW:
        order.order_status = new_status
        db.session.commit()
        flash(f"Order {order.token_number} updated to {new_status}.", "success")
    else:
        flash("Could not update order.", "danger")

    return redirect(request.referrer or url_for("manage_orders"))


@app.route("/api/admin/kitchen-orders")
@admin_required
def api_kitchen_orders():
    """Used by the kitchen panel to poll for live orders."""
    active_orders = (
        Order.query.filter(Order.order_status != "Delivered")
        .order_by(Order.created_at.asc())
        .all()
    )
    data = []
    for o in active_orders:
        data.append({
            "id": o.id,
            "token_number": o.token_number,
            "customer": o.user.name,
            "status": o.order_status,
            "total_amount": o.total_amount,
            "created_at": o.created_at.strftime("%I:%M %p"),
            "items": [
                {"name": oi.menu_item.food_name, "quantity": oi.quantity}
                for oi in o.items
            ],
        })
    return jsonify(data)


# ---------------------------------------------------------------
# Database initialization with sample data
# ---------------------------------------------------------------
def seed_database():
    db.create_all()

    if not User.query.filter_by(email="admin@canteen.com").first():
        admin = User(name="Canteen Admin", email="admin@canteen.com", role="admin")
        admin.set_password("admin123")
        db.session.add(admin)

    if not User.query.filter_by(email="student@canteen.com").first():
        student = User(name="Demo Student", email="student@canteen.com", role="student")
        student.set_password("student123")
        db.session.add(student)

    if MenuItem.query.count() == 0:
        sample_items = [
            MenuItem(food_name="Masala Dosa", category="Breakfast", price=45,
                     image_url="https://images.unsplash.com/photo-1668236543090-82eba5ee5976?w=500",
                     description="Crispy rice crepe with spiced potato filling, served with chutney."),
            MenuItem(food_name="Veg Sandwich", category="Snacks", price=35,
                     image_url="https://images.unsplash.com/photo-1528735602780-2552fd46c7af?w=500",
                     description="Grilled bread loaded with fresh vegetables and chutney."),
            MenuItem(food_name="Chicken Biryani", category="Lunch", price=120,
                     image_url="https://images.unsplash.com/photo-1701579231378-3726490a407b?w=500",
                     description="Aromatic basmati rice cooked with tender chicken and spices."),
            MenuItem(food_name="Paneer Butter Masala", category="Lunch", price=110,
                     image_url="https://images.unsplash.com/photo-1631452180519-c014fe946bc7?w=500",
                     description="Cottage cheese cubes in rich creamy tomato gravy."),
            MenuItem(food_name="Veg Fried Rice", category="Lunch", price=80,
                     image_url="https://images.unsplash.com/photo-1603133872878-684f208fb84b?w=500",
                     description="Stir-fried rice with mixed vegetables and soy sauce."),
            MenuItem(food_name="Cold Coffee", category="Beverages", price=40,
                     image_url="https://images.unsplash.com/photo-1517701604599-bb29b565090c?w=500",
                     description="Chilled coffee blended with milk and ice cream."),
            MenuItem(food_name="Masala Chai", category="Beverages", price=15,
                     image_url="https://images.unsplash.com/photo-1571934811356-5cc061b6821f?w=500",
                     description="Classic Indian spiced tea, brewed fresh."),
            MenuItem(food_name="Samosa (2 pcs)", category="Snacks", price=20,
                     image_url="https://images.unsplash.com/photo-1601050690597-df0568f70950?w=500",
                     description="Crispy fried pastry filled with spiced potatoes and peas."),
            MenuItem(food_name="Veg Noodles", category="Dinner", price=70,
                     image_url="https://images.unsplash.com/photo-1612927601601-6638404737ce?w=500",
                     description="Stir-fried noodles tossed with fresh vegetables."),
            MenuItem(food_name="Butter Naan", category="Dinner", price=25,
                     image_url="https://images.unsplash.com/photo-1565557623262-b51c2513a641?w=500",
                     description="Soft tandoor-baked flatbread brushed with butter."),
            MenuItem(food_name="Gulab Jamun (2 pcs)", category="Desserts", price=30,
                     image_url="https://images.unsplash.com/photo-1601303516361-1d04a9eaa0d3?w=500",
                     description="Soft milk-solid dumplings soaked in rose-flavored syrup."),
            MenuItem(food_name="Fresh Lime Soda", category="Beverages", price=25,
                     image_url="https://images.unsplash.com/photo-1621263764928-df1444c5e859?w=500",
                     description="Refreshing lime juice with soda and a hint of mint."),
        ]
        db.session.bulk_save_objects(sample_items)

    db.session.commit()


with app.app_context():
    seed_database()
# ---------------------------------------------------------------
# Razorpay Payment Route
# ---------------------------------------------------------------

@app.route("/create-payment", methods=["POST"])
def create_payment():

    data = request.json

    amount = int(float(data["amount"]) * 100)

    razorpay_order = client.order.create({
        "amount": amount,
        "currency": "INR",
        "payment_capture": 1
    })

    return jsonify({
        "success": True,
        "order_id": razorpay_order["id"],
        "key": RAZORPAY_KEY_ID,
        "amount": amount
    })

if __name__ == "__main__":
    app.run(debug=True)
