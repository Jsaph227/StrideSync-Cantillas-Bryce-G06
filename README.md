# StrideSync

**A web-based step challenge application** — IT317 G06 project by Bryce Josef Cantillas.

StrideSync helps people build a walking habit. Members log their daily steps, set daily and weekly goals, join step challenges, and see how they rank on a leaderboard. Admins manage users and challenges.

Built with **full-stack Django** (Django templates for the frontend) and **PostgreSQL** (local PostgreSQL or Supabase).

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
- **Step tracking:** log, edit and delete one entry per day; history with 7/30/90-day and all-time totals.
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
```bash
python manage.py test
```

---

## Project structure
```
stridesync/      project settings and root URLs
accounts/        custom User model, auth, role dashboards, profile, user management
steps/           StepLog and Goal models, step history, goals
challenges/      Challenge and participation models, challenges, leaderboard
templates/       base layout, partials, 403/404 pages
static/css/      styles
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

## Git workflow
- `main`: stable, submitted work
- `develop`: integration branch; features are merged here first, then `develop` is merged into `main`
