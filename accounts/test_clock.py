from types import SimpleNamespace
from unittest import mock

from django.test import SimpleTestCase
from firebase_admin import auth

from accounts import firebase as fb

APP = SimpleNamespace(project_id="demo")
CLAIMS = {"iss": "https://securetoken.google.com/demo", "sub": "uid-1", "auth_time": 1000, "email": "a@b.c"}
TOO_EARLY = auth.InvalidIdTokenError("Token used too early, 1 < 2.")


class SlowClockTests(SimpleTestCase):
    def verify(self, sdk_error=TOO_EARLY, claims=None, user=None):
        user = user or SimpleNamespace(disabled=False, tokens_valid_after_timestamp=None)
        with mock.patch.object(fb, "get_app", return_value=APP), \
             mock.patch("firebase_admin.auth.verify_id_token", side_effect=sdk_error), \
             mock.patch("google.oauth2.id_token.verify_firebase_token", return_value=dict(claims or CLAIMS)) as wide, \
             mock.patch("firebase_admin.auth.get_user", return_value=user):
            return fb.verify_id_token("token"), wide

    def test_slow_clock_accepted_with_wider_allowance(self):
        claims, wide = self.verify()
        self.assertEqual(claims["uid"], "uid-1")
        self.assertEqual(wide.call_args.kwargs["audience"], "demo")
        self.assertEqual(wide.call_args.kwargs["clock_skew_in_seconds"], fb.MAX_CLOCK_SKEW_SECONDS)

    def test_other_token_errors_are_not_retried(self):
        with self.assertRaises(auth.InvalidIdTokenError):
            self.verify(sdk_error=auth.InvalidIdTokenError("Invalid signature"))

    def test_other_project_rejected(self):
        with self.assertRaises(ValueError):
            self.verify(claims={**CLAIMS, "iss": "https://securetoken.google.com/other"})

    def test_disabled_user_rejected(self):
        with self.assertRaises(auth.UserDisabledError):
            self.verify(user=SimpleNamespace(disabled=True, tokens_valid_after_timestamp=None))

    def test_revoked_token_rejected(self):
        with self.assertRaises(auth.RevokedIdTokenError):
            self.verify(user=SimpleNamespace(disabled=False, tokens_valid_after_timestamp=2_000_000))
