"""LearnSpace data, kept in Cloud Firestore.

Everything the site stores lives in Firestore: student accounts, courses,
enrolments (with progress) and contact messages.

Firestore layout:

    courses/{slug}
        title, category, level, instructor, summary, description, hours,
        icon, card_background, card_text, is_published, is_featured,
        sort_order, modules: [{id, title, summary}], owner_uid (the teacher
        who made it in the site, if any), created_at, updated_at
    enrollments/{user_key}__{slug}
        user_key, user_email, course_slug, course_title, enrolled_at,
        completed_modules: [module ids]
    contact_messages/{auto id}
        name, email, subject, message, user_key, created_at, is_resolved
    users/{firebase uid}
        email, first_name, last_name, interest, role ("student" or
        "teacher"), teacher_approved (false while a new teacher waits for an
        admin; missing means approved), is_active, is_staff, created_at,
        updated_at, last_login

There is no local database at all: sign-in sessions are kept in a signed
cookie that only holds the Firebase user ID (see accounts/auth.py).

Use `get_store()` to reach the data. When Firebase isn't configured (and in
tests) an in-memory store with the same methods is used instead.
"""

from __future__ import annotations

import copy
import logging
import threading
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone

from django.conf import settings
from django.urls import reverse

logger = logging.getLogger(__name__)

CATEGORIES = {"development": "Development", "design": "Design", "data": "Data"}
LEVELS = {"beginner": "Beginner", "intermediate": "Intermediate", "advanced": "Advanced"}

# Card colours (background, text) for courses teachers create in the site.
CATEGORY_COLOURS = {
    "development": ("#e6eedf", "#366047"),
    "design": ("#ede8f4", "#766294"),
    "data": ("#deedf1", "#487383"),
}

COURSES = "courses"
ENROLLMENTS = "enrollments"
CONTACT_MESSAGES = "contact_messages"
USERS = "users"


def now():
    return datetime.now(timezone.utc)


def user_key(user):
    """The ID a signed-in person's data is stored under: their Firebase user ID."""
    return user.uid


# ---------------------------------------------------------------------------
# What the pages work with
# ---------------------------------------------------------------------------


@dataclass
class Module:
    id: str
    title: str
    summary: str = ""


@dataclass
class Course:
    slug: str
    title: str
    category: str
    instructor: str
    level: str = "beginner"
    summary: str = ""
    description: str = ""
    hours: int = 1
    icon: str = ""
    card_background: str = "#e6eedf"
    card_text: str = "#366047"
    is_published: bool = True
    is_featured: bool = False
    sort_order: int = 0
    modules: list[Module] = field(default_factory=list)
    owner_uid: str = ""

    @classmethod
    def from_dict(cls, slug, data):
        modules = [
            Module(id=str(m.get("id")), title=m.get("title", ""), summary=m.get("summary", ""))
            for m in data.get("modules") or []
        ]
        return cls(
            slug=slug,
            title=data.get("title", slug),
            category=data.get("category", ""),
            instructor=data.get("instructor", ""),
            level=data.get("level", "beginner"),
            summary=data.get("summary", ""),
            description=data.get("description", ""),
            hours=int(data.get("hours") or 0),
            icon=data.get("icon", ""),
            card_background=data.get("card_background", "#e6eedf"),
            card_text=data.get("card_text", "#366047"),
            is_published=bool(data.get("is_published", True)),
            is_featured=bool(data.get("is_featured", False)),
            sort_order=int(data.get("sort_order") or 0),
            modules=modules,
            owner_uid=data.get("owner_uid", ""),
        )

    def to_dict(self):
        return {
            "title": self.title,
            "category": self.category,
            "level": self.level,
            "instructor": self.instructor,
            "summary": self.summary,
            "description": self.description,
            "hours": self.hours,
            "icon": self.icon,
            "card_background": self.card_background,
            "card_text": self.card_text,
            "is_published": self.is_published,
            "is_featured": self.is_featured,
            "sort_order": self.sort_order,
            "modules": [{"id": m.id, "title": m.title, "summary": m.summary} for m in self.modules],
            "owner_uid": self.owner_uid,
        }

    def __str__(self):
        return self.title

    @property
    def num_modules(self):
        return len(self.modules)

    module_count = num_modules

    def get_absolute_url(self):
        return reverse("courses:detail", args=[self.slug])

    def get_category_display(self):
        return CATEGORIES.get(self.category, self.category.title())

    def get_level_display(self):
        return LEVELS.get(self.level, self.level.title())

    def has_module(self, module_id):
        return any(m.id == str(module_id) for m in self.modules)


@dataclass
class Enrollment:
    course: Course
    user_key: str
    enrolled_at: datetime | None = None
    completed_modules: set[str] = field(default_factory=set)

    @property
    def progress_percent(self):
        ids = {m.id for m in self.course.modules}
        if not ids:
            return 0
        return round(len(self.completed_modules & ids) * 100 / len(ids))


def _sort_courses(courses):
    return sorted(courses, key=lambda c: (c.sort_order, c.title.lower()))


def _enrollment_id(key, slug):
    return f"{key}__{slug}"


# ---------------------------------------------------------------------------
# Firestore
# ---------------------------------------------------------------------------


class FirestoreStore:
    def __init__(self, client):
        self.db = client

    # Courses
    def list_courses(self, published_only=True):
        from google.cloud.firestore_v1.base_query import FieldFilter

        query = self.db.collection(COURSES)
        if published_only:
            query = query.where(filter=FieldFilter("is_published", "==", True))
        return _sort_courses(Course.from_dict(d.id, d.to_dict()) for d in query.stream())

    def get_course(self, slug, published_only=True):
        if not slug or "/" in slug:
            return None
        snap = self.db.collection(COURSES).document(slug).get()
        if not snap.exists:
            return None
        course = Course.from_dict(snap.id, snap.to_dict())
        if published_only and not course.is_published:
            return None
        return course

    def save_course(self, course, overwrite=False):
        """Writes a course. Returns False if it already existed and overwrite is off."""
        from google.api_core.exceptions import AlreadyExists

        ref = self.db.collection(COURSES).document(course.slug)
        data = {**course.to_dict(), "updated_at": now()}
        if overwrite:
            ref.set({**data, "created_at": now()}, merge=False)
            return True
        try:
            ref.create({**data, "created_at": now()})
        except AlreadyExists:
            return False
        return True

    def update_course(self, course):
        """Saves changes to a course that exists, keeping its created_at."""
        self.db.collection(COURSES).document(course.slug).update({**course.to_dict(), "updated_at": now()})

    def list_courses_by_owner(self, owner_uid):
        """A teacher's own courses, published or not."""
        from google.cloud.firestore_v1.base_query import FieldFilter

        query = self.db.collection(COURSES).where(filter=FieldFilter("owner_uid", "==", owner_uid))
        return _sort_courses(Course.from_dict(d.id, d.to_dict()) for d in query.stream())

    def count_enrollments(self, slug):
        from google.cloud.firestore_v1.base_query import FieldFilter

        query = self.db.collection(ENROLLMENTS).where(filter=FieldFilter("course_slug", "==", slug))
        return int(query.count().get()[0][0].value)

    # Enrolments
    def _enrollment_ref(self, key, slug):
        return self.db.collection(ENROLLMENTS).document(_enrollment_id(key, slug))

    def get_enrollment(self, key, course):
        snap = self._enrollment_ref(key, course.slug).get()
        if not snap.exists:
            return None
        data = snap.to_dict()
        return Enrollment(course, key, data.get("enrolled_at"), set(data.get("completed_modules") or []))

    def enroll(self, key, email, course):
        """Returns True if a new enrolment was made, False if it already existed."""
        from google.api_core.exceptions import AlreadyExists

        try:
            self._enrollment_ref(key, course.slug).create({
                "user_key": key,
                "user_email": email,
                "course_slug": course.slug,
                "course_title": course.title,
                "enrolled_at": now(),
                "completed_modules": [],
            })
        except AlreadyExists:
            return False
        return True

    def toggle_module(self, key, course, module_id):
        """Marks a module done, or not done again. Returns the new state."""
        from google.cloud import firestore

        ref = self._enrollment_ref(key, course.slug)
        module_id = str(module_id)

        @firestore.transactional
        def flip(transaction):
            snap = ref.get(transaction=transaction)
            if not snap.exists:
                raise LookupError("Not enrolled")
            done = set(snap.to_dict().get("completed_modules") or [])
            if module_id in done:
                done.discard(module_id)
                state = False
            else:
                done.add(module_id)
                state = True
            transaction.update(ref, {"completed_modules": sorted(done)})
            return state

        return flip(self.db.transaction())

    def list_enrollments(self, key):
        from google.cloud.firestore_v1.base_query import FieldFilter

        snaps = list(self.db.collection(ENROLLMENTS).where(filter=FieldFilter("user_key", "==", key)).stream())
        if not snaps:
            return []
        slugs = [s.to_dict().get("course_slug") for s in snaps]
        refs = [self.db.collection(COURSES).document(slug) for slug in slugs if slug]
        courses = {d.id: Course.from_dict(d.id, d.to_dict()) for d in self.db.get_all(refs) if d.exists}
        result = []
        for snap in snaps:
            data = snap.to_dict()
            course = courses.get(data.get("course_slug"))
            if course is None:  # The course was deleted.
                continue
            result.append(Enrollment(course, key, data.get("enrolled_at"), set(data.get("completed_modules") or [])))
        result.sort(key=lambda e: e.enrolled_at or now(), reverse=True)
        return result

    def delete_course(self, slug):
        """Deletes a course and its enrolments."""
        from google.cloud.firestore_v1.base_query import FieldFilter

        query = self.db.collection(ENROLLMENTS).where(filter=FieldFilter("course_slug", "==", slug))
        for snap in query.stream():
            snap.reference.delete()
        self.db.collection(COURSES).document(slug).delete()

    def count_all_enrollments(self):
        return int(self.db.collection(ENROLLMENTS).count().get()[0][0].value)

    # Contact messages
    def add_contact_message(self, data):
        ref = self.db.collection(CONTACT_MESSAGES).document()
        ref.set({**data, "created_at": now(), "is_resolved": False})
        return ref.id

    def list_contact_messages(self):
        snaps = self.db.collection(CONTACT_MESSAGES).stream()
        rows = [{"id": s.id, **s.to_dict()} for s in snaps]
        rows.sort(key=lambda m: m.get("created_at") or now(), reverse=True)
        return rows

    def set_contact_message_resolved(self, message_id, resolved):
        self.db.collection(CONTACT_MESSAGES).document(message_id).update({"is_resolved": bool(resolved)})

    def list_users(self):
        rows = [{"uid": s.id, **s.to_dict()} for s in self.db.collection(USERS).stream()]
        rows.sort(key=lambda u: u.get("created_at") or now(), reverse=True)
        return rows

    def find_user_by_email(self, email):
        from google.cloud.firestore_v1.base_query import FieldFilter

        query = self.db.collection(USERS).where(filter=FieldFilter("email", "==", email.strip().lower()))
        for snap in query.limit(1).stream():
            return snap.id, snap.to_dict()
        return None, None

    # Student profiles
    def get_user(self, key):
        snap = self.db.collection(USERS).document(key).get()
        return snap.to_dict() if snap.exists else None

    def create_user(self, key, data):
        self.db.collection(USERS).document(key).set({**data, "created_at": now(), "updated_at": now()})

    def save_user_profile(self, key, data):
        self.db.collection(USERS).document(key).set({**data, "updated_at": now()}, merge=True)


# ---------------------------------------------------------------------------
# In memory (tests, and running without Firebase)
# ---------------------------------------------------------------------------


class MemoryStore:
    def __init__(self):
        self._lock = threading.Lock()
        self.courses = {}
        self.enrollments = {}
        self.contact_messages = {}
        self.users = {}

    def list_courses(self, published_only=True):
        with self._lock:
            items = [Course.from_dict(slug, copy.deepcopy(d)) for slug, d in self.courses.items()]
        return _sort_courses(c for c in items if c.is_published or not published_only)

    def get_course(self, slug, published_only=True):
        with self._lock:
            data = copy.deepcopy(self.courses.get(slug))
        if data is None:
            return None
        course = Course.from_dict(slug, data)
        if published_only and not course.is_published:
            return None
        return course

    def save_course(self, course, overwrite=False):
        with self._lock:
            if course.slug in self.courses and not overwrite:
                return False
            self.courses[course.slug] = {**course.to_dict(), "created_at": now(), "updated_at": now()}
            return True

    def update_course(self, course):
        with self._lock:
            created = self.courses.get(course.slug, {}).get("created_at", now())
            self.courses[course.slug] = {**course.to_dict(), "created_at": created, "updated_at": now()}

    def list_courses_by_owner(self, owner_uid):
        return [c for c in self.list_courses(published_only=False) if c.owner_uid == owner_uid]

    def count_enrollments(self, slug):
        with self._lock:
            return sum(1 for d in self.enrollments.values() if d["course_slug"] == slug)

    def get_enrollment(self, key, course):
        with self._lock:
            data = self.enrollments.get(_enrollment_id(key, course.slug))
            if data is None:
                return None
            return Enrollment(course, key, data["enrolled_at"], set(data["completed_modules"]))

    def enroll(self, key, email, course):
        with self._lock:
            doc_id = _enrollment_id(key, course.slug)
            if doc_id in self.enrollments:
                return False
            self.enrollments[doc_id] = {
                "user_key": key, "user_email": email, "course_slug": course.slug,
                "course_title": course.title, "enrolled_at": now(), "completed_modules": [],
            }
            return True

    def toggle_module(self, key, course, module_id):
        module_id = str(module_id)
        with self._lock:
            data = self.enrollments.get(_enrollment_id(key, course.slug))
            if data is None:
                raise LookupError("Not enrolled")
            done = set(data["completed_modules"])
            state = module_id not in done
            if state:
                done.add(module_id)
            else:
                done.discard(module_id)
            data["completed_modules"] = sorted(done)
            return state

    def list_enrollments(self, key):
        with self._lock:
            rows = [copy.deepcopy(d) for d in self.enrollments.values() if d["user_key"] == key]
        result = []
        for data in rows:
            course = self.get_course(data["course_slug"], published_only=False)
            if course:
                result.append(Enrollment(course, key, data["enrolled_at"], set(data["completed_modules"])))
        result.sort(key=lambda e: e.enrolled_at, reverse=True)
        return result

    def delete_course(self, slug):
        with self._lock:
            self.courses.pop(slug, None)
            for doc_id in [k for k, d in self.enrollments.items() if d["course_slug"] == slug]:
                del self.enrollments[doc_id]

    def count_all_enrollments(self):
        with self._lock:
            return len(self.enrollments)

    def add_contact_message(self, data):
        doc_id = uuid.uuid4().hex
        with self._lock:
            self.contact_messages[doc_id] = {**data, "created_at": now(), "is_resolved": False}
        return doc_id

    def list_contact_messages(self):
        with self._lock:
            rows = [{"id": k, **copy.deepcopy(d)} for k, d in self.contact_messages.items()]
        rows.sort(key=lambda m: m["created_at"], reverse=True)
        return rows

    def set_contact_message_resolved(self, message_id, resolved):
        with self._lock:
            self.contact_messages[message_id]["is_resolved"] = bool(resolved)

    def list_users(self):
        with self._lock:
            rows = [{"uid": k, **copy.deepcopy(d)} for k, d in self.users.items()]
        rows.sort(key=lambda u: u.get("created_at") or now(), reverse=True)
        return rows

    def find_user_by_email(self, email):
        email = email.strip().lower()
        with self._lock:
            for uid, data in self.users.items():
                if data.get("email") == email:
                    return uid, copy.deepcopy(data)
        return None, None

    def get_user(self, key):
        with self._lock:
            data = self.users.get(key)
            return copy.deepcopy(data) if data is not None else None

    def create_user(self, key, data):
        with self._lock:
            self.users[key] = {**data, "created_at": now(), "updated_at": now()}

    def save_user_profile(self, key, data):
        with self._lock:
            self.users.setdefault(key, {}).update({**data, "updated_at": now()})


# ---------------------------------------------------------------------------
# Choosing the store
# ---------------------------------------------------------------------------

_store = None
_store_lock = threading.Lock()


def _make_store():
    if settings.DATA_BACKEND == "firestore":
        from accounts.firebase import get_app
        from firebase_admin import firestore

        return FirestoreStore(firestore.client(app=get_app()))
    logger.warning(
        "Firebase is not configured, so LearnSpace is keeping its data in memory. "
        "It will be lost when the server stops. See README.md to connect Firestore."
    )
    store = MemoryStore()
    from .seed import seed_courses

    seed_courses(store)
    return store


def get_store():
    global _store
    if _store is None:
        with _store_lock:
            if _store is None:
                _store = _make_store()
    return _store


def set_store(store):
    """Swaps the store (used by tests). Returns the previous one."""
    global _store
    previous, _store = _store, store
    return previous
