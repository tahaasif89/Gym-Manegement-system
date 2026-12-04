# Admin Panel routes: login, dashboard, members, trainers, plans, payments, attendance, reports
import sqlite3
from datetime import date, timedelta
from flask import Blueprint, render_template, request, redirect, url_for, session, flash
from werkzeug.security import check_password_hash, generate_password_hash

import config
from database import get_db
from helpers import admin_required, make_transaction_id

admin_bp = Blueprint("admin", __name__)


def _expire_old_subscriptions(db):
    db.execute("UPDATE subscriptions SET status='Expired' WHERE end_date < date('now','localtime') AND status='Active'")


# ==================== LOGIN / LOGOUT ====================

@admin_bp.route("/admin/login", methods=["GET", "POST"])
def login():
    if session.get("admin_id"):
        return redirect(url_for("admin.dashboard"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        if not username or not password:
            flash("Both username and password are required.", "danger")
        else:
            admin = get_db().execute("SELECT * FROM admin WHERE username = ?", (username,)).fetchone()
            if admin and check_password_hash(admin["password_hash"], password):
                session["admin_id"] = admin["admin_id"]
                session["admin_name"] = admin["username"]
                return redirect(url_for("admin.dashboard"))
            flash("Incorrect username or password! Please try again.", "danger")

    return render_template("admin_login.html")


@admin_bp.route("/admin/logout")
def logout():
    session.clear()
    return redirect(url_for("admin.login"))


# ==================== DASHBOARD ====================

@admin_bp.route("/admin/dashboard")
@admin_required
def dashboard():
    db = get_db()
    _expire_old_subscriptions(db)
    db.commit()

    stats = {
        "total_members": db.execute("SELECT COUNT(*) c FROM members WHERE status='Active'").fetchone()["c"],
        "total_trainers": db.execute("SELECT COUNT(*) c FROM trainers WHERE status='Active'").fetchone()["c"],
        "monthly_income": db.execute(
            "SELECT COALESCE(SUM(amount),0) t FROM payments WHERE strftime('%Y-%m', payment_date) = strftime('%Y-%m','now','localtime')"
        ).fetchone()["t"],
        "today_attendance": db.execute(
            "SELECT COUNT(*) c FROM attendance WHERE date = date('now','localtime')"
        ).fetchone()["c"],
        "expiring_count": db.execute(
            "SELECT COUNT(*) c FROM subscriptions WHERE status='Active' AND end_date BETWEEN date('now','localtime') AND date('now','localtime','+7 day')"
        ).fetchone()["c"],
        "online_count": db.execute("SELECT COUNT(*) c FROM members WHERE registration_type='Online'").fetchone()["c"],
    }

    expiring = db.execute(
        "SELECT m.name, m.phone, p.plan_name, s.end_date FROM subscriptions s "
        "JOIN members m ON s.member_id = m.member_id JOIN membership_plans p ON s.plan_id = p.plan_id "
        "WHERE s.status='Active' AND s.end_date BETWEEN date('now','localtime') AND date('now','localtime','+7 day') "
        "ORDER BY s.end_date ASC"
    ).fetchall()

    recent_payments = db.execute(
        "SELECT pay.amount, pay.payment_date, pay.payment_method, m.name FROM payments pay "
        "JOIN members m ON pay.member_id = m.member_id ORDER BY pay.payment_id DESC LIMIT 5"
    ).fetchall()

    new_regs = db.execute(
        "SELECT member_id, name, phone, cnic, gender, joining_date FROM members "
        "WHERE registration_type='Online' ORDER BY member_id DESC LIMIT 5"
    ).fetchall()

    # Trainer earnings: gym keeps 20% of what trainers earn from members
    trainer_earnings, trainer_totals = _trainer_earnings(db)

    return render_template("admin/dashboard.html", stats=stats, expiring=expiring,
                           recent_payments=recent_payments, new_regs=new_regs,
                           trainer_earnings=trainer_earnings, trainer_totals=trainer_totals,
                           commission_percent=TRAINER_COMMISSION_PERCENT)


# ==================== MEMBERS ====================

@admin_bp.route("/admin/members")
@admin_required
def members():
    db = get_db()
    search = request.args.get("search", "").strip()
    status = request.args.get("status", "")

    sql = "SELECT m.*, t.name AS trainer_name FROM members m LEFT JOIN trainers t ON m.trainer_id = t.trainer_id WHERE 1=1"
    params = []
    if search:
        sql += " AND (m.name LIKE ? OR m.phone LIKE ?)"
        params += [f"%{search}%", f"%{search}%"]
    if status:
        sql += " AND m.status = ?"
        params.append(status)
    sql += " ORDER BY m.member_id DESC"

    rows = db.execute(sql, params).fetchall()
    return render_template("admin/members.html", rows=rows, search=search, status=status)


@admin_bp.route("/admin/members/add", methods=["GET", "POST"])
@admin_required
def add_member():
    db = get_db()
    trainers = db.execute("SELECT * FROM trainers WHERE status='Active' ORDER BY name").fetchall()
    plans = db.execute("SELECT * FROM membership_plans ORDER BY price ASC").fetchall()

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        phone = request.form.get("phone", "").strip()
        cnic = request.form.get("cnic", "").strip()
        plan_id = request.form.get("plan_id", type=int)
        start_date = request.form.get("start_date") or date.today().isoformat()

        if not name or not phone or not plan_id:
            flash("Name, phone and plan are required.", "danger")
        else:
            plan = db.execute("SELECT * FROM membership_plans WHERE plan_id = ?", (plan_id,)).fetchone()
            if not plan:
                flash("Invalid plan selected.", "danger")
            else:
                try:
                    cur = db.execute(
                        "INSERT INTO members (name, age, gender, phone, cnic, email, address, weight, height, trainer_id, joining_date, status, registration_type) "
                        "VALUES (?,?,?,?,?,?,?,?,?,?,?, 'Active', 'Admin')",
                        (name,
                         request.form.get("age", type=int),
                         request.form.get("gender", "Male"),
                         phone, cnic or None,
                         request.form.get("email", "").strip() or None,
                         request.form.get("address", "").strip() or None,
                         request.form.get("weight", type=float),
                         request.form.get("height", type=float),
                         request.form.get("trainer_id", type=int) or None,
                         request.form.get("joining_date") or date.today().isoformat()),
                    )
                    member_id = cur.lastrowid
                    end_date = date.fromisoformat(start_date) + timedelta(days=plan["duration_days"])
                    db.execute(
                        "INSERT INTO subscriptions (member_id, plan_id, start_date, end_date, status) VALUES (?,?,?,?,'Active')",
                        (member_id, plan_id, start_date, end_date.isoformat()),
                    )
                    db.commit()
                    flash(f"Member added successfully! Membership expiry: {end_date.strftime('%d %b %Y')}", "success")
                    return redirect(url_for("admin.members"))
                except sqlite3.IntegrityError:
                    flash("This phone number is already registered.", "danger")

    return render_template("admin/member_form.html", mode="add", trainers=trainers, plans=plans, member=None)


@admin_bp.route("/admin/members/<int:member_id>/edit", methods=["GET", "POST"])
@admin_required
def edit_member(member_id):
    db = get_db()
    member = db.execute("SELECT * FROM members WHERE member_id = ?", (member_id,)).fetchone()
    if not member:
        flash("Member not found.", "danger")
        return redirect(url_for("admin.members"))

    trainers = db.execute("SELECT * FROM trainers WHERE status='Active' ORDER BY name").fetchall()

    if request.method == "POST":
        db.execute(
            "UPDATE members SET name=?, age=?, gender=?, phone=?, cnic=?, email=?, address=?, weight=?, height=?, "
            "trainer_id=?, joining_date=?, status=? WHERE member_id=?",
            (request.form.get("name", "").strip(),
             request.form.get("age", type=int),
             request.form.get("gender", "Male"),
             request.form.get("phone", "").strip(),
             request.form.get("cnic", "").strip() or None,
             request.form.get("email", "").strip() or None,
             request.form.get("address", "").strip() or None,
             request.form.get("weight", type=float),
             request.form.get("height", type=float),
             request.form.get("trainer_id", type=int) or None,
             request.form.get("joining_date") or member["joining_date"],
             request.form.get("status", "Active"),
             member_id),
        )
        db.commit()
        flash("Member updated successfully!", "success")
        return redirect(url_for("admin.members"))

    return render_template("admin/member_form.html", mode="edit", trainers=trainers, plans=None, member=member)


@admin_bp.route("/admin/members/<int:member_id>/delete")
@admin_required
def delete_member(member_id):
    db = get_db()
    # Delete related records first (safe even without cascading)
    db.execute("DELETE FROM subscriptions WHERE member_id = ?", (member_id,))
    db.execute("DELETE FROM payments WHERE member_id = ?", (member_id,))
    db.execute("DELETE FROM attendance WHERE member_id = ?", (member_id,))
    db.execute("DELETE FROM members WHERE member_id = ?", (member_id,))
    db.commit()
    flash("Member deleted successfully!", "success")
    return redirect(url_for("admin.members"))


@admin_bp.route("/admin/members/<int:member_id>")
@admin_required
def member_view(member_id):
    db = get_db()
    member = db.execute(
        "SELECT m.*, t.name AS trainer_name, t.specialization FROM members m "
        "LEFT JOIN trainers t ON m.trainer_id = t.trainer_id WHERE m.member_id = ?", (member_id,)
    ).fetchone()
    if not member:
        flash("Member not found.", "danger")
        return redirect(url_for("admin.members"))

    subs = db.execute(
        "SELECT s.*, p.plan_name, p.price FROM subscriptions s JOIN membership_plans p ON s.plan_id = p.plan_id "
        "WHERE s.member_id = ? ORDER BY s.subscription_id DESC", (member_id,)
    ).fetchall()
    payments = db.execute(
        "SELECT * FROM payments WHERE member_id = ? ORDER BY payment_id DESC", (member_id,)
    ).fetchall()
    attendance = db.execute(
        "SELECT * FROM attendance WHERE member_id = ? ORDER BY date DESC LIMIT 20", (member_id,)
    ).fetchall()
    total_paid = db.execute("SELECT COALESCE(SUM(amount),0) t FROM payments WHERE member_id = ?", (member_id,)).fetchone()["t"]

    return render_template("admin/member_view.html", member=member, subs=subs, payments=payments,
                           attendance=attendance, total_paid=total_paid)


@admin_bp.route("/admin/members/<int:member_id>/renew", methods=["GET", "POST"])
@admin_required
def renew_member(member_id):
    db = get_db()
    member = db.execute("SELECT * FROM members WHERE member_id = ?", (member_id,)).fetchone()
    if not member:
        flash("Member not found.", "danger")
        return redirect(url_for("admin.members"))

    plans = db.execute("SELECT * FROM membership_plans ORDER BY price ASC").fetchall()

    if request.method == "POST":
        plan_id = request.form.get("plan_id", type=int)
        start_date = request.form.get("start_date") or date.today().isoformat()
        plan = plan_id and db.execute("SELECT * FROM membership_plans WHERE plan_id = ?", (plan_id,)).fetchone()
        if not plan:
            flash("Invalid plan selected.", "danger")
        else:
            end_date = date.fromisoformat(start_date) + timedelta(days=plan["duration_days"])
            db.execute("UPDATE subscriptions SET status='Expired' WHERE member_id = ? AND status='Active'", (member_id,))
            db.execute(
                "INSERT INTO subscriptions (member_id, plan_id, start_date, end_date, status) VALUES (?,?,?,?,'Active')",
                (member_id, plan_id, start_date, end_date.isoformat()),
            )
            db.commit()
            flash(f"New membership added successfully! Expiry: {end_date.strftime('%d %b %Y')}", "success")
            return redirect(url_for("admin.member_view", member_id=member_id))

    return render_template("admin/member_renew.html", member=member, plans=plans)


# ==================== TRAINERS ====================

# Gym keeps 20% of every trainer's earnings from members
TRAINER_COMMISSION_PERCENT = 20


def _trainer_earnings(db):
    """For each trainer: active clients x monthly fee = income; gym keeps 20%."""
    rows = db.execute(
        "SELECT t.*, (SELECT COUNT(*) FROM members m WHERE m.trainer_id = t.trainer_id AND m.status='Active') AS client_count "
        "FROM trainers t WHERE t.status = 'Active' ORDER BY t.trainer_id ASC"
    ).fetchall()
    result = []
    totals = {"income": 0, "commission": 0, "payout": 0, "clients": 0}
    for t in rows:
        income = (t["monthly_fee"] or 0) * (t["client_count"] or 0)
        commission = income * TRAINER_COMMISSION_PERCENT / 100
        payout = income - commission
        totals["income"] += income
        totals["commission"] += commission
        totals["payout"] += payout
        totals["clients"] += t["client_count"]
        result.append({"t": t, "income": income, "commission": commission, "payout": payout})
    return result, totals


@admin_bp.route("/admin/trainers")
@admin_required
def trainers():
    db = get_db()
    search = request.args.get("search", "").strip()
    sql = ("SELECT t.*, (SELECT COUNT(*) FROM members m WHERE m.trainer_id = t.trainer_id) AS member_count "
           "FROM trainers t WHERE 1=1")
    params = []
    if search:
        sql += " AND (t.name LIKE ? OR t.specialization LIKE ? OR t.category LIKE ?)"
        params += [f"%{search}%", f"%{search}%", f"%{search}%"]
    sql += " ORDER BY t.trainer_id ASC"
    rows = db.execute(sql, params).fetchall()
    earnings, totals = _trainer_earnings(db)
    return render_template("admin/trainers.html", rows=rows, search=search, earnings=earnings,
                           totals=totals, commission_percent=TRAINER_COMMISSION_PERCENT)


@admin_bp.route("/admin/trainer-attendance", methods=["GET", "POST"])
@admin_required
def trainer_attendance():
    """Trainers have their own attendance (separate from member attendance)."""
    db = get_db()
    trainers_list = db.execute("SELECT * FROM trainers WHERE status='Active' ORDER BY name").fetchall()

    if request.method == "POST":
        trainer_id = request.form.get("trainer_id", type=int)
        att_date = request.form.get("date") or date.today().isoformat()
        check_in = request.form.get("check_in_time") or None
        check_out = request.form.get("check_out_time") or None
        status = request.form.get("status", "Present")

        if not trainer_id:
            flash("Please select a trainer.", "danger")
        else:
            try:
                db.execute(
                    "INSERT INTO trainer_attendance (trainer_id, date, check_in_time, check_out_time, status) VALUES (?,?,?,?,?)",
                    (trainer_id, att_date, check_in, check_out, status),
                )
                db.commit()
                flash("Trainer attendance marked successfully!", "success")
            except sqlite3.IntegrityError:
                flash("Attendance for this trainer on this date already exists.", "warning")

    att_date = request.args.get("date", "")
    sql = ("SELECT a.*, t.name AS trainer_name, t.photo AS trainer_photo, t.category AS trainer_category "
           "FROM trainer_attendance a JOIN trainers t ON a.trainer_id = t.trainer_id WHERE 1=1")
    params = []
    if att_date:
        sql += " AND a.date = ?"
        params.append(att_date)
    sql += " ORDER BY a.attendance_id DESC"
    rows = db.execute(sql, params).fetchall()
    today = date.today().isoformat()
    return render_template("admin/trainer_attendance.html", rows=rows, trainers_list=trainers_list,
                           att_date=att_date, today=today)


@admin_bp.route("/admin/trainer-attendance/<int:attendance_id>/delete")
@admin_required
def delete_trainer_attendance(attendance_id):
    get_db().execute("DELETE FROM trainer_attendance WHERE attendance_id = ?", (attendance_id,))
    get_db().commit()
    flash("Trainer attendance deleted successfully!", "success")
    return redirect(url_for("admin.trainer_attendance"))


@admin_bp.route("/admin/trainer-subscriptions")
@admin_required
def trainer_subscriptions():
    """Who hired which trainer + subscription package status (Active / Expired)."""
    db = get_db()
    db.execute("UPDATE trainer_subscriptions SET status='Expired' WHERE end_date < date('now','localtime') AND status='Active'")
    db.commit()

    rows = db.execute(
        "SELECT ts.*, m.name AS member_name, m.phone AS member_phone, "
        "t.name AS trainer_name, t.category AS trainer_category, t.photo AS trainer_photo "
        "FROM trainer_subscriptions ts "
        "JOIN members m ON ts.member_id = m.member_id "
        "JOIN trainers t ON ts.trainer_id = t.trainer_id "
        "ORDER BY ts.subscription_id DESC"
    ).fetchall()

    active_count = sum(1 for r in rows if r["status"] == "Active")
    return render_template("admin/trainer_subscriptions.html", rows=rows, active_count=active_count)


@admin_bp.route("/admin/trainers/add", methods=["GET", "POST"])
@admin_required
def add_trainer():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        if not name:
            flash("Trainer name is required.", "danger")
        else:
            get_db().execute(
                "INSERT INTO trainers (name, phone, email, specialization, salary, joining_date, status, category, "
                "experience_years, shift_time, shift_start, shift_end, monthly_fee, gender_focus, photo) "
                "VALUES (?,?,?,?,?,?, 'Active',?,?,?,?,?,?,?,?)",
                (name,
                 request.form.get("phone", "").strip(),
                 request.form.get("email", "").strip() or None,
                 request.form.get("specialization", "").strip() or None,
                 request.form.get("salary", type=float),
                 request.form.get("joining_date") or date.today().isoformat(),
                 request.form.get("category", "General"),
                 request.form.get("experience_years", type=int) or 1,
                 request.form.get("shift_time", "").strip() or None,
                 request.form.get("shift_start") or None,
                 request.form.get("shift_end") or None,
                 request.form.get("monthly_fee", type=float) or 0,
                 request.form.get("gender_focus", "Male"),
                 request.form.get("photo", "trainer_aesthetic.jpg")),
            )
            get_db().commit()
            flash("Trainer added successfully!", "success")
            return redirect(url_for("admin.trainers"))
    photos = ["trainer_aesthetic.jpg", "trainer_bulk.jpg", "trainer_girls.jpg"]
    return render_template("admin/trainer_form.html", mode="add", trainer=None, photos=photos)


@admin_bp.route("/admin/trainers/<int:trainer_id>/edit", methods=["GET", "POST"])
@admin_required
def edit_trainer(trainer_id):
    db = get_db()
    trainer = db.execute("SELECT * FROM trainers WHERE trainer_id = ?", (trainer_id,)).fetchone()
    if not trainer:
        flash("Trainer not found.", "danger")
        return redirect(url_for("admin.trainers"))

    if request.method == "POST":
        db.execute(
            "UPDATE trainers SET name=?, phone=?, email=?, specialization=?, salary=?, joining_date=?, status=?, "
            "category=?, experience_years=?, shift_time=?, shift_start=?, shift_end=?, monthly_fee=?, gender_focus=?, photo=? "
            "WHERE trainer_id=?",
            (request.form.get("name", "").strip(),
             request.form.get("phone", "").strip(),
             request.form.get("email", "").strip() or None,
             request.form.get("specialization", "").strip() or None,
             request.form.get("salary", type=float),
             request.form.get("joining_date") or trainer["joining_date"],
             request.form.get("status", "Active"),
             request.form.get("category", "General"),
             request.form.get("experience_years", type=int) or 1,
             request.form.get("shift_time", "").strip() or None,
             request.form.get("shift_start") or None,
             request.form.get("shift_end") or None,
             request.form.get("monthly_fee", type=float) or 0,
             request.form.get("gender_focus", "Male"),
             request.form.get("photo", trainer["photo"] or "trainer_aesthetic.jpg"),
             trainer_id),
        )
        db.commit()
        flash("Trainer updated successfully!", "success")
        return redirect(url_for("admin.trainers"))

    photos = ["trainer_aesthetic.jpg", "trainer_bulk.jpg", "trainer_girls.jpg"]
    return render_template("admin/trainer_form.html", mode="edit", trainer=trainer, photos=photos)


@admin_bp.route("/admin/trainers/<int:trainer_id>/delete")
@admin_required
def delete_trainer(trainer_id):
    db = get_db()
    db.execute("UPDATE members SET trainer_id = NULL WHERE trainer_id = ?", (trainer_id,))
    db.execute("DELETE FROM trainers WHERE trainer_id = ?", (trainer_id,))
    db.commit()
    flash("Trainer deleted successfully!", "success")
    return redirect(url_for("admin.trainers"))


# ==================== PLANS ====================

@admin_bp.route("/admin/plans")
@admin_required
def plans():
    db = get_db()
    rows = db.execute(
        "SELECT p.*, (SELECT COUNT(*) FROM subscriptions s WHERE s.plan_id = p.plan_id) AS sub_count "
        "FROM membership_plans p ORDER BY p.price ASC"
    ).fetchall()
    return render_template("admin/plans.html", rows=rows)


@admin_bp.route("/admin/plans/add", methods=["GET", "POST"])
@admin_required
def add_plan():
    if request.method == "POST":
        name = request.form.get("plan_name", "").strip()
        duration = request.form.get("duration_days", type=int)
        price = request.form.get("price", type=float)
        if not name or not duration or not price:
            flash("Plan name, duration and price are required.", "danger")
        else:
            get_db().execute(
                "INSERT INTO membership_plans (plan_name, duration_days, price, description) VALUES (?,?,?,?)",
                (name, duration, price, request.form.get("description", "").strip() or None),
            )
            get_db().commit()
            flash("Plan added successfully!", "success")
            return redirect(url_for("admin.plans"))
    return render_template("admin/plan_form.html", mode="add", plan=None)


@admin_bp.route("/admin/plans/<int:plan_id>/edit", methods=["GET", "POST"])
@admin_required
def edit_plan(plan_id):
    db = get_db()
    plan = db.execute("SELECT * FROM membership_plans WHERE plan_id = ?", (plan_id,)).fetchone()
    if not plan:
        flash("Plan not found.", "danger")
        return redirect(url_for("admin.plans"))

    if request.method == "POST":
        db.execute(
            "UPDATE membership_plans SET plan_name=?, duration_days=?, price=?, description=? WHERE plan_id=?",
            (request.form.get("plan_name", "").strip(), request.form.get("duration_days", type=int),
             request.form.get("price", type=float), request.form.get("description", "").strip() or None, plan_id),
        )
        db.commit()
        flash("Plan updated successfully!", "success")
        return redirect(url_for("admin.plans"))

    return render_template("admin/plan_form.html", mode="edit", plan=plan)


@admin_bp.route("/admin/plans/<int:plan_id>/delete")
@admin_required
def delete_plan(plan_id):
    db = get_db()
    in_use = db.execute("SELECT COUNT(*) c FROM subscriptions WHERE plan_id = ?", (plan_id,)).fetchone()["c"]
    if in_use > 0:
        flash("This plan cannot be deleted because members have subscribed to it.", "danger")
    else:
        db.execute("DELETE FROM membership_plans WHERE plan_id = ?", (plan_id,))
        db.commit()
        flash("Plan deleted successfully!", "success")
    return redirect(url_for("admin.plans"))


# ==================== PAYMENTS ====================

@admin_bp.route("/admin/payments")
@admin_required
def payments():
    db = get_db()
    search = request.args.get("search", "").strip()
    month = request.args.get("month", "")
    method = request.args.get("method", "")

    sql = "SELECT pay.*, m.name AS member_name FROM payments pay JOIN members m ON pay.member_id = m.member_id WHERE 1=1"
    params = []
    if search:
        sql += " AND m.name LIKE ?"
        params.append(f"%{search}%")
    if month:
        sql += " AND strftime('%Y-%m', pay.payment_date) = ?"
        params.append(month)
    if method:
        sql += " AND pay.payment_method = ?"
        params.append(method)
    sql += " ORDER BY pay.payment_id DESC"
    rows = db.execute(sql, params).fetchall()

    total = db.execute("SELECT COALESCE(SUM(amount),0) t FROM payments").fetchone()["t"]
    online_count = db.execute("SELECT COUNT(*) c FROM payments WHERE payment_method != 'Cash'").fetchone()["c"]
    by_method = db.execute(
        "SELECT payment_method, COUNT(*) cnt, COALESCE(SUM(amount),0) total FROM payments "
        "GROUP BY payment_method ORDER BY total DESC"
    ).fetchall()

    return render_template("admin/payments.html", rows=rows, total=total, online_count=online_count,
                           by_method=by_method, search=search, month=month, method=method)


@admin_bp.route("/admin/payments/add", methods=["GET", "POST"])
@admin_required
def add_payment():
    db = get_db()
    # Active subscriptions shown with price (selecting one auto-fills member + amount)
    subs = db.execute(
        "SELECT s.subscription_id, s.price, s.member_id, s.member_name, s.plan_name, s.end_date FROM ("
        " SELECT s.subscription_id, p.price, s.member_id, m.name AS member_name, p.plan_name, s.end_date"
        " FROM subscriptions s JOIN membership_plans p ON s.plan_id = p.plan_id JOIN members m ON s.member_id = m.member_id"
        " WHERE s.status='Active' ORDER BY s.end_date DESC) s ORDER BY s.member_name"
    ).fetchall()
    members_list = db.execute("SELECT member_id, name FROM members WHERE status='Active' ORDER BY name").fetchall()

    if request.method == "POST":
        member_id = request.form.get("member_id", type=int)
        amount = request.form.get("amount", type=float)
        payment_date = request.form.get("payment_date") or date.today().isoformat()
        method = request.form.get("payment_method", "Cash")
        status = request.form.get("status", "Paid")

        if not member_id or not amount or amount <= 0:
            flash("Please select a member and enter a valid amount.", "danger")
        elif method not in config.ADMIN_METHODS:
            flash("Invalid method. Card/Wallet payments are made by members online from the User Panel.", "danger")
        else:
            active_sub = db.execute(
                "SELECT subscription_id FROM subscriptions WHERE member_id = ? AND status='Active' ORDER BY end_date DESC LIMIT 1",
                (member_id,),
            ).fetchone()
            db.execute(
                "INSERT INTO payments (member_id, subscription_id, amount, payment_date, payment_method, transaction_id, status) "
                "VALUES (?,?,?,?,?,?,?)",
                (member_id, active_sub["subscription_id"] if active_sub else None,
                 amount, payment_date, method, make_transaction_id(method), status),
            )
            db.commit()
            flash(f"Payment recorded successfully! Rs. {amount:,.0f} ({method}).", "success")
            return redirect(url_for("admin.payments"))

    selected_member = request.args.get("member_id", type=int)
    return render_template("admin/payment_form.html", subs=subs, members_list=members_list,
                           selected_member=selected_member, admin_methods=config.ADMIN_METHODS)


@admin_bp.route("/admin/payments/<int:payment_id>/delete")
@admin_required
def delete_payment(payment_id):
    get_db().execute("DELETE FROM payments WHERE payment_id = ?", (payment_id,))
    get_db().commit()
    flash("Payment deleted successfully!", "success")
    return redirect(url_for("admin.payments"))


# ==================== ATTENDANCE ====================

@admin_bp.route("/admin/attendance", methods=["GET", "POST"])
@admin_required
def attendance():
    db = get_db()
    if request.method == "POST":
        member_id = request.form.get("member_id", type=int)
        att_date = request.form.get("date") or date.today().isoformat()
        check_in = request.form.get("check_in_time") or None
        check_out = request.form.get("check_out_time") or None

        if not member_id:
            flash("Please select a member.", "danger")
        else:
            try:
                db.execute(
                    "INSERT INTO attendance (member_id, date, check_in_time, check_out_time) VALUES (?,?,?,?)",
                    (member_id, att_date, check_in, check_out),
                )
                db.commit()
                flash("Attendance marked successfully!", "success")
            except sqlite3.IntegrityError:
                flash("Attendance for this member on this date already exists.", "warning")

    att_date = request.args.get("date", "")
    sql = ("SELECT a.*, m.name AS member_name FROM attendance a JOIN members m ON a.member_id = m.member_id WHERE 1=1")
    params = []
    if att_date:
        sql += " AND a.date = ?"
        params.append(att_date)
    sql += " ORDER BY a.attendance_id DESC"
    rows = db.execute(sql, params).fetchall()
    members_list = db.execute("SELECT member_id, name FROM members WHERE status='Active' ORDER BY name").fetchall()

    return render_template("admin/attendance.html", rows=rows, members_list=members_list,
                           att_date=att_date, today=date.today().isoformat())


@admin_bp.route("/admin/attendance/<int:attendance_id>/delete")
@admin_required
def delete_attendance(attendance_id):
    get_db().execute("DELETE FROM attendance WHERE attendance_id = ?", (attendance_id,))
    get_db().commit()
    flash("Attendance deleted successfully!", "success")
    return redirect(url_for("admin.attendance"))


# ==================== REPORTS ====================

@admin_bp.route("/admin/reports")
@admin_required
def reports():
    db = get_db()
    _expire_old_subscriptions(db)
    db.commit()

    month = request.args.get("month") or date.today().strftime("%Y-%m")

    month_payments = db.execute(
        "SELECT pay.*, m.name AS member_name FROM payments pay JOIN members m ON pay.member_id = m.member_id "
        "WHERE strftime('%Y-%m', pay.payment_date) = ? ORDER BY pay.payment_date DESC", (month,)
    ).fetchall()
    month_income = sum(p["amount"] for p in month_payments)
    by_method = db.execute(
        "SELECT payment_method, COUNT(*) cnt, COALESCE(SUM(amount),0) total FROM payments "
        "WHERE strftime('%Y-%m', payment_date) = ? GROUP BY payment_method ORDER BY total DESC", (month,)
    ).fetchall()

    expiring = db.execute(
        "SELECT m.name, m.phone, p.plan_name, s.end_date FROM subscriptions s "
        "JOIN members m ON s.member_id = m.member_id JOIN membership_plans p ON s.plan_id = p.plan_id "
        "WHERE s.status='Active' AND s.end_date BETWEEN date('now','localtime') AND date('now','localtime','+7 day') "
        "ORDER BY s.end_date ASC"
    ).fetchall()

    expired = db.execute(
        "SELECT m.name, m.phone, p.plan_name, s.end_date FROM subscriptions s "
        "JOIN members m ON s.member_id = m.member_id JOIN membership_plans p ON s.plan_id = p.plan_id "
        "WHERE s.status='Expired' ORDER BY s.end_date DESC LIMIT 50"
    ).fetchall()

    return render_template("admin/reports.html", month=month, month_payments=month_payments,
                           month_income=month_income, by_method=by_method,
                           expiring=expiring, expired=expired)
