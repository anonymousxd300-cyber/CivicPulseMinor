# CivicPulse — Project guide

CivicPulse is a college project prototype for reporting and managing local civic issues.
It uses Flask for the web application, SQLite for data storage, and HTML, CSS and
JavaScript for the interface.

## Project structure

```text
CivicPulse_Enhanced/
├── app.py                 Flask routes, database work and application logic
├── civicpulse.db          SQLite database (created when the app starts)
├── requirements.txt       Python packages needed by the project
├── uploads/               Images attached to submitted reports
├── templates/             Pages rendered by Flask
│   ├── index.html         Public landing page
│   ├── auth.html          Citizen registration and sign-in
│   ├── report.html        New complaint form
│   ├── my_reports.html    Citizen's personal report area
│   ├── track.html         Public tracking page
│   └── dashboard.html    Admin operations dashboard
└── static/
    ├── style.css          Shared page styles and themes
    └── app.js             Theme, menu, animation and command-palette behaviour
```

## Main user journeys

1. A citizen creates an account or signs in.
2. The citizen submits a category, description, location and optional image.
3. The application checks for a nearby unresolved report in the same category.
4. A tracking code is created so the citizen can follow the report.
5. An administrator reviews reports, changes their status and adds an update.
6. The citizen can see the latest status in their account or on the tracking page.

## Where to make changes

- Change page content in the matching file under `templates/`.
- Change colours, spacing and responsive layout in `static/style.css`.
- Change browser interactions in `static/app.js`.
- Change routes, validation, database queries and calculations in `app.py`.

## Run locally

```bash
py -m venv venv
venv\Scripts\activate
py -m pip install -r requirements.txt
py app.py
```

Then open `http://127.0.0.1:5000` in a browser.

## Starter administrator account

The local prototype creates this administrator if it does not already exist:

- Email: `admin@civicpulse.local`
- Password: `Admin@12345`

Change the starter password before sharing or deploying the project. You can set
`CIVICPULSE_ADMIN_EMAIL`, `CIVICPULSE_ADMIN_PASSWORD` and `CIVICPULSE_SECRET`
as environment variables for local configuration.

## Notes and limitations

- The Smart Issue Assistant uses keyword rules. It is not a trained AI model.
- The priority score is a project heuristic, not an official city-government formula.
- This is a demonstration prototype. Before public deployment it needs stronger
  security, administrator account management, upload-content validation, CSRF
  protection, backups and production server configuration.
- The map and address search need an internet connection.

## A good way to learn the code

Start with the `/report` route in `app.py`, then follow the form in `report.html`.
Next, look at the database insert and tracking page. After that, trace the admin
status update route and see how the citizen page displays the new status. This
small end-to-end flow covers the most important part of the application.


## Unauthorized banner reports and citizen rewards

The report category `Unauthorized Hoardings & Banners` covers unapproved
posters, political/commercial banners, hoardings, pole attachments and signs
whose visibility is obstructed. The keyword-based assistant can suggest this
category when descriptions mention banners, hoardings or posters.

The `reward_transactions` table is an append-only points ledger. A citizen gets
20 points the first time an admin moves a report to `In Progress` (treated as
verification), 10 additional points if the verified report included a photo,
and 50 points the first time it is marked `Resolved`. Unique event keys prevent
repeated status changes from paying the same milestone again. Redemption debits
points and creates a unique sample coupon code. Coupon codes are DEMO ONLY;
real-world fulfilment would require a merchant/provider integration.

For sample data, run `python seed_demo_data.py`. The script creates three demo
citizens and 24 clearly labelled fictional Indore reports. It is safe to rerun.


DEMO DATA UPDATE
Run `python seed_demo_data.py` from this folder to add 120 clearly labelled fictional Indore reports and the sample citizen accounts. The seeder is safe to run again: it uses a database marker to avoid inserting the same batch twice. These are demonstration records, not genuine public complaints.
