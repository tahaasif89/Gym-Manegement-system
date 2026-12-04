# Public routes: Website (home page) + New Member Registration
import re
from flask import Blueprint, render_template, request, redirect, url_for, session, flash
from werkzeug.security import generate_password_hash

import config
from database import get_db

public_bp = Blueprint("public", __name__)


@public_bp.route("/")
def index():
    """Public website - opens when someone opens the site (e.g. searches 'Hexa Gym')."""
    db = get_db()
    timings = db.execute("SELECT * FROM gym_timings ORDER BY timing_type ASC, open_time ASC").fetchall()
    plans = db.execute("SELECT * FROM membership_plans ORDER BY price ASC").fetchall()
    return render_template("site.html", timings=timings, plans=plans)


@public_bp.route("/register", methods=["GET", "POST"])
def register():
    """New member registration from the website (CNIC, phone, name, address...).

    After successful registration the member is logged in automatically and
    taken to the payment page where they choose Cash or Card/Wallet payment.
    """
    db = get_db()
    plans = db.execute("SELECT * FROM membership_plans ORDER BY price ASC").fetchall()
    timings = db.execute("SELECT * FROM gym_timings ORDER BY timing_type ASC, open_time ASC").fetchall()

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        cnic = request.form.get("cnic", "").strip()
        phone = request.form.get("phone", "").strip()
        email = request.form.get("email", "").strip()
        gender = request.form.get("gender", "Male")
        age = request.form.get("age", type=int)
        address = request.form.get("address", "").strip()
        weight = request.form.get("weight", type=float)
        height = request.form.get("height", type=float)
        plan_id = request.form.get("plan_id", "")
        password = request.form.get("password", "")
        confirm = request.form.get("confirm_password", "")
        cnic_digits = re.sub(r"[^0-9]", "", cnic)

        # --- Validations ---
        if not name or not cnic or not phone or not address or not plan_id or not password:
            flash("Please fill all required fields.", "danger")
        elif len(cnic_digits) != 13:
            flash("Please enter a valid CNIC number (13 digits, e.g. 35201-1234567-1).", "danger")
        elif not re.match(r"^[0-9+\-]{10,15}$", phone):
            flash("Please enter a valid phone number (e.g. 0300-1234567).", "danger")
        elif len(password) < 6:
            flash("Password must be at least 6 characters long.", "danger")
        elif password != confirm:
            flash("Password and Confirm Password do not match.", "danger")
        else:
            # Phone must be unique (it is also the member login ID)
            exists = db.execute("SELECT member_id FROM members WHERE phone = ?", (phone,)).fetchone()
            if exists:
                flash("This phone number is already registered. Please login instead.", "danger")
            else:
                db.execute(
                    "INSERT INTO members (name, age, gender, phone, cnic, email, address, weight, height, "
                    "joining_date, status, registration_type, password_hash) "
                    "VALUES (?,?,?,?,?,?,?,?,?, date('now','localtime'), 'Active', 'Online', ?)",
                    (name, age, gender, phone, cnic, email or None, address, weight, height,
                     generate_password_hash(password, method="pbkdf2:sha256")),
                )
                db.commit()
                member_id = db.execute("SELECT member_id FROM members WHERE phone = ?", (phone,)).fetchone()["member_id"]

                # Auto login -> now the new member chooses the payment method (Cash or Card/Wallet)
                session["member_id"] = member_id
                session["member_name"] = name
                flash(f"Welcome to {config.GYM_NAME}! Your registration is complete. "
                      "Now choose your membership plan and payment method (Cash or Card/Wallet).", "success")
                return redirect(url_for("member.pay"))

    return render_template("register.html", plans=plans, timings=timings)
