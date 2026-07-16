from django.urls import path
from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("task/<str:mode>/", views.task, name="task"),
    path(
        "export/attempts.csv",
        views.export_attempts_csv,
        name="export_attempts_csv",
    ),
]