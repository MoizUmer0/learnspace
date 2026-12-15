"""Signing in without a database.

The browser signs in with Firebase and sends its ID token to Django
(accounts.views.firebase_session). Django checks it, then remembers only the
person's Firebase user ID in a signed session cookie. On each request the
profile is read from Firestore (collection "users"), so there is no SQLite
or any other local database.

To turn someone off, set `is_active` to false on their document in
Firestore > users. To show the "Admin" link for someone, set `is_staff` to
true there. `role` is "student" or "teacher"; teachers can create and edit
their own courses under /teach/.
"""

from dataclasses import dataclass
from urllib.parse import urlencode

from django.http import Http404
from django.middleware.csrf import rotate_token
from django.shortcuts import redirect
from django.urls import reverse
from django.utils.functional import SimpleLazyObject

SESSION_KEY = "firebase_uid"
ROLES = ("student", "teacher")


@dataclass
class SiteUser:
    uid: str
    email: str = ""
    first_name: str = ""
    last_name: str = ""
    interest: str = "other"
    role: str = "student"
    teacher_approved: bool = True
    is_staff: bool = False
    is_active: bool = True

    is_authenticated = True
    is_anonymous = False

    @classmethod
    def from_profile(cls, uid, data):
        return cls(
            uid=uid,
            email=data.get("email", ""),
            first_name=data.get("first_name", ""),
            last_name=data.get("last_name", ""),
            interest=data.get("interest", "other"),
            role=data.get("role") if data.get("role") in ROLES else "student",
            teacher_approved=bool(data.get("teacher_approved", True)),
            is_staff=bool(data.get("is_staff", False)),
            is_active=bool(data.get("is_active", True)),
        )

    @property
    def is_teacher(self):
        return self.role == "teacher"

    @property
    def can_teach(self):
        """Approved teachers and admins can create and edit courses."""
        return (self.is_teacher and self.teacher_approved) or self.is_staff

    def get_full_name(self):
        return f"{self.first_name} {self.last_name}".strip()

    def get_short_name(self):
        return self.first_name

    def __str__(self):
        return self.email or self.uid


class AnonymousUser:
    uid = None
    email = first_name = last_name = ""
    role = ""
    is_teacher = False
    can_teach = False
    teacher_approved = False
    is_staff = False
    is_active = False
    is_authenticated = False
    is_anonymous = True

    def get_full_name(self):
        return ""

    def __str__(self):
        return "Anonymous"


def _load_user(request):
    from learnspace.store import get_store

    uid = request.session.get(SESSION_KEY)
    if not uid:
        return AnonymousUser()
    profile = get_store().get_user(uid)
    if not profile or not profile.get("is_active", True):
        request.session.flush()
        return AnonymousUser()
    return SiteUser.from_profile(uid, profile)


class AuthMiddleware:
    """Sets request.user from the signed session cookie and Firestore."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request.user = SimpleLazyObject(lambda: _load_user(request))
        return self.get_response(request)


def login(request, uid, remember=True):
    request.session.cycle_key()
    request.session[SESSION_KEY] = uid
    if not remember:
        request.session.set_expiry(0)  # Ends when the browser closes.
    rotate_token(request)


def logout(request):
    request.session.flush()
    request.user = AnonymousUser()


def login_required(view):
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect(f"{reverse('accounts:login')}?{urlencode({'next': request.get_full_path()})}")
        return view(request, *args, **kwargs)

    wrapper.__name__ = view.__name__
    wrapper.__doc__ = view.__doc__
    return wrapper


def teacher_required(view):
    """Signed-in teachers (and admins) only. Students get a "page not found"."""

    @login_required
    def wrapper(request, *args, **kwargs):
        if not (request.user.is_teacher or request.user.is_staff):
            raise Http404("This page is for teacher accounts.")
        return view(request, *args, **kwargs)

    wrapper.__name__ = view.__name__
    wrapper.__doc__ = view.__doc__
    return wrapper


def staff_required(view):
    """Signed-in admins (is_staff) only. Anyone else is sent to the admin sign-in page."""

    def wrapper(request, *args, **kwargs):
        if not request.user.is_staff:
            return redirect(f"{reverse('admin_panel:login')}?{urlencode({'next': request.get_full_path()})}")
        return view(request, *args, **kwargs)

    wrapper.__name__ = view.__name__
    wrapper.__doc__ = view.__doc__
    return wrapper


def user_context(request):
    """Template context processor: makes {{ user }} available."""
    return {"user": getattr(request, "user", AnonymousUser())}
