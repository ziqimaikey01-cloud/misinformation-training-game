from django.contrib import admin
from .models import TrainingAttempt

# Register your models here.

@admin.register(TrainingAttempt)
class TrainingAttemptAdmin(admin.ModelAdmin):
    list_display = (
        "task_id",
        "selected_answer",
        "correct_answer",
        "is_correct",
        "confidence",
        "training_mode",
        "submitted_at",
    )