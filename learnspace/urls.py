from django.urls import include, path

urlpatterns = [
    path("accounts/", include("accounts.urls")),
    path("courses/", include("courses.urls")),
    path("contact/", include("contact.urls")),
    path("", include("courses.page_urls")),
]
