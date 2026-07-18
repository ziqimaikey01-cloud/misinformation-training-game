import csv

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
    return render(request, "game/home.html")


def task(request, mode):
    if mode not in VALID_MODES:
        return redirect("home")

    is_reflection_mode = mode == "reflection"

    # Only use active items assigned to the training phase.
    training_items = list(
        TrainingItem.objects.filter(
            phase=TrainingItem.Phase.TRAINING,
            is_active=True,
        )
    )

    # If the database contains no active training items, finish gracefully.
    if not training_items:
        return redirect("training_complete", mode=mode)

    # On GET, the item ID comes from ?item=1.
    # On POST, it comes from the hidden form field.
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
        # Opening the mode without an item ID starts from the first item.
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
            return render(request, "game/task.html", context)

        if is_reflection_mode and not reflection_text:
            context["error"] = (
                "Please provide a short reflection before submitting."
            )
            return render(request, "game/task.html", context)

        is_correct = (
            selected_answer == current_item.correct_answer
        )

        TrainingAttempt.objects.create(
            task_id=current_item.id,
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

    return render(request, "game/task.html", context)


def training_complete(request, mode):
    if mode not in VALID_MODES:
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
            "task_id",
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
                attempt.task_id,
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