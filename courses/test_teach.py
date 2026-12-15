from django.urls import reverse

from learnspace.testing import StoreTestCase


def course_post(**overrides):
    data = {
        "title": "Intro to SQL", "category": "data", "level": "beginner", "hours": "5",
        "summary": "Query data with SQL.", "description": "", "icon": "", "is_published": "on",
        "module_id": ["", "", ""], "module_title": ["Tables", "SELECT", ""], "module_summary": ["", "", ""],
    }
    data.update(overrides)
    return data


class RoleSignInTests(StoreTestCase):
    def test_teacher_sign_up_saves_role_and_goes_to_teaching(self):
        resp = self.firebase_post(
            {"idToken": "t", "firstName": "Sara", "lastName": "Ali", "role": "teacher"},
            {"uid": "t1", "email": "sara@example.com"},
        )
        self.assertEqual(resp.json()["redirect"], reverse("teach:dashboard"))
        self.assertEqual(self.store.get_user("t1")["role"], "teacher")

    def test_sign_up_without_role_is_student(self):
        self.firebase_post({"idToken": "t"}, {"uid": "s1", "email": "s@example.com"})
        self.assertEqual(self.store.get_user("s1")["role"], "student")

    def test_unknown_role_is_student(self):
        self.firebase_post({"idToken": "t", "role": "admin"}, {"uid": "s1", "email": "s@example.com"})
        self.assertEqual(self.store.get_user("s1")["role"], "student")

    def test_wrong_slider_on_sign_in_is_refused(self):
        self.store.create_user("s1", {"email": "s@example.com", "role": "student", "is_active": True})
        resp = self.firebase_post({"idToken": "t", "role": "teacher"}, {"uid": "s1", "email": "s@example.com"})
        self.assertEqual(resp.status_code, 403)
        self.assertIn("student account", resp.json()["error"])
        self.assertNotIn("firebase_uid", self.client.session)

    def test_old_accounts_without_role_sign_in_as_students(self):
        self.store.create_user("s1", {"email": "s@example.com", "is_active": True})
        resp = self.firebase_post({"idToken": "t", "role": "student"}, {"uid": "s1", "email": "s@example.com"})
        self.assertEqual(resp.status_code, 200)

    def test_pages_show_the_slider(self):
        for name in ("accounts:login", "accounts:register"):
            resp = self.client.get(reverse(name) + "?role=teacher")
            self.assertContains(resp, 'id="role-teacher" name="role" value="teacher" checked')


class TeachPagesTests(StoreTestCase):
    def sign_in_teacher(self, uid="t1", email="sara@example.com"):
        return self.sign_in(uid=uid, email=email, first_name="Sara", last_name="Ali", role="teacher")

    def test_students_cannot_open_teaching_pages(self):
        self.sign_in()
        self.assertEqual(self.client.get(reverse("teach:dashboard")).status_code, 404)
        self.assertEqual(self.client.post(reverse("teach:create"), course_post()).status_code, 404)

    def test_signed_out_people_are_sent_to_sign_in(self):
        resp = self.client.get(reverse("teach:dashboard"))
        self.assertEqual(resp.status_code, 302)
        self.assertIn(reverse("accounts:login"), resp["Location"])

    def test_teacher_creates_a_course(self):
        self.sign_in_teacher()
        resp = self.client.post(reverse("teach:create"), course_post())
        self.assertRedirects(resp, reverse("teach:dashboard"))
        course = self.store.get_course("intro-to-sql")
        self.assertEqual(course.owner_uid, "t1")
        self.assertEqual(course.instructor, "Sara Ali")
        self.assertEqual([(m.id, m.title) for m in course.modules], [("1", "Tables"), ("2", "SELECT")])
        self.assertContains(self.client.get(reverse("courses:list")), "Intro to SQL")
        self.assertContains(self.client.get(reverse("teach:dashboard")), "Intro to SQL")

    def test_needs_a_module(self):
        self.sign_in_teacher()
        resp = self.client.post(reverse("teach:create"), course_post(module_title=["", "", ""]))
        self.assertContains(resp, "Add at least one module.")
        self.assertIsNone(self.store.get_course("intro-to-sql", published_only=False))

    def test_same_title_gets_its_own_address(self):
        self.sign_in_teacher()
        self.client.post(reverse("teach:create"), course_post(title="Python Essentials"))
        self.assertEqual(self.store.get_course("python-essentials-2").owner_uid, "t1")
        self.assertEqual(self.store.get_course("python-essentials").instructor, "Hashim Omer Khan")

    def test_reserved_address_is_avoided(self):
        self.sign_in_teacher()
        self.client.post(reverse("teach:create"), course_post(title="My learning"))
        self.assertIsNotNone(self.store.get_course("my-learning-2"))

    def test_editing_keeps_module_ids_so_progress_survives(self):
        self.sign_in_teacher()
        self.client.post(reverse("teach:create"), course_post())
        # Reorder, rename, remove "Tables" (id 1) and add a new module.
        self.client.post(reverse("teach:edit", args=["intro-to-sql"]), course_post(
            module_id=["2", "1", ""], module_title=["SELECT basics", "", "Joins"], module_summary=["", "", ""],
        ))
        course = self.store.get_course("intro-to-sql")
        self.assertEqual([(m.id, m.title) for m in course.modules], [("2", "SELECT basics"), ("3", "Joins")])

    def test_drafts_are_hidden_from_everyone_but_the_owner(self):
        self.sign_in_teacher()
        self.client.post(reverse("teach:create"), course_post(is_published=""))
        url = reverse("courses:detail", args=["intro-to-sql"])
        self.assertContains(self.client.get(url), "Draft:")
        self.assertNotContains(self.client.get(reverse("courses:list")), "Intro to SQL")
        self.sign_in(uid="s1", email="s@example.com")
        self.assertEqual(self.client.get(url).status_code, 404)

    def test_teachers_cannot_edit_other_teachers_courses(self):
        self.sign_in_teacher()
        self.client.post(reverse("teach:create"), course_post())
        self.sign_in_teacher(uid="t2", email="other@example.com")
        self.assertEqual(self.client.get(reverse("teach:edit", args=["intro-to-sql"])).status_code, 404)
        self.assertEqual(self.client.get(reverse("teach:edit", args=["python-essentials"])).status_code, 404)
        self.assertNotContains(self.client.get(reverse("teach:dashboard")), reverse("teach:edit", args=["intro-to-sql"]))

    def test_dashboard_counts_students(self):
        self.sign_in_teacher()
        self.client.post(reverse("teach:create"), course_post())
        self.store.enroll("s1", "s@example.com", self.store.get_course("intro-to-sql"))
        self.assertContains(self.client.get(reverse("teach:dashboard")), "1 student enrolled")

    def test_header_shows_my_teaching(self):
        self.sign_in_teacher()
        self.assertContains(self.client.get(reverse("pages:about")), "My teaching")
