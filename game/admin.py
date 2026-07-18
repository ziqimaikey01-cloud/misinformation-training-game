from django.contrib import admin
from .models import TrainingAttempt, TrainingItem

# Register your models here.

@admin.register(TrainingItem)
class TrainingItemAdmin(admin.ModelAdmin):
    list_display = (
        "code",
        "author",
        "correct_answer",
        "phase",
        "display_order",
        "is_active",
    )

    list_filter = (
        "phase",
        "correct_answer",
        "is_active",
    )

    search_fields = (
        "code",
        "author",
        "content",
        "correct_answer",
    )

    ordering = (
        "display_order",
        "id",
    )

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