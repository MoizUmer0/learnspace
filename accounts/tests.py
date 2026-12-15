from django.test import override_settings
from django.urls import reverse

from learnspace.testing import FIREBASE_ON, StoreTestCase


def claims(uid="uid-1", email="sara@example.com", name=None):
    data = {"uid": uid, "email": email, "email_verified": False}
    if name:
        data["name"] = name
    return data


class FirebaseSessionTests(StoreTestCase):
    def test_new_user_created_in_firestore_and_signed_in(self):
        resp = self.firebase_post(
            {"idToken": "t", "firstName": "Sara", "lastName": "Khan", "interest": "data", "remember": True},
            claims(),
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["redirect"], reverse("courses:dashboard"))
        profile = self.store.users["uid-1"]
        self.assertEqual(
            (profile["email"], profile["first_name"], profile["last_name"], profile["interest"], profile["is_active"]),
            ("sara@example.com", "Sara", "Khan", "data", True),
        )
        self.assertIn("last_login", profile)
        self.assertEqual(self.client.session["firebase_uid"], "uid-1")
        self.assertFalse(self.client.session.get_expire_at_browser_close())
        with override_settings(**FIREBASE_ON):
            dash = self.client.get(reverse("courses:dashboard"))
        self.assertContains(dash, "Hi Sara")

    def test_google_name_used_when_no_names_sent(self):
        self.firebase_post({"idToken": "t"}, claims(name="Ali Raza Khan"))
        profile = self.store.users["uid-1"]
        self.assertEqual((profile["first_name"], profile["last_name"]), ("Ali", "Raza Khan"))
        self.assertTrue(self.client.session.get_expire_at_browser_close())

    def test_bad_interest_falls_back(self):
        self.firebase_post({"idToken": "t", "interest": "hacking"}, claims())
        self.assertEqual(self.store.users["uid-1"]["interest"], "other")

    def test_returning_user_keeps_profile(self):
        self.store.create_user("uid-1", {"email": "sara@example.com", "first_name": "Sara", "is_active": True})
        resp = self.firebase_post({"idToken": "t", "firstName": "Other"}, claims(email="Sara@Example.com"))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(self.store.users["uid-1"]["first_name"], "Sara")
        self.assertEqual(len(self.store.users), 1)

    def test_bad_token_rejected(self):
        resp = self.firebase_post({"idToken": "forged"}, error=ValueError("bad token"))
        self.assertEqual(resp.status_code, 401)
        self.assertFalse(self.store.users)
        self.assertNotIn("firebase_uid", self.client.session)

    def test_token_without_email_rejected(self):
        resp = self.firebase_post({"idToken": "t"}, {"uid": "uid-1"})
        self.assertEqual(resp.status_code, 400)

    def test_inactive_user_rejected(self):
        self.store.create_user("uid-1", {"email": "sara@example.com", "is_active": False})
        resp = self.firebase_post({"idToken": "t"}, claims())
        self.assertEqual(resp.status_code, 403)

    def test_turning_off_signs_out_on_next_request(self):
        self.sign_in("uid-1")
        self.assertEqual(self.client.get(reverse("courses:dashboard")).status_code, 200)
        self.store.users["uid-1"]["is_active"] = False
        self.assertEqual(self.client.get(reverse("courses:dashboard")).status_code, 302)

    def test_unsafe_next_ignored(self):
        resp = self.firebase_post({"idToken": "t", "next": "https://evil.example/"}, claims())
        self.assertEqual(resp.json()["redirect"], reverse("courses:dashboard"))
        resp = self.firebase_post({"idToken": "t", "next": "/courses/python-essentials/"}, claims())
        self.assertEqual(resp.json()["redirect"], "/courses/python-essentials/")

    def test_csrf_required(self):
        from django.test import Client
        client = Client(enforce_csrf_checks=True)
        with override_settings(**FIREBASE_ON):
            resp = client.post(reverse("accounts:firebase_session"), "{}", content_type="application/json")
        self.assertEqual(resp.status_code, 403)

    def test_logout(self):
        self.sign_in()
        self.assertEqual(self.client.get(reverse("accounts:logout")).status_code, 405)
        resp = self.client.post(reverse("accounts:logout"))
        self.assertRedirects(resp, reverse("pages:home"), fetch_redirect_response=False)
        self.assertEqual(self.client.get(reverse("courses:dashboard")).status_code, 302)

    def test_staff_sees_admin_link(self):
        self.sign_in(is_staff=True)
        with override_settings(FIREBASE_CONSOLE_URL="https://console.example/fs"):
            self.assertContains(self.client.get("/"), "https://console.example/fs")
        self.store.users["uid-1"]["is_staff"] = False
        self.assertNotContains(self.client.get("/"), "Admin dashboard")


@override_settings(**FIREBASE_ON)
class SignInPageTests(StoreTestCase):
    def test_pages_load_firebase_script(self):
        for name in ["accounts:login", "accounts:register", "accounts:firebase_password_reset"]:
            resp = self.client.get(reverse(name))
            self.assertContains(resp, 'id="firebase-config"')
            self.assertContains(resp, "js/firebase-auth.js")
        login = self.client.get(reverse("accounts:login"))
        self.assertContains(login, "Continue with Google")
        self.assertContains(login, reverse("accounts:firebase_password_reset"))

    def test_post_without_javascript(self):
        resp = self.client.post(reverse("accounts:register"), {"email": "x@example.com"})
        self.assertContains(resp, "enable JavaScript")
        self.assertFalse(self.store.users)

    def test_signed_in_user_redirected(self):
        self.sign_in()
        self.assertRedirects(self.client.get(reverse("accounts:login")), reverse("courses:dashboard"),
                             fetch_redirect_response=False)


@override_settings(FIREBASE_ENABLED=False)
class FirebaseOffTests(StoreTestCase):
    def test_without_firebase_sign_in_is_unavailable(self):
        resp = self.client.get(reverse("accounts:login"))
        self.assertNotContains(resp, "firebase-auth.js")
        self.assertContains(resp, "Sign-in isn")
        resp = self.client.post(reverse("accounts:firebase_session"), "{}", content_type="application/json")
        self.assertEqual(resp.status_code, 404)
