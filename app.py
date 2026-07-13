"""
Smart Hotel Room Booking System
--------------------------------
A working Flask implementation of the SRS in ACE080BCT051.pdf.

Implements:
  R1  Registration_User
  R2  Login_User
  R3  Search_Hotel_Room
  R4  Reserve_Room
  R6  Processing_Payment (mock eSewa / Khalti / Card gateway)
  R7  Sending_Notifications (in-app notification feed)
  R8  Management_Room_Status (hotel/admin side)
  R9  Handling_Reservation (approve / cancel bookings)
  R10 Tracking_Revenue (revenue dashboard)
  R12 Management_User_Accounts (admin can disable users)

Run with:  python app.py
Then visit http://127.0.0.1:5000
Default admin login:  admin@shrbs.com / admin123
"""

import os
import sqlite3
from datetime import datetime, date
from functools import wraps

from flask import (Flask, render_template, request, redirect, url_for,
                    session, flash, g)
from werkzeug.security import generate_password_hash, check_password_hash

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "hotel.db")

app = Flask(__name__)
app.secret_key = "smart-hotel-room-booking-secret-key"


# ---------------------------------------------------------------------------
# Database helpers
# ---------------------------------------------------------------------------

def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


@app.teardown_appcontext
def close_db(exception=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    first_time = not os.path.exists(DB_PATH)
    db = sqlite3.connect(DB_PATH)
    db.executescript(SCHEMA)
    db.commit()

    if first_time:
        seed(db)
    db.close()


SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    email TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    id_document TEXT,               -- passport / citizenship / national id (R1)
    role TEXT NOT NULL DEFAULT 'tourist',   -- tourist | admin
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS hotels (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    city TEXT NOT NULL,
    description TEXT,
    latitude REAL,
    longitude REAL
);

CREATE TABLE IF NOT EXISTS rooms (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    hotel_id INTEGER NOT NULL REFERENCES hotels(id) ON DELETE CASCADE,
    room_type TEXT NOT NULL,
    price_per_night REAL NOT NULL,
    amenities TEXT,
    status TEXT NOT NULL DEFAULT 'available', -- available | occupied | maintenance
    capacity INTEGER NOT NULL DEFAULT 2
);

CREATE TABLE IF NOT EXISTS reservations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    room_id INTEGER NOT NULL REFERENCES rooms(id) ON DELETE CASCADE,
    check_in TEXT NOT NULL,
    check_out TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending',   -- pending | confirmed | cancelled
    total_price REAL NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS transactions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    reservation_id INTEGER NOT NULL REFERENCES reservations(id) ON DELETE CASCADE,
    method TEXT NOT NULL,           -- eSewa | Khalti | Card
    amount REAL NOT NULL,
    receipt_code TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS notifications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    message TEXT NOT NULL,
    type TEXT NOT NULL DEFAULT 'info',
    is_read INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);
"""


def seed(db):
    now = datetime.utcnow().isoformat()
    db.execute(
        "INSERT INTO users (name, email, password_hash, id_document, role, created_at) "
        "VALUES (?,?,?,?,?,?)",
        ("System Admin", "admin@shrbs.com", generate_password_hash("admin123"),
         "N/A", "admin", now),
    )

    hotels = [
        ("Kathmandu Heritage Inn", "Kathmandu",
         "Boutique hotel near Thamel, walking distance to Durbar Square.", 27.7172, 85.3240),
        ("Pokhara Lakeside Resort", "Pokhara",
         "Lakefront resort with views of the Annapurna range.", 28.2096, 83.9856),
        ("Everest Base Camp Lodge", "Namche Bazaar",
         "Trekking lodge on the classic route to Everest Base Camp.", 27.8069, 86.7140),
        ("Chitwan Jungle Retreat", "Chitwan",
         "Eco-lodge bordering Chitwan National Park.", 27.5291, 84.3542),
    ]
    hotel_ids = []
    for h in hotels:
        cur = db.execute(
            "INSERT INTO hotels (name, city, description, latitude, longitude) VALUES (?,?,?,?,?)",
            h,
        )
        hotel_ids.append(cur.lastrowid)

    rooms = [
        (hotel_ids[0], "Standard Single", 2500, "WiFi, Breakfast", "available", 1),
        (hotel_ids[0], "Deluxe Double", 4200, "WiFi, Breakfast, AC", "available", 2),
        (hotel_ids[0], "Family Suite", 7800, "WiFi, Breakfast, AC, Balcony", "maintenance", 4),
        (hotel_ids[1], "Lake View Room", 5000, "WiFi, Lake View, Breakfast", "available", 2),
        (hotel_ids[1], "Premium Suite", 9500, "WiFi, Lake View, Breakfast, Spa", "available", 3),
        (hotel_ids[2], "Basic Trekker Room", 1500, "Hot Shower, Meals", "available", 2),
        (hotel_ids[2], "Sherpa Deluxe Room", 2800, "Hot Shower, Meals, Heater", "occupied", 2),
        (hotel_ids[3], "Jungle View Cottage", 4500, "WiFi, Breakfast, Safari Included", "available", 2),
        (hotel_ids[3], "Machan Suite", 6200, "WiFi, Breakfast, Safari Included, AC", "available", 4),
    ]
    for r in rooms:
        db.execute(
            "INSERT INTO rooms (hotel_id, room_type, price_per_night, amenities, status, capacity) "
            "VALUES (?,?,?,?,?,?)",
            r,
        )
    db.commit()


# ---------------------------------------------------------------------------
# Auth helpers
# ---------------------------------------------------------------------------

def login_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if not session.get("user_id"):
            flash("Please log in to continue.", "warning")
            return redirect(url_for("login", next=request.path))
        return f(*args, **kwargs)
    return wrapper


def admin_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if session.get("role") != "admin":
            flash("Admin access required.", "danger")
            return redirect(url_for("index"))
        return f(*args, **kwargs)
    return wrapper


def current_user():
    if session.get("user_id"):
        db = get_db()
        return db.execute("SELECT * FROM users WHERE id=?", (session["user_id"],)).fetchone()
    return None


@app.context_processor
def inject_user():
    user = current_user()
    unread = 0
    if user:
        db = get_db()
        unread = db.execute(
            "SELECT COUNT(*) c FROM notifications WHERE user_id=? AND is_read=0",
            (user["id"],),
        ).fetchone()["c"]
    return dict(current_user=user, unread_count=unread)


def notify(user_id, message, ntype="info"):
    db = get_db()
    db.execute(
        "INSERT INTO notifications (user_id, message, type, created_at) VALUES (?,?,?,?)",
        (user_id, message, ntype, datetime.utcnow().isoformat()),
    )
    db.commit()


# ---------------------------------------------------------------------------
# Public / auth routes
# ---------------------------------------------------------------------------

@app.route("/")
def index():
    db = get_db()
    hotels = db.execute("SELECT * FROM hotels").fetchall()
    return render_template("index.html", hotels=hotels)


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        id_document = request.form.get("id_document", "").strip()

        if not (name and email and password and id_document):
            flash("All fields are required, including your ID document number (R1).", "danger")
            return render_template("register.html")

        db = get_db()
        existing = db.execute("SELECT id FROM users WHERE email=?", (email,)).fetchone()
        if existing:
            flash("An account with that email already exists.", "danger")
            return render_template("register.html")

        db.execute(
            "INSERT INTO users (name, email, password_hash, id_document, role, created_at) "
            "VALUES (?,?,?,?,?,?)",
            (name, email, generate_password_hash(password), id_document, "tourist",
             datetime.utcnow().isoformat()),
        )
        db.commit()
        flash("Registration successful! Please log in.", "success")
        return redirect(url_for("login"))

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        db = get_db()
        user = db.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()

        if user is None or not check_password_hash(user["password_hash"], password):
            flash("Invalid email or password.", "danger")
            return render_template("login.html")

        if not user["is_active"]:
            flash("This account has been disabled by an administrator.", "danger")
            return render_template("login.html")

        session["user_id"] = user["id"]
        session["role"] = user["role"]
        session["name"] = user["name"]
        flash(f"Welcome back, {user['name']}!", "success")
        nxt = request.args.get("next")
        if user["role"] == "admin":
            return redirect(url_for("admin_dashboard"))
        return redirect(nxt or url_for("index"))

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("index"))


# ---------------------------------------------------------------------------
# Search (R3)
# ---------------------------------------------------------------------------

@app.route("/search")
def search():
    db = get_db()
    city = request.args.get("city", "").strip()
    max_price = request.args.get("max_price", "").strip()
    amenity = request.args.get("amenity", "").strip()

    query = """
        SELECT rooms.*, hotels.name AS hotel_name, hotels.city AS city
        FROM rooms JOIN hotels ON rooms.hotel_id = hotels.id
        WHERE rooms.status = 'available'
    """
    params = []
    if city:
        query += " AND hotels.city LIKE ?"
        params.append(f"%{city}%")
    if max_price:
        try:
            query += " AND rooms.price_per_night <= ?"
            params.append(float(max_price))
        except ValueError:
            pass
    if amenity:
        query += " AND rooms.amenities LIKE ?"
        params.append(f"%{amenity}%")

    rooms = db.execute(query, params).fetchall()
    cities = [r["city"] for r in db.execute("SELECT DISTINCT city FROM hotels").fetchall()]
    return render_template("search.html", rooms=rooms, cities=cities,
                            city=city, max_price=max_price, amenity=amenity)


@app.route("/hotel/<int:hotel_id>")
def hotel_detail(hotel_id):
    db = get_db()
    hotel = db.execute("SELECT * FROM hotels WHERE id=?", (hotel_id,)).fetchone()
    if not hotel:
        flash("Hotel not found.", "danger")
        return redirect(url_for("index"))
    rooms = db.execute("SELECT * FROM rooms WHERE hotel_id=?", (hotel_id,)).fetchall()
    return render_template("hotel_detail.html", hotel=hotel, rooms=rooms)


# ---------------------------------------------------------------------------
# Booking + Payment (R4, R6)
# ---------------------------------------------------------------------------

@app.route("/book/<int:room_id>", methods=["GET", "POST"])
@login_required
def book_room(room_id):
    db = get_db()
    room = db.execute(
        "SELECT rooms.*, hotels.name AS hotel_name FROM rooms "
        "JOIN hotels ON rooms.hotel_id = hotels.id WHERE rooms.id=?",
        (room_id,),
    ).fetchone()
    if not room:
        flash("Room not found.", "danger")
        return redirect(url_for("search"))

    if room["status"] != "available":
        flash("Sorry, this room is no longer available.", "warning")
        return redirect(url_for("search"))

    if request.method == "POST":
        check_in = request.form.get("check_in")
        check_out = request.form.get("check_out")
        try:
            d_in = datetime.strptime(check_in, "%Y-%m-%d").date()
            d_out = datetime.strptime(check_out, "%Y-%m-%d").date()
        except (ValueError, TypeError):
            flash("Please provide valid dates.", "danger")
            return render_template("book_room.html", room=room)

        if d_out <= d_in:
            flash("Check-out date must be after check-in date.", "danger")
            return render_template("book_room.html", room=room)
        if d_in < date.today():
            flash("Check-in date cannot be in the past.", "danger")
            return render_template("book_room.html", room=room)

        nights = (d_out - d_in).days
        total_price = nights * room["price_per_night"]

        cur = db.execute(
            "INSERT INTO reservations (user_id, room_id, check_in, check_out, status, "
            "total_price, created_at) VALUES (?,?,?,?,?,?,?)",
            (session["user_id"], room_id, check_in, check_out, "pending",
             total_price, datetime.utcnow().isoformat()),
        )
        reservation_id = cur.lastrowid
        db.commit()

        return redirect(url_for("payment", reservation_id=reservation_id))

    return render_template("book_room.html", room=room)


@app.route("/payment/<int:reservation_id>", methods=["GET", "POST"])
@login_required
def payment(reservation_id):
    db = get_db()
    res = db.execute(
        "SELECT reservations.*, rooms.room_type, rooms.hotel_id, hotels.name AS hotel_name "
        "FROM reservations JOIN rooms ON reservations.room_id = rooms.id "
        "JOIN hotels ON rooms.hotel_id = hotels.id "
        "WHERE reservations.id=? AND reservations.user_id=?",
        (reservation_id, session["user_id"]),
    ).fetchone()

    if not res:
        flash("Reservation not found.", "danger")
        return redirect(url_for("index"))

    if res["status"] != "pending":
        flash("This reservation has already been processed.", "info")
        return redirect(url_for("my_bookings"))

    if request.method == "POST":
        method = request.form.get("method", "Card")
        # --- mock payment gateway integration for eSewa / Khalti / Card ---
        receipt_code = f"{method.upper()}-{reservation_id}-{int(datetime.utcnow().timestamp())}"

        db.execute(
            "INSERT INTO transactions (reservation_id, method, amount, receipt_code, created_at) "
            "VALUES (?,?,?,?,?)",
            (reservation_id, method, res["total_price"], receipt_code, datetime.utcnow().isoformat()),
        )
        db.execute("UPDATE reservations SET status='confirmed' WHERE id=?", (reservation_id,))
        db.execute("UPDATE rooms SET status='occupied' WHERE id=?", (res["room_id"],))
        db.commit()

        notify(session["user_id"],
               f"Booking confirmed at {res['hotel_name']} ({res['room_type']}), "
               f"{res['check_in']} to {res['check_out']}. Receipt: {receipt_code}",
               "success")

        flash("Payment successful! Your booking is confirmed.", "success")
        return redirect(url_for("booking_confirmation", reservation_id=reservation_id))

    return render_template("payment.html", res=res)


@app.route("/confirmation/<int:reservation_id>")
@login_required
def booking_confirmation(reservation_id):
    db = get_db()
    res = db.execute(
        "SELECT reservations.*, rooms.room_type, hotels.name AS hotel_name, "
        "transactions.receipt_code, transactions.method "
        "FROM reservations JOIN rooms ON reservations.room_id = rooms.id "
        "JOIN hotels ON rooms.hotel_id = hotels.id "
        "LEFT JOIN transactions ON transactions.reservation_id = reservations.id "
        "WHERE reservations.id=? AND reservations.user_id=?",
        (reservation_id, session["user_id"]),
    ).fetchone()
    if not res:
        flash("Reservation not found.", "danger")
        return redirect(url_for("index"))
    return render_template("confirmation.html", res=res)


@app.route("/my-bookings")
@login_required
def my_bookings():
    db = get_db()
    bookings = db.execute(
        "SELECT reservations.*, rooms.room_type, hotels.name AS hotel_name "
        "FROM reservations JOIN rooms ON reservations.room_id = rooms.id "
        "JOIN hotels ON rooms.hotel_id = hotels.id "
        "WHERE reservations.user_id=? ORDER BY reservations.created_at DESC",
        (session["user_id"],),
    ).fetchall()
    return render_template("my_bookings.html", bookings=bookings)


@app.route("/cancel-booking/<int:reservation_id>", methods=["POST"])
@login_required
def cancel_booking(reservation_id):
    db = get_db()
    res = db.execute(
        "SELECT * FROM reservations WHERE id=? AND user_id=?",
        (reservation_id, session["user_id"]),
    ).fetchone()
    if res and res["status"] != "cancelled":
        db.execute("UPDATE reservations SET status='cancelled' WHERE id=?", (reservation_id,))
        db.execute("UPDATE rooms SET status='available' WHERE id=?", (res["room_id"],))
        db.commit()
        notify(session["user_id"], "Your booking has been cancelled.", "info")
        flash("Booking cancelled.", "info")
    return redirect(url_for("my_bookings"))


# ---------------------------------------------------------------------------
# Notifications (R7)
# ---------------------------------------------------------------------------

@app.route("/notifications")
@login_required
def notifications():
    db = get_db()
    items = db.execute(
        "SELECT * FROM notifications WHERE user_id=? ORDER BY created_at DESC",
        (session["user_id"],),
    ).fetchall()
    db.execute("UPDATE notifications SET is_read=1 WHERE user_id=?", (session["user_id"],))
    db.commit()
    return render_template("notifications.html", items=items)


# ---------------------------------------------------------------------------
# Admin (R8, R9, R10, R11, R12)
# ---------------------------------------------------------------------------

@app.route("/admin")
@admin_required
def admin_dashboard():
    db = get_db()
    total_revenue = db.execute("SELECT COALESCE(SUM(amount),0) t FROM transactions").fetchone()["t"]
    total_bookings = db.execute("SELECT COUNT(*) c FROM reservations").fetchone()["c"]
    confirmed = db.execute("SELECT COUNT(*) c FROM reservations WHERE status='confirmed'").fetchone()["c"]
    total_rooms = db.execute("SELECT COUNT(*) c FROM rooms").fetchone()["c"]
    occupied = db.execute("SELECT COUNT(*) c FROM rooms WHERE status='occupied'").fetchone()["c"]
    total_users = db.execute("SELECT COUNT(*) c FROM users WHERE role='tourist'").fetchone()["c"]

    by_hotel = db.execute("""
        SELECT hotels.name, COALESCE(SUM(transactions.amount),0) revenue,
               COUNT(transactions.id) bookings
        FROM hotels
        LEFT JOIN rooms ON rooms.hotel_id = hotels.id
        LEFT JOIN reservations ON reservations.room_id = rooms.id AND reservations.status='confirmed'
        LEFT JOIN transactions ON transactions.reservation_id = reservations.id
        GROUP BY hotels.id
        ORDER BY revenue DESC
    """).fetchall()

    return render_template("admin_dashboard.html", total_revenue=total_revenue,
                            total_bookings=total_bookings, confirmed=confirmed,
                            total_rooms=total_rooms, occupied=occupied,
                            total_users=total_users, by_hotel=by_hotel)


@app.route("/admin/rooms")
@admin_required
def admin_rooms():
    db = get_db()
    rooms = db.execute(
        "SELECT rooms.*, hotels.name AS hotel_name FROM rooms "
        "JOIN hotels ON rooms.hotel_id = hotels.id ORDER BY hotels.name"
    ).fetchall()
    return render_template("admin_rooms.html", rooms=rooms)


@app.route("/admin/rooms/<int:room_id>/update", methods=["POST"])
@admin_required
def admin_update_room(room_id):
    db = get_db()
    status = request.form.get("status")
    price = request.form.get("price_per_night")
    db.execute("UPDATE rooms SET status=?, price_per_night=? WHERE id=?",
               (status, price, room_id))
    db.commit()
    flash("Room updated.", "success")
    return redirect(url_for("admin_rooms"))


@app.route("/admin/reservations")
@admin_required
def admin_reservations():
    db = get_db()
    reservations = db.execute("""
        SELECT reservations.*, users.name AS user_name, users.email AS user_email,
               rooms.room_type, hotels.name AS hotel_name
        FROM reservations
        JOIN users ON reservations.user_id = users.id
        JOIN rooms ON reservations.room_id = rooms.id
        JOIN hotels ON rooms.hotel_id = hotels.id
        ORDER BY reservations.created_at DESC
    """).fetchall()
    return render_template("admin_reservations.html", reservations=reservations)


@app.route("/admin/reservations/<int:reservation_id>/<action>", methods=["POST"])
@admin_required
def admin_reservation_action(reservation_id, action):
    db = get_db()
    res = db.execute("SELECT * FROM reservations WHERE id=?", (reservation_id,)).fetchone()
    if not res:
        flash("Reservation not found.", "danger")
        return redirect(url_for("admin_reservations"))

    if action == "confirm":
        db.execute("UPDATE reservations SET status='confirmed' WHERE id=?", (reservation_id,))
        db.execute("UPDATE rooms SET status='occupied' WHERE id=?", (res["room_id"],))
        notify(res["user_id"], "Your reservation has been confirmed by the hotel.", "success")
    elif action == "cancel":
        db.execute("UPDATE reservations SET status='cancelled' WHERE id=?", (reservation_id,))
        db.execute("UPDATE rooms SET status='available' WHERE id=?", (res["room_id"],))
        notify(res["user_id"], "Your reservation was cancelled by the hotel.", "warning")
    db.commit()
    flash("Reservation updated.", "success")
    return redirect(url_for("admin_reservations"))


@app.route("/admin/users")
@admin_required
def admin_users():
    db = get_db()
    users = db.execute("SELECT * FROM users WHERE role='tourist' ORDER BY created_at DESC").fetchall()
    return render_template("admin_users.html", users=users)


@app.route("/admin/users/<int:user_id>/toggle", methods=["POST"])
@admin_required
def admin_toggle_user(user_id):
    db = get_db()
    user = db.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
    if user:
        new_state = 0 if user["is_active"] else 1
        db.execute("UPDATE users SET is_active=? WHERE id=?", (new_state, user_id))
        db.commit()
        flash("User account status updated.", "success")
    return redirect(url_for("admin_users"))


if __name__ == "__main__":
    init_db()
    app.run(debug=True)
