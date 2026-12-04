# Gym Management System — Python (Flask) + SQLite

A complete mid-level Web Development project for **Hexa Gym**, built with **Python Flask** and **SQLite** (no XAMPP needed!).

**New in this version — Professional Trainer System:**
- **User Panel — "Hire Trainer" page:** every trainer's **physique photo** is shown so members pick the trainer whose body matches their goal:
  - **Hamza Ali — Aesthetic Trainer** (Gen-Z style cuts & abs, 4 years exp, Evening shift 4 PM–12 AM, **Rs. 8,000/month**)
  - **Bilal Hussain — Bulk/Mass Trainer** (classic bodybuilding, Ronnie Coleman style heavy training, 10 years exp, Morning shift 6 AM–2 PM, **Rs. 12,000/month**)
  - **Fatima Khan — Girls Fitness Trainer** (girls-only sessions as per gym timetable, 6 years exp, **Rs. 6,000/month**)
- Fee depends on **experience** and **how long the trainer works at the gym daily** (shift hours)
- **30-day Trainer Subscription packages:** members subscribe from the Hire Trainer page (Subscribe button) OR add a trainer while paying the gym fee on the Pay Online page ("Add a Personal Trainer" option) — cancel anytime
- **Admin Panel — Trainer Packages page:** shows which member hired which trainer, package fee, dates and status (Active / Expired / Cancelled); memberships expire automatically after 30 days
- **Admin Panel — Trainer Earnings:** trainers earn fees from members; **the gym keeps 20% commission** — full calculation (fee × clients = income → gym 20% / trainer 80%) shown on the **Trainers page and the Dashboard home page**
- **Trainer Attendance** — separate from member attendance, with trainer photos (duplicate protected)
- Trainer photos are stored in `static/img/trainers/` (replace the JPG files to change images)

**Same features as before, now in Python:**

- **Public Website** (opens at `/`): gym hero, **gym timings (Co-Gym 6:00 AM – 12:00 AM + separate Girls-Only timings)**, plans with prices, register button
- **New Member Registration from the website** (`/register`): Full Name, **CNIC**, Phone, Email, Gender, Age, Address, Weight, Height, Plan, Password → member instantly appears in the Admin Panel (Online Registrations widget + Online badge) → auto-login → **Cash or Card/Wallet payment — user's choice**
- **Admin Panel**: dashboard (stats + expiring soon + recent payments + online registrations + **trainer earnings/20% commission**), members CRUD + search/filter, **trainers with photos, fees, experience, shifts + earnings calculation**, **trainer attendance**, plans CRUD (delete protected), payments (admin records **Cash / Bank Transfer only** — card/wallet payments come from members online), attendance (duplicate protected), reports (monthly income, income by method, expiring, expired, printable)
- **Member Panel**: dashboard, membership history, **Pay Online** (Cash / Visa / Mastercard / Stripe / PayPal / Google Pay / Apple Pay with demo gateway, card detection, transaction IDs), payment history, attendance, **Hire Trainer** (physique photos + fees), **gym timings** (girls timing highlighted for female members), profile (shows your trainer's photo)
- All UI in English, passwords hashed (Werkzeug), all queries use parameterized statements (SQL Injection safe)

## How to Run (3 simple steps)

### Step 1: Install Python (if not installed)
- Download from https://www.python.org/downloads/ → during install **tick "Add Python to PATH"**
- Check: open PowerShell/CMD and run `python --version`

### Step 2: Install Flask (one time only)
Open the project folder in VS Code → open Terminal → run:
```
pip install -r requirements.txt
```
(If `pip` is not recognized, use: `py -m pip install -r requirements.txt`)

### Step 3: Run the project
```
python app.py
```
You will see:
```
============================================================
  HEXA GYM - Gym Management System (Flask + SQLite)
============================================================
  Public Website : http://127.0.0.1:5000
  Admin Panel    : http://127.0.0.1:5000/admin/login   (admin / admin123)
  Member Login   : http://127.0.0.1:5000/member/login  (0301-1111111 / member123)
============================================================
```
Open **http://127.0.0.1:5000** in Chrome — the Hexa Gym public website opens. That's it — **no XAMPP, no MySQL, no phpMyAdmin needed.**

## Important URLs

| Page | URL |
|---|---|
| Public Website | `http://127.0.0.1:5000` |
| New Member Registration | `http://127.0.0.1:5000/register` |
| Admin Panel | `http://127.0.0.1:5000/admin/login` |
| Member Panel | `http://127.0.0.1:5000/member/login` |

## Login Details

| Panel | Username | Password |
|---|---|---|
| Admin | `admin` | `admin123` |
| Member (all demo members) | phone e.g. `0301-1111111` | `member123` |

Demo member phones: `0301-1111111` (Ali Raza), `0302-2222222` (Usman Tariq), `0303-3333333` (Ayesha Malik), `0304-4444444` (Hassan Ali), `0305-5555555` (Zainab Noor).
New members who register on the website login with the phone + password they chose.

## Project Structure

```
gym-management-flask/
│── app.py                 (entry point - run this: python app.py)
│── config.py              (gym name/address - change here when selling to another gym)
│── database.py            (SQLite tables + demo data, auto-created)
│── helpers.py             (login decorators, payment method badges, date filters)
│── requirements.txt       (flask)
│── routes/
│   │── public.py          (website + register)
│   │── admin.py           (admin panel routes)
│   │── member.py          (member panel routes)
│── templates/
│   │── _admin.html        (admin layout - sidebar/topbar)
│   │── _member.html       (member layout)
│   │── site.html          (public website)
│   │── register.html, admin_login.html, member_login.html
│   │── admin/*.html       (dashboard, members, trainers, plans, payments, attendance, reports)
│   │── member/*.html      (dashboard, membership, pay, payments, attendance, timings, profile)
│── static/
│   │── css/style.css
│   │── js/script.js       (pay method selection, card detection, confirm dialogs)
│── gym.db                 (SQLite database - created automatically on first run)
│── static/img/trainers/   (trainer physique photos - replace JPGs to change images)
```

## Database Tables (9) — SQLite (`gym.db`)

1. **admin** — admin login info
2. **trainers** — trainer records
3. **members** — member records (CNIC, password hash, registration_type Admin/Online)
4. **membership_plans** — Monthly / Quarterly / Half Yearly / Yearly
5. **subscriptions** — member plan, start date, end date (expiry)
6. **payments** — amount, date, payment_method, transaction_id, status
7. **attendance** — member, date, check-in/out times
8. **gym_timings** — Co-Gym + Girls-Only batches (shown on website & member panel)
9. **trainer_attendance** — trainer's own daily attendance (separate from members)
10. **trainer_subscriptions** — member ↔ trainer packages: fee, start/end dates, Active/Expired/Cancelled status

**Trainer earnings formula (shown in Admin):** `Monthly Fee × Active Clients = Income` → **Gym keeps 20%** (commission), **Trainer takes 80%**.

> `gym.db` is created automatically with demo data on first run. To reset the project, just **delete `gym.db`** and run `python app.py` again.

## Troubleshooting

- **`python` is not recognized** → Reinstall Python and tick "Add Python to PATH", or use `py app.py`.
- **`pip` is not recognized** → Use `py -m pip install -r requirements.txt`.
- **Port 5000 already in use** → In `app.py` change `port=5000` to `port=8000`, then open `http://127.0.0.1:8000`.
- **Template error after editing** → Read the error page in the browser (debug mode is on), fix and save — Flask reloads automatically.
- **Want fresh demo data again** → Delete `gym.db` file, run again (an old database from the previous version is also reset automatically on first run).

## Viva Tips (Python version)

- **Framework:** Flask (Python) with Jinja2 templates and Blueprint-based routing (public / admin / member modules).
- **Database:** SQLite — file-based relational DB that ships with Python (`sqlite3` module), no server needed.
- **SQL Injection protection:** every query uses parameterized statements (`?` placeholders).
- **Password security:** `werkzeug.security.generate_password_hash / check_password_hash` (PBKDF2) — never plain text.
- **Sessions:** Flask session cookie keeps admin/member logged in; `@admin_required` / `@member_required` decorators protect routes.
- **Relations:** `members.trainer_id → trainers`, `subscriptions.member_id/plan_id → members/plans`, `payments.member_id → members` (PRIMARY KEY / FOREIGN KEY).
- **Expiry logic:** `end_date = start_date + plan duration`; dashboard highlights memberships ending within 7 days and auto-marks expired ones.
- **Payment flow:** member pays online (demo gateway generates `TXN-VISA-4821` style transaction IDs) → payment saved with method → Admin Payments shows member name + method badge; admin records only Cash/Bank Transfer at reception.
- **CRUD:** members/trainers/plans pages = Create (add), Read (list/view), Update (edit), Delete (delete).
- **Future work:** real Stripe/PayPal API, SMS reminders, mobile app.
