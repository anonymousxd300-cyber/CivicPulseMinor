"""Add clearly labelled sample accounts and civic reports for a local demo.

Safe to run more than once: a seed marker prevents duplicate sample records. Creates 120 fictional Indore reports.
Run from the project folder with: python seed_demo_data.py
"""
import sqlite3
from werkzeug.security import generate_password_hash
from app import app, calculate_priority, get_db_connection

DEMO_CITIZENS = [
    ("Aarav Demo", "aarav@civicpulse.test", "DemoCitizen@123"),
    ("Meera Demo", "meera@civicpulse.test", "DemoCitizen@123"),
    ("Kabir Demo", "kabir@civicpulse.test", "DemoCitizen@123"),
]

# Approximate public-area coordinates around Indore; these are fictional reports.
SAMPLES = [
    ("Pothole", "DEMO DATA — Deep pothole reported near the service lane; two-wheelers are swerving around it.", "Vijay Nagar", 22.7533, 75.8937, 5, 4, "In Progress", 0),
    ("Garbage", "DEMO DATA — Waste has accumulated beside the community bins and needs collection.", "Scheme 54", 22.7488, 75.8956, 3, 2, "Pending", 1),
    ("Water Leakage", "DEMO DATA — Water is continuously leaking from a roadside pipeline joint.", "Palasia", 22.7252, 75.8839, 4, 2, "Resolved", 2),
    ("Broken Streetlight", "DEMO DATA — Streetlight is not working on a dim residential stretch.", "Bhawarkua", 22.6898, 75.8665, 3, 2, "Pending", 0),
    ("Drainage", "DEMO DATA — Drain is blocked and rainwater is collecting near the crossing.", "Rau", 22.6395, 75.8067, 4, 4, "In Progress", 1),
    ("Unauthorized Hoardings & Banners", "DEMO DATA — Large banner appears tied to an electric pole and partly covers a traffic sign.", "AB Road, Geeta Bhawan", 22.7196, 75.8792, 4, 5, "Pending", 2),
    ("Pothole", "DEMO DATA — Broken road surface has created a wide pothole near the bus stop.", "LIG Square", 22.7391, 75.8911, 4, 4, "Resolved", 0),
    ("Garbage", "DEMO DATA — Mixed household waste is overflowing from the roadside container.", "Annapurna Road", 22.6815, 75.8472, 3, 2, "In Progress", 2),
    ("Water Leakage", "DEMO DATA — A small pipe leak is making the footpath slippery.", "Sudama Nagar", 22.6819, 75.8328, 2, 1, "Pending", 0),
    ("Unauthorized Hoardings & Banners", "DEMO DATA — Multiple commercial posters are pasted on a public wall without visible permission.", "Chappan Dukan", 22.7277, 75.8874, 3, 3, "In Progress", 1),
    ("Broken Streetlight", "DEMO DATA — Two lamps along the internal road are not illuminating at night.", "Vijay Nagar Sector A", 22.7552, 75.8991, 3, 2, "Resolved", 2),
    ("Drainage", "DEMO DATA — Open drain cover is damaged and could be hazardous for pedestrians.", "Rajendra Nagar", 22.6544, 75.8508, 5, 4, "Pending", 0),
    ("Pothole", "DEMO DATA — Several small potholes have appeared after recent rain.", "MR 10 Road", 22.7654, 75.9082, 3, 4, "In Progress", 1),
    ("Garbage", "DEMO DATA — Construction debris has been left near the public park entrance.", "Nipania", 22.7539, 75.9264, 4, 2, "Pending", 2),
    ("Unauthorized Hoardings & Banners", "DEMO DATA — Political advertisement banner is fastened to a roadside pole and obstructs visibility.", "Bhanwarkuan Square", 22.6907, 75.8678, 5, 5, "Resolved", 0),
    ("Water Leakage", "DEMO DATA — Water is flowing from a damaged valve close to the road edge.", "Airport Road", 22.7272, 75.8011, 4, 3, "Pending", 1),
    ("Drainage", "DEMO DATA — Drainage water is overflowing onto the lane after rainfall.", "Silicon City", 22.6289, 75.8171, 4, 3, "In Progress", 2),
    ("Broken Streetlight", "DEMO DATA — Streetlight near the pedestrian crossing remains switched off.", "Race Course Road", 22.7272, 75.8797, 3, 4, "Pending", 0),
    ("Pothole", "DEMO DATA — Deep road depression is causing vehicles to slow suddenly.", "Bengali Square", 22.7096, 75.9121, 5, 4, "Resolved", 1),
    ("Garbage", "DEMO DATA — Litter and plastic waste are scattered around the market-side bin.", "Khajrana", 22.7190, 75.9086, 2, 2, "Pending", 2),
    ("Unauthorized Hoardings & Banners", "DEMO DATA — Several banners are attached to public poles along the footpath.", "Palasia Square", 22.7258, 75.8846, 3, 4, "In Progress", 0),
    ("Drainage", "DEMO DATA — A manhole area is clogged and water is not draining properly.", "Musakhedi", 22.6810, 75.8841, 4, 3, "Pending", 1),
    ("Water Leakage", "DEMO DATA — Water is seeping from the pavement near a public tap.", "Tilak Nagar", 22.7077, 75.9016, 2, 1, "Resolved", 2),
    ("Other", "DEMO DATA — Public footpath has a damaged section that needs inspection.", "Old Palasia", 22.7231, 75.8870, 2, 2, "Pending", 0),
]


# Add enough varied, fictional entries to make the dashboard feel populated.
# The first 24 records above are hand-written examples; these add another 96.
MORE_AREAS = [
    ("Vijay Nagar", 22.7533, 75.8937), ("Scheme 78", 22.7418, 75.9030),
    ("New Palasia", 22.7259, 75.8812), ("Bhawarkua", 22.6898, 75.8665),
    ("Rau Circle", 22.6395, 75.8067), ("LIG Colony", 22.7391, 75.8911),
    ("Annapurna", 22.6815, 75.8472), ("Sudama Nagar", 22.6819, 75.8328),
    ("Geeta Bhawan", 22.7196, 75.8792), ("Chappan Dukan", 22.7277, 75.8874),
    ("Rajendra Nagar", 22.6544, 75.8508), ("MR 10", 22.7654, 75.9082),
    ("Nipania", 22.7539, 75.9264), ("Airport Road", 22.7272, 75.8011),
    ("Silicon City", 22.6289, 75.8171), ("Race Course Road", 22.7272, 75.8797),
    ("Bengali Square", 22.7096, 75.9121), ("Khajrana", 22.7190, 75.9086),
    ("Musakhedi", 22.6810, 75.8841), ("Tilak Nagar", 22.7077, 75.9016),
    ("Old Palasia", 22.7231, 75.8870), ("Gumasta Nagar", 22.6900, 75.8500),
    ("Sudama Nagar Extension", 22.6770, 75.8360), ("Scheme 140", 22.7190, 75.9250),
]
ISSUES = [
    ("Pothole", "A damaged road patch is forcing vehicles to move around it."),
    ("Garbage", "Waste is overflowing near a public collection point and needs pickup."),
    ("Water Leakage", "Water is leaking from a roadside pipe and spreading across the lane."),
    ("Broken Streetlight", "A streetlight is not illuminating the pedestrian area after dusk."),
    ("Drainage", "A blocked drain is causing water to collect along the roadside."),
    ("Unauthorized Hoardings & Banners", "A banner is attached to public infrastructure and may obstruct visibility."),
    ("Other", "A damaged section of public footpath needs inspection and repair."),
]
STATUSES = ["Pending", "In Progress", "Resolved"]
for extra_index in range(96):
    area_index = (extra_index * 5 + 3) % len(MORE_AREAS)
    area, base_lat, base_lng = MORE_AREAS[area_index]
    category, issue_text = ISSUES[(extra_index * 3 + 1) % len(ISSUES)]
    # Small deterministic coordinate offsets keep demo markers visually spread out.
    lat_offset = ((extra_index % 7) - 3) * 0.00055
    lng_offset = (((extra_index // 3) % 7) - 3) * 0.00055
    status = STATUSES[(extra_index * 2 + 1) % len(STATUSES)]
    severity = 2 + (extra_index % 4)
    traffic = 1 + ((extra_index * 3) % 5)
    owner = extra_index % len(DEMO_CITIZENS)
    SAMPLES.append((
        category,
        f"DEMO DATA — {issue_text} Sample reference CP-DEMO-EXTRA-{extra_index + 1:03d}; fictional training entry.",
        area, round(base_lat + lat_offset, 6), round(base_lng + lng_offset, 6),
        severity, traffic, status, owner,
    ))

with app.app_context():
    db = get_db_connection()
    db.execute("CREATE TABLE IF NOT EXISTS demo_seed_log (seed_name TEXT PRIMARY KEY, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)")
    if db.execute("SELECT 1 FROM demo_seed_log WHERE seed_name='indore_demo_v2_120'").fetchone():
        print("Demo records are already present; no changes made.")
        db.close()
        raise SystemExit(0)

    user_ids = {}
    for name, email, password in DEMO_CITIZENS:
        existing = db.execute("SELECT id FROM users WHERE email=?", (email,)).fetchone()
        if existing:
            user_ids[email] = existing["id"]
        else:
            cur = db.execute(
                "INSERT INTO users (name,email,password_hash,role) VALUES (?,?,?,'user')",
                (name, email, generate_password_hash(password)),
            )
            user_ids[email] = cur.lastrowid

    for index, item in enumerate(SAMPLES):
        category, description, location, lat, lng, severity, traffic, status, owner = item
        email = DEMO_CITIZENS[owner][1]
        score = calculate_priority(severity, traffic, 1)
        tracking = f"CP-DEMO-{index+1:04d}"
        cur = db.execute(
            """INSERT INTO complaints
            (category,description,location,latitude,longitude,severity,traffic_impact,
             priority_score,status,report_count,tracking_code,user_id)
            VALUES (?,?,?,?,?,?,?,?,?,1,?,?)""",
            (category, description, location, lat, lng, severity, traffic, score,
             status, tracking, user_ids[email]),
        )
        complaint_id = cur.lastrowid
        db.execute(
            "INSERT INTO status_updates (complaint_id,status,note,updated_by) VALUES (?,?,?,NULL)",
            (complaint_id, status, "Sample record created by the CivicPulse demo data seeder."),
        )
        # Give demo citizens a small, realistic points history for verified/resolved samples.
        if status in ("In Progress", "Resolved"):
            db.execute(
                "INSERT OR IGNORE INTO reward_transactions (user_id,complaint_id,points,reason,event_key) VALUES (?,?,?,?,?)",
                (user_ids[email], complaint_id, 20, "Demo report verified by admin", f"demo:{complaint_id}:verified"),
            )
        if status == "Resolved":
            db.execute(
                "INSERT OR IGNORE INTO reward_transactions (user_id,complaint_id,points,reason,event_key) VALUES (?,?,?,?,?)",
                (user_ids[email], complaint_id, 50, "Demo issue marked resolved", f"demo:{complaint_id}:resolved"),
            )

    db.execute("INSERT INTO demo_seed_log (seed_name) VALUES ('indore_demo_v2_120')")
    db.commit()
    db.close()
    print(f"Added {len(SAMPLES)} clearly labelled demo reports and 3 demo citizen accounts.")
    print("Demo citizen passwords: DemoCitizen@123")
