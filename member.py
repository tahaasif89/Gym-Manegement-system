# Member (User) Panel routes: login, dashboard, membership, pay online, payments, attendance, timings, profile
from datetime import date, timedelta
from flask import Blueprint, render_template, request, redirect, url_for, session, flash
from werkzeug.security import check_password_hash

import config
from database import get_db
from helpers import member_required, make_transaction_id

member_bp = Blueprint("member", __name__)


def _expire_old_subscriptions(db):
    """Mark subscriptions past their end date as Expired."""
    db.execute("UPDATE subscriptions SET status='Expired' WHERE end_date < date('now','localtime') AND status='Active'")


@member_bp.route("/member/login", methods=["GET", "POST"])
def login():
    if session.get("member_id"):
        return redirect(url_for("member.dashboard"))

    if request.method == "POST":
        phone = request.form.get("phone", "").strip()
        password = request.form.get("password", "")

        if not phone or not password:
            flash("Both phone number and password are required.", "danger")
        else:
            db = get_db()
            member = db.execute("SELECT * FROM members WHERE phone = ?", (phone,)).fetchone()
            if not member:
                flash("Phone number not found. Please register first or contact the admin.", "danger")
            elif not member["password_hash"]:
                flash("No password is set for this account. Please contact the gym admin.", "danger")
            elif check_password_hash(member["password_hash"], password):
                session["member_id"] = member["member_id"]
                session["member_name"] = member["name"]
                return redirect(url_for("member.dashboard"))
            else:
                flash("Incorrect password! Please try again.", "danger")

    return render_template("member_login.html")


@member_bp.route("/member/logout")
def logout():
    session.clear()
    return redirect(url_for("member.login"))


@member_bp.route("/member/dashboard")
@member_required
def dashboard():
    db = get_db()
    _expire_old_subscriptions(db)
    db.commit()
    mid = session["member_id"]

    member = db.execute(
        "SELECT m.*, t.name AS trainer_name, t.phone AS trainer_phone, t.specialization "
        "FROM members m LEFT JOIN trainers t ON m.trainer_id = t.trainer_id WHERE m.member_id = ?", (mid,)
    ).fetchone()

    subscription = db.execute(
        "SELECT s.*, p.plan_name, p.price FROM subscriptions s JOIN membership_plans p ON s.plan_id = p.plan_id "
        "WHERE s.member_id = ? AND s.status = 'Active' ORDER BY s.end_date DESC LIMIT 1", (mid,)
    ).fetchone()

    total_paid = db.execute("SELECT COALESCE(SUM(amount),0) AS total FROM payments WHERE member_id = ?", (mid,)).fetchone()["total"]
    month_attendance = db.execute(
        "SELECT COUNT(*) AS total FROM attendance WHERE member_id = ? AND strftime('%Y-%m', date) = strftime('%Y-%m','now','localtime')",
        (mid,),
    ).fetchone()["total"]

    days_left = 0
    if subscription:
        days_left = max(0, (date.fromisoformat(subscription["end_date"]) - date.today()).days)

    timings = db.execute("SELECT * FROM gym_timings ORDER BY timing_type ASC, open_time ASC").fetchall()
    return render_template("member/dashboard.html", member=member, subscription=subscription,
                           total_paid=total_paid, month_attendance=month_attendance,
                           days_left=days_left, timings=timings)


@member_bp.route("/member/membership")
@member_required
def membership():
    db = get_db()
    mid = session["member_id"]
    subs = db.execute(
        "SELECT s.*, p.plan_name, p.price FROM subscriptions s JOIN membership_plans p ON s.plan_id = p.plan_id "
        "WHERE s.member_id = ? ORDER BY s.subscription_id DESC", (mid,)
    ).fetchall()
    return render_template("member/membership.html", subs=subs)


@member_bp.route("/member/pay", methods=["GET", "POST"])
@member_required
def pay():
    db = get_db()
    mid = session["member_id"]
    plans = db.execute("SELECT * FROM membership_plans ORDER BY price ASC").fetchall()
    trainers = db.execute(
        "SELECT * FROM trainers WHERE status = 'Active' ORDER BY trainer_id ASC"
    ).fetchall()

    if request.method == "POST":
        plan_id = request.form.get("plan_id", type=int)
        amount = request.form.get("amount", type=float)
        method = request.form.get("payment_method", "Cash")
        add_trainer_id = request.form.get("add_trainer_id", type=int)  # optional trainer add-on

        plan = plan_id and db.execute("SELECT * FROM membership_plans WHERE plan_id = ?", (plan_id,)).fetchone()
        if not plan:
            flash("Invalid plan selected.", "danger")
        elif not amount or amount <= 0:
            flash("Please enter a valid amount.", "danger")
        elif method not in config.ONLINE_METHODS:
            flash("Invalid payment method selected.", "danger")
        else:
            # Create a new subscription (renewal) and mark the old one as expired
            start = date.today()
            end = start + timedelta(days=plan["duration_days"])
            db.execute(
                "UPDATE subscriptions SET status='Expired' WHERE member_id = ? AND status = 'Active'", (mid,)
            )
            cur = db.execute(
                "INSERT INTO subscriptions (member_id, plan_id, start_date, end_date, status) VALUES (?,?,?,?,'Active')",
                (mid, plan_id, start.isoformat(), end.isoformat()),
            )
            db.execute(
                "INSERT INTO payments (member_id, subscription_id, amount, payment_date, payment_method, transaction_id, status) "
                "VALUES (?,?,?, date('now','localtime'), ?, ?, 'Paid')",
                (mid, cur.lastrowid, amount, method, make_transaction_id(method)),
            )

            # Optional: hire a trainer with the same payment (30-day trainer subscription)
            trainer_msg = ""
            if add_trainer_id:
                trainer = db.execute(
                    "SELECT * FROM trainers WHERE trainer_id = ? AND status = 'Active'", (add_trainer_id,)
                ).fetchone()
                me = db.execute("SELECT gender FROM members WHERE member_id = ?", (mid,)).fetchone()
                if trainer and not (trainer["gender_focus"] == "Female" and me["gender"] != "Female"):
                    db.execute(
                        "UPDATE trainer_subscriptions SET status='Replaced' WHERE member_id = ? AND status = 'Active'",
                        (mid,),
                    )
                    db.execute(
                        "INSERT INTO trainer_subscriptions (member_id, trainer_id, start_date, end_date, monthly_fee, status) "
                        "VALUES (?,?,?,?,?, 'Active')",
                        (mid, add_trainer_id, start.isoformat(),
                         (start + timedelta(days=30)).isoformat(), trainer["monthly_fee"]),
                    )
                    db.execute("UPDATE members SET trainer_id = ? WHERE member_id = ?", (add_trainer_id, mid))
                    trainer_msg = f" Trainer hired: {trainer['name']} ({trainer['category']}) for 30 days."
                elif trainer:
                    flash("This trainer trains female members only.", "danger")
                    return redirect(url_for("member.pay"))

            db.commit()
            flash(f"Payment Successful! Rs. {amount:,.0f} paid via {method}. "
                  f"Your membership is now active and visible in the Admin Panel.{trainer_msg}", "success")
            return redirect(url_for("member.payments"))

    # Current active subscription (shown on the page)
    subscription = db.execute(
        "SELECT s.*, p.plan_name FROM subscriptions s JOIN membership_plans p ON s.plan_id = p.plan_id "
        "WHERE s.member_id = ? AND s.status = 'Active' ORDER BY s.end_date DESC LIMIT 1", (mid,)
    ).fetchone()
    return render_template("member/pay.html", plans=plans, trainers=trainers, subscription=subscription)


@member_bp.route("/member/payments")
@member_required
def payments():
    db = get_db()
    mid = session["member_id"]
    rows = db.execute(
        "SELECT pay.*, p.plan_name FROM payments pay "
        "LEFT JOIN subscriptions s ON pay.subscription_id = s.subscription_id "
        "LEFT JOIN membership_plans p ON s.plan_id = p.plan_id "
        "WHERE pay.member_id = ? ORDER BY pay.payment_id DESC", (mid,)
    ).fetchall()
    total = db.execute("SELECT COALESCE(SUM(amount),0) AS total FROM payments WHERE member_id = ?", (mid,)).fetchone()["total"]
    return render_template("member/payments.html", rows=rows, total=total)


@member_bp.route("/member/attendance")
@member_required
def attendance():
    db = get_db()
    mid = session["member_id"]
    rows = db.execute(
        "SELECT * FROM attendance WHERE member_id = ? AND date >= date('now','localtime','-30 day') "
        "ORDER BY date DESC", (mid,)
    ).fetchall()
    return render_template("member/attendance.html", rows=rows)


def _expire_old_trainer_subs(db):
    """Mark trainer subscriptions past their end date as Expired."""
    db.execute("UPDATE trainer_subscriptions SET status='Expired' WHERE end_date < date('now','localtime') AND status='Active'")


@member_bp.route("/member/trainers", methods=["GET", "POST"])
@member_required
def trainers():
    """Hire a trainer - every trainer's photo, full description, experience, shift and monthly fee is shown.
    Subscribe creates a 30-day trainer subscription package."""
    db = get_db()
    mid = session["member_id"]
    _expire_old_trainer_subs(db)
    db.commit()
    me = db.execute("SELECT gender, trainer_id FROM members WHERE member_id = ?", (mid,)).fetchone()

    if request.method == "POST":
        action = request.form.get("action", "subscribe")
        trainer_id = request.form.get("trainer_id", type=int)
        trainer = trainer_id and db.execute(
            "SELECT * FROM trainers WHERE trainer_id = ? AND status = 'Active'", (trainer_id,)
        ).fetchone()

        if action == "cancel":
            db.execute(
                "UPDATE trainer_subscriptions SET status='Cancelled' WHERE member_id = ? AND status = 'Active'",
                (mid,),
            )
            db.commit()
            flash("Trainer subscription cancelled.", "info")
            return redirect(url_for("member.trainers"))

        if not trainer:
            flash("Trainer not found.", "danger")
        elif trainer["gender_focus"] == "Female" and me["gender"] != "Female":
            flash("This trainer trains female members only.", "danger")
        else:
            # 30-day trainer subscription package
            start = date.today()
            end = start + timedelta(days=30)
            db.execute(
                "UPDATE trainer_subscriptions SET status='Replaced' WHERE member_id = ? AND status = 'Active'",
                (mid,),
            )
            db.execute(
                "INSERT INTO trainer_subscriptions (member_id, trainer_id, start_date, end_date, monthly_fee, status) "
                "VALUES (?,?,?,?,?, 'Active')",
                (mid, trainer_id, start.isoformat(), end.isoformat(), trainer["monthly_fee"]),
            )
            db.execute("UPDATE members SET trainer_id = ? WHERE member_id = ?", (trainer_id, mid))
            db.commit()
            flash(f"Trainer subscription activated! {trainer['name']} ({trainer['category']}) is your trainer for 30 days "
                  f"— package Rs. {trainer['monthly_fee']:,.0f}. Pay the fee at the reception. "
                  "The Admin Panel can see your subscription.", "success")
            return redirect(url_for("member.trainers"))

    rows = db.execute(
        "SELECT t.*, (SELECT COUNT(*) FROM trainer_subscriptions ts WHERE ts.trainer_id = t.trainer_id AND ts.status='Active') AS client_count "
        "FROM trainers t WHERE t.status = 'Active' ORDER BY t.trainer_id ASC"
    ).fetchall()

    # Member's current trainer subscription (if any)
    my_sub = db.execute(
        "SELECT ts.*, t.name AS trainer_name, t.category AS trainer_category, t.photo AS trainer_photo "
        "FROM trainer_subscriptions ts JOIN trainers t ON ts.trainer_id = t.trainer_id "
        "WHERE ts.member_id = ? AND ts.status = 'Active' ORDER BY ts.subscription_id DESC LIMIT 1",
        (mid,),
    ).fetchone()

    days_left = 0
    if my_sub:
        days_left = max(0, (date.fromisoformat(my_sub["end_date"]) - date.today()).days)

    return render_template("member/trainers.html", rows=rows, my_sub=my_sub, days_left=days_left,
                           my_gender=me["gender"] if me else "Male")


@member_bp.route("/member/timings")
@member_required
def timings():
    db = get_db()
    mid = session["member_id"]
    member = db.execute("SELECT gender FROM members WHERE member_id = ?", (mid,)).fetchone()
    rows = db.execute("SELECT * FROM gym_timings ORDER BY timing_type ASC, open_time ASC").fetchall()
    return render_template("member/timings.html", rows=rows, my_gender=member["gender"] if member else "Male")


@member_bp.route("/member/profile")
@member_required
def profile():
    db = get_db()
    mid = session["member_id"]
    member = db.execute(
        "SELECT m.*, t.name AS trainer_name, t.phone AS trainer_phone, t.specialization, t.photo AS trainer_photo, t.monthly_fee AS trainer_fee "
        "FROM members m LEFT JOIN trainers t ON m.trainer_id = t.trainer_id WHERE m.member_id = ?", (mid,)
    ).fetchone()
    return render_template("member/profile.html", member=member)
