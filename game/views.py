import csv
import uuid

from django.http import HttpResponse
from django.shortcuts import redirect, render

from .models import (
    FeedAttempt,
    FeedScenario,
    TrainingAttempt,
    TrainingItem,
)
from django.db import transaction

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
        activity = request.POST.get("activity")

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

        # Start Stage 2 as a new simulated-feed session.
        if activity == "stage2":
            request.session["participant_id"] = (
                participant_id
            )

            request.session.pop(
                "stage2_session_id",
                None,
            )

            request.session.pop(
                "stage2_scenario_id",
                None,
            )

            request.session["stage2_completed"] = False

            return redirect("stage2_feed")

        if mode not in VALID_MODES:
            return render(
                request,
                "game/home.html",
                {
                    "error": (
                        "Please select a valid training activity."
                    ),
                    "participant_id": participant_id,
                },
            )

        # Start a new Stage 1 guided-practice session.
        request.session["participant_id"] = participant_id
        request.session["training_session_id"] = str(
            uuid.uuid4()
        )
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

def select_active_feed_scenario():
    """Return the first active Stage 2 feed scenario."""

    return (
        FeedScenario.objects.filter(
            is_active=True,
        )
        .order_by(
            "display_order",
            "id",
        )
        .first()
    )


def stage2_feed(request):
    """
    Display and process the Stage 2 simulated social-media feed.
    """

    participant_id = request.session.get(
        "participant_id"
    )

    # Stage 2 currently reuses the participant ID created
    # through the existing home page.
    if not participant_id:
        return redirect("home")

    scenario = select_active_feed_scenario()

    if scenario is None:
        return HttpResponse(
            "No active Stage 2 feed is available.",
            status=503,
        )

    posts = list(
        scenario.posts.filter(
            is_active=True,
        ).order_by(
            "display_order",
            "id",
        )
    )

    if not posts:
        return HttpResponse(
            "The active Stage 2 feed contains no posts.",
            status=503,
        )

    stage2_session_id = request.session.get(
        "stage2_session_id"
    )

    stage2_scenario_id = request.session.get(
        "stage2_scenario_id"
    )

    # Start a new Stage 2 session when this is the first visit
    # or when the active scenario has changed.
    if (
        not stage2_session_id
        or stage2_scenario_id != scenario.id
    ):
        stage2_session_id = str(uuid.uuid4())

        request.session["stage2_session_id"] = (
            stage2_session_id
        )

        request.session["stage2_scenario_id"] = (
            scenario.id
        )

        request.session["stage2_completed"] = False

    existing_attempts = FeedAttempt.objects.filter(
        participant_id=participant_id,
        session_id=stage2_session_id,
        scenario=scenario,
    )

    # Prevent the same Stage 2 session from being submitted twice.
    if existing_attempts.exists():
        return redirect("stage2_results")

    context = {
        "participant_id": participant_id,
        "scenario": scenario,
        "posts": posts,
        "total_posts": len(posts),
    }

    if request.method == "POST":
        submitted_answers = {}
        missing_posts = []

        for post in posts:
            field_name = f"post_{post.id}"

            submitted_value = request.POST.get(
                field_name
            )

            submitted_answers[post.id] = (
                submitted_value
            )

            if submitted_value not in {
                "misinformation",
                "not_misinformation",
            }:
                missing_posts.append(post.id)

        if missing_posts:
            for post in posts:
                post.submitted_value = (
                    submitted_answers.get(post.id)
                )

            context["error"] = (
                "Please make a judgement for every post "
                "before submitting the feed."
            )

            return render(
                request,
                "game/stage2_feed.html",
                context,
            )

        with transaction.atomic():
            for post in posts:
                submitted_value = (
                    submitted_answers[post.id]
                )

                selected_as_misinformation = (
                    submitted_value
                    == "misinformation"
                )

                is_correct = (
                    selected_as_misinformation
                    == post.is_misinformation
                )

                FeedAttempt.objects.create(
                    participant_id=participant_id,
                    session_id=stage2_session_id,
                    scenario=scenario,
                    post=post,
                    selected_as_misinformation=(
                        selected_as_misinformation
                    ),
                    is_correct=is_correct,
                    confidence=None,
                )

        request.session["stage2_completed"] = True

        return redirect("stage2_results")

    return render(
        request,
        "game/stage2_feed.html",
        context,
    )


def stage2_results(request):
    """Display the results of the current Stage 2 session."""

    participant_id = request.session.get(
        "participant_id"
    )

    stage2_session_id = request.session.get(
        "stage2_session_id"
    )

    stage2_scenario_id = request.session.get(
        "stage2_scenario_id"
    )

    if (
        not participant_id
        or not stage2_session_id
        or not stage2_scenario_id
    ):
        return redirect("stage2_feed")

    scenario = FeedScenario.objects.filter(
        id=stage2_scenario_id,
    ).first()

    if scenario is None:
        return redirect("stage2_feed")

    attempts = list(
        FeedAttempt.objects.filter(
            participant_id=participant_id,
            session_id=stage2_session_id,
            scenario=scenario,
        )
        .select_related("post")
        .order_by(
            "post__display_order",
            "post__id",
        )
    )

    if not attempts:
        return redirect("stage2_feed")

    true_positives = 0
    true_negatives = 0
    false_positives = 0
    false_negatives = 0
    review_items = []

    for number, attempt in enumerate(
        attempts,
        start=1,
    ):
        post = attempt.post

        if (
            attempt.selected_as_misinformation
            and post.is_misinformation
        ):
            true_positives += 1

        elif (
            not attempt.selected_as_misinformation
            and not post.is_misinformation
        ):
            true_negatives += 1

        elif (
            attempt.selected_as_misinformation
            and not post.is_misinformation
        ):
            false_positives += 1

        else:
            false_negatives += 1

        review_items.append(
            {
                "number": number,
                "code": post.code,
                "author": post.author,
                "handle": post.handle,
                "content": post.content,
                "selected_as_misinformation": (
                    attempt.selected_as_misinformation
                ),
                "is_misinformation": (
                    post.is_misinformation
                ),
                "is_correct": attempt.is_correct,
                "technique": post.technique,
                "explanation": post.explanation,
            }
        )

    total_posts = len(attempts)

    correct_count = (
        true_positives + true_negatives
    )

    accuracy_percent = round(
        correct_count / total_posts * 100,
        1,
    )

    return render(
        request,
        "game/stage2_results.html",
        {
            "participant_id": participant_id,
            "scenario": scenario,
            "total_posts": total_posts,
            "correct_count": correct_count,
            "accuracy_percent": accuracy_percent,
            "true_positives": true_positives,
            "true_negatives": true_negatives,
            "false_positives": false_positives,
            "false_negatives": false_negatives,
            "review_items": review_items,
        },
    )