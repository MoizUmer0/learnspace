from django.test import TestCase
from django.urls import reverse

from .models import User

GOOD = {
    "first_name": "Sara", "last_name": "Khan", "email": "Sara@Example.com", "interest": "python",
    "password": "learn-space-42!", "confirm_password": "learn-space-42!", "accept_terms": "on",
}


class RegisterTests(TestCase):
    def test_register_creates_user_and_signs_in(self):
        resp = self.client.post(reverse("accounts:register"), GOOD)
        self.assertRedirects(resp, reverse("courses:dashboard"))
        user = User.objects.get()
        self.assertEqual(user.email, "sara@example.com")
        self.assertEqual(user.interest, "python")
        self.assertTrue(user.check_password(GOOD["password"]))
        self.assertEqual(int(self.client.session["_auth_user_id"]), user.pk)

    def test_mismatched_passwords_rejected(self):
        resp = self.client.post(reverse("accounts:register"), {**GOOD, "confirm_password": "other-pass-99!"})
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "The two passwords don&#x27;t match.")
        self.assertFalse(User.objects.exists())

    def test_duplicate_email_rejected(self):
        User.objects.create_user("sara@example.com", "x-pass-1234!")
        resp = self.client.post(reverse("accounts:register"), GOOD)
        self.assertContains(resp, "already exists")

    def test_terms_required_and_values_kept(self):
        data = {k: v for k, v in GOOD.items() if k != "accept_terms"}
        resp = self.client.post(reverse("accounts:register"), data)
        self.assertContains(resp, "Please accept the terms")
        self.assertContains(resp, 'value="Sara"')
        self.assertContains(resp, '<option value="python" selected>')

    def test_weak_password_rejected(self):
        resp = self.client.post(reverse("accounts:register"), {**GOOD, "password": "123", "confirm_password": "123"})
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(User.objects.exists())


class LoginTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("ali@example.com", "learn-space-42!", first_name="Ali")

    def test_login_success_case_insensitive_email(self):
        resp = self.client.post(reverse("accounts:login"), {"email": "ALI@example.com", "password": "learn-space-42!"})
        self.assertRedirects(resp, reverse("courses:dashboard"))

    def test_login_without_remember_me_expires_at_browser_close(self):
        self.client.post(reverse("accounts:login"), {"email": "ali@example.com", "password": "learn-space-42!"})
        self.assertTrue(self.client.session.get_expire_at_browser_close())

    def test_login_with_remember_me_persists(self):
        self.client.post(reverse("accounts:login"),
                         {"email": "ali@example.com", "password": "learn-space-42!", "remember_me": "on"})
        self.assertFalse(self.client.session.get_expire_at_browser_close())

    def test_bad_password(self):
        resp = self.client.post(reverse("accounts:login"), {"email": "ali@example.com", "password": "nope"})
        self.assertContains(resp, "don&#x27;t match an account")

    def test_next_is_followed_only_when_safe(self):
        url = reverse("accounts:login")
        creds = {"email": "ali@example.com", "password": "learn-space-42!"}
        resp = self.client.post(url, {**creds, "next": "/courses/python-essentials/"})
        self.assertRedirects(resp, "/courses/python-essentials/")
        self.client.logout()
        resp = self.client.post(url, {**creds, "next": "https://evil.example/"})
        self.assertRedirects(resp, reverse("courses:dashboard"))

    def test_logout_requires_post(self):
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(reverse("accounts:logout")).status_code, 405)
        resp = self.client.post(reverse("accounts:logout"))
        self.assertRedirects(resp, reverse("pages:home"))

    def test_password_reset_sends_email(self):
        from django.core import mail
        resp = self.client.post(reverse("accounts:password_reset"), {"email": "ali@example.com"})
        self.assertRedirects(resp, reverse("accounts:password_reset_done"))
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("/accounts/reset/", mail.outbox[0].body)
