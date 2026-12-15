from django.conf import settings


def firebase(request):
    return {
        "firebase_enabled": settings.FIREBASE_ENABLED,
        "firebase_web_config": settings.FIREBASE_WEB_CONFIG if settings.FIREBASE_ENABLED else None,
        "firebase_sdk_version": settings.FIREBASE_JS_SDK_VERSION,
        "firebase_console_url": settings.FIREBASE_CONSOLE_URL,
    }
