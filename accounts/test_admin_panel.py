from io import StringIO

from django.core.management import CommandError, call_command
from django.urls import reverse

from learnspace.testing import StoreTestCase


class AdminPanelTests(StoreTestCase):
    def setUp(self):
        self.store.create_user("s1", {"email": "stu@example.com", "first_name": "Stu", "role": "student", "is_active": True})
        self.store.create_user("t1", {"email": "tea@example.com", "first_name": "Tea", "role": "teacher",
                                      "teacher_approved": False, "is_active": True})

    def sign_in_admin(self):
        return self.sign_in(uid="a1", email="admin@example.com", first_name="Ada", is_staff=True)

    def act(self, uid, action):
        return self.client.post(reverse("admin_panel:person_action", args=[uid]), {"action": action})

    def test_only_admins_can_open_it(self):
        self.sign_in(uid="s1", email="stu@example.com")
        for name in ("overview", "people", "courses", "messages"):
            resp = self.client.get(reverse(f"admin_panel:{name}"))
            self.assertTrue(resp["Location"].startswith(reverse("admin_panel:login")))
        self.assertTrue(self.act("t1", "approve")["Location"].startswith(reverse("admin_panel:login")))
        self.assertFalse(self.store.get_user("t1")["teacher_approved"])

    def test_signed_out_people_get_the_admin_sign_in_page(self):
        resp = self.client.get(reverse("admin_panel:overview"))
        self.assertEqual(resp["Location"], "/admin/login/?next=%2Fadmin%2F")
        page = self.client.get(resp["Location"])
        self.assertContains(page, "Admin sign-in")
        self.assertContains(page, 'data-admin="true"')

    def test_admin_sign_in_lets_admins_in(self):
        self.store.create_user("a1", {"email": "admin@example.com", "is_staff": True, "is_active": True})
        resp = self.firebase_post({"idToken": "t", "admin": True, "next": "/admin/"}, {"uid": "a1", "email": "admin@example.com"})
        self.assertEqual(resp.json()["redirect"], "/admin/")
        self.assertEqual(self.client.get(reverse("admin_panel:overview")).status_code, 200)

    def test_admin_sign_in_refuses_everyone_else(self):
        resp = self.firebase_post({"idToken": "t", "admin": True}, {"uid": "s1", "email": "stu@example.com"})
        self.assertEqual(resp.status_code, 403)
        self.assertIn("isn't an admin", resp.json()["error"])
        self.assertNotIn("firebase_uid", self.client.session)
        # A new Google account can't be created from the admin sign-in page.
        self.firebase_post({"idToken": "t", "admin": True}, {"uid": "new", "email": "new@example.com"})
        self.assertIsNone(self.store.get_user("new"))

    def test_admins_skip_the_admin_sign_in_page(self):
        self.sign_in_admin()
        self.assertRedirects(self.client.get(reverse("admin_panel:login")), reverse("admin_panel:overview"))

    def test_overview_lists_teachers_waiting(self):
        self.sign_in_admin()
        resp = self.client.get(reverse("admin_panel:overview"))
        self.assertContains(resp, "tea@example.com")
        self.assertContains(resp, "Teachers to approve")

    def test_people_lists_everyone_and_filters(self):
        self.sign_in_admin()
        resp = self.client.get(reverse("admin_panel:people"))
        self.assertContains(resp, "stu@example.com")
        self.assertContains(resp, "tea@example.com")
        resp = self.client.get(reverse("admin_panel:people") + "?show=teacher")
        self.assertNotContains(resp, "stu@example.com")
        resp = self.client.get(reverse("admin_panel:people") + "?q=stu")
        self.assertNotContains(resp, "tea@example.com")

    def test_new_teacher_waits_until_approved(self):
        self.sign_in(uid="t1", email="tea@example.com")
        self.assertRedirects(self.client.get(reverse("teach:create")), reverse("teach:dashboard"))
        self.assertContains(self.client.get(reverse("teach:dashboard")), "Waiting for approval")
        self.sign_in_admin()
        self.act("t1", "approve")
        self.assertTrue(self.store.get_user("t1")["teacher_approved"])
        self.sign_in(uid="t1", email="tea@example.com")
        self.assertEqual(self.client.get(reverse("teach:create")).status_code, 200)

    def test_teacher_sign_up_starts_waiting(self):
        self.firebase_post({"idToken": "t", "role": "teacher"}, {"uid": "t9", "email": "new@example.com"})
        self.assertFalse(self.store.get_user("t9")["teacher_approved"])

    def test_change_roles(self):
        self.sign_in_admin()
        self.act("s1", "make_teacher")
        self.assertEqual(self.store.get_user("s1")["role"], "teacher")
        self.assertTrue(self.store.get_user("s1")["teacher_approved"])
        self.act("s1", "make_student")
        self.assertEqual(self.store.get_user("s1")["role"], "student")

    def test_turning_off_signs_the_person_out(self):
        self.sign_in_admin()
        self.act("s1", "turn_off")
        self.assertFalse(self.store.get_user("s1")["is_active"])
        resp = self.firebase_post({"idToken": "t"}, {"uid": "s1", "email": "stu@example.com"})
        self.assertEqual(resp.status_code, 403)

    def test_admin_cannot_lock_themselves_out(self):
        self.sign_in_admin()
        self.act("a1", "turn_off")
        self.act("a1", "remove_admin")
        profile = self.store.get_user("a1")
        self.assertTrue(profile["is_active"])
        self.assertTrue(profile["is_staff"])

    def test_back_only_goes_to_this_site(self):
        self.sign_in_admin()
        resp = self.client.post(reverse("admin_panel:person_action", args=["s1"]),
                                {"action": "make_teacher", "back": "https://evil.example.com/"})
        self.assertEqual(resp["Location"], reverse("admin_panel:people"))

    def test_manage_every_course(self):
        self.sign_in_admin()
        resp = self.client.get(reverse("admin_panel:courses"))
        self.assertContains(resp, "Python Essentials")
        self.client.post(reverse("admin_panel:course_action", args=["python-essentials"]), {"action": "unpublish"})
        self.assertIsNone(self.store.get_course("python-essentials"))
        self.client.post(reverse("admin_panel:course_action", args=["python-essentials"]), {"action": "publish"})
        self.client.post(reverse("admin_panel:course_action", args=["data-analytics-basics"]), {"action": "feature"})
        self.assertTrue(self.store.get_course("data-analytics-basics").is_featured)
        # Admins can edit starter courses with the course editor.
        self.assertEqual(self.client.get(reverse("teach:edit", args=["python-essentials"])).status_code, 200)

    def test_delete_course_asks_first(self):
        self.sign_in_admin()
        course = self.store.get_course("python-essentials")
        self.store.enroll("s1", "stu@example.com", course)
        url = reverse("admin_panel:course_delete", args=["python-essentials"])
        self.assertContains(self.client.get(url), "1 student")
        self.assertIsNotNone(self.store.get_course("python-essentials"))
        self.client.post(url)
        self.assertIsNone(self.store.get_course("python-essentials", published_only=False))
        self.assertEqual(self.store.list_enrollments("s1"), [])

    def test_contact_messages(self):
        msg_id = self.store.add_contact_message({"name": "N", "email": "n@example.com", "subject": "Hello there", "message": "Hi"})
        self.sign_in_admin()
        self.assertContains(self.client.get(reverse("admin_panel:messages")), "Hello there")
        self.client.post(reverse("admin_panel:message_action", args=[msg_id]), {"action": "resolve"})
        self.assertNotContains(self.client.get(reverse("admin_panel:messages")), "Hello there")
        self.assertContains(self.client.get(reverse("admin_panel:messages") + "?show=all"), "Hello there")

    def test_header_admin_link(self):
        self.sign_in_admin()
        self.assertContains(self.client.get(reverse("pages:about")), f'href="{reverse("admin_panel:overview")}"')


class AdminAccountTests(StoreTestCase):
    def test_admin_is_shown_as_admin_not_student(self):
        self.sign_in(uid="a1", email="admin@example.com", first_name="Ada", is_staff=True)
        self.store.create_user("s1", {"email": "stu@example.com", "role": "student", "is_active": True})
        students = self.client.get(reverse("admin_panel:people") + "?show=student")
        self.assertNotContains(students, "admin@example.com")
        self.assertContains(students, "stu@example.com")
        self.assertContains(self.client.get(reverse("admin_panel:people") + "?show=admin"), "admin@example.com")
        page = self.client.get(reverse("pages:about"))
        self.assertContains(page, '>Admin</a>')
        self.assertNotContains(page, ">My learning</a>")

    def test_admin_lands_on_admin_page_with_either_slider(self):
        self.store.create_user("a1", {"email": "admin@example.com", "is_staff": True, "is_active": True})
        for role in ("student", "teacher"):
            resp = self.firebase_post({"idToken": "t", "role": role}, {"uid": "a1", "email": "admin@example.com"})
            self.assertEqual(resp.json()["redirect"], "/admin/")

    def test_old_address_redirects(self):
        self.assertRedirects(self.client.get("/admin-panel/"), "/admin/", fetch_redirect_response=False)


class MakeAdminCommandTests(StoreTestCase):
    def test_make_and_remove_admin(self):
        self.store.create_user("u1", {"email": "me@example.com", "is_active": True})
        out = StringIO()
        call_command("make_admin", "Me@Example.com", stdout=out)
        self.assertTrue(self.store.get_user("u1")["is_staff"])
        self.assertIn("is now an admin", out.getvalue())
        call_command("make_admin", "me@example.com", "--remove", stdout=out)
        self.assertFalse(self.store.get_user("u1")["is_staff"])

    def test_unknown_email(self):
        with self.assertRaises(CommandError):
            call_command("make_admin", "nobody@example.com")
