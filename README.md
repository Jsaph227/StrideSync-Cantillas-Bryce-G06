# StrideSync

**A web-based step challenge application** — CSIT327 G06 project by Bryce Josef Cantillas.

StrideSync helps people build a walking habit. Members log their daily steps, set daily and weekly goals, join step challenges, and see how they rank on a leaderboard. Admins manage users and challenges.

Built with **full-stack Django** (Django templates for the frontend) and **PostgreSQL** (local PostgreSQL or Supabase).

## 🌐 Live site

**Deployment link:** https://stridesync-f185.onrender.com

Hosted on Render (free web service) with a Supabase PostgreSQL database. The free plan sleeps when unused, so the first page load can take about a minute.

### Test accounts
| Role | Username | Password |
|---|---|---|
| Admin | `demo_admin` | `StrideDemo123!` |
| Member | `demo_member1` (also `demo_member2` … `demo_member5`) | `StrideDemo123!` |

These are test accounts only, created with `python manage.py seed_demo`. Members already have 30 days of sample steps, goals and challenge memberships.

---

## Features

### Account feature
| Requirement | Where |
|---|---|
| Registration with validation (required fields, valid email, unique username/email, matching password confirmation) | `accounts/forms.py` → `RegistrationForm` |
| Hashed passwords through Django's built-in auth | `accounts/models.py` (`AbstractUser`) |
| Clear success/error messages | Django messages framework, shown in `templates/partials/messages.html` |
| Login with username **or** email, error on invalid credentials | `accounts/backends.py`, `accounts/views.py` → `StrideLoginView` |
| Logout that ends the session (POST only) | `accounts/views.py` → `logout_view` |
| Protected pages redirect logged-out users to login | `@login_required` and `accounts/decorators.py` |
| Two roles: **Admin** and **Member**, each with its own dashboard | `User.Role`, `/dashboard/admin/`, `/dashboard/member/` |
| Users can't open another role's dashboard by URL (403 page) | `accounts/decorators.py` → `role_required` |
| View and edit own profile (name, email, contact number, bio, photo) and change password | `/profile/`, `/profile/edit/`, `/profile/password/` |
| Users can only see/edit their own profile (no user id in profile URLs) | `accounts/views.py` |

### StrideSync features
- **Step tracking (core feature):** log, edit and delete one entry per day; history with 7/30/90-day, all-time or custom date-range totals; export your history as CSV.
- **Goals:** daily and weekly (Monday–Sunday) step targets with progress bars.
- **Challenges:** three predefined challenges are created on first migrate. Members join or leave, and every step logged inside a challenge's dates counts toward it. Admins create, edit, publish and delete challenges.
- **Leaderboard:** weekly, monthly and all-time rankings, plus a leaderboard for each challenge.
- **Dashboards:** members see their totals, goals, a 7-day chart, their challenges and their weekly rank. Admins see user counts, activity, running challenges and the top walkers.

### Roles
| | Member | Admin |
|---|---|---|
| Register through the sign-up form | ✅ (always created as Member) | ❌ (use `createsuperuser`) |
| Log steps, set goals, join challenges | ✅ | ❌ |
| Leaderboard and challenge pages | ✅ | ✅ (view) |
| Manage users and challenges | ❌ | ✅ |

---

## Getting started

### 1. Requirements
- Python 3.12+
- PostgreSQL 14+ running locally, **or** a Supabase project

### 2. Clone and install
```bash
git clone https://github.com/Jsaph227/StrideSync-Cantillas-Bryce-G06.git
cd StrideSync-Cantillas-Bryce-G06

python -m venv venv
# Windows
venv\Scripts\activate
# macOS / Linux
source venv/bin/activate

pip install -r requirements.txt
```

### 3. Configure the database
Create a database (local PostgreSQL):
```sql
CREATE DATABASE stridesync;
```
Copy `.env.example` to `.env` and fill in your values:
```bash
copy .env.example .env      # Windows
cp .env.example .env        # macOS / Linux
```
For **Supabase**, use the values under *Project Settings → Database → Connection parameters* and set `DB_SSLMODE=require`.

> `.env` is in `.gitignore`. Never commit it.

### 4. Migrate, create an admin, and run
```bash
python manage.py migrate
python manage.py createsuperuser     # this account is an Admin
python manage.py runserver
```
Open http://127.0.0.1:8000/

### 5. (Optional) Demo data
```bash
python manage.py seed_demo
```
Creates `demo_admin` and `demo_member1` … `demo_member5` (password `StrideDemo123!`) with 30 days of sample steps, goals and challenge memberships. Use `--password` to pick your own.

### Run the tests
The tests run against PostgreSQL. Django creates a temporary `test_` database and deletes it afterwards, so your real data is never touched.
```bash
python manage.py test --keepdb      # all 76 tests (recommended on Supabase)
python manage.py test               # same, but creates and deletes the test database each time
python manage.py test steps         # core feature (step tracking) only
python manage.py test stridesync    # hardening tests
python manage.py test -v 2          # list every test by name
```
> **Why `--keepdb` on Supabase:** Supabase's connection pooler can keep a connection open to the temporary `test_postgres` database, so Django sometimes can't delete it at the end ("database is being accessed by other users"). The tests still pass; `--keepdb` simply reuses that test database next time, which also makes runs much faster.
>
> On Supabase, the database user needs permission to create databases. If `test` fails with *permission denied to create database*, run the tests against a local PostgreSQL instead (point `.env` at it temporarily).

| Test file | What it covers |
|---|---|
| `steps/tests.py` (20) | **Core feature:** valid and invalid step entries, one entry per day, future dates, editing/deleting own entries, blocked access to other users' entries (404), login/role required, goals, progress math, date-range filter, CSV export |
| `stridesync/tests.py` (17) | **Hardening:** custom 404/500 pages, CSRF rejection, POST-only deletes, redirect after POST, PostgreSQL check/unique constraints, `on_delete` behaviour, `transaction.on_commit` photo cleanup, query count on list pages |
| `accounts/tests.py` (25) | Registration validation, password hashing, login/logout, role-based dashboards and 403s, profile editing and photo upload |
| `challenges/tests.py` (14) | Joining/leaving, challenge progress window, leaderboard ranking, admin CRUD and access control |

### See the custom error pages
Set `DEBUG=False` in `.env` and restart the server, then open a page that doesn't exist (e.g. `/nope/`). Static files keep working with `DEBUG=False` thanks to WhiteNoise.

---

## Deployment (Render + Supabase)
These are the steps used to deploy the live site.

1. **Database.** Use the Supabase project's **Session pooler** connection (Connect → Session pooler). It works over IPv4, which Render needs. Run `python manage.py migrate` and `python manage.py seed_demo` once against it.
2. **Production settings in code** (`stridesync/settings.py`):
   - `DEBUG`, `SECRET_KEY` and all database credentials come from environment variables; `DEBUG` is off unless set to `True`.
   - `ALLOWED_HOSTS` and `CSRF_TRUSTED_ORIGINS` are read from environment variables, and Render's own hostname (`RENDER_EXTERNAL_HOSTNAME`) is added automatically.
   - Static files are served by **WhiteNoise** from `staticfiles/` after `collectstatic`.
   - `USE_HTTPS=True` turns on secure cookies, HTTPS redirect and HSTS.
3. **Render web service.** New → Web Service, connected to this GitHub repository:
   - Branch: `main`
   - Runtime: Python 3 (version pinned to 3.13 in `.python-version`)
   - Build command: `bash build.sh` (installs `requirements.txt`, runs `collectstatic` and `migrate`)
   - Start command: `gunicorn stridesync.wsgi:application`
   - Instance type: Free
4. **Environment variables on Render** (values are never stored in the code):

   | Key | Value |
   |---|---|
   | `SECRET_KEY` | generated by Render |
   | `DEBUG` | `False` |
   | `USE_HTTPS` | `True` |
   | `DB_NAME` | `postgres` |
   | `DB_USER` | Supabase pooler user (`postgres.<project-ref>`) |
   | `DB_PASSWORD` | Supabase database password |
   | `DB_HOST` | Supabase pooler host (`aws-1-<region>.pooler.supabase.com`) |
   | `DB_PORT` | `5432` |
   | `DB_SSLMODE` | `require` |

5. **Deploy.** Every merge into `main` triggers a new deploy. Check the live site in a private window: log in, use the core feature, and open an invalid URL to see the custom 404 page.

> Uploaded profile photos are stored on the web service's disk, which Render's free plan resets on each deploy (see ISS-04 in the PD3 report).

## Project structure
```
stridesync/      project settings and root URLs
accounts/        custom User model, auth, role dashboards, profile, user management
steps/           StepLog and Goal models, step history, goals
challenges/      Challenge and participation models, challenges, leaderboard
templates/       base layout, partials, 403/404 pages
static/          CSS and JavaScript
build.sh         Render build script
docs/            PD reports
```

## Main URLs
| URL | Who |
|---|---|
| `/register/`, `/login/` | Everyone |
| `/dashboard/` | Logged in (redirects by role) |
| `/dashboard/member/`, `/steps/`, `/steps/goals/`, `/challenges/` | Members |
| `/dashboard/admin/`, `/manage/users/`, `/challenges/manage/` | Admins |
| `/challenges/leaderboard/`, `/challenges/<id>/` | Members and admins |
| `/profile/`, `/profile/edit/`, `/profile/password/` | Logged in (own profile only) |
| `/django-admin/` | Superusers |

## Security and hardening
- Every step, goal and challenge view requires login and checks the user's role **in the view** (403 otherwise).
- Records are always looked up together with `user=request.user`, so changing an ID in the URL gives a 404.
- CSRF tokens on every form. Updates and deletes use POST only, and deletes ask for confirmation.
- Django ORM only (no raw SQL); templates rely on auto-escaping.
- `SECRET_KEY`, database credentials and `DEBUG` come from `.env`; `DEBUG` is off unless `.env` turns it on.
- PostgreSQL `CHECK` and `UNIQUE` constraints back up the form validation.
- Data-changing views run inside `transaction.atomic()`, and every POST redirects afterwards.

## Git workflow
- `main`: stable code only (no direct commits)
- `develop`: integration branch
- Work branches from `develop`: `feature/<name>`, `fix/<issue>`, `hardening/<area>`, `test/<area>`
- Work branch → Pull Request into `develop` → Pull Request from `develop` into `main`. Merged branches are kept.
