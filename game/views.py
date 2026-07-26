import csv
import uuid

from django.http import HttpResponse
# from django.shortcuts import get_object_or_404, redirect, render
from django.shortcuts import redirect, render

from .models import TrainingAttempt, TrainingItem


CUE_CHOICES = [
    "Emotional language",
    "Source cue",
    "Impersonation",
    "Conspiracy framing",
    "Clickbait language",
]

VALID_MODES = {"feedback", "reflection"}
TRAINING_LENGTH = 5


def select_next_training_item(current_level, answered_item_ids):
    """
    Select an unanswered item for the participant's current level.

    If no unanswered item exists at the current level, select the
    nearest available difficulty. A higher level is preferred when
    two candidate levels are equally close.
    """
    candidates = list(
        TrainingItem.objects.filter(
            phase=TrainingItem.Phase.TRAINING,
            is_active=True,
        )
        .exclude(id__in=answered_item_ids)
        .order_by("display_order", "id")
    )

    if not candidates:
        return None

    same_level_items = [
        item
        for item in candidates
        if item.difficulty == current_level
    ]

    if same_level_items:
        return same_level_items[0]

    return min(
        candidates,
        key=lambda item: (
            abs(item.difficulty - current_level),
            0 if item.difficulty > current_level else 1,
            item.display_order,
            item.id,
        ),
    )

def home(request):
    if request.method == "POST":
        participant_id = request.POST.get(
            "participant_id",
            "",
        ).strip()

        mode = request.POST.get("mode")

        if not participant_id:
            return render(
                request,
                "game/home.html",
                {
                    "error": "Please enter a participant ID.",
                },
            )

        if len(participant_id) > 50:
            return render(
                request,
                "game/home.html",
                {
                    "error": (
                        "Participant ID must contain no more "
                        "than 50 characters."
                    ),
                    "participant_id": participant_id,
                },
            )

        if mode not in VALID_MODES:
            return render(
                request,
                "game/home.html",
                {
                    "error": "Please select a valid training mode.",
                    "participant_id": participant_id,
                },
            )

        # Store the current training session in Django's session.
        # A new UUID is generated whenever a mode is started.
        request.session["participant_id"] = participant_id
        request.session["training_session_id"] = str(uuid.uuid4())
        request.session["training_mode"] = mode
        request.session["current_level"] = 1
        request.session["current_score"] = 0
        request.session["answered_item_ids"] = []
        request.session["questions_completed"] = 0

        return redirect("task", mode=mode)

    return render(request, "game/home.html")


def task(request, mode):
    if mode not in VALID_MODES:
        return redirect("home")

    participant_id = request.session.get("participant_id")
    session_id = request.session.get("training_session_id")
    session_mode = request.session.get("training_mode")

    current_level = request.session.get("current_level", 1)
    current_score = request.session.get("current_score", 0)

    answered_item_ids = request.session.get(
        "answered_item_ids",
        [],
    )
    questions_completed = request.session.get(
        "questions_completed",
        0,
    )

    # A participant must begin through the home page.
    # This also prevents changing mode in the URL during a session.
    if (
        not participant_id
        or not session_id
        or session_mode != mode
    ):
        return redirect("home")

    is_reflection_mode = mode == "reflection"

    active_item_count = TrainingItem.objects.filter(
        phase=TrainingItem.Phase.TRAINING,
        is_active=True,
    ).count()

    total_items = min(
        TRAINING_LENGTH,
        active_item_count,
    )

    if total_items == 0 or questions_completed >= total_items:
        return redirect(
            "training_complete",
            mode=mode,
        )

    current_item = select_next_training_item(
        current_level,
        answered_item_ids,
    )

    if current_item is None:
        return redirect(
            "training_complete",
            mode=mode,
        )

    current_number = questions_completed + 1

    context = {
        "task": current_item,
        "choices": CUE_CHOICES,
        "mode": mode,
        "is_reflection_mode": is_reflection_mode,
        "current_number": current_number,
        "total_items": total_items,
        "participant_id": participant_id,
        "current_level": current_level,
        "current_score": current_score,
    }

    if request.method == "POST":
        posted_item_id = request.POST.get("item_id")

        # Prevent stale forms or browser refreshes from submitting
        # an item that is no longer the expected current item.
        if (
            posted_item_id
            and posted_item_id != str(current_item.id)
        ):
            return redirect(
                "task",
                mode=mode,
            )

        if current_item.id in answered_item_ids:
            return redirect(
                "task",
                mode=mode,
            )

        selected_answer = request.POST.get("answer")
        confidence = request.POST.get("confidence")

        reflection_text = request.POST.get(
            "reflection_text",
            "",
        ).strip()

        try:
            confidence_value = int(confidence)
        except (TypeError, ValueError):
            confidence_value = None

        if (
            selected_answer not in CUE_CHOICES
            or confidence_value not in range(1, 6)
        ):
            context["error"] = (
                "Please select an answer and a confidence rating."
            )

            return render(
                request,
                "game/task.html",
                context,
            )

        if is_reflection_mode and not reflection_text:
            context["error"] = (
                "Please provide a short reflection before submitting."
            )

            return render(
                request,
                "game/task.html",
                context,
            )

        is_correct = (
            selected_answer == current_item.correct_answer
        )

        level_before = current_level

        if is_correct:
            score_awarded = level_before * 10
            level_after = min(level_before + 1, 5)
        else:
            score_awarded = 0
            level_after = level_before

        score_after = current_score + score_awarded

        updated_answered_item_ids = [
            *answered_item_ids,
            current_item.id,
        ]

        questions_completed_after = (
            questions_completed + 1
        )

        request.session["current_level"] = level_after
        request.session["current_score"] = score_after
        request.session["answered_item_ids"] = (
            updated_answered_item_ids
        )
        request.session["questions_completed"] = (
            questions_completed_after
        )

        TrainingAttempt.objects.create(
            participant_id=participant_id,
            session_id=session_id,
            task_id=current_item.id,
            item_difficulty=current_item.difficulty,
            level_before=level_before,
            level_after=level_after,
            score_awarded=score_awarded,
            score_after=score_after,
            post_author=current_item.author,
            post_content=current_item.content,
            selected_answer=selected_answer,
            correct_answer=current_item.correct_answer,
            is_correct=is_correct,
            confidence=confidence_value,
            training_mode=mode,
            reflection_text=reflection_text,
        )

        next_item = None

        if questions_completed_after < total_items:
            next_item = select_next_training_item(
                level_after,
                updated_answered_item_ids,
            )

        result_context = {
            "task": current_item,
            "selected_answer": selected_answer,
            "confidence": confidence_value,
            "reflection_text": reflection_text,
            "is_correct": is_correct,
            "mode": mode,
            "next_item": next_item,
            "current_number": current_number,
            "total_items": total_items,
            "participant_id": participant_id,
            "level_before": level_before,
            "level_after": level_after,
            "score_awarded": score_awarded,
            "score_after": score_after,
        }

        if is_reflection_mode:
            return render(
                request,
                "game/reflection_result.html",
                result_context,
            )

        return render(
            request,
            "game/feedback.html",
            result_context,
        )

    return render(
        request,
        "game/task.html",
        context,
    )


def training_complete(request, mode):
    if mode not in VALID_MODES:
        return redirect("home")

    participant_id = request.session.get("participant_id")
    session_id = request.session.get("training_session_id")
    session_mode = request.session.get("training_mode")

    current_level = request.session.get("current_level", 1)
    current_score = request.session.get("current_score", 0)

    answered_item_ids = request.session.get(
        "answered_item_ids",
        [],
    )
    questions_completed = request.session.get(
        "questions_completed",
        0,
    )

    
    if (
        not participant_id
        or not session_id
        or session_mode != mode
    ):
        return redirect("home")

    active_item_count = TrainingItem.objects.filter(
        phase=TrainingItem.Phase.TRAINING,
        is_active=True,
    ).count()

    planned_total = min(
        TRAINING_LENGTH,
        active_item_count,
    )

    next_item = select_next_training_item(
        current_level,
        answered_item_ids,
    )

    # Prevent opening the completion page before the session
    # has actually finished.
    if (
        questions_completed < planned_total
        and next_item is not None
    ):
        return redirect(
            "task",
            mode=mode,
        )

    total_items = questions_completed

    mode_label = (
        "Feedback-based mode"
        if mode == "feedback"
        else "Reflection-prompted mode"
    )

    review_items = []

    if mode == "reflection":
        attempts = list(
            TrainingAttempt.objects.filter(
                participant_id=participant_id,
                session_id=session_id,
                training_mode=mode,
            ).order_by("submitted_at")
        )

        training_items_by_id = TrainingItem.objects.in_bulk(
            [
                attempt.task_id
                for attempt in attempts
            ]
        )

        for number, attempt in enumerate(
            attempts,
            start=1,
        ):
            training_item = training_items_by_id.get(
                attempt.task_id
            )

            review_items.append(
                {
                    "number": number,
                    "post_author": attempt.post_author,
                    "post_content": attempt.post_content,
                    "selected_answer": (
                        attempt.selected_answer
                    ),
                    "correct_answer": (
                        attempt.correct_answer
                    ),
                    "is_correct": attempt.is_correct,
                    "confidence": attempt.confidence,
                    "reflection_text": (
                        attempt.reflection_text
                    ),
                    "explanation": (
                        training_item.explanation
                        if training_item
                        else "Explanation unavailable."
                    ),
                }
            )

    return render(
        request,
        "game/training_complete.html",
        {
            "mode": mode,
            "mode_label": mode_label,
            "total_items": total_items,
            "participant_id": participant_id,
            "current_level": current_level,
            "current_score": current_score,
            "review_items": review_items,
        },
    )


def export_attempts_csv(request):
    response = HttpResponse(content_type="text/csv")

    response["Content-Disposition"] = (
        'attachment; filename="training_attempts.csv"'
    )

    writer = csv.writer(response)

    writer.writerow(
        [
            "record_id",
            "participant_id",
            "session_id",
            "task_id",
            "item_difficulty",
            "level_before",
            "level_after",
            "score_awarded",
            "score_after",
            "post_author",
            "post_content",
            "selected_answer",
            "correct_answer",
            "is_correct",
            "confidence",
            "training_mode",
            "reflection_text",
            "submitted_at",
        ]
    )

    attempts = TrainingAttempt.objects.order_by("submitted_at")

    for attempt in attempts:
        writer.writerow(
            [
                attempt.id,
                attempt.participant_id,
                attempt.session_id,
                attempt.task_id,
                attempt.item_difficulty,
                attempt.level_before,
                attempt.level_after,
                attempt.score_awarded,
                attempt.score_after,
                attempt.post_author,
                attempt.post_content,
                attempt.selected_answer,
                attempt.correct_answer,
                attempt.is_correct,
                attempt.confidence,
                attempt.training_mode,
                attempt.reflection_text,
                attempt.submitted_at.isoformat(),
            ]
        )

    return response