# 🍽️ Hostel Canteen Food Ordering System

A complete full-stack web application built with **Python Flask**, **SQLAlchemy**, and **Bootstrap 5**,
designed for a hostel/college canteen. Students can browse the menu, order food, and track their order
in real time with an auto-generated token number. Admins get a full dashboard to manage food items and
run a live kitchen panel.

---

## 🧱 Tech Stack

| Layer        | Technology                          |
|--------------|--------------------------------------|
| Backend      | Python, Flask, Flask-SQLAlchemy       |
| Database     | SQLite                                |
| Frontend     | HTML5, CSS3, Bootstrap 5, JavaScript  |
| Icons/Fonts  | Bootstrap Icons, Google Fonts (Poppins) |

---

## 📁 Project Structure

```
canteen/
│
├── app.py                  # Flask app, routes, sample data seeding
├── models.py                # SQLAlchemy models (User, MenuItem, Order, OrderItem)
├── requirements.txt
│
├── templates/
│   ├── base.html
│   ├── _student_layout.html
│   ├── _admin_layout.html
│   ├── index.html
│   ├── login.html
│   ├── register.html
│   ├── dashboard.html
│   ├── menu.html
│   ├── cart.html
│   ├── orders.html
│   ├── admin_dashboard.html
│   ├── manage_food.html
│   └── manage_orders.html
│
├── static/
│   ├── css/style.css
│   ├── js/script.js
│   └── images/             # (optional local images)
│
└── instance/
    └── database.db          # created automatically on first run
```

---

## 🚀 Setup Instructions (VS Code)

### 1. Open the project folder
Unzip the downloaded project and open the folder in VS Code (`File → Open Folder`).

### 2. Create a virtual environment (recommended)

```bash
python -m venv venv
```

Activate it:

- **Windows:** `venv\Scripts\activate`
- **macOS/Linux:** `source venv/bin/activate`

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Run the application

```bash
python app.py
```

The database (`instance/database.db`) and sample food items are created **automatically** the first
time you run the app — no manual migration step needed.

### 5. Open in browser

Go to: **http://127.0.0.1:5000**

---

## 🔑 Demo Login Credentials

| Role    | Email                | Password    |
|---------|------------------------|-------------|
| Student | student@canteen.com    | student123  |
| Admin   | admin@canteen.com      | admin123    |

You can also register a brand new student account from the **Register** page.

---

## ✨ Features

### Student
- Modern landing page with hero section and featured foods
- Registration & login (session-based auth)
- Dashboard with stats (total orders, active orders, total spent)
- Food menu with category filters + live search
- Cart system (add/remove/update quantity, persisted in the browser for the session)
- Checkout with **automatic token number generation** (e.g. `TKN-260618-7G4K`)
- Animated order-success popup
- Order tracking with a 4-step progress bar: Pending → Preparing → Ready → Delivered
- Order history with token numbers, items, totals, and timestamps

### Admin
- Admin dashboard: total orders, total revenue, pending orders, most popular item
- Food management: add / edit / delete items, toggle availability, image via URL
- Order management: searchable + filterable table of all orders, inline status updates
- **Live Kitchen Panel** that auto-refreshes every 6 seconds and shows active orders with
  one-click "Mark as Preparing / Ready / Delivered" buttons

### UI/UX
- Glassmorphism auth cards, soft shadows, rounded cards
- Custom "tandoor orange / herb green / turmeric gold" gradient palette (not generic blue/purple)
- Dark sidebar navigation (separate styling for student vs admin)
- Toast notifications for actions (add to cart, login, errors, etc.)
- Scroll fade-up animations on the landing page
- Fully responsive — sidebar collapses into a toggleable drawer on mobile

---

## 🗄️ Database Schema

**users** — id, name, email, password (hashed), role (student/admin)
**menu_items** — id, food_name, category, price, image_url, availability, description
**orders** — id, user_id, token_number, total_amount, order_status, created_at
**order_items** — id, order_id, menu_item_id, quantity, subtotal

Passwords are hashed with Werkzeug's `generate_password_hash` — never stored in plain text.

---

## 🔄 Resetting the Database

If you want a clean database (e.g. to re-seed sample food items), simply delete the file:

```
instance/database.db
```

and restart the app — it will be recreated automatically with fresh sample data and demo accounts.

---

## 📌 Notes for Submission / Viva

- The cart is stored client-side (`sessionStorage`) until checkout, at which point it's sent to
  `/api/place-order`, which creates the `Order` + `OrderItem` rows and returns a unique token number.
- Token numbers are generated server-side and guaranteed unique (`generate_token_number()` in `app.py`).
- The kitchen panel polls `/api/admin/kitchen-orders` every 6 seconds — a simple way to simulate
  "live" updates without WebSockets, well-suited for an academic project.
- All admin/student routes are protected with custom `@login_required`, `@student_required`, and
  `@admin_required` decorators built on top of Flask sessions.

Enjoy, and good luck with your submission! 🎉
