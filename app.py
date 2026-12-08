"""CampusEase – AI-Powered Smart Campus Assistant (Flask Application)."""

from __future__ import annotations

import os
from functools import wraps
from typing import Any, Callable

from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request, session

from backend.ai_assistant import CampusAIAssistant
from backend.db import CAMPUS_RULES, Database

load_dotenv()

app = Flask(__name__, template_folder="templates", static_folder="static")
app.secret_key = os.getenv("FLASK_SECRET_KEY", "campusease-dev-secret-key-2026")
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

db = Database()
ai_assistant = CampusAIAssistant(db)


def current_user() -> dict[str, Any] | None:
    uid = session.get("user_id")
    if not uid:
        return None
    user = db.get_user_by_id(uid)
    if not user:
        session.pop("user_id", None)
    return user


def login_required(fn: Callable[..., Any]) -> Callable[..., Any]:
    @wraps(fn)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        user = current_user()
        if not user:
            return jsonify({"error": "Authentication required. Please sign in first."}), 401
        return fn(*args, user=user, **kwargs)

    return wrapper


def admin_required(fn: Callable[..., Any]) -> Callable[..., Any]:
    @wraps(fn)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        user = current_user()
        if not user:
            return jsonify({"error": "Authentication required."}), 401
        if user.get("role") != "admin":
            return jsonify({"error": "Admin privileges required."}), 403
        return fn(*args, user=user, **kwargs)

    return wrapper


# ---------- Page Route ----------
@app.get("/")
def index() -> str:
    return render_template("index.html")


# ---------- System Status ----------
@app.get("/api/system/status")
def system_status() -> Any:
    maps_key = os.getenv("GOOGLE_MAPS_API_KEY", "").strip()
    gemini_live = ai_assistant.is_gemini_configured()
    return jsonify(
        {
            "database_mode": db.mode,
            "gemini_live": gemini_live,
            "gemini_model": os.getenv("GEMINI_MODEL", "gemini-2.5-flash") if gemini_live else "campusease-grounded",
            "google_maps_live": bool(maps_key and not maps_key.startswith("your-")),
            "google_maps_api_key": maps_key if (maps_key and not maps_key.startswith("your-")) else "",
            "rules": CAMPUS_RULES,
        }
    )


# ---------- Auth & Profile Routes ----------
@app.post("/api/auth/register")
def register() -> Any:
    data = request.get_json(silent=True) or {}
    name = (data.get("name") or "").strip()
    email = (data.get("email") or "").strip()
    password = data.get("password") or ""
    student_id = (data.get("student_id") or "").strip()
    department = (data.get("department") or "").strip()
    year = (data.get("year") or "").strip()

    if len(name) < 2:
        return jsonify({"error": "Full name must be at least 2 characters."}), 400
    if "@" not in email or "." not in email:
        return jsonify({"error": "Please enter a valid college email address."}), 400
    if len(password) < 6:
        return jsonify({"error": "Password must be at least 6 characters."}), 400

    user, err = db.register_user(name, email, password, student_id, department, year)
    if err or not user:
        return jsonify({"error": err or "Registration failed."}), 409

    session["user_id"] = user["id"]
    return jsonify({"user": user, "message": "Account created successfully!"}), 201


@app.post("/api/auth/login")
def login() -> Any:
    data = request.get_json(silent=True) or {}
    email = (data.get("email") or "").strip()
    password = data.get("password") or ""
    if not email or not password:
        return jsonify({"error": "Email and password are required."}), 400

    user = db.authenticate_user(email, password)
    if not user:
        return jsonify({"error": "Invalid email or password."}), 401

    session["user_id"] = user["id"]
    return jsonify({"user": user, "message": f"Welcome back, {user['name']}!"})


@app.post("/api/auth/logout")
def logout() -> Any:
    session.pop("user_id", None)
    return jsonify({"message": "Signed out successfully."})


@app.get("/api/auth/me")
def me() -> Any:
    return jsonify({"user": current_user()})


@app.put("/api/auth/profile")
@login_required
def update_profile(user: dict[str, Any]) -> Any:
    data = request.get_json(silent=True) or {}
    name = (data.get("name") or user["name"]).strip()
    department = (data.get("department") or user["department"]).strip()
    year = (data.get("year") or user["year"]).strip()
    phone = (data.get("phone") or user.get("phone", "")).strip()
    if len(name) < 2:
        return jsonify({"error": "Name cannot be shorter than 2 characters."}), 400
    updated = db.update_profile(user["id"], name, department, year, phone)
    return jsonify({"user": updated, "message": "Profile updated."})


# ---------- AI Campus Assistant ----------
@app.post("/api/ai/chat")
def ai_chat() -> Any:
    data = request.get_json(silent=True) or {}
    message = (data.get("message") or "").strip()
    history = data.get("history") or []
    if not message:
        return jsonify({"error": "Please provide a message."}), 400
    if len(message) > 2000:
        return jsonify({"error": "Message is too long (max 2000 characters)."}), 400

    result = ai_assistant.ask(message, history=history, user=current_user())
    return jsonify(result)


# ---------- Smart Library Seat Finder ----------
@app.get("/api/library/seats")
def library_seats() -> Any:
    return jsonify(db.get_library_seats())


@app.get("/api/library/my-bookings")
@login_required
def my_bookings(user: dict[str, Any]) -> Any:
    return jsonify({"bookings": db.get_user_bookings(user["id"])})


@app.post("/api/library/book")
@login_required
def book_seat(user: dict[str, Any]) -> Any:
    data = request.get_json(silent=True) or {}
    seat_id = (data.get("seat_id") or "").strip()
    duration_hours = data.get("duration_hours", 2)
    if not seat_id:
        return jsonify({"error": "seat_id is required."}), 400
    try:
        hours_int = int(duration_hours)
    except (TypeError, ValueError):
        return jsonify({"error": "duration_hours must be an integer."}), 400

    booking, err = db.book_library_seat(seat_id, user, hours_int)
    if err:
        return jsonify({"error": err}), 400
    return jsonify({"booking": booking, "message": f"Seat {booking['seat_number']} reserved!", "library": db.get_library_seats()}), 201


@app.post("/api/library/cancel")
@login_required
def cancel_seat(user: dict[str, Any]) -> Any:
    data = request.get_json(silent=True) or {}
    seat_id = (data.get("seat_id") or "").strip()
    if not seat_id:
        return jsonify({"error": "seat_id is required."}), 400
    ok, msg = db.cancel_library_seat(seat_id, user, force_admin=False)
    if not ok:
        return jsonify({"error": msg}), 400
    return jsonify({"message": msg, "library": db.get_library_seats()})


# ---------- Smart Canteen Queue Management ----------
@app.get("/api/canteen/status")
def canteen_status() -> Any:
    status = db.get_canteen_status()
    # Expose live queue summary without leaking full order lists unless needed
    return jsonify(
        {
            "queue_length": status["queue_length"],
            "ready_count": status["ready_count"],
            "estimated_wait_mins": status["estimated_wait_mins"],
            "crowd_level": status["crowd_level"],
            "active_orders": status["active_orders"],
        }
    )


@app.get("/api/canteen/menu")
def canteen_menu() -> Any:
    return jsonify({"menu": db.get_canteen_menu()})


@app.get("/api/canteen/my-orders")
@login_required
def my_orders(user: dict[str, Any]) -> Any:
    return jsonify({"orders": db.get_user_orders(user["id"])})


@app.post("/api/canteen/orders")
@login_required
def place_order(user: dict[str, Any]) -> Any:
    data = request.get_json(silent=True) or {}
    items = data.get("items") or []
    notes = data.get("notes") or ""
    order, err = db.place_canteen_order(user, items, notes)
    if err:
        return jsonify({"error": err}), 400
    return jsonify({"order": order, "message": f"Order {order['pickup_code']} placed in queue!"}), 201


@app.post("/api/canteen/orders/<order_id>/cancel")
@login_required
def cancel_order(order_id: str, user: dict[str, Any]) -> Any:
    ok, msg = db.update_order_status(order_id, "cancelled", user_id=user["id"], is_admin=False)
    if not ok:
        return jsonify({"error": msg}), 400
    return jsonify({"message": msg})


# ---------- Smart Campus Navigation ----------
@app.get("/api/campus/locations")
def campus_locations() -> Any:
    return jsonify({"locations": db.get_locations()})


@app.get("/api/campus/directions")
def campus_directions() -> Any:
    from_id = (request.args.get("from") or "").strip()
    to_id = (request.args.get("to") or "").strip()
    if not from_id or not to_id:
        return jsonify({"error": "Both 'from' and 'to' location IDs are required."}), 400
    route = db.get_directions(from_id, to_id)
    if not route:
        return jsonify({"error": "Selected origin or destination was not found."}), 404
    return jsonify(route)


# ---------- Announcements ----------
@app.get("/api/announcements")
def list_announcements() -> Any:
    return jsonify({"announcements": db.get_announcements()})


# ---------- Admin Console Routes ----------
@app.post("/api/admin/library/seats/<seat_id>/status")
@admin_required
def admin_seat_status(seat_id: str, user: dict[str, Any]) -> Any:
    data = request.get_json(silent=True) or {}
    status = (data.get("status") or "").strip()
    ok, msg = db.admin_set_seat_status(seat_id, status)
    if not ok:
        return jsonify({"error": msg}), 400
    return jsonify({"message": msg, "library": db.get_library_seats()})


@app.get("/api/admin/canteen/orders")
@admin_required
def admin_canteen_orders(user: dict[str, Any]) -> Any:
    return jsonify({"orders": db.get_canteen_status()["all_orders"]})


@app.patch("/api/admin/canteen/orders/<order_id>")
@admin_required
def admin_update_order(order_id: str, user: dict[str, Any]) -> Any:
    data = request.get_json(silent=True) or {}
    status = (data.get("status") or "").strip()
    ok, msg = db.update_order_status(order_id, status, is_admin=True)
    if not ok:
        return jsonify({"error": msg}), 400
    return jsonify({"message": msg})


@app.post("/api/admin/announcements")
@admin_required
def admin_create_announcement(user: dict[str, Any]) -> Any:
    data = request.get_json(silent=True) or {}
    title = (data.get("title") or "").strip()
    content = (data.get("content") or "").strip()
    if len(title) < 3 or len(content) < 5:
        return jsonify({"error": "Title and content are required."}), 400
    ann = db.create_announcement(
        title=title,
        category=data.get("category") or "Campus Update",
        content=content,
        event_date=data.get("event_date") or "Upcoming",
        location=data.get("location") or "Main Campus",
        is_pinned=bool(data.get("is_pinned", False)),
    )
    return jsonify({"announcement": ann, "message": "Announcement published!"}), 201


@app.delete("/api/admin/announcements/<ann_id>")
@admin_required
def admin_delete_announcement(ann_id: str, user: dict[str, Any]) -> Any:
    if not db.delete_announcement(ann_id):
        return jsonify({"error": "Announcement not found."}), 404
    return jsonify({"message": "Announcement removed."})


@app.post("/api/admin/locations")
@admin_required
def admin_add_location(user: dict[str, Any]) -> Any:
    data = request.get_json(silent=True) or {}
    loc, err = db.add_location(data)
    if err:
        return jsonify({"error": err}), 400
    return jsonify({"location": loc, "message": f"Location '{loc['name']}' added!"}), 201


@app.post("/api/admin/demo/reset")
@admin_required
def admin_reset_demo(user: dict[str, Any]) -> Any:
    db.reset_demo_data()
    return jsonify({"message": "Sample library seats and canteen queue reset to initial demo state."})


# ---------- Error Handlers ----------
@app.errorhandler(404)
def handle_404(err: Any) -> Any:
    if request.path.startswith("/api/"):
        return jsonify({"error": "API endpoint not found."}), 404
    return render_template("index.html"), 200


@app.errorhandler(500)
def handle_500(err: Any) -> Any:
    return jsonify({"error": "Internal server error. Please try again."}), 500


if __name__ == "__main__":
    port = int(os.getenv("PORT", "5000"))
    debug = os.getenv("FLASK_DEBUG", "1") == "1"
    app.run(host="127.0.0.1", port=port, debug=debug)
