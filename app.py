"""CivicPulse: civic issue reporting and prioritisation prototype."""

import math
import os
import sqlite3
import uuid

from flask import (
    Flask,
    flash,
    jsonify,
    redirect,
    render_template,
    session,
    request,
    send_from_directory,
    url_for,
)
from werkzeug.utils import secure_filename
from werkzeug.security import check_password_hash, generate_password_hash


# -----------------------------------------------------------------------------
# Application configuration
# -----------------------------------------------------------------------------

app = Flask(__name__)
app.secret_key = os.environ.get("CIVICPULSE_SECRET", "replace-this-secret")
app.config["UPLOAD_FOLDER"] = os.path.join(app.root_path, "uploads")
app.config["DATABASE"] = os.path.join(app.root_path, "civicpulse.db")
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024

os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

CATEGORIES = [
    "Pothole",
    "Garbage",
    "Water Leakage",
    "Broken Streetlight",
    "Drainage",
    "Unauthorized Hoardings & Banners",
    "Other",
]
STATUSES = ["Pending", "In Progress", "Resolved"]
ALLOWED_IMAGE_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}


# -----------------------------------------------------------------------------
# Database helpers
# -----------------------------------------------------------------------------

def get_db_connection():
    """Open a SQLite connection and return rows as dictionary-like objects."""
    connection = sqlite3.connect(app.config["DATABASE"])
    connection.row_factory = sqlite3.Row
    return connection


def create_database():
    """Create the complaints table and add fields introduced in newer versions."""
    connection = get_db_connection()

    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS complaints (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            category TEXT NOT NULL,
            description TEXT NOT NULL,
            location TEXT NOT NULL,
            image_path TEXT,
            status TEXT DEFAULT 'Pending',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """
    )

    existing_columns = {
        row["name"]
        for row in connection.execute("PRAGMA table_info(complaints)")
    }
    new_columns = {
        "latitude": "REAL",
        "longitude": "REAL",
        "duplicate_of": "INTEGER",
        "report_count": "INTEGER DEFAULT 1",
        "severity": "INTEGER DEFAULT 3",
        "traffic_impact": "INTEGER DEFAULT 1",
        "priority_score": "INTEGER DEFAULT 0",
        "tracking_code": "TEXT",
        "ai_recommendation": "TEXT",
        "user_id": "INTEGER",
    }

    for column_name, column_type in new_columns.items():
        if column_name not in existing_columns:
            connection.execute(
                f"ALTER TABLE complaints ADD COLUMN {column_name} {column_type}"
            )

    connection.execute(
        """CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'user',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )"""
    )
    connection.execute(
        """CREATE TABLE IF NOT EXISTS status_updates (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            complaint_id INTEGER NOT NULL,
            status TEXT NOT NULL,
            note TEXT,
            updated_by INTEGER,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(complaint_id) REFERENCES complaints(id)
        )"""
    )
    connection.execute(
        """CREATE TABLE IF NOT EXISTS reward_transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            complaint_id INTEGER,
            points INTEGER NOT NULL,
            reason TEXT NOT NULL,
            event_key TEXT NOT NULL UNIQUE,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(user_id) REFERENCES users(id),
            FOREIGN KEY(complaint_id) REFERENCES complaints(id)
        )"""
    )
    connection.execute(
        """CREATE TABLE IF NOT EXISTS reward_redemptions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            reward_name TEXT NOT NULL,
            points_spent INTEGER NOT NULL,
            coupon_code TEXT NOT NULL UNIQUE,
            status TEXT NOT NULL DEFAULT 'DEMO ONLY',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(user_id) REFERENCES users(id)
        )"""
    )

    # Create a starter administrator once. Change these credentials before deployment.
    admin_email = os.environ.get("CIVICPULSE_ADMIN_EMAIL", "admin@civicpulse.local").lower()
    admin_password = os.environ.get("CIVICPULSE_ADMIN_PASSWORD", "Admin@12345")
    existing_admin = connection.execute(
        "SELECT id FROM users WHERE email = ?", (admin_email,)
    ).fetchone()
    if not existing_admin:
        connection.execute(
            "INSERT INTO users (name, email, password_hash, role) VALUES (?, ?, ?, 'admin')",
            ("CivicPulse Administrator", admin_email, generate_password_hash(admin_password)),
        )

    connection.commit()
    connection.close()


def is_allowed_image(filename):
    """Check whether an uploaded filename has an allowed extension."""
    return (
        "." in filename
        and filename.rsplit(".", 1)[1].lower() in ALLOWED_IMAGE_EXTENSIONS
    )


# -----------------------------------------------------------------------------
# Location and priority calculations
# -----------------------------------------------------------------------------

def calculate_distance_meters(lat1, lon1, lat2, lon2):
    """Calculate the distance between two coordinates using the Haversine formula."""
    earth_radius = 6_371_000
    lat1, lon1, lat2, lon2 = map(
        math.radians, [lat1, lon1, lat2, lon2]
    )

    latitude_difference = lat2 - lat1
    longitude_difference = lon2 - lon1

    value = (
        math.sin(latitude_difference / 2) ** 2
        + math.cos(lat1)
        * math.cos(lat2)
        * math.sin(longitude_difference / 2) ** 2
    )
    return 2 * earth_radius * math.atan2(
        math.sqrt(value), math.sqrt(1 - value)
    )


def calculate_priority(severity, traffic_impact, report_count):
    """Return the prototype priority score for a complaint."""
    return 8 * severity + 6 * traffic_impact + 6 * min(report_count, 5)


# -----------------------------------------------------------------------------
# Rule-based Smart Issue Assistant
# -----------------------------------------------------------------------------

def analyse_description(description):
    """Suggest issue details using keywords (not a trained AI/ML model)."""
    text = (description or "").lower()

    category_keywords = {
        "Pothole": [
            "pothole", "crater", "road hole", "broken road", "road damage"
        ],
        "Garbage": [
            "garbage", "trash", "waste", "rubbish", "litter", "dump"
        ],
        "Water Leakage": [
            "water leak", "leakage", "pipe burst", "broken pipe", "water flowing"
        ],
        "Broken Streetlight": [
            "streetlight", "street light", "lamp post", "no light",
            "light not working"
        ],
        "Drainage": [
            "drain", "sewage", "overflow", "blocked gutter", "waterlogging",
            "manhole"
        ],
        "Unauthorized Hoardings & Banners": [
            "banner", "hoarding", "poster", "political advertisement",
            "illegal advertisement", "electric pole poster"
        ],
    }

    keyword_scores = {
        category: sum(keyword in text for keyword in keywords)
        for category, keywords in category_keywords.items()
    }
    suggested_category = max(keyword_scores, key=keyword_scores.get)
    matching_keywords = keyword_scores[suggested_category]

    if matching_keywords == 0:
        suggested_category = "Other"

    urgent_keywords = [
        "accident", "injury", "dangerous", "exposed wire", "electrocution",
        "collapse", "road blocked", "open manhole"
    ]
    higher_severity_keywords = [
        "major", "severe", "deep", "overflow", "large"
    ]
    traffic_keywords = [
        "traffic", "vehicles", "intersection", "school", "hospital",
        "main road", "accident", "road blocked"
    ]

    if any(keyword in text for keyword in urgent_keywords):
        suggested_severity = 5
    elif any(keyword in text for keyword in higher_severity_keywords):
        suggested_severity = 4
    else:
        suggested_severity = 3

    suggested_traffic_impact = (
        4 if any(keyword in text for keyword in traffic_keywords) else 2
    )

    recommendations = {
        "Pothole": (
            "Inspect the road surface, assess vehicle and pedestrian risk, "
            "then schedule patching or resurfacing."
        ),
        "Garbage": (
            "Arrange a sanitation inspection, remove accumulated waste and "
            "review collection frequency."
        ),
        "Water Leakage": (
            "Inspect the nearby pipeline, isolate the leak if needed and "
            "arrange a repair."
        ),
        "Broken Streetlight": (
            "Inspect the electrical fitting and restore lighting; check "
            "nearby poles for related faults."
        ),
        "Drainage": (
            "Inspect the drain or manhole, clear blockages and check for "
            "flooding risks."
        ),
        "Unauthorized Hoardings & Banners": (
            "Verify the display permission, document the public obstruction and route it "
            "to the municipal advertising or encroachment team for removal."
        ),
        "Other": "Review the report and route it to the appropriate civic department.",
    }

    confidence = min(95, 55 + matching_keywords * 13) if matching_keywords else 40

    return {
        "category": suggested_category,
        "severity": suggested_severity,
        "traffic": suggested_traffic_impact,
        "confidence": confidence,
        "recommendation": recommendations[suggested_category],
        "note": (
            "Keyword-based prototype assistance only. Please review "
            "suggestions before applying."
        ),
    }


# -----------------------------------------------------------------------------
# Website pages and API routes
# -----------------------------------------------------------------------------

@app.route("/")
def home():
    connection = get_db_connection()
    total_reports = connection.execute(
        "SELECT COUNT(*) FROM complaints"
    ).fetchone()[0]
    resolved_reports = connection.execute(
        "SELECT COUNT(*) FROM complaints WHERE status = 'Resolved'"
    ).fetchone()[0]
    connection.close()

    return render_template(
        "index.html",
        total=total_reports,
        resolved=resolved_reports,
    )


@app.route("/analyze", methods=["POST"])
def analyze():
    """Return Smart Issue Assistant suggestions for the supplied description."""
    data = request.get_json(silent=True) or {}
    description = str(data.get("description", ""))[:2000]
    return jsonify(analyse_description(description))


@app.route("/report", methods=["GET", "POST"])
def report():
    if not session.get("user_id"):
        flash("Sign in to submit and manage your civic reports.", "info")
        return redirect(url_for("login", next=url_for("report")))
    if request.method == "GET":
        return render_template("report.html")

    # Read and validate the submitted form fields.
    category = request.form.get("category", "").strip()
    description = request.form.get("description", "").strip()
    location = request.form.get("location", "").strip()
    severity = request.form.get("severity", type=int)
    traffic_impact = request.form.get("traffic_impact", type=int)

    valid_severity = severity is not None and 1 <= severity <= 5
    valid_traffic = traffic_impact is not None and 1 <= traffic_impact <= 5

    if (
        category not in CATEGORIES
        or not description
        or not location
        or not valid_severity
        or not valid_traffic
    ):
        flash("Please complete all fields with valid values.", "error")
        return redirect(url_for("report"))

    # Coordinates are required so the report can be placed on the map.
    try:
        latitude = float(request.form.get("latitude", ""))
        longitude = float(request.form.get("longitude", ""))
        if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
            raise ValueError
    except (ValueError, TypeError):
        flash("Please select a valid location on the map.", "error")
        return redirect(url_for("report"))

    # Save an optional image using a generated filename.
    image_filename = None
    uploaded_image = request.files.get("image")

    if uploaded_image and uploaded_image.filename:
        if not is_allowed_image(uploaded_image.filename):
            flash("Image must be PNG, JPG, JPEG or WEBP.", "error")
            return redirect(url_for("report"))

        extension = secure_filename(uploaded_image.filename).rsplit(".", 1)[1].lower()
        image_filename = f"{uuid.uuid4().hex}.{extension}"
        image_path = os.path.join(app.config["UPLOAD_FOLDER"], image_filename)
        uploaded_image.save(image_path)

    assistant_suggestion = analyse_description(description)
    connection = get_db_connection()
    cursor = connection.cursor()

    # Check for an unresolved report of the same category within 50 metres.
    possible_duplicates = cursor.execute(
        """
        SELECT * FROM complaints
        WHERE category = ?
          AND status != 'Resolved'
          AND latitude IS NOT NULL
          AND longitude IS NOT NULL
        ORDER BY id DESC
        """,
        (category,),
    ).fetchall()

    duplicate_id = None
    for previous_report in possible_duplicates:
        distance = calculate_distance_meters(
            latitude,
            longitude,
            previous_report["latitude"],
            previous_report["longitude"],
        )
        if distance <= 50:
            duplicate_id = previous_report["duplicate_of"] or previous_report["id"]
            break

    tracking_code = f"CP-{uuid.uuid4().hex[:8].upper()}"
    priority_score = calculate_priority(severity, traffic_impact, 1)

    cursor.execute(
        """
        INSERT INTO complaints (
            category, description, location, image_path, latitude, longitude,
            severity, traffic_impact, priority_score, duplicate_of,
            report_count, tracking_code, ai_recommendation, user_id
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?, ?)
        """,
        (
            category,
            description,
            location,
            image_filename,
            latitude,
            longitude,
            severity,
            traffic_impact,
            priority_score,
            duplicate_id,
            tracking_code,
            assistant_suggestion["recommendation"],
            session.get("user_id"),
        ),
    )

    # Add the initial receipt event to the citizen's activity timeline.
    connection.execute(
        "INSERT INTO status_updates (complaint_id, status, note, updated_by) VALUES (?, 'Pending', ?, ?)",
        (cursor.lastrowid, "Report received and added to the civic review queue.", session.get("user_id")),
    )

    # Increase the original report's count when a nearby duplicate is found.
    if duplicate_id:
        cursor.execute(
            "UPDATE complaints SET report_count = report_count + 1 WHERE id = ?",
            (duplicate_id,),
        )
        original_report = cursor.execute(
            """
            SELECT severity, traffic_impact, report_count
            FROM complaints WHERE id = ?
            """,
            (duplicate_id,),
        ).fetchone()
        updated_score = calculate_priority(
            original_report["severity"],
            original_report["traffic_impact"],
            original_report["report_count"],
        )
        cursor.execute(
            "UPDATE complaints SET priority_score = ? WHERE id = ?",
            (updated_score, duplicate_id),
        )

    connection.commit()
    connection.close()

    return redirect(url_for("track", code=tracking_code))


@app.route("/track", methods=["GET", "POST"])
def track():
    tracking_code = request.values.get("code", "").strip().upper()
    complaint = None

    if tracking_code:
        connection = get_db_connection()
        complaint = connection.execute(
            "SELECT * FROM complaints WHERE tracking_code = ?",
            (tracking_code,),
        ).fetchone()
        connection.close()

        if complaint is None:
            flash("Tracking code not found. Check the code and try again.", "error")

    return render_template(
        "track.html",
        complaint=complaint,
        code=tracking_code,
    )


@app.route("/dashboard")
def dashboard():
    if not session.get("user_id"):
        return redirect(url_for("login", next=url_for("dashboard")))
    if session.get("role") != "admin":
        return redirect(url_for("my_reports"))

    connection = get_db_connection()
    complaints = connection.execute(
        """
        SELECT * FROM complaints
        ORDER BY priority_score DESC, created_at DESC
        """
    ).fetchall()
    category_rows = connection.execute(
        "SELECT category, COUNT(*) AS total FROM complaints GROUP BY category"
    ).fetchall()
    status_rows = connection.execute(
        "SELECT status, COUNT(*) AS total FROM complaints GROUP BY status"
    ).fetchall()
    citizen_count = connection.execute(
        "SELECT COUNT(*) FROM users WHERE role = 'user'"
    ).fetchone()[0]

    map_data = [
        {
            "id": row["id"],
            "category": row["category"],
            "description": row["description"],
            "location": row["location"],
            "status": row["status"],
            "priority": row["priority_score"],
            "lat": row["latitude"],
            "lng": row["longitude"],
        }
        for row in complaints
        if row["latitude"] is not None and row["longitude"] is not None
    ]
    connection.close()

    stats = {
        "total": len(complaints),
        "pending": sum(row["status"] == "Pending" for row in complaints),
        "progress": sum(row["status"] == "In Progress" for row in complaints),
        "resolved": sum(row["status"] == "Resolved" for row in complaints),
        "high": sum(
            row["priority_score"] >= 70 and row["status"] != "Resolved"
            for row in complaints
        ),
        "citizens": citizen_count,
    }
    charts = {
        "categories": [
            {"label": row["category"], "value": row["total"]}
            for row in category_rows
        ],
        "statuses": [
            {"label": row["status"], "value": row["total"]}
            for row in status_rows
        ],
    }

    return render_template(
        "dashboard.html",
        complaints=complaints,
        map_data=map_data,
        stats=stats,
        charts=charts,
    )


@app.route("/update_status/<int:complaint_id>", methods=["POST"])
def update_status(complaint_id):
    if session.get("role") != "admin":
        flash("Only administrators can update report statuses.", "error")
        return redirect(url_for("login"))

    status = request.form.get("status")
    if status not in STATUSES:
        flash("Invalid status.", "error")
        return redirect(url_for("dashboard"))

    connection = get_db_connection()
    complaint = connection.execute(
        "SELECT * FROM complaints WHERE id = ?", (complaint_id,)
    ).fetchone()
    if complaint is None:
        connection.close()
        flash("Report not found.", "error")
        return redirect(url_for("dashboard"))

    connection.execute(
        "UPDATE complaints SET status = ? WHERE id = ?", (status, complaint_id)
    )
    connection.execute(
        "INSERT INTO status_updates (complaint_id, status, note, updated_by) VALUES (?, ?, ?, ?)",
        (complaint_id, status, request.form.get("note", "").strip(), session.get("user_id")),
    )

    # The first move into In Progress is treated as admin verification.
    # Unique event keys prevent duplicate rewards if status is changed repeatedly.
    owner_id = complaint["user_id"]
    if owner_id and status in ("In Progress", "Resolved"):
        connection.execute(
            "INSERT OR IGNORE INTO reward_transactions "
            "(user_id, complaint_id, points, reason, event_key) VALUES (?, ?, 20, ?, ?)",
            (owner_id, complaint_id, "Report verified by CivicPulse admin", f"report:{complaint_id}:verified"),
        )
        if complaint["image_path"]:
            connection.execute(
                "INSERT OR IGNORE INTO reward_transactions "
                "(user_id, complaint_id, points, reason, event_key) VALUES (?, ?, 10, ?, ?)",
                (owner_id, complaint_id, "Photo evidence submitted with verified report", f"report:{complaint_id}:photo"),
            )
    if owner_id and status == "Resolved":
        connection.execute(
            "INSERT OR IGNORE INTO reward_transactions "
            "(user_id, complaint_id, points, reason, event_key) VALUES (?, ?, 50, ?, ?)",
            (owner_id, complaint_id, "Issue marked resolved", f"report:{complaint_id}:resolved"),
        )

    connection.commit()
    connection.close()
    flash(f"Report #{complaint_id} updated. Reward points are credited only once per milestone.", "success")
    return redirect(url_for("dashboard"))

# Accounts, citizen portal and administration
# -----------------------------------------------------------------------------

@app.context_processor
def inject_account():
    """Make the signed-in account available to navigation templates."""
    return {"account": session.get("name"), "account_role": session.get("role")}


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()[:80]
        email = request.form.get("email", "").strip().lower()[:120]
        password = request.form.get("password", "")
        if not name or "@" not in email or len(password) < 8:
            flash("Enter your name, a valid email and a password of at least 8 characters.", "error")
            return render_template("auth.html", mode="register")
        connection = get_db_connection()
        try:
            cursor = connection.execute(
                "INSERT INTO users (name, email, password_hash, role) VALUES (?, ?, ?, 'user')",
                (name, email, generate_password_hash(password)),
            )
            connection.commit()
            session.clear()
            session.update({"user_id": cursor.lastrowid, "name": name, "role": "user"})
            flash("Your citizen account is ready. Welcome to CivicPulse!", "success")
            return redirect(url_for("my_reports"))
        except sqlite3.IntegrityError:
            flash("An account with that email already exists. Please sign in.", "error")
        finally:
            connection.close()
    return render_template("auth.html", mode="register")


@app.route("/login", methods=["GET", "POST"])
def login():
    next_page = request.args.get("next") or request.form.get("next")
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        connection = get_db_connection()
        user = connection.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        connection.close()
        if user and check_password_hash(user["password_hash"], password):
            session.clear()
            session.update({"user_id": user["id"], "name": user["name"], "role": user["role"]})
            flash(f"Welcome back, {user['name']}.", "success")
            if next_page and next_page.startswith("/") and not next_page.startswith("//"):
                return redirect(next_page)
            return redirect(url_for("dashboard" if user["role"] == "admin" else "my_reports"))
        flash("Email or password is incorrect.", "error")
    return render_template("auth.html", mode="login", next_page=next_page or "")


@app.route("/logout")
def logout():
    session.clear()
    flash("You have been signed out.", "success")
    return redirect(url_for("home"))


@app.route("/my-reports")
def my_reports():
    if not session.get("user_id"):
        return redirect(url_for("login", next=url_for("my_reports")))
    connection = get_db_connection()
    reports = connection.execute(
        "SELECT * FROM complaints WHERE user_id = ? ORDER BY created_at DESC",
        (session["user_id"],),
    ).fetchall()
    updates = connection.execute(
        """SELECT su.*, c.tracking_code FROM status_updates su
           JOIN complaints c ON c.id = su.complaint_id
           WHERE c.user_id = ? ORDER BY su.created_at DESC LIMIT 12""",
        (session["user_id"],),
    ).fetchall()
    points = connection.execute(
        "SELECT COALESCE(SUM(points), 0) FROM reward_transactions WHERE user_id = ?",
        (session["user_id"],),
    ).fetchone()[0]
    connection.close()
    return render_template("my_reports.html", reports=reports, updates=updates, points=points)


@app.route("/rewards", methods=["GET", "POST"])
def rewards():
    if not session.get("user_id"):
        return redirect(url_for("login", next=url_for("rewards")))

    reward_catalog = [
        {"name": "₹50 Shopping Voucher", "cost": 500, "description": "Sample shopping discount coupon"},
        {"name": "₹100 Food Coupon", "cost": 900, "description": "Sample food-order coupon"},
        {"name": "10% Shopping Discount", "cost": 700, "description": "Sample percentage-off coupon"},
        {"name": "₹100 Movie Voucher", "cost": 1000, "description": "Sample cinema coupon"},
        {"name": "₹200 Shopping Voucher", "cost": 1800, "description": "Sample shopping discount coupon"},
    ]
    connection = get_db_connection()
    if request.method == "POST":
        # Lock the SQLite write transaction before checking the balance.
        connection.execute("BEGIN IMMEDIATE")
        try:
            reward_index = int(request.form.get("reward_index", "-1"))
            if reward_index < 0 or reward_index >= len(reward_catalog):
                raise ValueError
            reward = reward_catalog[reward_index]
        except (ValueError, IndexError):
            connection.close()
            flash("Please choose a valid reward.", "error")
            return redirect(url_for("rewards"))

        balance = connection.execute(
            "SELECT COALESCE(SUM(points), 0) FROM reward_transactions WHERE user_id = ?",
            (session["user_id"],),
        ).fetchone()[0]
        if balance < reward["cost"]:
            connection.close()
            flash("Not enough points for this reward yet.", "error")
            return redirect(url_for("rewards"))

        # Debit and redemption are committed together to prevent partial redemption.
        code = "CP-DEMO-" + uuid.uuid4().hex[:10].upper()
        connection.execute(
            "INSERT INTO reward_transactions (user_id, points, reason, event_key) VALUES (?, ?, ?, ?)",
            (session["user_id"], -reward["cost"], f"Redeemed: {reward['name']}", f"redeem:{code}"),
        )
        connection.execute(
            "INSERT INTO reward_redemptions (user_id, reward_name, points_spent, coupon_code) VALUES (?, ?, ?, ?)",
            (session["user_id"], reward["name"], reward["cost"], code),
        )
        connection.commit()
        flash("Demo coupon generated. It is a project prototype and cannot be used at external merchants.", "success")

    balance = connection.execute(
        "SELECT COALESCE(SUM(points), 0) FROM reward_transactions WHERE user_id = ?",
        (session["user_id"],),
    ).fetchone()[0]
    transactions = connection.execute(
        "SELECT * FROM reward_transactions WHERE user_id = ? ORDER BY created_at DESC, id DESC LIMIT 20",
        (session["user_id"],),
    ).fetchall()
    redemptions = connection.execute(
        "SELECT * FROM reward_redemptions WHERE user_id = ? ORDER BY created_at DESC",
        (session["user_id"],),
    ).fetchall()
    connection.close()
    return render_template("rewards.html", catalog=reward_catalog, balance=balance, transactions=transactions, redemptions=redemptions)


@app.route("/admin")
def admin_home():
    if not session.get("user_id"):
        return redirect(url_for("login", next=url_for("admin_home")))
    if session.get("role") != "admin":
        flash("This area is reserved for CivicPulse administrators.", "error")
        return redirect(url_for("my_reports"))
    return redirect(url_for("dashboard"))


@app.route("/uploads/<filename>")
def uploaded_file(filename):
    return send_from_directory(app.config["UPLOAD_FOLDER"], filename)


# -----------------------------------------------------------------------------
# Start the local development server
# -----------------------------------------------------------------------------

create_database()

if __name__ == "__main__":
    app.run(debug=True)
