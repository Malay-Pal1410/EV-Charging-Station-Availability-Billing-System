import os
from datetime import datetime

from flask import Flask, redirect, render_template, request, url_for
import mysql.connector
from mysql.connector import Error


app = Flask(__name__)


def load_env_file(file_name=".env"):
    env_path = os.path.join(os.path.dirname(__file__), file_name)
    if not os.path.exists(env_path):
        return

    with open(env_path, "r", encoding="utf-8") as env_file:
        for raw_line in env_file:
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue

            key, value = line.split("=", 1)
            key = key.strip()
            value = value.strip().strip('"').strip("'")

            if key and key not in os.environ:
                os.environ[key] = value


load_env_file()

DB_CONFIG = {
    "host": os.getenv("DB_HOST", "localhost"),
    "user": os.getenv("DB_USER", "root"),
    "password": os.getenv("DB_PASSWORD", ""),
    "database": os.getenv("DB_NAME", "ev_charging_system"),
    "port": int(os.getenv("DB_PORT", "3306")),
}


def run_query(query, params=None, *, fetchone=False, commit=False):
    connection = None
    cursor = None
    try:
        connection = mysql.connector.connect(**DB_CONFIG)
        cursor = connection.cursor(dictionary=True)
        cursor.execute(query, params or ())

        if commit:
            connection.commit()
            return cursor.lastrowid

        if fetchone:
            return cursor.fetchone()

        return cursor.fetchall()
    finally:
        if cursor is not None:
            cursor.close()
        if connection is not None and connection.is_connected():
            connection.close()


def fetch_count(table_name):
    row = run_query(f"SELECT COUNT(*) AS total FROM {table_name}", fetchone=True)
    return row["total"] if row else 0


def get_columns(rows, fallback_columns):
    return list(rows[0].keys()) if rows else fallback_columns


def format_booking_time(raw_value):
    try:
        parsed = datetime.fromisoformat(raw_value.replace("Z", "+00:00"))
    except ValueError:
        return raw_value
    return parsed.strftime("%Y-%m-%d %H:%M:%S")


def get_next_booking_id():
    row = run_query(
        "SELECT COALESCE(MAX(Booking_ID), 0) + 1 AS next_booking_id FROM Booking",
        fetchone=True,
    )
    return row["next_booking_id"] if row else 1


@app.route("/")
def home():
    stats = []
    users = []
    user_columns = ["User_ID", "Name", "Email", "Contact_Number", "Street", "City_ID"]
    recent_bookings = []
    booking_columns = ["Booking_ID", "User_ID", "Station_ID", "Booking_Time"]
    db_error = None

    try:
        stats = [
            {"label": "Registered Users", "value": fetch_count("users")},
            {"label": "Cities Covered", "value": fetch_count("City")},
            {"label": "Charging Stations", "value": fetch_count("Charging_Station")},
            {"label": "Charging Slots", "value": fetch_count("Charging_Slots")},
            {"label": "Bookings Logged", "value": fetch_count("Booking")},
            {"label": "Charging Sessions", "value": fetch_count("Charging_Session")},
            {"label": "Billing Records", "value": fetch_count("Billing")},
        ]
        users = run_query(
            """
            SELECT User_ID, Name, Email, Contact_Number, Street, City_ID
            FROM users
            ORDER BY User_ID
            """
        )
        user_columns = get_columns(users, user_columns)
        recent_bookings = run_query(
            """
            SELECT Booking_ID, User_ID, Station_ID, Booking_Time
            FROM Booking
            ORDER BY Booking_Time DESC
            LIMIT 5
            """
        )
        booking_columns = get_columns(recent_bookings, booking_columns)
    except Error as exc:
        db_error = str(exc)

    return render_template(
        "index.html",
        stats=stats,
        users=users,
        user_columns=user_columns,
        recent_bookings=recent_bookings,
        booking_columns=booking_columns,
        db_error=db_error,
    )


@app.route("/stations")
def stations():
    rows = []
    columns = ["Station_ID", "Station_Name", "Location", "Total_Slots"]
    db_error = None

    try:
        rows = run_query(
            """
            SELECT Station_ID, Station_Name, Location, Total_Slots
            FROM Charging_Station
            ORDER BY Station_ID
            """
        )
        columns = get_columns(rows, columns)
    except Error as exc:
        db_error = str(exc)

    return render_template(
        "stations.html",
        page_title="Charging Stations",
        page_description="Browse the live charging-station records stored in the MySQL database.",
        rows=rows,
        columns=columns,
        row_count=len(rows),
        db_error=db_error,
    )


@app.route("/cities")
def cities():
    rows = []
    columns = ["City_ID", "City_Name", "State"]
    db_error = None

    try:
        rows = run_query(
            """
            SELECT City_ID, City_Name, State
            FROM City
            ORDER BY City_ID
            """
        )
        columns = get_columns(rows, columns)
    except Error as exc:
        db_error = str(exc)

    return render_template(
        "cities.html",
        page_title="Cities",
        page_description="Browse the cities currently linked to your EV charging platform.",
        rows=rows,
        columns=columns,
        row_count=len(rows),
        db_error=db_error,
    )


@app.route("/bookings")
def bookings():
    rows = []
    columns = ["Booking_ID", "User_ID", "Station_ID", "Booking_Time"]
    db_error = None
    status = request.args.get("status")

    try:
        rows = run_query(
            """
            SELECT Booking_ID, User_ID, Station_ID, Booking_Time
            FROM Booking
            ORDER BY Booking_Time DESC
            """
        )
        columns = get_columns(rows, columns)
    except Error as exc:
        db_error = str(exc)

    return render_template(
        "bookings.html",
        page_title="Bookings",
        page_description="Track charging reservations and showcase the booking activity in your database.",
        rows=rows,
        columns=columns,
        row_count=len(rows),
        db_error=db_error,
        success_message="Booking inserted successfully." if status == "created" else None,
    )


@app.route("/slots")
def slots():
    rows = []
    columns = ["Slot_ID", "Station_ID", "Slot_Status"]
    db_error = None

    try:
        rows = run_query(
            """
            SELECT Slot_ID, Station_ID, Slot_Status
            FROM Charging_Slots
            ORDER BY Slot_ID
            """
        )
        columns = get_columns(rows, columns)
    except Error as exc:
        db_error = str(exc)

    return render_template(
        "slots.html",
        page_title="Charging Slots",
        page_description="See every slot in the system along with the station it belongs to and its current availability.",
        rows=rows,
        columns=columns,
        row_count=len(rows),
        db_error=db_error,
    )


@app.route("/sessions")
def sessions():
    rows = []
    columns = ["Session_ID", "Booking_ID", "Start_Time", "End_Time", "Units_Consumed"]
    db_error = None

    try:
        rows = run_query(
            """
            SELECT Session_ID, Booking_ID, Start_Time, End_Time, Units_Consumed
            FROM Charging_Session
            ORDER BY Session_ID
            """
        )
        columns = get_columns(rows, columns)
    except Error as exc:
        db_error = str(exc)

    return render_template(
        "sessions.html",
        page_title="Charging Sessions",
        page_description="Present every charging session with its booking window and units consumed.",
        rows=rows,
        columns=columns,
        row_count=len(rows),
        db_error=db_error,
    )


@app.route("/add_booking")
def add_booking():
    return render_template(
        "add_booking.html",
        form_data={},
        form_error=None,
        db_error=None,
    )


@app.route("/insert_booking", methods=["POST"])
def insert_booking():
    form_data = {
        "user_id": request.form.get("user_id", "").strip(),
        "station_id": request.form.get("station_id", "").strip(),
        "booking_time": request.form.get("booking_time", "").strip(),
    }

    if not all(form_data.values()):
        return render_template(
            "add_booking.html",
            form_data=form_data,
            form_error="Please fill in all three fields before submitting the booking.",
            db_error=None,
        )

    booking_time = format_booking_time(form_data["booking_time"])

    try:
        run_query(
            """
            INSERT INTO Booking (User_ID, Station_ID, Booking_Time)
            VALUES (%s, %s, %s)
            """,
            (form_data["user_id"], form_data["station_id"], booking_time),
            commit=True,
        )
    except Error as exc:
        if getattr(exc, "errno", None) == 1364:
            try:
                booking_id = get_next_booking_id()
                run_query(
                    """
                    INSERT INTO Booking (Booking_ID, User_ID, Station_ID, Booking_Time)
                    VALUES (%s, %s, %s, %s)
                    """,
                    (booking_id, form_data["user_id"], form_data["station_id"], booking_time),
                    commit=True,
                )
            except Error as inner_exc:
                return render_template(
                    "add_booking.html",
                    form_data=form_data,
                    form_error="The booking could not be saved.",
                    db_error=str(inner_exc),
                )
        else:
            return render_template(
                "add_booking.html",
                form_data=form_data,
                form_error="The booking could not be saved.",
                db_error=str(exc),
            )

    return redirect(url_for("bookings", status="created"))


@app.route("/billing")
def billing():
    rows = []
    columns = ["Bill_ID", "Session_ID", "Price_Per_Unit", "Total_Bill", "Payment_Status"]
    db_error = None

    try:
        rows = run_query(
            """
            SELECT Bill_ID, Session_ID, Price_Per_Unit, Total_Bill, Payment_Status
            FROM Billing
            ORDER BY Bill_ID
            """
        )
        columns = get_columns(rows, columns)
    except Error as exc:
        db_error = str(exc)

    return render_template(
        "billing.html",
        page_title="Billing",
        page_description="Present the billing records tied to EV charging sessions and payment status.",
        rows=rows,
        columns=columns,
        row_count=len(rows),
        db_error=db_error,
    )


if __name__ == "__main__":
    app.run(debug=True, port=5000)
