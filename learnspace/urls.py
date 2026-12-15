from django.urls import include, path
from django.views.generic import RedirectView

urlpatterns = [
    path("accounts/", include("accounts.urls")),
    path("courses/", include("courses.urls")),
    path("contact/", include("contact.urls")),
    path("teach/", include("courses.teach")),
    path("admin/", include("accounts.admin_panel")),
    path("admin-panel/", RedirectView.as_view(url="/admin/")),  # The old address.
    path("", include("courses.page_urls")),
]
