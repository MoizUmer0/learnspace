from django.urls import path

from . import views

app_name = "courses"

urlpatterns = [
    path("", views.course_list, name="list"),
    path("my-learning/", views.dashboard, name="dashboard"),
    path("<slug:slug>/", views.course_detail, name="detail"),
    path("<slug:slug>/enroll/", views.enroll, name="enroll"),
    path("<slug:slug>/modules/<int:module_id>/toggle/", views.toggle_module, name="toggle_module"),
]
