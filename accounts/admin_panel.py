"""The admin pages (/admin/), for accounts with is_staff set.

Admins see every student and teacher, change roles, approve new teachers,
turn accounts on and off, manage every course (including drafts and the
starter courses) and read contact messages.

Make your own account an admin with: python manage.py make_admin you@example.com
"""

from django.conf import settings
from django.contrib import messages
from django.http import Http404
from django.shortcuts import redirect, render
from django.urls import path, reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from learnspace.store import get_store

from .auth import staff_required

app_name = "admin_panel"

PEOPLE_FILTERS = {
    "all": "Everyone",
    "student": "Students",
    "teacher": "Teachers",
    "pending": "Waiting for approval",
    "admin": "Admins",
    "off": "Turned off",
}


def _back(request, default):
    """Returns to the list the admin came from (only pages on this site)."""
    target = request.POST.get("back")
    if target and url_has_allowed_host_and_scheme(target, allowed_hosts={request.get_host()}):
        return redirect(target)
    return redirect(default)


def _role(profile):
    return profile.get("role") if profile.get("role") in ("student", "teacher") else "student"


def _account_type(profile):
    """What the lists show: admins are shown as admins, not as students."""
    if profile.get("is_staff"):
        return "admin"
    return _role(profile)


def _is_pending(profile):
    return _role(profile) == "teacher" and not profile.get("teacher_approved", True)


def _display_name(profile):
    name = f"{profile.get('first_name', '')} {profile.get('last_name', '')}".strip()
    return name or profile.get("email", "")


def _matches(profile, view):
    if view == "student":
        return _account_type(profile) == "student"
    if view == "teacher":
        return _account_type(profile) == "teacher"
    if view == "pending":
        return _is_pending(profile)
    if view == "admin":
        return bool(profile.get("is_staff"))
    if view == "off":
        return not profile.get("is_active", True)
    return True


def admin_login(request):
    """The admin sign-in page. Only admin accounts can sign in here."""
    target = request.GET.get("next", "")
    if not (target and url_has_allowed_host_and_scheme(target, allowed_hosts={request.get_host()})):
        target = ""
    if request.user.is_staff:
        return redirect(target or "admin_panel:overview")
    error = None
    if not settings.FIREBASE_ENABLED:
        error = "Sign-in isn't set up yet: the Firebase files are missing on the server."
    return render(request, "admin_panel/login.html", {
        "form": {"non_field_errors": [error] if error else []},
        "next": target or reverse("admin_panel:overview"),
    })


@staff_required
def overview(request):
    store = get_store()
    users = store.list_users()
    courses = store.list_courses(published_only=False)
    contact = store.list_contact_messages()
    stats = {
        "students": sum(1 for u in users if _account_type(u) == "student"),
        "teachers": sum(1 for u in users if _account_type(u) == "teacher"),
        "admins": sum(1 for u in users if _account_type(u) == "admin"),
        "pending": sum(1 for u in users if _is_pending(u)),
        "courses": len(courses),
        "drafts": sum(1 for c in courses if not c.is_published),
        "enrollments": store.count_all_enrollments(),
        "open_messages": sum(1 for m in contact if not m.get("is_resolved")),
    }
    return render(request, "admin_panel/overview.html", {
        "stats": stats,
        "pending": [dict(u, name=_display_name(u)) for u in users if _is_pending(u)],
        "firebase_console_url": settings.FIREBASE_CONSOLE_URL,
        "tab": "overview",
    })


@staff_required
def people(request):
    view = request.GET.get("show", "all")
    if view not in PEOPLE_FILTERS:
        view = "all"
    query = request.GET.get("q", "").strip().lower()
    rows = []
    for profile in get_store().list_users():
        if not _matches(profile, view):
            continue
        name = _display_name(profile)
        if query and query not in name.lower() and query not in profile.get("email", "").lower():
            continue
        rows.append(dict(profile, name=name, role=_role(profile), account_type=_account_type(profile),
                         pending=_is_pending(profile),
                         is_active=profile.get("is_active", True)))
    return render(request, "admin_panel/people.html", {
        "rows": rows, "view": view, "filters": PEOPLE_FILTERS, "query": request.GET.get("q", ""),
        "tab": "people",
    })


PERSON_ACTIONS = {
    "approve": ({"role": "teacher", "teacher_approved": True}, "{name} is approved as a teacher."),
    "make_teacher": ({"role": "teacher", "teacher_approved": True}, "{name} is now a teacher."),
    "make_student": ({"role": "student"}, "{name} is now a student."),
    "turn_off": ({"is_active": False}, "{name}'s account is turned off. They're signed out on their next page."),
    "turn_on": ({"is_active": True}, "{name}'s account is turned on again."),
    "make_admin": ({"is_staff": True}, "{name} is now an admin."),
    "remove_admin": ({"is_staff": False}, "{name} is no longer an admin."),
}


@staff_required
@require_POST
def person_action(request, uid):
    action = request.POST.get("action")
    if action not in PERSON_ACTIONS:
        raise Http404("Unknown action.")
    store = get_store()
    profile = store.get_user(uid)
    if profile is None:
        raise Http404("No such person.")
    if uid == request.user.uid and action in ("turn_off", "remove_admin"):
        messages.error(request, "You can't turn off your own account or remove your own admin access.")
    else:
        changes, text = PERSON_ACTIONS[action]
        store.save_user_profile(uid, changes)
        messages.success(request, text.format(name=_display_name(profile)))
    return _back(request, "admin_panel:people")


@staff_required
def courses(request):
    store = get_store()
    names = {u["uid"]: _display_name(u) for u in store.list_users()}
    rows = [
        {"course": c, "owner": names.get(c.owner_uid, "") if c.owner_uid else "", "students": store.count_enrollments(c.slug)}
        for c in store.list_courses(published_only=False)
    ]
    return render(request, "admin_panel/courses.html", {"rows": rows, "tab": "courses"})


COURSE_ACTIONS = {
    "publish": ("is_published", True, "{title} is published."),
    "unpublish": ("is_published", False, "{title} is now a draft."),
    "feature": ("is_featured", True, "{title} is shown on the home page."),
    "unfeature": ("is_featured", False, "{title} is no longer on the home page."),
}


def _course_or_404(slug):
    course = get_store().get_course(slug, published_only=False)
    if course is None:
        raise Http404("No such course.")
    return course


@staff_required
@require_POST
def course_action(request, slug):
    course = _course_or_404(slug)
    action = request.POST.get("action")
    if action not in COURSE_ACTIONS:
        raise Http404("Unknown action.")
    field, value, text = COURSE_ACTIONS[action]
    setattr(course, field, value)
    get_store().update_course(course)
    messages.success(request, text.format(title=course.title))
    return redirect("admin_panel:courses")


@staff_required
def course_delete(request, slug):
    course = _course_or_404(slug)
    store = get_store()
    if request.method == "POST":
        store.delete_course(slug)
        messages.success(request, f"{course.title} is deleted.")
        return redirect("admin_panel:courses")
    return render(request, "admin_panel/course_delete.html", {
        "course": course, "students": store.count_enrollments(slug), "tab": "courses",
    })


@staff_required
def contact_messages(request):
    show = request.GET.get("show", "open")
    rows = get_store().list_contact_messages()
    if show == "open":
        rows = [m for m in rows if not m.get("is_resolved")]
    return render(request, "admin_panel/messages.html", {"rows": rows, "show": show, "tab": "messages"})


@staff_required
@require_POST
def message_action(request, message_id):
    resolved = request.POST.get("action") == "resolve"
    try:
        get_store().set_contact_message_resolved(message_id, resolved)
    except Exception:
        raise Http404("No such message.")
    messages.success(request, "Marked as handled." if resolved else "Marked as open again.")
    return _back(request, "admin_panel:messages")


urlpatterns = [
    path("", overview, name="overview"),
    path("login/", admin_login, name="login"),
    path("people/", people, name="people"),
    path("people/<str:uid>/", person_action, name="person_action"),
    path("courses/", courses, name="courses"),
    path("courses/<slug:slug>/", course_action, name="course_action"),
    path("courses/<slug:slug>/delete/", course_delete, name="course_delete"),
    path("messages/", contact_messages, name="messages"),
    path("messages/<str:message_id>/", message_action, name="message_action"),
]
