# CivicPulse – beginner code guide

This file is a quick map of the source code. It is not a replacement for reading the code line by line with your instructor or project guide.

## 1. Main files

- `app.py`: Flask backend, routes, database setup, login, complaint submission, map data, admin status changes, rewards and coupon redemption.
- `templates/`: HTML templates rendered by Flask. These contain the pages citizens and administrators see.
- `static/style.css`: layout, colours, responsive styling and map marker appearance.
- `static/app.js`: shared browser interactions such as theme controls and toast messages.
- `static/map.js`: Leaflet map, report pins, heat layer and map expand/collapse behaviour.
- `civicpulse.db`: created automatically when the app starts. It is intentionally not bundled, so each extraction starts with a clean database.
- `seed_demo_data.py`: creates 120 clearly labelled fictional Indore demonstration reports and three demo citizen accounts. It is safe to run again because it records that the sample batch has already been inserted.
- `requirements.txt`: Python packages needed to run the project.

## 2. How a complaint moves through the application

1. A citizen registers or signs in through `/register` or `/login`.
2. The citizen opens `/report` and submits a category, description, location, coordinates, severity and traffic impact. An optional image can be attached.
3. Flask validates the fields and stores the complaint in SQLite.
4. The app generates a tracking code and adds a first status-history entry.
5. The dashboard reads complaint records from SQLite and passes the records with coordinates to the browser map.
6. An administrator changes a complaint status through `/update_status/<id>`.
7. Reward transactions are added for eligible milestones. Unique event keys stop the same milestone being credited more than once.
8. A citizen can check their own reports and point balance, and redeem sample/demo coupons on `/rewards`.

## 3. Map modes

`templates/dashboard.html` loads Leaflet, its heat plugin, and the JSON data prepared by Flask. `static/map.js` reads that data and draws:

- **Pins:** one coloured marker for each report with valid latitude/longitude. Clicking a marker opens a report summary.
- **Heat view:** a density layer. Brighter/stronger areas indicate a higher concentration/weight of reports; it is a visual aid, not an official risk measurement.

The map requires an internet connection for OpenStreetMap tiles and the external JavaScript libraries. If the heat plugin is blocked or unavailable, the pin mode remains usable and the browser console records the issue. Reports without valid coordinates are excluded from the map but remain in the report list.

## 4. Priority score

The prototype uses this heuristic:

`Priority = 8 × Severity + 6 × Traffic Impact + 6 × min(Report Count, 5)`

Severity and traffic impact are each entered on a scale from 1 to 5. The report-count contribution is capped at five. This is a project-designed prioritisation formula, not an official municipal-government formula.

## 5. Smart Issue Assistant

The assistant in `analyse_description()` checks the report description for keywords. It suggests a category, severity, traffic impact and a recommended department action. It is rule-based keyword matching; it is not a trained AI or machine-learning model. Suggestions should be reviewed by a person.

## 6. Rewards

Points are recorded as transactions instead of only storing a mutable balance. Positive transactions add points and redemption transactions subtract points. The balance is the sum of the transactions. The demo reward codes are generated locally and cannot be redeemed at real shops, restaurants or cinemas.

## 7. Demo credentials

- Admin email: `admin@civicpulse.local`
- Admin password: `Admin@12345`
- Citizen emails: `aarav@civicpulse.test`, `meera@civicpulse.test`, `kabir@civicpulse.test`
- Citizen password for all three: `DemoCitizen@123`

These are classroom demonstration credentials only. Change them before any public deployment. The application also supports `CIVICPULSE_SECRET`, `CIVICPULSE_ADMIN_EMAIL` and `CIVICPULSE_ADMIN_PASSWORD` environment variables.

## 8. Run locally

From this folder:

```bash
python -m pip install -r requirements.txt
python seed_demo_data.py
python app.py
```

Then open `http://127.0.0.1:5000` in a browser.

## 9. Prototype limitations to explain honestly

- The demo is not connected to the Indore Municipal Corporation or any government system.
- Demo reports and sample accounts are fictional.
- Demo coupons are not real merchant vouchers.
- OpenStreetMap tiles and CDN-hosted JavaScript need internet access.
- The Smart Issue Assistant is keyword-based, not a trained AI model.
- Before real public deployment, the project needs production security work, including HTTPS, a strong secret key, CSRF protection, stricter upload validation, rate limiting, backups, and an actual municipal workflow/partnership.
