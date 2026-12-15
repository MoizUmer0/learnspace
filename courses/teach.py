"""Pages where teachers create and edit their own courses (/teach/).

A course made here belongs to the teacher who made it (`owner_uid`), and only
they (or staff) can edit it. Module IDs stay the same when a course is
edited, because students' progress refers to them.
"""

from django import forms
from django.contrib import messages
from django.http import Http404
from django.shortcuts import redirect, render
from django.urls import path
from django.utils.text import slugify

from accounts.auth import teacher_required
from learnspace.store import CATEGORIES, CATEGORY_COLOURS, LEVELS, Course, Module, get_store

app_name = "teach"

# Course addresses that would clash with other pages under /courses/.
RESERVED_SLUGS = {"my-learning"}
MAX_MODULES = 50
BLANK_MODULE_ROWS = 3


class CourseForm(forms.Form):
    title = forms.CharField(max_length=120)
    category = forms.ChoiceField(choices=list(CATEGORIES.items()))
    level = forms.ChoiceField(choices=list(LEVELS.items()))
    summary = forms.CharField(max_length=200, help_text="One sentence for the course card.")
    description = forms.CharField(max_length=5000, required=False, widget=forms.Textarea)
    hours = forms.IntegerField(min_value=1, max_value=500, initial=1)
    icon = forms.CharField(max_length=3, required=False, help_text="Up to 3 characters, like Py or JS.")
    is_published = forms.BooleanField(required=False, initial=True)


def _module_rows(request, course=None):
    """The module rows to show on the form: what was posted, or the course's
    modules, plus a few blank rows for adding more."""
    if request.method == "POST":
        ids = request.POST.getlist("module_id")
        titles = request.POST.getlist("module_title")
        summaries = request.POST.getlist("module_summary")
        rows = [
            {"id": i, "title": t, "summary": s}
            for i, t, s in zip(ids, titles, summaries)
            if t.strip() or s.strip()
        ]
    else:
        rows = [{"id": m.id, "title": m.title, "summary": m.summary} for m in (course.modules if course else [])]
    return rows + [{"id": "", "title": "", "summary": ""}] * BLANK_MODULE_ROWS


def _read_modules(request, existing_ids):
    """Turns the posted rows into modules. Returns (modules, error)."""
    ids = request.POST.getlist("module_id")
    titles = request.POST.getlist("module_title")
    summaries = request.POST.getlist("module_summary")
    numeric = [int(i) for i in existing_ids if str(i).isdigit()]
    next_id = max(numeric, default=0) + 1
    modules, used = [], set()
    for module_id, title, summary in zip(ids, titles, summaries):
        title, summary = title.strip(), summary.strip()
        if not title:
            if summary:
                return None, "Every module needs a title."
            continue
        if len(title) > 150 or len(summary) > 300:
            return None, "Module titles can be up to 150 characters and summaries up to 300."
        if module_id not in existing_ids or module_id in used:
            module_id = str(next_id)
            next_id += 1
        used.add(module_id)
        modules.append(Module(id=module_id, title=title, summary=summary))
    if not modules:
        return None, "Add at least one module."
    if len(modules) > MAX_MODULES:
        return None, f"A course can have up to {MAX_MODULES} modules."
    return modules, None


def _new_slug(title):
    store = get_store()
    base = slugify(title)[:60].strip("-") or "course"
    slug, n = base, 2
    while slug in RESERVED_SLUGS or store.get_course(slug, published_only=False) is not None:
        slug = f"{base}-{n}"
        n += 1
    return slug


def _own_course_or_404(request, slug):
    course = get_store().get_course(slug, published_only=False)
    if course is None or not (course.owner_uid == request.user.uid or request.user.is_staff):
        raise Http404("No such course.")
    return course


@teacher_required
def dashboard(request):
    store = get_store()
    courses = store.list_courses_by_owner(request.user.uid)
    rows = [{"course": c, "students": store.count_enrollments(c.slug)} for c in courses]
    return render(request, "teach/dashboard.html", {"rows": rows})


def _course_form_page(request, course=None):
    if request.method == "POST":
        form = CourseForm(request.POST)
        existing_ids = {m.id for m in course.modules} if course else set()
        modules, module_error = _read_modules(request, existing_ids)
        if form.is_valid() and not module_error:
            data = form.cleaned_data
            store = get_store()
            if course is None:
                background, text = CATEGORY_COLOURS[data["category"]]
                course = Course(
                    slug=_new_slug(data["title"]),
                    title=data["title"],
                    category=data["category"],
                    instructor=request.user.get_full_name() or request.user.email,
                    card_background=background,
                    card_text=text,
                    sort_order=100,
                    owner_uid=request.user.uid,
                )
                created = True
            else:
                if data["category"] != course.category:
                    course.card_background, course.card_text = CATEGORY_COLOURS[data["category"]]
                created = False
            course.title = data["title"]
            course.category = data["category"]
            course.level = data["level"]
            course.summary = data["summary"]
            course.description = data["description"]
            course.hours = data["hours"]
            course.icon = data["icon"] or data["title"][:2]
            course.is_published = data["is_published"]
            course.modules = modules
            if created:
                if not store.save_course(course):
                    course.slug = _new_slug(course.title)  # Someone took the address a moment ago.
                    store.save_course(course)
                messages.success(request, f"{course.title} is created.")
            else:
                store.update_course(course)
                messages.success(request, f"{course.title} is saved.")
            return redirect("teach:dashboard")
    else:
        if course is None:
            form = CourseForm()
        else:
            form = CourseForm(initial={
                "title": course.title, "category": course.category, "level": course.level,
                "summary": course.summary, "description": course.description, "hours": course.hours,
                "icon": course.icon, "is_published": course.is_published,
            })
        module_error = None
    return render(request, "teach/course_form.html", {
        "form": form,
        "course": course,
        "module_rows": _module_rows(request, course),
        "module_error": module_error,
    })


def _waiting_for_approval(request):
    messages.info(request, "Your teacher account is waiting for an admin to approve it. You can add courses after that.")
    return redirect("teach:dashboard")


@teacher_required
def course_create(request):
    if not request.user.can_teach:
        return _waiting_for_approval(request)
    return _course_form_page(request)


@teacher_required
def course_edit(request, slug):
    if not request.user.can_teach:
        return _waiting_for_approval(request)
    return _course_form_page(request, _own_course_or_404(request, slug))


urlpatterns = [
    path("", dashboard, name="dashboard"),
    path("new/", course_create, name="create"),
    path("<slug:slug>/edit/", course_edit, name="edit"),
]
