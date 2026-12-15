from django.urls import reverse

from learnspace.testing import StoreTestCase


class PageTests(StoreTestCase):
    def test_public_pages_render(self):
        for name in ["pages:home", "pages:about", "courses:list", "contact:contact",
                     "accounts:login", "accounts:register", "accounts:firebase_password_reset"]:
            with self.subTest(name=name):
                self.assertEqual(self.client.get(reverse(name)).status_code, 200)

    def test_seeded_courses_listed(self):
        resp = self.client.get(reverse("courses:list"))
        courses = self.store.list_courses()
        self.assertEqual(len(courses), 6)
        for course in courses:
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
        self.store.courses["python-essentials"]["is_published"] = False
        self.assertNotContains(self.client.get(reverse("courses:list")), "Python Essentials")
        self.assertEqual(self.client.get("/courses/python-essentials/").status_code, 404)

    def test_unknown_course_404(self):
        self.assertEqual(self.client.get("/courses/nope/").status_code, 404)

    def test_course_page_lists_modules(self):
        resp = self.client.get("/courses/python-essentials/")
        self.assertContains(resp, "Functions and data structures")
        self.assertContains(resp, "3 modules")


class EnrollmentTests(StoreTestCase):
    def setUp(self):
        super().setUp()
        self.course = self.store.get_course("python-essentials")

    def test_enroll_requires_login(self):
        resp = self.client.post(reverse("courses:enroll", args=[self.course.slug]))
        self.assertEqual(resp.status_code, 302)
        self.assertIn(reverse("accounts:login"), resp["Location"])
        self.assertFalse(self.store.enrollments)

    def test_enroll_progress_and_dashboard(self):
        self.uid = self.sign_in()
        self.client.post(reverse("courses:enroll", args=[self.course.slug]))
        self.client.post(reverse("courses:enroll", args=[self.course.slug]))  # second time is harmless
        self.assertEqual(len(self.store.enrollments), 1)
        module = self.course.modules[0]
        self.client.post(reverse("courses:toggle_module", args=[self.course.slug, module.id]))
        self.assertEqual(self.store.get_enrollment(self.uid, self.course).progress_percent, 33)
        resp = self.client.get(reverse("courses:dashboard"))
        self.assertContains(resp, "Python Essentials")
        self.assertContains(resp, "33% complete")
        detail = self.client.get(self.course.get_absolute_url())
        self.assertContains(detail, "✓ Completed")
        self.client.post(reverse("courses:toggle_module", args=[self.course.slug, module.id]))
        self.assertEqual(self.store.get_enrollment(self.uid, self.course).progress_percent, 0)

    def test_cannot_toggle_module_of_other_course(self):
        self.uid = self.sign_in()
        self.client.post(reverse("courses:enroll", args=[self.course.slug]))
        resp = self.client.post(reverse("courses:toggle_module", args=[self.course.slug, "99"]))
        self.assertEqual(resp.status_code, 404)

    def test_cannot_toggle_without_enrolling(self):
        self.uid = self.sign_in()
        resp = self.client.post(reverse("courses:toggle_module", args=[self.course.slug, "1"]))
        self.assertEqual(resp.status_code, 404)

    def test_enrolments_are_per_user(self):
        self.sign_in()
        self.client.post(reverse("courses:enroll", args=[self.course.slug]))
        self.client.post(reverse("accounts:logout"))
        self.sign_in("fb-hina", "hina@example.com", "Hina")
        self.assertContains(self.client.get(reverse("courses:dashboard")), "You haven't enrolled")

    def test_dashboard_requires_login(self):
        self.assertEqual(self.client.get(reverse("courses:dashboard")).status_code, 302)
