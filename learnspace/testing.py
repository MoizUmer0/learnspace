"""Test helpers. Each test gets a fresh in-memory store with the starter
courses, so tests never touch the real Firestore database."""

import json
from unittest import mock

from django.test import SimpleTestCase, override_settings
from django.urls import reverse

from .seed import seed_courses
from .store import MemoryStore, set_store

FIREBASE_ON = dict(
    FIREBASE_ENABLED=True,
    FIREBASE_WEB_CONFIG={"apiKey": "test-key", "authDomain": "demo.firebaseapp.com", "projectId": "demo"},
    FIREBASE_CREDENTIALS="unused-in-tests.json",
)


class StoreTestCase(SimpleTestCase):
    def _pre_setup(self):
        super()._pre_setup()
        self.store = MemoryStore()
        seed_courses(self.store)
        self._previous_store = set_store(self.store)

    def _post_teardown(self):
        set_store(self._previous_store)
        super()._post_teardown()

    def firebase_post(self, body, claims=None, error=None):
        """Posts to the Firebase sign-in endpoint with a faked token check."""
        with override_settings(**FIREBASE_ON), mock.patch("accounts.firebase.verify_id_token") as verify:
            if error:
                verify.side_effect = error
            else:
                verify.return_value = claims
            return self.client.post(
                reverse("accounts:firebase_session"), json.dumps(body), content_type="application/json"
            )

    def sign_in(self, uid="uid-1", email="ali@example.com", first_name="Ali", **profile):
        """Signs the test client in as a student (creating their profile)."""
        if self.store.get_user(uid) is None:
            self.store.create_user(uid, {"email": email, "first_name": first_name, "last_name": "",
                                         "interest": "other", "is_active": True, "is_staff": False, **profile})
        resp = self.firebase_post({"idToken": "t", "remember": True}, {"uid": uid, "email": email})
        assert resp.status_code == 200, resp.content
        return uid
