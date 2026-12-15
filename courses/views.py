from django.contrib import messages
from django.http import Http404
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from accounts.auth import login_required
from learnspace.store import CATEGORIES, get_store, user_key


def _course_or_404(slug):
    course = get_store().get_course(slug)
    if course is None:
        raise Http404("No such course.")
    return course


def home(request):
    featured = [c for c in get_store().list_courses() if c.is_featured][:3]
    return render(request, "pages/home.html", {"featured_courses": featured})


def about(request):
    return render(request, "pages/about.html")


def course_list(request):
    # Every course is sent to the page so the instant JavaScript filter can show
    # any category. The ?category= value decides which ones start out visible,
    # so the links also work with JavaScript turned off.
    courses = get_store().list_courses()
    category = request.GET.get("category", "").lower()
    if category not in CATEGORIES:
        category = "all"
    visible_count = sum(1 for c in courses if category == "all" or c.category == category)
    return render(
        request,
        "courses/course_list.html",
        {"courses": courses, "active_category": category, "visible_count": visible_count},
    )


def course_detail(request, slug):
    course = get_store().get_course(slug, published_only=False)
    is_owner = course is not None and request.user.is_authenticated and (
        course.owner_uid == request.user.uid or request.user.is_staff
    )
    if course is None or not (course.is_published or is_owner):
        raise Http404("No such course.")
    enrollment = None
    if request.user.is_authenticated:
        enrollment = get_store().get_enrollment(user_key(request.user), course)
    return render(
        request,
        "courses/course_detail.html",
        {
            "course": course,
            "modules": course.modules,
            "enrollment": enrollment,
            "completed_ids": enrollment.completed_modules if enrollment else set(),
            "is_owner": is_owner,
        },
    )


@login_required
@require_POST
def enroll(request, slug):
    course = _course_or_404(slug)
    if get_store().enroll(user_key(request.user), request.user.email, course):
        messages.success(request, f"You're enrolled in {course.title}.")
    else:
        messages.info(request, f"You're already enrolled in {course.title}.")
    return redirect(course.get_absolute_url())


@login_required
@require_POST
def toggle_module(request, slug, module_id):
    course = _course_or_404(slug)
    if not course.has_module(module_id):
        raise Http404("No such module in this course.")
    try:
        get_store().toggle_module(user_key(request.user), course, module_id)
    except LookupError:
        raise Http404("You're not enrolled in this course.")
    return redirect(course.get_absolute_url())


@login_required
def dashboard(request):
    enrollments = get_store().list_enrollments(user_key(request.user))
    return render(request, "courses/dashboard.html", {"enrollments": enrollments})
