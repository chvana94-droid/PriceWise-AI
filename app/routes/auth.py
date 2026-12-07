"""Authentication and user profile routes (implemented in Stage 7)."""

from flask import Blueprint, render_template

auth_bp = Blueprint("auth", __name__, url_prefix="/auth")


@auth_bp.route("/login")
def login():
    """User login page (implemented in Stage 7)."""
    return render_template(
        "coming_soon.html",
        page_title="Sign In",
        target_stage="Stage 7",
        description=(
            "Secure login with Werkzeug password hashing, CSRF protection, "
            "and personal wishlist/alert access."
        ),
    )


@auth_bp.route("/register")
def register():
    """User registration page (implemented in Stage 7)."""
    return render_template(
        "coming_soon.html",
        page_title="Create Account",
        target_stage="Stage 7",
        description=(
            "Register a personal PriceWise AI account to track INR target prices "
            "and receive email alerts."
        ),
    )


@auth_bp.route("/logout")
def logout():
    """User logout placeholder (implemented in Stage 7)."""
    return render_template(
        "coming_soon.html",
        page_title="Sign Out",
        target_stage="Stage 7",
        description="Session sign-out will become active alongside user accounts in Stage 7.",
    )


@auth_bp.route("/profile")
def profile():
    """User profile page (implemented in Stage 7)."""
    return render_template(
        "coming_soon.html",
        page_title="User Profile",
        target_stage="Stage 7",
        description=(
            "Manage your name, email preferences, password, tracked products, "
            "and test SMTP email delivery."
        ),
    )
