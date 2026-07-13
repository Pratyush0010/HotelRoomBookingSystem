# Smart Hotel Room Booking System

A working, self-contained Flask website implementing the Software Requirements
Specification (SRS) from *Lab 01 — Software Design* (Pratyush Poudel, ACE080BCT051).

The system lets tourists search real-time hotel/room availability across Nepal,
book rooms, and pay through a mock eSewa / Khalti / Card gateway. Hotel/system
administrators get a dashboard to manage room status, pricing, reservations,
user accounts, and revenue.

---

## 1. Requirements

- Python 3.9 or newer
- pip

No external database server is needed — the app uses a local SQLite file
(`hotel.db`) that is created and seeded automatically the first time you run it.

---

## 2. Installation & Running

```bash

# 1. Install dependencies
pip install -r requirements.txt

# 2. Run the app
python app.py
```

You should see output similar to:

```
 * Running on http://127.0.0.1:5000
 * Debug mode: on
```

Open **http://127.0.0.1:5000** in your browser.

On first run, `app.py` calls `init_db()`, which:
1. Creates `hotel.db` (SQLite) with all required tables if it doesn't exist.
2. Seeds it with one admin account, 4 hotels, and 9 rooms across Nepal
   (Kathmandu, Pokhara, Namche Bazaar, Chitwan) so the site is demo-ready
   immediately — no manual data entry required.

To reset all data (bookings, users, etc.) back to the seeded demo state,
stop the server and delete `hotel.db`, then run `python app.py` again.

---

## 3. Logging In

### Admin account (pre-seeded)
| Field    | Value              |
|----------|--------------------|
| Email    | `admin@shrbs.com`  |
| Password | `admin123`         |

Logging in with this account redirects you straight to `/admin` (Admin
Dashboard) and swaps the navigation bar to admin-only links (Rooms,
Reservations, Users).

### Tourist accounts
There are no pre-seeded tourist accounts — register your own from the
**Register** page (`/register`). Registration requires a name, email,
password, and a national ID / passport / citizenship number (per SRS
requirement R1).

---

## 4. Project Structure

```
hotel_app/
├── app.py                     # All application logic, routes, and DB schema
├── requirements.txt           # Python dependencies
├── hotel.db                   # SQLite database (created on first run, not shipped)
├── static/                    # (reserved for any custom CSS/JS/images you add)
└── templates/
    ├── base.html               # Shared layout: nav bar, flash messages, CSS
    ├── index.html               # Landing page / featured hotels
    ├── register.html            # R1 — tourist registration
    ├── login.html                # R2 — login
    ├── search.html               # R3 — search & filter rooms
    ├── hotel_detail.html         # Rooms for a single hotel
    ├── book_room.html            # R4 — choose check-in/out dates
    ├── payment.html               # R6 — mock payment gateway
    ├── confirmation.html          # Booking receipt
    ├── my_bookings.html            # Tourist's booking history + cancel
    ├── notifications.html          # R7 — in-app notification feed
    ├── admin_dashboard.html        # R10/R11 — revenue & occupancy stats
    ├── admin_rooms.html             # R8 — manage room status & pricing
    ├── admin_reservations.html      # R9 — confirm/cancel reservations
    └── admin_users.html             # R12 — enable/disable tourist accounts
```

Everything runs from a single Flask app (`app.py`) — there is no separate
frontend build step, no Node.js, and no external API keys required.

---

## 5. Database Schema

All tables live in `hotel.db` (SQLite). Foreign keys cascade on delete.

### `users`
| Column         | Type    | Notes                                      |
|----------------|---------|---------------------------------------------|
| id              | INTEGER | Primary key                                 |
| name            | TEXT    | Full name                                   |
| email           | TEXT    | Unique, used for login                      |
| password_hash   | TEXT    | Hashed via Werkzeug `generate_password_hash`|
| id_document     | TEXT    | Passport / citizenship / national ID number |
| role            | TEXT    | `tourist` or `admin`                        |
| is_active       | INTEGER | 1 = active, 0 = disabled by admin           |
| created_at      | TEXT    | ISO timestamp                               |

### `hotels`
| Column      | Type    | Notes                |
|-------------|---------|-----------------------|
| id           | INTEGER | Primary key           |
| name         | TEXT    | Hotel name             |
| city         | TEXT    | City / region          |
| description  | TEXT    | Short marketing blurb  |
| latitude     | REAL    | For future map/nav use |
| longitude    | REAL    | For future map/nav use |

### `rooms`
| Column           | Type    | Notes                                             |
|-------------------|---------|-----------------------------------------------------|
| id                 | INTEGER | Primary key                                          |
| hotel_id           | INTEGER | FK → hotels.id                                       |
| room_type          | TEXT    | e.g. "Deluxe Double"                                 |
| price_per_night    | REAL    | NPR                                                   |
| amenities          | TEXT    | Free-text list (WiFi, Breakfast, AC, ...)             |
| status             | TEXT    | `available`, `occupied`, or `maintenance`             |
| capacity           | INTEGER | Number of guests the room sleeps                      |

### `reservations`
| Column        | Type    | Notes                                            |
|----------------|---------|-----------------------------------------------------|
| id              | INTEGER | Primary key                                          |
| user_id         | INTEGER | FK → users.id                                        |
| room_id         | INTEGER | FK → rooms.id                                        |
| check_in        | TEXT    | `YYYY-MM-DD`                                          |
| check_out       | TEXT    | `YYYY-MM-DD`                                          |
| status          | TEXT    | `pending`, `confirmed`, or `cancelled`                |
| total_price     | REAL    | nights × price_per_night, computed at booking time    |
| created_at      | TEXT    | ISO timestamp                                          |

### `transactions`
| Column          | Type    | Notes                                    |
|------------------|---------|---------------------------------------------|
| id                | INTEGER | Primary key                                  |
| reservation_id    | INTEGER | FK → reservations.id                         |
| method            | TEXT    | `eSewa`, `Khalti`, or `Card`                 |
| amount            | REAL    | NPR                                            |
| receipt_code      | TEXT    | Generated mock receipt, e.g. `ESEWA-12-...`   |
| created_at        | TEXT    | ISO timestamp                                  |

### `notifications`
| Column      | Type    | Notes                                    |
|--------------|---------|---------------------------------------------|
| id            | INTEGER | Primary key                                  |
| user_id       | INTEGER | FK → users.id                                |
| message       | TEXT    | Notification text                            |
| type          | TEXT    | `info`, `success`, or `warning` (styles UI)  |
| is_read       | INTEGER | 1 = read, 0 = unread                         |
| created_at    | TEXT    | ISO timestamp                                |

---

## 6. Route Map

### Public
| Route              | Method    | Purpose                          |
|---------------------|-----------|-------------------------------------|
| `/`                   | GET       | Landing page, featured hotels        |
| `/register`           | GET/POST  | R1 — create a tourist account         |
| `/login`               | GET/POST  | R2 — authenticate                      |
| `/logout`               | GET       | Clear session                           |
| `/search`                | GET       | R3 — filter rooms by city/price/amenity |
| `/hotel/<hotel_id>`       | GET       | All rooms for one hotel                  |

### Tourist (login required)
| Route                                  | Method    | Purpose                                       |
|------------------------------------------|-----------|----------------------------------------------------|
| `/book/<room_id>`                          | GET/POST  | R4 — pick check-in/out dates, creates a `pending` reservation |
| `/payment/<reservation_id>`                 | GET/POST  | R6 — choose eSewa/Khalti/Card, marks reservation `confirmed`, room `occupied`, fires a notification |
| `/confirmation/<reservation_id>`             | GET       | Booking receipt screen                              |
| `/my-bookings`                                | GET       | List all of the current user's bookings              |
| `/cancel-booking/<reservation_id>`             | POST      | Cancel a booking, frees the room back to `available`  |
| `/notifications`                                | GET       | R7 — view + mark notifications as read                |

### Admin (admin role required)
| Route                                       | Method    | Purpose                                              |
|------------------------------------------------|-----------|-----------------------------------------------------------|
| `/admin`                                          | GET       | R10/R11 — revenue totals, occupancy stats, revenue by hotel |
| `/admin/rooms`                                     | GET       | R8 — list every room across all hotels                        |
| `/admin/rooms/<room_id>/update`                     | POST      | R8 — change a room's status and/or nightly price               |
| `/admin/reservations`                                | GET       | R9 — list every reservation system-wide                          |
| `/admin/reservations/<reservation_id>/<action>`       | POST      | R9 — `action` = `confirm` or `cancel`                              |
| `/admin/users`                                          | GET       | R12 — list all tourist accounts                                    |
| `/admin/users/<user_id>/toggle`                          | POST      | R12 — enable/disable a tourist account                              |

Routes decorated with `@login_required` redirect anonymous visitors to
`/login`. Routes decorated with `@admin_required` redirect non-admins back
to the home page with a flash message.

---

## 7. Feature Walkthrough (mapped to the SRS)

| SRS ID | Requirement                          | Where it lives                                                        |
|--------|----------------------------------------|---------------------------------------------------------------------------|
| R1     | Registration_User                        | `/register` — captures name, email, password, and ID document number       |
| R2     | Login_User                                | `/login` — session-based auth, passwords hashed with Werkzeug              |
| R3     | Search_Hotel_Room                          | `/search` — filter by city, max price, amenity; only shows `available` rooms |
| R4     | Reserve_Room                                | `/book/<room_id>` — validates dates, computes total price, creates `pending` reservation |
| R6     | Processing_Payment                           | `/payment/<reservation_id>` — mock eSewa/Khalti/Card checkout, generates receipt code |
| R7     | Sending_Notifications                         | `/notifications` — in-app feed; a notification fires on booking confirmation, cancellation, and admin actions |
| R8     | Management_Room_Status                         | `/admin/rooms` — admin edits room status (available/occupied/maintenance) and nightly price |
| R9     | Handling_Reservation                            | `/admin/reservations` — admin confirms or cancels any reservation |
| R10    | Tracking_Revenue                                 | `/admin` dashboard — total revenue, confirmed bookings, revenue broken down per hotel |
| R11    | Generating_Reports_and_Analytics                  | Partially covered by the admin dashboard's aggregate stats (occupancy, booking counts) |
| R12    | Management_User_Accounts                           | `/admin/users` — admin can disable/enable tourist accounts |

**Not implemented in this demo** (flagged so you can note them as future work
in your report):
- R5 Providing_Navigation_and_Directions (GPS/map turn-by-turn navigation)
- R13 Configuration_System (global runtime/currency/geofence configuration)
- R14 Controlling_Access_and_Security (fine-grained role-based access control beyond tourist/admin, encryption-at-rest)
- R15 Sharing_Tourism_Data_and_Compliance (anonymized data exports to Nepal Tourism Board)

These were out of scope for a single-file teaching demo but the schema
(e.g. `latitude`/`longitude` on `hotels`) leaves room to extend into them.

---

## 8. How Booking + Payment Works (end-to-end flow)

1. Tourist searches `/search`, filtering by city/price/amenity.
2. Tourist clicks **Book Now** on an `available` room → `/book/<room_id>`.
3. Tourist enters check-in/check-out dates. The server validates:
   - check-out is after check-in
   - check-in is not in the past
   - computes `total_price = nights × price_per_night`
4. A `reservations` row is created with `status='pending'`.
5. Tourist is redirected to `/payment/<reservation_id>` and picks eSewa,
   Khalti, or Card.
6. On submit, the app:
   - inserts a row into `transactions` with a generated receipt code
   - flips the reservation to `status='confirmed'`
   - flips the room to `status='occupied'`
   - creates a `success` notification for the tourist
7. Tourist lands on `/confirmation/<reservation_id>` showing the receipt.
8. The booking now appears under `/my-bookings`, where it can be cancelled
   (this frees the room back to `available`).

> **Note:** The payment step is a *mock* gateway for demonstration purposes.
> No real money moves and no external eSewa/Khalti/card network is called —
> this satisfies the SRS's payment *workflow* (R6) without needing live
> merchant credentials.

---

## 9. Security Notes

- Passwords are never stored in plaintext — `werkzeug.security.generate_password_hash`
  / `check_password_hash` are used throughout.
- Sessions are signed using Flask's `secret_key` (set in `app.py` — change
  this to a random, secret value before any real deployment).
- Disabled (`is_active=0`) accounts are blocked from logging in even with
  correct credentials.
- This is a teaching/demo project: `debug=True` is enabled in `app.run()`.
  **Turn this off** (`debug=False`) before deploying anywhere public, since
  debug mode exposes an interactive Python debugger on errors.

---

## 10. Troubleshooting

| Symptom                                    | Fix                                                                 |
|----------------------------------------------|--------------------------------------------------------------------|
| `ModuleNotFoundError: No module named 'flask'` | Run `pip install -r requirements.txt` inside your active environment |
| Port 5000 already in use                        | Edit the last line of `app.py`: `app.run(debug=True, port=5001)`     |
| Changes to hotels/rooms not showing              | You edited `seed()` after `hotel.db` already existed — delete `hotel.db` and restart to reseed |
| "Admin access required" when visiting `/admin`    | You're logged in as a tourist account, not the admin account — log out and use `admin@shrbs.com` / `admin123` |
| Want to add more hotels/rooms permanently          | Edit the `seed()` function in `app.py`, delete `hotel.db`, and restart — or insert rows directly via `sqlite3 hotel.db` |

---

## 11. Extending the Project

Ideas if you want to build this further for a later lab or your final report:

- **R5 Navigation:** use the existing `latitude`/`longitude` columns on
  `hotels` with a mapping library (e.g. Leaflet.js) to show routes.
- **R11 Analytics:** add a charting library (Chart.js) to the admin
  dashboard to visualize occupancy trends over time.
- **R14 Security:** add rate-limiting on `/login`, CSRF tokens on forms,
  and encrypt `id_document` at rest.
- **R15 Compliance exports:** add an admin route that exports anonymized
  booking counts per city as CSV/JSON for tourism board reporting.
- Swap SQLite for PostgreSQL/MySQL for multi-user production use.

---

*Smart Hotel Room Booking System —  Software Engineering Lab Project
*Pratyush Poudel, ACE080BCT051*
