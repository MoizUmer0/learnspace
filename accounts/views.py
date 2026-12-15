import json
import logging

from django.conf import settings
from django.contrib import messages
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from learnspace.store import get_store, now

from . import firebase as fb
from .auth import ROLES, login, logout

logger = logging.getLogger(__name__)

INTERESTS = {"web-dev", "ui-ux", "python", "data", "other"}


def _safe_next(request, target=None):
    target = target or request.POST.get("next") or request.GET.get("next")
    if target and url_has_allowed_host_and_scheme(
        target, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        return target
    return None


def home_for(user):
    """Where someone lands after signing in."""
    if getattr(user, "is_staff", False):
        return reverse("admin_panel:overview")
    return reverse("teach:dashboard") if getattr(user, "is_teacher", False) else reverse("courses:dashboard")


def _sign_in_page(request, template):
    if request.user.is_authenticated:
        return redirect(home_for(request.user))
    error = None
    if not settings.FIREBASE_ENABLED:
        error = "Sign-in isn't set up yet: the Firebase files are missing on the server."
    elif request.method == "POST":
        # The Firebase script on the page handles the form.
        error = "Please enable JavaScript to sign in."
    form = {"non_field_errors": [error] if error else []}
    role = request.GET.get("role") if request.GET.get("role") in ROLES else "student"
    return render(request, template, {"form": form, "next": _safe_next(request) or "", "role": role})


def register(request):
    return _sign_in_page(request, "accounts/register.html")


def login_view(request):
    return _sign_in_page(request, "accounts/login.html")


@require_POST
def logout_view(request):
    logout(request)
    messages.info(request, "You've been signed out.")
    return redirect("pages:home")


def _json_error(message, status=400):
    return JsonResponse({"ok": False, "error": message}, status=status)


@require_POST
def firebase_session(request):
    """Turns a Firebase ID token from the browser into a site sign-in.

    The browser signs in with Firebase (email and password, or Google), then
    posts the ID token here. We check it with the Firebase Admin SDK, create
    or update the person's profile in Firestore, and start the session.
    """
    if not settings.FIREBASE_ENABLED:
        return _json_error("Firebase sign-in is not set up on this server.", 404)
    try:
        payload = json.loads(request.body or b"{}")
    except ValueError:
        return _json_error("The request could not be read.")

    try:
        claims = fb.verify_id_token(payload.get("idToken", ""))
    except Exception:  # Any problem with the token means no sign-in.
        logger.info("Rejected a Firebase ID token", exc_info=True)
        return _json_error("Your sign-in could not be confirmed. Please try again.", 401)

    uid = claims["uid"]
    email = (claims.get("email") or "").strip().lower()
    if not email:
        return _json_error("This account has no email address, so it can't be used here.")

    chosen_role = payload.get("role")
    if chosen_role not in ROLES:
        chosen_role = None

    store = get_store()
    profile = store.get_user(uid)
    if payload.get("admin") and not (profile and profile.get("is_staff") and profile.get("is_active", True)):
        # The admin sign-in page only lets admins in, and never creates accounts.
        return _json_error("This account isn't an admin. Sign in with an admin account.", 403)
    created = profile is None
    if created:
        first = (payload.get("firstName") or "").strip()[:150]
        last = (payload.get("lastName") or "").strip()[:150]
        if not first and not last and claims.get("name"):
            first, _, last = claims["name"].partition(" ")
        interest = payload.get("interest")
        if interest not in INTERESTS:
            interest = "other"
        profile = {
            "email": email, "first_name": first, "last_name": last, "interest": interest,
            "role": chosen_role or "student", "is_active": True, "is_staff": False,
        }
        if profile["role"] == "teacher":
            profile["teacher_approved"] = False  # An admin approves new teachers.
        store.create_user(uid, profile)
    else:
        if not profile.get("is_active", True):
            return _json_error("This account has been turned off. Please contact us.", 403)
        role = profile.get("role") if profile.get("role") in ROLES else "student"
        if chosen_role and chosen_role != role and not profile.get("is_staff"):
            other = "Teacher" if role == "teacher" else "Student"
            return _json_error(
                f"This is a {role} account. Move the slider to {other} and sign in again.", 403
            )
        if profile.get("email") != email:
            store.save_user_profile(uid, {"email": email})

    login(request, uid, remember=bool(payload.get("remember")))
    store.save_user_profile(uid, {"last_login": now()})

    if profile.get("is_staff"):
        landing = reverse("admin_panel:overview")
    elif profile.get("role") == "teacher":
        landing = reverse("teach:dashboard")
    else:
        landing = reverse("courses:dashboard")
    target = _safe_next(request, payload.get("next")) or landing
    name = profile.get("first_name") or email
    if created and profile["role"] == "teacher":
        messages.success(request, f"Welcome to LearnSpace, {name}! An admin will approve your teacher account soon.")
    elif created:
        messages.success(request, f"Welcome to LearnSpace, {name}! Your account is ready.")
    else:
        messages.success(request, f"Welcome back, {name}!")
    return JsonResponse({"ok": True, "redirect": target})


def firebase_password_reset(request):
    return render(request, "accounts/firebase_password_reset.html")
