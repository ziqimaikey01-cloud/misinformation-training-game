from django.urls import path

from . import views


urlpatterns = [
    path(
        "",
        views.home,
        name="home",
    ),
    path(
        "task/<str:mode>/",
        views.task,
        name="task",
    ),
    path(
        "complete/<str:mode>/",
        views.training_complete,
        name="training_complete",
    ),
    path(
        "stage-2/",
        views.stage2_feed,
        name="stage2_feed",
    ),
    path(
        "stage-2/results/",
        views.stage2_results,
        name="stage2_results",
    ),
        path(
        "assessment/<str:phase>/",
        views.assessment,
        name="assessment",
    ),
    path(
        "evaluation/results/",
        views.evaluation_results,
        name="evaluation_results",
    ),
    path(
        "export/attempts.csv",
        views.export_attempts_csv,
        name="export_attempts_csv",
    ),
]