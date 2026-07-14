from django.shortcuts import render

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