from django.urls import path

from . import views


urlpatterns = [
    path("", views.home, name="home"),
    path("task/<str:mode>/", views.task, name="task"),
    path(
        "complete/<str:mode>/",
        views.training_complete,
        name="training_complete",
    ),
    path(
        "export/attempts.csv",
        views.export_attempts_csv,
        name="export_attempts_csv",
    ),
]