import csv
import uuid

from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render

from .models import TrainingAttempt, TrainingItem


CUE_CHOICES = [
    "Emotional language",
    "Source cue",
    "Impersonation",
    "Conspiracy framing",
    "Clickbait language",
]

VALID_MODES = {"feedback", "reflection"}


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

    # A participant must begin through the home page.
    # This also prevents changing mode in the URL during a session.
    if (
        not participant_id
        or not session_id
        or session_mode != mode
    ):
        return redirect("home")

    is_reflection_mode = mode == "reflection"

    training_items = list(
        TrainingItem.objects.filter(
            phase=TrainingItem.Phase.TRAINING,
            is_active=True,
        )
    )

    if not training_items:
        return redirect("training_complete", mode=mode)

    requested_item_id = (
        request.POST.get("item_id")
        or request.GET.get("item")
    )

    if requested_item_id:
        current_item = get_object_or_404(
            TrainingItem,
            id=requested_item_id,
            phase=TrainingItem.Phase.TRAINING,
            is_active=True,
        )
    else:
        current_item = training_items[0]

    current_index = next(
        index
        for index, item in enumerate(training_items)
        if item.id == current_item.id
    )

    current_number = current_index + 1
    total_items = len(training_items)

    next_item = None

    if current_index + 1 < total_items:
        next_item = training_items[current_index + 1]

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

        request.session["current_level"] = level_after
        request.session["current_score"] = score_after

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
    
    if (
        not participant_id
        or not session_id
        or session_mode != mode
    ):
        return redirect("home")

    total_items = TrainingItem.objects.filter(
        phase=TrainingItem.Phase.TRAINING,
        is_active=True,
    ).count()

    mode_label = (
        "Feedback-based mode"
        if mode == "feedback"
        else "Reflection-prompted mode"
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