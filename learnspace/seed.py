"""The six starter courses from the original LearnSpace site.

`python manage.py seed_firestore` adds them to Firestore. Courses that are
already there are left as they are, so edits made in the Firebase console
are kept.
"""

from .store import Course, Module

COURSES = [
    {
        "title": "Web Development Bootcamp", "slug": "web-development-bootcamp", "category": "development",
        "level": "beginner", "instructor": "Ehtesham Zahid", "hours": 12, "icon": "</>",
        "card_background": "#e6eedf", "card_text": "#366047", "is_featured": True,
        "summary": "Build and publish your first websites with HTML, CSS and JavaScript.",
        "modules": ["HTML structure and semantics", "Styling and layout with CSS", "Interactive pages with JavaScript"],
    },
    {
        "title": "UI/UX Design Fundamentals", "slug": "ui-ux-design-fundamentals", "category": "design",
        "level": "beginner", "instructor": "Sumbal Saeed", "hours": 8, "icon": "Aa",
        "card_background": "#ede8f4", "card_text": "#766294", "is_featured": True,
        "summary": "Learn how to plan, sketch and test interfaces people enjoy using.",
        "modules": ["Understanding users", "Wireframes and layout", "Visual design and prototyping"],
    },
    {
        "title": "Python Essentials", "slug": "python-essentials", "category": "development",
        "level": "beginner", "instructor": "Hashim Omer Khan", "hours": 10, "icon": "Py",
        "card_background": "#f6ead3", "card_text": "#8d6e36", "is_featured": True,
        "summary": "Write clear Python programs from your first variable to working scripts.",
        "modules": ["Python basics", "Functions and data structures", "Working with files and modules"],
    },
    {
        "title": "Data Analytics Basics", "slug": "data-analytics-basics", "category": "data",
        "level": "beginner", "instructor": "Abdullah", "hours": 6, "icon": "∑",
        "card_background": "#deedf1", "card_text": "#487383", "is_featured": False,
        "summary": "Turn raw data into clear answers with spreadsheets and simple charts.",
        "modules": ["Collecting and cleaning data", "Analysing with spreadsheets", "Presenting insights"],
    },
    {
        "title": "JavaScript Foundations", "slug": "javascript-foundations", "category": "development",
        "level": "intermediate", "instructor": "Moiz Umer", "hours": 9, "icon": "JS",
        "card_background": "#f3efcf", "card_text": "#80722d", "is_featured": False,
        "summary": "Go deeper into JavaScript: functions, the DOM and asynchronous code.",
        "modules": ["Core language features", "Working with the DOM", "Async JavaScript and APIs"],
    },
    {
        "title": "Introduction to Typography", "slug": "introduction-to-typography", "category": "design",
        "level": "beginner", "instructor": "Mohid Tahir", "hours": 4, "icon": "Tt",
        "card_background": "#f0e3df", "card_text": "#996957", "is_featured": False,
        "summary": "Choose and pair typefaces that make your designs easy to read.",
        "modules": ["Anatomy of type", "Choosing and pairing fonts", "Hierarchy and readability"],
    },
]


def seed_courses(store, overwrite=False):
    """Adds the starter courses. Returns the slugs that were written."""
    written = []
    for index, data in enumerate(COURSES):
        data = dict(data)
        titles = data.pop("modules")
        course = Course(
            **data,
            sort_order=index,
            modules=[Module(id=str(n), title=t) for n, t in enumerate(titles, start=1)],
        )
        if store.save_course(course, overwrite=overwrite):
            written.append(course.slug)
    return written
