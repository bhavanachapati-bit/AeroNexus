"""Authentication and role-based access control decorators."""

from functools import wraps

from flask import jsonify, redirect, request, session, url_for

from database import db
from models.user import User


def get_current_user() -> User | None:
    """Return the logged-in User object from session, if valid."""
    user_id = session.get("user_id")
    if not user_id:
        return None
    return db.session.get(User, user_id)


def login_required(fn):
    """Require an authenticated session for HTML pages or API endpoints."""

    @wraps(fn)
    def wrapper(*args, **kwargs):
        user = get_current_user()
        if not user or not user.is_active:
            if request.path.startswith("/api/"):
                return jsonify({"error": "Authentication required"}), 401
            return redirect(url_for("auth.login_page", next=request.path))
        return fn(*args, **kwargs)

    return wrapper


def role_required(*allowed_roles: str):
    """Require that the authenticated user has one of the specified roles."""

    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            user = get_current_user()
            if not user or not user.is_active:
                if request.path.startswith("/api/"):
                    return jsonify({"error": "Authentication required"}), 401
                return redirect(url_for("auth.login_page", next=request.path))
            if user.role not in allowed_roles:
                if request.path.startswith("/api/"):
                    return jsonify(
                        {
                            "error": "Forbidden: insufficient role permissions",
                            "required_roles": list(allowed_roles),
                            "current_role": user.role,
                        }
                    ), 403
                return redirect(url_for("dashboard.index"))
            return fn(*args, **kwargs)

        return wrapper

    return decorator
