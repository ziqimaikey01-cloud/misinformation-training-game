import csv
from django.shortcuts import render
from .models import TrainingAttempt
from django.http import HttpResponse

# Create your views here.
SAMPLE_TASK = {
    "id": 1,
    "author": "Daily Health Updates",
    "content": "Doctors are hiding this one simple trick that can cure stress overnight. Share before it gets deleted!",
    "correct_answer": "Conspiracy framing",
    "explanation": (
        "This post suggests that doctors are hiding information and uses urgent language "
        "to make the claim seem more suspicious and emotionally persuasive."
    ),
}

CUE_CHOICES = [
    "Emotional language",
    "Source cue",
    "Impersonation",
    "Conspiracy framing",
    "Clickbait language",
]


def home(request):
    return render(request, "game/home.html")


def task(request):
    if request.method == "POST":
        selected_answer = request.POST.get("answer")
        confidence = request.POST.get("confidence")

        is_correct = selected_answer == SAMPLE_TASK["correct_answer"]

        TrainingAttempt.objects.create(
            task_id=SAMPLE_TASK["id"],
            post_author=SAMPLE_TASK["author"],
            post_content=SAMPLE_TASK["content"],
            selected_answer=selected_answer,
            correct_answer=SAMPLE_TASK["correct_answer"],
            is_correct=is_correct,
            confidence=int(confidence),
            training_mode="feedback",
        )
        
        return render(
            request,
            "game/feedback.html",
            {
                "task": SAMPLE_TASK,
                "selected_answer": selected_answer,
                "confidence": confidence,
                "is_correct": is_correct,
            },
        )

    return render(
        request,
        "game/task.html",
        {
            "task": SAMPLE_TASK,
            "choices": CUE_CHOICES,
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
                attempt.submitted_at.isoformat(),
            ]
        )

    return response