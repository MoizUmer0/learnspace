from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login, logout
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .forms import LoginForm, RegisterForm


def _safe_next(request):
    target = request.POST.get("next") or request.GET.get("next")
    if target and url_has_allowed_host_and_scheme(
        target, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        return target
    return None


def register(request):
    if request.user.is_authenticated:
        return redirect("courses:dashboard")
    form = RegisterForm(request.POST or None)
    if request.method == "POST" and settings.FIREBASE_ENABLED:
        # With Firebase on, accounts are created by Firebase in the browser.
        form.add_error(None, "Please enable JavaScript to create your account.")
    elif request.method == "POST" and form.is_valid():
        user = form.save()
        login(request, user, backend="django.contrib.auth.backends.ModelBackend")
        messages.success(request, f"Welcome to LearnSpace, {user.first_name}! Your account is ready.")
        return redirect(_safe_next(request) or "courses:dashboard")
    return render(request, "accounts/register.html", {"form": form, "next": _safe_next(request) or ""})


def login_view(request):
    if request.user.is_authenticated:
        return redirect("courses:dashboard")
    form = LoginForm(request, data=request.POST or None)
    if request.method == "POST" and form.is_valid():
        login(request, form.user)
        if not form.cleaned_data["remember_me"]:
            # Session ends when the browser closes.
            request.session.set_expiry(0)
        messages.success(request, f"Welcome back, {form.user.first_name or form.user.email}!")
        return redirect(_safe_next(request) or "courses:dashboard")
    return render(request, "accounts/login.html", {"form": form, "next": _safe_next(request) or ""})


@require_POST
def logout_view(request):
    logout(request)
    messages.info(request, "You've been signed out.")
    return redirect("pages:home")


# ---------------------------------------------------------------------------
# Firebase sign-in
# ---------------------------------------------------------------------------

import json
import logging

from django.db import transaction
from django.http import JsonResponse
from django.urls import reverse

from . import firebase as fb
from .models import User

logger = logging.getLogger(__name__)


def _json_error(message, status=400):
    return JsonResponse({"ok": False, "error": message}, status=status)


@require_POST
def firebase_session(request):
    """Turns a Firebase ID token from the browser into a Django sign-in.

    The browser signs in with Firebase (email and password, or Google), then
    posts the ID token here. We check it with the Firebase Admin SDK, find or
    create the matching LearnSpace user, and start a normal Django session.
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

    created = False
    with transaction.atomic():
        user = User.objects.select_for_update().filter(firebase_uid=uid).first()
        if user is None:
            existing = User.objects.select_for_update().filter(email__iexact=email).first()
            if existing is not None:
                if existing.firebase_uid and existing.firebase_uid != uid:
                    return _json_error("This email belongs to a different account.", 409)
                # Only link to an existing account when Firebase has confirmed
                # the person owns the email, so nobody can take over an account
                # by signing up in Firebase with someone else's address.
                if not claims.get("email_verified"):
                    return _json_error(
                        "An account with this email already exists. Sign in with Google, "
                        "or verify your email first.",
                        409,
                    )
                existing.firebase_uid = uid
                existing.save(update_fields=["firebase_uid"])
                user = existing
            else:
                first = (payload.get("firstName") or "").strip()[:150]
                last = (payload.get("lastName") or "").strip()[:150]
                if not first and not last and claims.get("name"):
                    first, _, last = claims["name"].partition(" ")
                interest = payload.get("interest")
                if interest not in User.Interest.values:
                    interest = User.Interest.OTHER
                user = User(email=email, firebase_uid=uid, first_name=first, last_name=last, interest=interest)
                user.set_unusable_password()
                user.save()
                created = True

    if not user.is_active:
        return _json_error("This account has been turned off. Please contact us.", 403)

    login(request, user, backend="django.contrib.auth.backends.ModelBackend")
    if not payload.get("remember"):
        request.session.set_expiry(0)

    target = payload.get("next")
    if not (target and url_has_allowed_host_and_scheme(target, {request.get_host()}, request.is_secure())):
        target = reverse("courses:dashboard")
    name = user.first_name or user.email
    if created:
        messages.success(request, f"Welcome to LearnSpace, {name}! Your account is ready.")
    else:
        messages.success(request, f"Welcome back, {name}!")
    return JsonResponse({"ok": True, "redirect": target})


def firebase_password_reset(request):
    if not settings.FIREBASE_ENABLED:
        return redirect("accounts:password_reset")
    return render(request, "accounts/firebase_password_reset.html")
