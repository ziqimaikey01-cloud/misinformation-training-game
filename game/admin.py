from django.contrib import admin

from .models import (
    FeedAttempt,
    FeedPost,
    FeedScenario,
    TrainingAttempt,
    TrainingItem,
    AssessmentAttempt,
    AssessmentItem,
    ContentCreationAttempt,
)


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


class FeedPostInline(admin.TabularInline):
    model = FeedPost

    extra = 1

    fields = (
        "code",
        "author",
        "handle",
        "content",
        "is_misinformation",
        "technique",
        "explanation",
        "display_order",
        "is_active",
    )

    ordering = (
        "display_order",
        "id",
    )


@admin.register(FeedScenario)
class FeedScenarioAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "display_order",
        "is_active",
        "created_at",
    )

    list_filter = (
        "is_active",
        "created_at",
    )

    search_fields = (
        "title",
        "description",
    )

    ordering = (
        "display_order",
        "id",
    )

    inlines = (
        FeedPostInline,
    )


@admin.register(FeedPost)
class FeedPostAdmin(admin.ModelAdmin):
    list_display = (
        "code",
        "scenario",
        "author",
        "handle",
        "is_misinformation",
        "technique",
        "display_order",
        "is_active",
    )

    list_filter = (
        "scenario",
        "is_misinformation",
        "technique",
        "is_active",
    )

    search_fields = (
        "code",
        "author",
        "handle",
        "content",
        "technique",
        "explanation",
    )

    ordering = (
        "scenario",
        "display_order",
        "id",
    )

    list_select_related = (
        "scenario",
    )


@admin.register(FeedAttempt)
class FeedAttemptAdmin(admin.ModelAdmin):
    list_display = (
        "participant_id",
        "session_id",
        "scenario",
        "post",
        "selected_as_misinformation",
        "is_correct",
        "confidence",
        "submitted_at",
    )

    list_filter = (
        "scenario",
        "selected_as_misinformation",
        "is_correct",
        "confidence",
        "submitted_at",
    )

    search_fields = (
        "participant_id",
        "session_id",
        "scenario__title",
        "post__code",
        "post__author",
        "post__content",
    )

    ordering = (
        "-submitted_at",
    )

    list_select_related = (
        "scenario",
        "post",
    )

@admin.register(AssessmentItem)
class AssessmentItemAdmin(admin.ModelAdmin):
    list_display = (
        "code",
        "form_version",
        "author",
        "is_misinformation",
        "technique",
        "display_order",
        "is_active",
    )

    list_filter = (
        "form_version",
        "is_misinformation",
        "technique",
        "is_active",
    )

    search_fields = (
        "code",
        "author",
        "handle",
        "content",
        "technique",
        "explanation",
    )

    ordering = (
        "form_version",
        "display_order",
        "id",
    )


@admin.register(AssessmentAttempt)
class AssessmentAttemptAdmin(admin.ModelAdmin):
    list_display = (
        "participant_id",
        "evaluation_session_id",
        "phase",
        "item",
        "reliability_rating",
        "selected_as_misinformation",
        "classification_correct",
        "selected_technique",
        "technique_correct",
        "submitted_at",
    )

    list_filter = (
        "phase",
        "item__form_version",
        "classification_correct",
        "technique_correct",
        "reliability_rating",
        "submitted_at",
    )

    search_fields = (
        "participant_id",
        "evaluation_session_id",
        "item__code",
        "item__author",
        "item__content",
        "selected_technique",
    )

    ordering = (
        "-submitted_at",
    )

    list_select_related = (
        "item",
    )

@admin.register(ContentCreationAttempt)
class ContentCreationAttemptAdmin(admin.ModelAdmin):
    list_display = (
        "participant_id",
        "selected_technique",
        "confidence",
        "submitted_at",
    )

    list_filter = (
        "selected_technique",
        "confidence",
        "submitted_at",
    )

    search_fields = (
        "participant_id",
        "prompt_text",
        "post_content",
        "technique_explanation",
    )

    readonly_fields = (
        "session_id",
        "submitted_at",
    )

    ordering = (
        "-submitted_at",
        "-id",
    )