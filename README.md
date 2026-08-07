# MediCare Hospital Management System

![developer](https://img.shields.io/badge/Developed%20By%20%3A-Manisha%20Gaire-red)
![python](https://img.shields.io/badge/Python-3.13-blue)
![django](https://img.shields.io/badge/Django-5.2%20LTS-092E20)
![drf](https://img.shields.io/badge/DRF-3.17-a30000)
[![tests](https://github.com/manishagaire1/HospitalManagementSystem/actions/workflows/ci.yml/badge.svg)](https://github.com/manishagaire1/HospitalManagementSystem/actions/workflows/ci.yml)

> Admit a patient, assign a doctor, book the appointment, discharge, invoice — the whole
> hospital round trip, over a REST API a separate browser client talks to across the wire.

A hospital management system built as a **client–server application**: a Django REST
Framework API on one side, an independent browser client on the other, communicating
over HTTP with JWT authentication.

### Try it in 60 seconds

```bash
git clone https://github.com/manishagaire1/HospitalManagementSystem.git
cd HospitalManagementSystem && python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cd backend && python manage.py migrate && python manage.py seed_demo
python manage.py runserver 8000 &          # API   → 127.0.0.1:8000/api/docs/
cd ../client && python -m http.server 5500 # client → 127.0.0.1:5500
```

Sign in as `manisha` / `AdminDemo!2026` — no `.env`, no build step, no Node.

### What makes it different from the usual CRUD demo

- **A real network boundary.** The server renders no application HTML. Two origins, CORS
  enforced by the browser, JWT in the header — the client could be replaced by a mobile
  app tomorrow and the API would not notice.
- **Authorization is the feature, not an afterthought.** A doctor sees only their own
  patients; a patient sees only their own records; an out-of-scope record answers `404`,
  not `403`, so the API never leaks what exists. Most of the test suite exists to prove it.
- **Invoices behave like documents.** Totals are computed server-side in `Decimal`, and a
  discharge record snapshots the patient's details, so editing a profile can never rewrite
  a bill that has already been issued.
- **It boots on a bare checkout.** CI runs the suite with no secrets configured, which is
  why the badge above means something.

---

## Architecture

The defining property of this project is that the server renders no application HTML.
The API speaks only JSON; the client is a separate, independently deployable bundle of
static files. They are developed, run and deployed apart, and talk strictly across a
network boundary.

```
┌──────────────────────────────┐         ┌──────────────────────────────┐
│  CLIENT  (port 5500)         │         │  SERVER  (port 8000)         │
│  static HTML/CSS/ES modules  │         │  Django 5.2 + DRF            │
│                              │         │                              │
│  app.js    routing + shell   │  HTTP   │  /api/auth/*    JWT          │
│  views.js  screens per role  │ ──────► │  /api/doctors/               │
│  api.js    the only network  │  JSON   │  /api/patients/              │
│            layer             │ ◄────── │  /api/appointments/          │
│  ui.js     render helpers    │  Bearer │  /api/discharges/            │
│                              │  token  │  /api/invoices/<id>/pdf/     │
│  No framework, no build step │         │                              │
└──────────────────────────────┘         └──────────────┬───────────────┘
                                                        │
                                                   ┌────▼────┐
                                                   │ SQLite  │
                                                   └─────────┘
```

Because the two run on different origins, the server must explicitly permit the client
via CORS — the boundary is not just a diagram, it is enforced by the browser at runtime.

### Backend layout

Split by domain, so each app owns its own models, serializers, views and tests:

| App            | Responsibility                                           |
| -------------- | -------------------------------------------------------- |
| `accounts`     | Custom `User` with a role column, JWT auth, permissions   |
| `doctors`      | Doctor profiles, departments, approval                   |
| `patients`     | Patient profiles, doctor assignment, admission           |
| `appointments` | Booking, approval and lifecycle transitions              |
| `billing`      | Discharge records, invoice arithmetic, PDF rendering      |

### Client layout

| File            | Responsibility                                                    |
| --------------- | ----------------------------------------------------------------- |
| `js/api.js`     | Every HTTP call, token storage, transparent refresh-and-retry      |
| `js/app.js`     | Hash routing, auth screens, role-based navigation                  |
| `js/views.js`   | One renderer per screen                                           |
| `js/ui.js`      | Escaping, tables, badges, modals, toasts                          |

`api.js` is the only file that knows a URL or a header, so the whole client–server
contract lives in one readable place.

---

## Functions

### Admin
- Sign in with no approval required.
- Register / view / approve / reject / remove doctors.
- Admit / view / approve / reject / discharge patients.
- Assign an attending doctor to a patient.
- Generate and download invoice PDFs (room charge × days, medicine, doctor fee, other).
- View, book and approve appointments.

### Doctor
- Register, then wait for admin approval before signing in.
- View only the patients assigned to them.
- View their own appointments and mark them complete.

### Patient
- Register, then wait for admin approval before signing in.
- Browse approved doctors by department.
- Book and cancel their own appointments.
- View and download their own invoices.

---

## Getting started

Requires Python 3.11+ (developed on 3.13).

```bash
# 1. Dependencies
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# 2. Configuration
cp .env.example .env
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
# paste that value into DJANGO_SECRET_KEY in .env

# 3. Database
cd backend
python manage.py migrate
python manage.py createsuperuser
```

A superuser is created with the default `PATIENT` role, so promote it once:

```bash
python manage.py shell -c "
from accounts.models import User, Role
User.objects.filter(is_superuser=True).update(role=Role.ADMIN)
"
```

### Demo data

To skip the manual setup and get a populated system straight away:

```bash
cd backend && python manage.py seed_demo      # --reset to start over
```

That creates five doctors, six patients, appointments across every status and one
issued invoice. One doctor and two patients are deliberately left unapproved so the
admin approval queue is not empty.

| Role    | Username  | Password         |
| ------- | --------- | ---------------- |
| Admin   | `manisha` | `AdminDemo!2026` |
| Doctor  | `sana`    | `Demo!Pass2026`  |
| Patient | `asha`    | `Demo!Pass2026`  |

### Running

Two servers, two terminals — that separation is the point of the architecture.

```bash
# Terminal 1 — API
cd backend && python manage.py runserver 8000

# Terminal 2 — client
cd client && python -m http.server 5500
```

Open **http://127.0.0.1:5500**. Interactive API docs live at
**http://127.0.0.1:8000/api/docs/**.

To point the client at a different API host, edit `window.MEDICARE_API_BASE` in
`client/index.html` and add that origin to `CORS_ALLOWED_ORIGINS` in `.env`.

---

## API reference

All endpoints are prefixed `/api/`. Everything except register and login requires an
`Authorization: Bearer <access token>` header.

### Authentication

| Method | Endpoint                 | Purpose                                   |
| ------ | ------------------------ | ----------------------------------------- |
| `POST` | `/auth/register/`        | Register as a doctor or patient           |
| `POST` | `/auth/login/`           | Exchange credentials for access + refresh |
| `POST` | `/auth/refresh/`         | Rotate an expired access token            |
| `GET`  | `/auth/me/`              | Current user                              |
| `POST` | `/auth/change-password/` | Change own password                       |

The access token carries `role`, `full_name` and `is_approved` as claims, so the client
knows which dashboard to render without a second round trip.

### Resources

| Method       | Endpoint                       | Notes                                         |
| ------------ | ------------------------------ | --------------------------------------------- |
| `GET`        | `/doctors/`                    | Scoped and redacted by role                   |
| `GET`        | `/doctors/departments/`        | Department choices                            |
| `POST`       | `/doctors/{id}/approve/`       | Admin only                                    |
| `GET`        | `/patients/`                   | Admin: all · Doctor: assigned · Patient: self |
| `GET`        | `/patients/me/`                | Own patient profile                           |
| `POST`       | `/patients/{id}/approve/`      | Admin only                                    |
| `POST`       | `/patients/{id}/discharge/`    | Admin only — creates the invoice              |
| `GET` `POST` | `/appointments/`               | Patients book; admins book for anyone         |
| `POST`       | `/appointments/{id}/approve/`  | Admin only                                    |
| `POST`       | `/appointments/{id}/complete/` | Treating doctor only                          |
| `POST`       | `/appointments/{id}/cancel/`   | Owning patient or admin                       |
| `GET`        | `/discharges/`                 | Invoice list, scoped by role                  |
| `GET`        | `/invoices/{id}/pdf/`          | PDF download, owner or admin                  |
| `GET`        | `/dashboard/admin/`            | Aggregate counts                              |

### Example

```bash
TOKEN=$(curl -s -X POST http://127.0.0.1:8000/api/auth/login/ \
  -H 'Content-Type: application/json' \
  -d '{"username":"manisha","password":"..."}' | jq -r .access)

curl -s http://127.0.0.1:8000/api/dashboard/admin/ -H "Authorization: Bearer $TOKEN"
```

---

## Testing

```bash
cd backend && python manage.py test
```

71 tests covering registration, role boundaries, doctor visibility and approval, booking
rules, invoice arithmetic and invoice access control. The suite deliberately concentrates
on authorization — "can this role reach this record" is where a hospital system does the
most damage when it is wrong.

The same suite runs in GitHub Actions on every push and pull request against `main`, on
a bare checkout with no `.env` — so the badge above reports the current state of the
tests rather than a number copied from a local run.

---

## Design decisions

**Role as a column, not a Group.** Deriving a user's role from Django auth Groups costs
a join on every permission check and lets roles silently overlap. `User.role` is a single
source of truth.

**Foreign keys instead of loose integers.** Assignments and appointment participants are
real relations, so a deleted doctor cannot leave dangling references and the ORM can
select related rows in one query.

**Invoice totals are server-derived.** The client supplies rates; days spent and the
total are computed from the patient record. Money is `Decimal`, so invoices carry cents.

**Invoices snapshot their details.** A discharge record copies the patient's name,
address and doctor at the time of discharge — an invoice is a historical document and
must not change when a profile is later edited.

**Scoping in `get_queryset`.** An out-of-scope record returns 404 rather than 403, so the
API does not leak the existence of records a caller may not see.

---

## Security notes

- Secrets live in `.env`, never in source. With `DEBUG=False` the app refuses to boot
  without a real `DJANGO_SECRET_KEY`, and enables HSTS, secure cookies and SSL redirect.
- Passwords go through Django's validators; the API never returns a password field.
- Self-registration cannot grant the admin role.
- All values interpolated into the DOM pass through an escaping helper.
- Concurrent refresh requests share one in-flight call, so token rotation cannot
  invalidate itself.

---

## Licence

Built on top of an MIT-licensed open-source hospital management project, then
restructured into a REST API with a separate client, re-modelled around foreign keys and
role-scoped authorization, and extended with invoice integrity rules and a test suite.
