import csv

from django.http import HttpResponse
from django.shortcuts import redirect, render

from .models import TrainingAttempt


SAMPLE_TASK = {
    "id": 1,
    "author": "Daily Health Updates",
    "content": (
        "Doctors are hiding this one simple trick that can cure stress "
        "overnight. Share before it gets deleted!"
    ),
    "correct_answer": "Conspiracy framing",
    "explanation": (
        "This post suggests that doctors are hiding information and uses "
        "urgent language to make the claim seem more suspicious and "
        "emotionally persuasive."
    ),
}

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

    context = {
        "task": SAMPLE_TASK,
        "choices": CUE_CHOICES,
        "mode": mode,
        "is_reflection_mode": is_reflection_mode,
    }

    if request.method == "POST":
        selected_answer = request.POST.get("answer")
        confidence = request.POST.get("confidence")
        reflection_text = request.POST.get("reflection_text", "").strip()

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

        is_correct = selected_answer == SAMPLE_TASK["correct_answer"]

        TrainingAttempt.objects.create(
            task_id=SAMPLE_TASK["id"],
            post_author=SAMPLE_TASK["author"],
            post_content=SAMPLE_TASK["content"],
            selected_answer=selected_answer,
            correct_answer=SAMPLE_TASK["correct_answer"],
            is_correct=is_correct,
            confidence=confidence_value,
            training_mode=mode,
            reflection_text=reflection_text,
        )

        result_context = {
            "task": SAMPLE_TASK,
            "selected_answer": selected_answer,
            "confidence": confidence_value,
            "reflection_text": reflection_text,
            "is_correct": is_correct,
            "mode": mode,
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