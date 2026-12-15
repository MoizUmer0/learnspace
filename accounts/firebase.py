"""The Firebase Admin SDK: checks ID tokens sent by the browser, and gives
learnspace/store.py its connection to Firestore."""

import logging
import threading

from django.conf import settings

logger = logging.getLogger(__name__)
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
    app = get_app()
    try:
        return auth.verify_id_token(id_token, app=app, check_revoked=True, clock_skew_seconds=60)
    except auth.InvalidIdTokenError as exc:
        if "used too early" not in str(exc):
            raise
        # This computer's clock is behind Google's. The Admin SDK allows at
        # most 60 seconds, so check the token again with a wider allowance.
        return _verify_with_slow_clock(id_token, app)


# How far behind this computer's clock may be before sign-in fails.
MAX_CLOCK_SKEW_SECONDS = 300


def _verify_with_slow_clock(id_token, app):
    """The same checks as auth.verify_id_token(check_revoked=True): Google's
    signature, this project as audience and issuer, the user still enabled and
    the token not revoked. Only the time allowance is wider."""
    import google.auth.transport.requests
    from firebase_admin import auth
    from google.oauth2 import id_token as google_id_token

    project_id = app.project_id
    claims = google_id_token.verify_firebase_token(
        id_token,
        google.auth.transport.requests.Request(),
        audience=project_id,
        clock_skew_in_seconds=MAX_CLOCK_SKEW_SECONDS,
    )
    if claims.get("iss") != f"https://securetoken.google.com/{project_id}":
        raise ValueError("The ID token was issued for another Firebase project.")
    uid = claims.get("sub")
    if not isinstance(uid, str) or not uid or len(uid) > 128:
        raise ValueError("The ID token has no valid user ID.")
    user = auth.get_user(uid, app=app)
    if user.disabled:
        raise auth.UserDisabledError("This user account has been disabled.")
    valid_since = user.tokens_valid_after_timestamp  # milliseconds
    if valid_since and claims.get("auth_time", 0) * 1000 < valid_since:
        raise auth.RevokedIdTokenError("The ID token has been revoked.")
    logger.warning(
        "This computer's clock is behind Google's; sign-in was accepted with a "
        "wider time allowance. Sync the clock to fix this."
    )
    claims["uid"] = uid
    return claims
