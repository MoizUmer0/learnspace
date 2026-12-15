from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Count, Prefetch
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .models import Course, Enrollment, Module


def _published():
    return Course.objects.filter(is_published=True).annotate(num_modules=Count("modules"))


def home(request):
    featured = _published().filter(is_featured=True)[:3]
    return render(request, "pages/home.html", {"featured_courses": featured})


def about(request):
    return render(request, "pages/about.html")


def course_list(request):
    # Every course is sent to the page so the instant JavaScript filter can show
    # any category. The ?category= value decides which ones start out visible,
    # so the links also work with JavaScript turned off.
    courses = list(_published())
    category = request.GET.get("category", "").lower()
    if category not in Course.Category.values:
        category = "all"
    visible_count = sum(1 for c in courses if category == "all" or c.category == category)
    return render(
        request,
        "courses/course_list.html",
        {"courses": courses, "active_category": category, "visible_count": visible_count},
    )


def course_detail(request, slug):
    course = get_object_or_404(_published(), slug=slug)
    enrollment = None
    completed_ids = set()
    if request.user.is_authenticated:
        enrollment = Enrollment.objects.filter(user=request.user, course=course).first()
        if enrollment:
            completed_ids = set(enrollment.completed_modules.values_list("id", flat=True))
    return render(
        request,
        "courses/course_detail.html",
        {
            "course": course,
            "modules": course.modules.all(),
            "enrollment": enrollment,
            "completed_ids": completed_ids,
        },
    )


@login_required
@require_POST
def enroll(request, slug):
    course = get_object_or_404(Course, slug=slug, is_published=True)
    _, created = Enrollment.objects.get_or_create(user=request.user, course=course)
    if created:
        messages.success(request, f"You're enrolled in {course.title}.")
    else:
        messages.info(request, f"You're already enrolled in {course.title}.")
    return redirect(course)


@login_required
@require_POST
def toggle_module(request, slug, module_id):
    enrollment = get_object_or_404(Enrollment, user=request.user, course__slug=slug)
    module = get_object_or_404(Module, pk=module_id, course=enrollment.course)
    if enrollment.completed_modules.filter(pk=module.pk).exists():
        enrollment.completed_modules.remove(module)
    else:
        enrollment.completed_modules.add(module)
    return redirect(enrollment.course)


@login_required
def dashboard(request):
    enrollments = (
        Enrollment.objects.filter(user=request.user)
        .select_related("course")
        .prefetch_related("completed_modules", Prefetch("course__modules"))
    )
    return render(request, "courses/dashboard.html", {"enrollments": enrollments})
