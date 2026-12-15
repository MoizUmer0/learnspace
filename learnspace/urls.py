from django.urls import include, path

urlpatterns = [
    path("accounts/", include("accounts.urls")),
    path("courses/", include("courses.urls")),
    path("contact/", include("contact.urls")),
    path("teach/", include("courses.teach")),
    path("admin-panel/", include("accounts.admin_panel")),
    path("", include("courses.page_urls")),
]
