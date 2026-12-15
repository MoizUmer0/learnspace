import json
from unittest import mock

from django.test import TestCase, override_settings
from django.urls import reverse

from .models import User

FIREBASE_ON = dict(
    FIREBASE_ENABLED=True,
    FIREBASE_WEB_CONFIG={"apiKey": "test-key", "authDomain": "demo.firebaseapp.com", "projectId": "demo"},
    FIREBASE_CREDENTIALS="unused-in-tests.json",
)


def claims(uid="uid-1", email="sara@example.com", verified=False, name=None):
    data = {"uid": uid, "email": email, "email_verified": verified}
    if name:
        data["name"] = name
    return data


@override_settings(**FIREBASE_ON)
class FirebaseSessionTests(TestCase):
    url = reverse("accounts:firebase_session")

    def post(self, body, token_claims=None, error=None):
        with mock.patch("accounts.firebase.verify_id_token") as verify:
            if error:
                verify.side_effect = error
            else:
                verify.return_value = token_claims
            return self.client.post(self.url, json.dumps(body), content_type="application/json")

    def test_new_user_created_and_signed_in(self):
        resp = self.post(
            {"idToken": "t", "firstName": "Sara", "lastName": "Khan", "interest": "data", "remember": True},
            claims(),
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["redirect"], reverse("courses:dashboard"))
        user = User.objects.get()
        self.assertEqual((user.email, user.firebase_uid, user.first_name, user.interest),
                         ("sara@example.com", "uid-1", "Sara", "data"))
        self.assertFalse(user.has_usable_password())
        self.assertEqual(int(self.client.session["_auth_user_id"]), user.pk)
        self.assertFalse(self.client.session.get_expire_at_browser_close())

    def test_google_name_used_when_no_names_sent(self):
        self.post({"idToken": "t"}, claims(name="Ali Raza Khan"))
        user = User.objects.get()
        self.assertEqual((user.first_name, user.last_name), ("Ali", "Raza Khan"))
        self.assertTrue(self.client.session.get_expire_at_browser_close())

    def test_returning_user_matched_by_uid(self):
        User.objects.create_user("sara@example.com", None, firebase_uid="uid-1")
        resp = self.post({"idToken": "t"}, claims(email="Sara@Example.com"))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(User.objects.count(), 1)

    def test_existing_email_linked_only_when_verified(self):
        User.objects.create_user("sara@example.com", "old-pass-123!")
        resp = self.post({"idToken": "t"}, claims(verified=False))
        self.assertEqual(resp.status_code, 409)
        self.assertIsNone(User.objects.get().firebase_uid)
        self.assertNotIn("_auth_user_id", self.client.session)

        resp = self.post({"idToken": "t"}, claims(verified=True))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(User.objects.get().firebase_uid, "uid-1")

    def test_email_owned_by_other_firebase_account_rejected(self):
        User.objects.create_user("sara@example.com", None, firebase_uid="someone-else")
        resp = self.post({"idToken": "t"}, claims(verified=True))
        self.assertEqual(resp.status_code, 409)

    def test_bad_token_rejected(self):
        resp = self.post({"idToken": "forged"}, error=ValueError("bad token"))
        self.assertEqual(resp.status_code, 401)
        self.assertFalse(User.objects.exists())

    def test_inactive_user_rejected(self):
        User.objects.create_user("sara@example.com", None, firebase_uid="uid-1", is_active=False)
        resp = self.post({"idToken": "t"}, claims())
        self.assertEqual(resp.status_code, 403)

    def test_unsafe_next_ignored(self):
        resp = self.post({"idToken": "t", "next": "https://evil.example/"}, claims())
        self.assertEqual(resp.json()["redirect"], reverse("courses:dashboard"))
        self.client.logout()
        resp = self.post({"idToken": "t", "next": "/courses/python-essentials/"}, claims())
        self.assertEqual(resp.json()["redirect"], "/courses/python-essentials/")

    def test_csrf_required(self):
        from django.test import Client
        client = Client(enforce_csrf_checks=True)
        resp = client.post(self.url, json.dumps({"idToken": "t"}), content_type="application/json")
        self.assertEqual(resp.status_code, 403)

    def test_pages_load_firebase_script(self):
        for name in ["accounts:login", "accounts:register", "accounts:firebase_password_reset"]:
            resp = self.client.get(reverse(name))
            self.assertContains(resp, 'id="firebase-config"')
            self.assertContains(resp, "js/firebase-auth.js")
        self.assertContains(self.client.get(reverse("accounts:login")), "Continue with Google")
        self.assertContains(self.client.get(reverse("accounts:login")), reverse("accounts:firebase_password_reset"))

    def test_plain_register_post_blocked(self):
        resp = self.client.post(reverse("accounts:register"), {"email": "x@example.com"})
        self.assertContains(resp, "enable JavaScript")
        self.assertFalse(User.objects.exists())


class FirebaseOffTests(TestCase):
    @override_settings(FIREBASE_ENABLED=False)
    def test_without_firebase_pages_use_django_forms(self):
        resp = self.client.get(reverse("accounts:login"))
        self.assertNotContains(resp, "firebase-auth.js")
        self.assertNotContains(resp, "Continue with Google")
        resp = self.client.post(reverse("accounts:firebase_session"), "{}", content_type="application/json")
        self.assertEqual(resp.status_code, 404)
