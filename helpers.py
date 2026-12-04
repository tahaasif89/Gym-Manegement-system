# Shared helpers: login protection decorators + payment method badges + date/time filters
import random
from datetime import datetime
from functools import wraps
from flask import session, redirect, url_for, flash
from markupsafe import Markup

# Badge CSS class for every payment method
METHOD_STYLES = {
    "Cash": "mb-cash",
    "Visa Card": "mb-visa",
    "Mastercard": "mb-master",
    "Stripe": "mb-stripe",
    "PayPal": "mb-paypal",
    "Google Pay": "mb-gpay",
    "Apple Pay": "mb-apple",
    "Bank Transfer": "mb-bank",
}

METHOD_ICONS = {
    "Cash": "💵",
    "Visa Card": "💳",
    "Mastercard": "💳",
    "Stripe": "🟣",
    "PayPal": "🔵",
    "Google Pay": "🅖",
    "Apple Pay": "🍎",
    "Bank Transfer": "🏦",
}

# Transaction ID prefix for the demo gateway
TXN_PREFIX = {
    "Visa Card": "VISA",
    "Mastercard": "MC",
    "Stripe": "STR",
    "PayPal": "PPL",
    "Google Pay": "GPAY",
    "Apple Pay": "APPLE",
    "Bank Transfer": "BANK",
}


# ---------- Login protection ----------

def admin_required(f):
    """Use on every admin route - redirects to the admin login page."""
    @wraps(f)
    def wrapper(*args, **kwargs):
        if not session.get("admin_id"):
            return redirect(url_for("admin.login"))
        return f(*args, **kwargs)
    return wrapper


def member_required(f):
    """Use on every member route - redirects to the member login page."""
    @wraps(f)
    def wrapper(*args, **kwargs):
        if not session.get("member_id"):
            return redirect(url_for("member.login"))
        return f(*args, **kwargs)
    return wrapper


# ---------- Payment method badges (used in templates as filters) ----------

def method_badge(method):
    """Render a colored badge for a payment method: {{ p.payment_method | method_badge }}"""
    method = method or "Cash"
    cls = METHOD_STYLES.get(method, "mb-cash")
    icon = METHOD_ICONS.get(method, "💳")
    return Markup(f'<span class="method-badge {cls}">{icon} {method}</span>')


def method_icon(method):
    """Return only the emoji icon of a payment method."""
    return METHOD_ICONS.get(method or "Cash", "💳")


def make_transaction_id(method):
    """Demo gateway transaction id, e.g. TXN-VISA-4821 (None for Cash)."""
    if not method or method == "Cash":
        return None
    prefix = TXN_PREFIX.get(method, "PAY")
    return f"TXN-{prefix}-{random.randint(1000, 9999)}"


# ---------- Date / time display filters ----------

def fmt_date(value):
    """'2026-12-01' -> '01 Dec 2026' (safe with empty values)."""
    if not value:
        return "-"
    try:
        return datetime.strptime(str(value)[:10], "%Y-%m-%d").strftime("%d %b %Y")
    except ValueError:
        return str(value)


def gym_time(value):
    """'06:00:00' -> '6:00 AM' (24h stored time to readable 12h time)."""
    if not value:
        return "-"
    try:
        return datetime.strptime(value, "%H:%M:%S").strftime("%I:%M %p").lstrip("0")
    except ValueError:
        return str(value)
