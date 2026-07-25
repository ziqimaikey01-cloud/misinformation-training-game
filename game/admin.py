from django.contrib import admin

from .models import TrainingAttempt, TrainingItem


@admin.register(TrainingItem)
class TrainingItemAdmin(admin.ModelAdmin):
    list_display = (
        "code",
        "author",
        "correct_answer",
        "difficulty",
        "phase",
        "display_order",
        "is_active",
    )

    list_filter = (
        "phase",
        "difficulty",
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
        "difficulty",
        "display_order",
        "id",
    )


@admin.register(TrainingAttempt)
class TrainingAttemptAdmin(admin.ModelAdmin):
    list_display = (
        "participant_id",
        "session_id",
        "task_id",
        "item_difficulty",
        "level_before",
        "level_after",
        "score_awarded",
        "score_after",
        "selected_answer",
        "is_correct",
        "confidence",
        "training_mode",
        "submitted_at",
    )

    list_filter = (
        "item_difficulty",
        "level_before",
        "level_after",
        "is_correct",
        "training_mode",
        "submitted_at",
    )

    search_fields = (
        "participant_id",
        "session_id",
        "post_author",
        "post_content",
        "selected_answer",
    )

    ordering = (
        "-submitted_at",
    )