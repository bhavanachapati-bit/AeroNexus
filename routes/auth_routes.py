"""Authentication, registration, session management, and admin RBAC routes."""

import json

from flask import Blueprint, flash, jsonify, redirect, render_template, request, session, url_for

from database import db
from database.seed import seed_database
from models.disruption import AuditLog
from models.user import User
from utils.auth import get_current_user, login_required, role_required

auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/login", methods=["GET", "POST"])
def login_page():
    """Authenticate user via session cookie or JSON API."""
    if request.method == "GET":
        if get_current_user():
            return redirect(url_for("dashboard.index"))
        return render_template("login.html")

    data = request.get_json(silent=True) if request.is_json else request.form
    username = (data.get("username") or "").strip()
    password = data.get("password") or ""

    user = User.query.filter_by(username=username).first()
    if not user or not user.check_password(password) or not user.is_active:
        if request.is_json:
            return jsonify({"error": "Invalid credentials or inactive account"}), 401
        flash("Invalid username or password.", "danger")
        return render_template("login.html"), 401

    session["user_id"] = user.id
    session["role"] = user.role
    session["username"] = user.username

    db.session.add(
        AuditLog(
            event_type="USER_LOGIN",
            actor=user.username,
            airport_code=user.assigned_airport,
            details_json=json.dumps({"role": user.role}),
        )
    )
    db.session.commit()

    if request.is_json:
        return jsonify({"message": "Login successful", "user": user.to_dict()}), 200
    next_url = request.args.get("next") or url_for("dashboard.index")
    return redirect(next_url)


@auth_bp.route("/register", methods=["GET", "POST"])
def register_page():
    """Register a new airport operator account."""
    if request.method == "GET":
        return render_template("register.html")

    data = request.get_json(silent=True) if request.is_json else request.form
    username = (data.get("username") or "").strip()
    email = (data.get("email") or "").strip().lower()
    full_name = (data.get("full_name") or "").strip()
    password = data.get("password") or ""
    assigned_airport = (data.get("assigned_airport") or "HYD").upper()

    if not username or not email or not full_name or len(password) < 6:
        msg = "All fields are required and password must be at least 6 characters."
        if request.is_json:
            return jsonify({"error": msg}), 400
        flash(msg, "danger")
        return render_template("register.html"), 400

    if assigned_airport not in {"HYD", "BOM", "VTZ", "ALL"}:
        assigned_airport = "HYD"

    if User.query.filter((User.username == username) | (User.email == email)).first():
        msg = "Username or email already exists."
        if request.is_json:
            return jsonify({"error": msg}), 409
        flash(msg, "danger")
        return render_template("register.html"), 409

    user = User(
        username=username,
        email=email,
        full_name=full_name,
        role="operator",
        assigned_airport=assigned_airport,
    )
    user.set_password(password)
    db.session.add(user)
    db.session.add(
        AuditLog(
            event_type="USER_REGISTER",
            actor=username,
            airport_code=assigned_airport,
            details_json=json.dumps({"role": "operator"}),
        )
    )
    db.session.commit()

    if request.is_json:
        return jsonify({"message": "Account created", "user": user.to_dict()}), 201
    flash("Registration successful. Please sign in.", "success")
    return redirect(url_for("auth.login_page"))


@auth_bp.route("/logout")
def logout():
    """Clear active user session."""
    session.clear()
    return redirect(url_for("auth.login_page"))


@auth_bp.route("/admin")
@role_required("admin")
def admin_page():
    """Render Admin Control & RBAC page."""
    users = User.query.order_by(User.created_at.desc()).all()
    logs = AuditLog.query.order_by(AuditLog.created_at.desc()).limit(30).all()
    return render_template(
        "admin.html",
        current_user=get_current_user(),
        users=users,
        audit_logs=logs,
    )


@auth_bp.route("/api/auth/me")
@login_required
def current_user_api():
    """Return current authenticated user metadata."""
    user = get_current_user()
    return jsonify({"user": user.to_dict()})


@auth_bp.route("/api/admin/users", methods=["GET"])
@role_required("admin")
def list_users_api():
    """List all users (Admin only)."""
    users = User.query.order_by(User.id.asc()).all()
    return jsonify({"users": [u.to_dict() for u in users]})


@auth_bp.route("/api/admin/users/<int:user_id>/role", methods=["POST"])
@role_required("admin")
def update_user_role_api(user_id: int):
    """Toggle user role or active state (Admin only)."""
    user = User.query.get_or_404(user_id)
    data = request.get_json(silent=True) or {}
    if "role" in data and data["role"] in {"admin", "operator"}:
        user.role = data["role"]
    if "is_active" in data:
        user.is_active = bool(data["is_active"])
    if "assigned_airport" in data and data["assigned_airport"] in {"HYD", "BOM", "VTZ", "ALL"}:
        user.assigned_airport = data["assigned_airport"]
    db.session.commit()
    return jsonify({"message": "User updated", "user": user.to_dict()})


@auth_bp.route("/api/admin/reset-seed", methods=["POST"])
@role_required("admin")
def reset_seed_api():
    """Reset digital twin database back to clean demo seed (Admin only)."""
    result = seed_database(force=True)
    return jsonify({"message": "Digital twin dataset reset.", **result})
