"""The Firebase Admin SDK: checks ID tokens sent by the browser, and gives
learnspace/store.py its connection to Firestore."""

import threading

from django.conf import settings

_lock = threading.Lock()
_app = None


class FirebaseNotConfigured(Exception):
    pass


def get_app():
    global _app
    if _app is not None:
        return _app
    if not settings.FIREBASE_CREDENTIALS:
        raise FirebaseNotConfigured("No Firebase service account key is set up.")
    with _lock:
        if _app is None:
            import firebase_admin
            from firebase_admin import credentials

            cred = credentials.Certificate(settings.FIREBASE_CREDENTIALS)
            _app = firebase_admin.initialize_app(cred, name="learnspace")
    return _app


def verify_id_token(id_token):
    """Returns the decoded token (uid, email, email_verified, name, ...).

    Raises ValueError, or one of firebase_admin.auth's errors, when the token
    is missing, malformed, expired, revoked or for another Firebase project.
    """
    from firebase_admin import auth

    if not id_token:
        raise ValueError("No ID token was sent.")
    return auth.verify_id_token(id_token, app=get_app(), check_revoked=True, clock_skew_seconds=10)
