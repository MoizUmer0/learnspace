from django.test import TestCase
from django.urls import reverse

from accounts.models import User

from .models import Course, Enrollment


class PageTests(TestCase):
    def test_public_pages_render(self):
        for name in ["pages:home", "pages:about", "courses:list", "contact:contact",
                     "accounts:login", "accounts:register", "accounts:password_reset"]:
            with self.subTest(name=name):
                self.assertEqual(self.client.get(reverse(name)).status_code, 200)

    def test_seeded_courses_listed(self):
        resp = self.client.get(reverse("courses:list"))
        self.assertEqual(Course.objects.count(), 6)
        for course in Course.objects.all():
            self.assertContains(resp, course.title)
        self.assertContains(resp, "6 courses available")

    def test_home_shows_three_featured(self):
        resp = self.client.get(reverse("pages:home"))
        self.assertEqual(len(resp.context["featured_courses"]), 3)
        self.assertContains(resp, "Web Development Bootcamp")

    def test_category_filter_without_javascript(self):
        resp = self.client.get(reverse("courses:list") + "?category=design")
        self.assertContains(resp, "2 courses available")
        self.assertEqual(resp.content.decode().count('style="display: none"'), 4)

    def test_unpublished_course_hidden(self):
        Course.objects.filter(slug="python-essentials").update(is_published=False)
        self.assertNotContains(self.client.get(reverse("courses:list")), "Python Essentials")
        self.assertEqual(self.client.get("/courses/python-essentials/").status_code, 404)


class EnrollmentTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("ali@example.com", "learn-space-42!", first_name="Ali")
        self.course = Course.objects.get(slug="python-essentials")

    def test_enroll_requires_login(self):
        resp = self.client.post(reverse("courses:enroll", args=[self.course.slug]))
        self.assertEqual(resp.status_code, 302)
        self.assertIn(reverse("accounts:login"), resp["Location"])
        self.assertFalse(Enrollment.objects.exists())

    def test_enroll_progress_and_dashboard(self):
        self.client.force_login(self.user)
        self.client.post(reverse("courses:enroll", args=[self.course.slug]))
        self.client.post(reverse("courses:enroll", args=[self.course.slug]))  # second time is harmless
        enrollment = Enrollment.objects.get()
        module = self.course.modules.first()
        self.client.post(reverse("courses:toggle_module", args=[self.course.slug, module.id]))
        self.assertEqual(enrollment.progress_percent, 33)
        resp = self.client.get(reverse("courses:dashboard"))
        self.assertContains(resp, "Python Essentials")
        self.assertContains(resp, "33% complete")
        self.client.post(reverse("courses:toggle_module", args=[self.course.slug, module.id]))
        self.assertEqual(enrollment.progress_percent, 0)

    def test_cannot_toggle_module_of_other_course(self):
        self.client.force_login(self.user)
        self.client.post(reverse("courses:enroll", args=[self.course.slug]))
        other = Course.objects.get(slug="data-analytics-basics").modules.first()
        resp = self.client.post(reverse("courses:toggle_module", args=[self.course.slug, other.id]))
        self.assertEqual(resp.status_code, 404)

    def test_dashboard_requires_login(self):
        self.assertEqual(self.client.get(reverse("courses:dashboard")).status_code, 302)
