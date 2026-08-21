import csv
import uuid

from django.db import transaction
from django.http import HttpResponse
from django.shortcuts import redirect, render

from .models import (
    AssessmentAttempt,
    AssessmentItem,
    FeedAttempt,
    FeedScenario,
    TrainingAttempt,
    TrainingItem,
    ContentCreationAttempt,
)

CUE_CHOICES = [
    "Emotional language",
    "Source cue",
    "Impersonation",
    "Conspiracy framing",
    "Clickbait language",
]

ASSESSMENT_TECHNIQUES = [
    "Impersonation",
    "Emotional language",
    "Conspiracy framing",
    "Polarisation",
]

VALID_ASSESSMENT_PHASES = {
    "pre",
    "post",
}

VALID_MODES = {"feedback", "reflection"}
TRAINING_LENGTH = 5

STAGE3_PROMPT = (
    "A fictional university is considering a new attendance "
    "policy for the next academic year. Create a simulated "
    "social-media post about this fictional situation."
)

def initialise_stage1_session(request, mode):
    """
    Initialise a new Stage 1 session for the assigned
    evaluation condition.
    """

    request.session["training_session_id"] = str(
        uuid.uuid4()
    )
    request.session["training_mode"] = mode
    request.session["current_level"] = 1
    request.session["current_score"] = 0
    request.session["answered_item_ids"] = []
    request.session["questions_completed"] = 0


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
    # Preserve the participant ID when returning to the home page.
    participant_id = request.session.get(
        "participant_id",
        "",
    )

    if request.method == "POST":
        submitted_participant_id = request.POST.get(
            "participant_id",
            "",
        ).strip()

        # if submitted_participant_id:
        #     participant_id = submitted_participant_id
        participant_id = submitted_participant_id

        mode = request.POST.get("mode")
        activity = request.POST.get("activity")

        if not participant_id:
            return render(
                request,
                "game/home.html",
                {
                    "error": "Please enter a participant ID.",
                    "participant_id": participant_id,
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

        # Start a new pre-test / post-test evaluation session.

        if activity == "evaluation":

            # Resume an unfinished controlled evaluation instead
            # of replacing it with a new evaluation session.
            if (
                request.session.get(
                    "evaluation_active",
                    False,
                )
                and not request.session.get(
                    "evaluation_post_completed",
                    False,
                )
            ):
                if not request.session.get(
                    "evaluation_pre_completed",
                    False,
                ):
                    return redirect(
                        "assessment",
                        phase="pre",
                    )

                assigned_mode = request.session.get(
                    "evaluation_training_mode"
                )

                if assigned_mode not in VALID_MODES:
                    return redirect("home")

                if not request.session.get(
                    "evaluation_stage1_completed",
                    False,
                ):
                    if not request.session.get(
                        "training_session_id"
                    ):
                        initialise_stage1_session(
                            request,
                            assigned_mode,
                        )

                    return redirect(
                        "task",
                        mode=assigned_mode,
                    )

                if not request.session.get(
                    "evaluation_stage2_completed",
                    False,
                ):
                    return redirect("stage2_feed")

                if not request.session.get(
                    "evaluation_stage3_completed",
                    False,
                ):
                    return redirect("stage3_create")

                return redirect(
                    "assessment",
                    phase="post",
                )

            # Prevent a participant who has already completed
            # the controlled evaluation from starting it again.
            already_completed = AssessmentAttempt.objects.filter(
                participant_id=participant_id,
                phase="post",
            ).exists()

            if already_completed:
                return render(
                    request,
                    "game/home.html",
                    {
                        "error": (
                            "This participant ID has already completed "
                            "the evaluation."
                        ),
                        "participant_id": participant_id,
                    },
                )
            evaluation_uuid = uuid.uuid4()

            if evaluation_uuid.int % 2 == 0:
                pre_form = "A"
                post_form = "B"
            else:
                pre_form = "B"
                post_form = "A"

            # Use a separate bit of the UUID so that
            # assessment form order and training mode are
            # not directly tied to each other.
            if (evaluation_uuid.int // 2) % 2 == 0:
                assigned_mode = "feedback"
            else:
                assigned_mode = "reflection"

            request.session["participant_id"] = (
                participant_id
            )

            request.session["evaluation_session_id"] = (
                str(evaluation_uuid)
            )

            request.session["evaluation_pre_form"] = (
                pre_form
            )

            request.session["evaluation_post_form"] = (
                post_form
            )

            request.session[
                "evaluation_training_mode"
            ] = assigned_mode

            request.session[
                "evaluation_pre_completed"
            ] = False

            request.session[
                "evaluation_stage1_completed"
            ] = False

            request.session[
                "evaluation_stage2_completed"
            ] = False

            request.session[
                "evaluation_stage3_completed"
            ] = False

            request.session[
                "evaluation_post_completed"
            ] = False

            request.session["evaluation_active"] = True

            # Remove previous standalone activity state.
            request.session.pop(
                "training_session_id",
                None,
            )
            request.session.pop(
                "training_mode",
                None,
            )
            request.session.pop(
                "answered_item_ids",
                None,
            )
            request.session.pop(
                "questions_completed",
                None,
            )
            request.session.pop(
                "stage2_session_id",
                None,
            )
            request.session.pop(
                "stage2_scenario_id",
                None,
            )
            request.session.pop(
                "stage3_attempt_id",
                None,
            )

            return redirect(
                "assessment",
                phase="pre",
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

        # Start Stage 3 as a new content-creation session.
        if activity == "stage3":
            request.session["participant_id"] = participant_id

            request.session.pop(
                "stage3_attempt_id",
                None,
            )

            return redirect("stage3_create")

        # Prevent standalone Stage 1 activities from
        # bypassing an unfinished controlled evaluation.
        if (
            mode in VALID_MODES
            and request.session.get(
                "evaluation_active",
                False,
            )
            and not request.session.get(
                "evaluation_post_completed",
                False,
            )
        ):
            if not request.session.get(
                "evaluation_pre_completed",
                False,
            ):
                return redirect(
                    "assessment",
                    phase="pre",
                )

            assigned_mode = request.session.get(
                "evaluation_training_mode"
            )

            if assigned_mode not in VALID_MODES:
                return redirect("home")

            if not request.session.get(
                "evaluation_stage1_completed",
                False,
            ):
                if not request.session.get(
                    "training_session_id"
                ):
                    initialise_stage1_session(
                        request,
                        assigned_mode,
                    )

                return redirect(
                    "task",
                    mode=assigned_mode,
                )

            if not request.session.get(
                "evaluation_stage2_completed",
                False,
            ):
                return redirect("stage2_feed")

            if not request.session.get(
                "evaluation_stage3_completed",
                False,
            ):
                return redirect("stage3_create")

            return redirect(
                "assessment",
                phase="post",
            )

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

    return render(
        request,
        "game/home.html",
        {
            "participant_id": participant_id,
        },
    )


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

    # A valid Stage 1 session must already exist, and the
    # URL mode must match the mode stored for that session.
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

    # Record that Stage 1 has been completed as part of
    # the controlled evaluation sequence.
    evaluation_active = request.session.get(
        "evaluation_active",
        False,
    )

    if evaluation_active:
        request.session[
            "evaluation_stage1_completed"
        ] = True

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
            "evaluation_active": evaluation_active,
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

    # Prevent participants in the controlled evaluation
    # from entering Stage 2 before completing Stage 1.
    if (
        request.session.get(
            "evaluation_active",
            False,
        )
        and not request.session.get(
            "evaluation_stage1_completed",
            False,
        )
    ):
        # A participant who has not completed the pre-test
        # must return to the beginning of the evaluation.
        if not request.session.get(
            "evaluation_pre_completed",
            False,
        ):
            return redirect(
                "assessment",
                phase="pre",
            )

        assigned_mode = request.session.get(
            "evaluation_training_mode"
        )

        if assigned_mode not in VALID_MODES:
            return redirect("home")

        # Recover the assigned Stage 1 session if its
        # technical session state is missing.
        if not request.session.get(
            "training_session_id"
        ):
            initialise_stage1_session(
                request,
                assigned_mode,
            )

        return redirect(
            "task",
            mode=assigned_mode,
        )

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

        # Record that Stage 2 has been completed as part of
        # the controlled evaluation sequence.
        if request.session.get(
            "evaluation_active",
            False,
        ):
            request.session[
                "evaluation_stage2_completed"
            ] = True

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

    evaluation_active = request.session.get(
        "evaluation_active",
        False,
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
            "evaluation_active": evaluation_active,
        },
    )

def stage3_create(request):
    """
    Display and process the Stage 3 content-creation task.
    """

    participant_id = request.session.get(
        "participant_id"
    )

    if not participant_id:
        return redirect("home")

    # Prevent participants in the controlled evaluation
    # from entering Stage 3 before completing Stage 2.
    if request.session.get(
        "evaluation_active",
        False,
    ):
        if not request.session.get(
            "evaluation_stage2_completed",
            False,
        ):
            return redirect("stage2_feed")

        # Prevent duplicate Stage 3 submissions by
        # returning completed participants to their result.
        if request.session.get(
            "evaluation_stage3_completed",
            False,
        ):
            return redirect("stage3_result")

    technique_choices = [
        value
        for value, label in (
            ContentCreationAttempt
            .TECHNIQUE_CHOICES
        )
    ]

    confidence_choices = [
        value
        for value, label in (
            ContentCreationAttempt
            .CONFIDENCE_CHOICES
        )
    ]

    form_data = {
        "selected_technique": "",
        "post_content": "",
        "technique_explanation": "",
        "confidence": "",
    }

    errors = []

    if request.method == "POST":
        form_data = {
            "selected_technique": (
                request.POST.get(
                    "selected_technique",
                    "",
                ).strip()
            ),
            "post_content": (
                request.POST.get(
                    "post_content",
                    "",
                ).strip()
            ),
            "technique_explanation": (
                request.POST.get(
                    "technique_explanation",
                    "",
                ).strip()
            ),
            "confidence": (
                request.POST.get(
                    "confidence",
                    "",
                ).strip()
            ),
        }

        if (
            form_data["selected_technique"]
            not in technique_choices
        ):
            errors.append(
                "Please select a misinformation "
                "technique."
            )

        if not form_data["post_content"]:
            errors.append(
                "Please create a simulated post."
            )

        if len(form_data["post_content"]) < 20:
            errors.append(
                "The simulated post must contain "
                "at least 20 characters."
            )

        if not form_data["technique_explanation"]:
            errors.append(
                "Please explain how the selected "
                "technique was used."
            )

        try:
            confidence = int(
                form_data["confidence"]
            )
        except (TypeError, ValueError):
            confidence = None

        if confidence not in confidence_choices:
            errors.append(
                "Please select a confidence rating."
            )

        if not errors:
            attempt = (
                ContentCreationAttempt.objects.create(
                    participant_id=participant_id,
                    prompt_text=STAGE3_PROMPT,
                    selected_technique=(
                        form_data[
                            "selected_technique"
                        ]
                    ),
                    post_content=(
                        form_data["post_content"]
                    ),
                    technique_explanation=(
                        form_data[
                            "technique_explanation"
                        ]
                    ),
                    confidence=confidence,
                )
            )

            request.session[
                "stage3_attempt_id"
            ] = attempt.id

            # Record completion of Stage 3 when this task is
            # part of the controlled evaluation sequence.
            if request.session.get(
                "evaluation_active",
                False,
            ):
                request.session[
                    "evaluation_stage3_completed"
                ] = True

            return redirect("stage3_result")

    return render(
        request,
        "game/stage3_create.html",
        {
            "participant_id": participant_id,
            "prompt_text": STAGE3_PROMPT,
            "technique_choices": (
                ContentCreationAttempt
                .TECHNIQUE_CHOICES
            ),
            "confidence_choices": (
                ContentCreationAttempt
                .CONFIDENCE_CHOICES
            ),
            "form_data": form_data,
            "errors": errors,
        },
    )

def stage3_result(request):
    """
    Display the participant's completed Stage 3 submission.
    """

    participant_id = request.session.get(
        "participant_id"
    )

    attempt_id = request.session.get(
        "stage3_attempt_id"
    )

    if not participant_id or not attempt_id:
        return redirect("home")

    attempt = (
        ContentCreationAttempt.objects.filter(
            id=attempt_id,
            participant_id=participant_id,
        ).first()
    )

    if not attempt:
        return redirect("home")

    evaluation_active = request.session.get(
        "evaluation_active",
        False,
    )

    return render(
        request,
        "game/stage3_result.html",
        {
            "participant_id": participant_id,
            "attempt": attempt,
            "evaluation_active": evaluation_active,
        },
    )

def get_assessment_form_for_phase(request, phase):
    """Return the assigned form version for a test phase."""

    if phase == "pre":
        return request.session.get(
            "evaluation_pre_form"
        )

    return request.session.get(
        "evaluation_post_form"
    )


def calculate_average(values):
    """Return a rounded mean or None for an empty list."""

    if not values:
        return None

    return round(
        sum(values) / len(values),
        2,
    )


def assessment(request, phase):
    """
    Display and process either the pre-test or post-test.

    Both phases use the same question format but different
    counterbalanced assessment forms.
    """

    if phase not in VALID_ASSESSMENT_PHASES:
        return redirect("home")

    participant_id = request.session.get(
        "participant_id"
    )

    evaluation_session_id = request.session.get(
        "evaluation_session_id"
    )

    form_version = get_assessment_form_for_phase(
        request,
        phase,
    )

    if (
        not participant_id
        or not evaluation_session_id
        or form_version not in {"A", "B"}
    ):
        return redirect("home")

    # Enforce the controlled evaluation sequence before
    # allowing access to the post-test.
    if phase == "post":
        if not request.session.get(
            "evaluation_pre_completed",
            False,
        ):
            return redirect(
                "assessment",
                phase="pre",
            )

        if request.session.get(
            "evaluation_active",
            False,
        ):
            if not request.session.get(
                "evaluation_stage1_completed",
                False,
            ):
                return redirect("stage2_feed")

            if not request.session.get(
                "evaluation_stage2_completed",
                False,
            ):
                return redirect("stage2_feed")

            if not request.session.get(
                "evaluation_stage3_completed",
                False,
            ):
                return redirect("stage3_create")

    items = list(
        AssessmentItem.objects.filter(
            form_version=form_version,
            is_active=True,
        ).order_by(
            "display_order",
            "id",
        )
    )

    if not items:
        return HttpResponse(
            (
                f"No active assessment items are "
                f"available for Form {form_version}."
            ),
            status=503,
        )

    existing_attempts = (
        AssessmentAttempt.objects.filter(
            participant_id=participant_id,
            evaluation_session_id=(
                evaluation_session_id
            ),
            phase=phase,
        )
    )

    # Prevent duplicate submissions caused by refreshes or
    # direct navigation back to a completed assessment.
    if existing_attempts.exists():
        if phase == "post":
            return redirect("evaluation_results")

        request.session[
            "evaluation_pre_completed"
        ] = True

        assigned_mode = request.session.get(
            "evaluation_training_mode"
        )

        if assigned_mode not in VALID_MODES:
            return redirect("home")

        # Do not create another Stage 1 session when the
        # completed pre-test page is refreshed.
        if not request.session.get(
            "training_session_id"
        ):
            initialise_stage1_session(
                request,
                assigned_mode,
            )

        return redirect(
            "task",
            mode=assigned_mode,
        )

    phase_label = (
        "Pre-test"
        if phase == "pre"
        else "Post-test"
    )

    context = {
        "participant_id": participant_id,
        "phase": phase,
        "phase_label": phase_label,
        "form_version": form_version,
        "items": items,
        "total_items": len(items),
        "technique_choices": (
            ASSESSMENT_TECHNIQUES
        ),
        "reliability_choices": range(1, 8),
    }

    if request.method == "POST":
        submitted_answers = {}
        invalid_items = []

        for item in items:
            reliability_raw = request.POST.get(
                f"reliability_{item.id}"
            )

            classification = request.POST.get(
                f"classification_{item.id}"
            )

            selected_technique = request.POST.get(
                f"technique_{item.id}",
                "",
            ).strip()

            try:
                reliability_rating = int(
                    reliability_raw
                )
            except (TypeError, ValueError):
                reliability_rating = None

            valid_reliability = (
                reliability_rating in range(1, 8)
            )

            valid_classification = (
                classification
                in {
                    "misinformation",
                    "reliable",
                }
            )

            technique_required = (
                classification == "misinformation"
            )

            valid_technique = (
                not technique_required
                or selected_technique
                in ASSESSMENT_TECHNIQUES
            )

            submitted_answers[item.id] = {
                "reliability_rating": (
                    reliability_rating
                ),
                "classification": classification,
                "selected_technique": (
                    selected_technique
                ),
            }

            if not (
                valid_reliability
                and valid_classification
                and valid_technique
            ):
                invalid_items.append(item.id)

        if invalid_items:
            for item in items:
                submitted = submitted_answers.get(
                    item.id,
                    {},
                )

                item.submitted_reliability = (
                    submitted.get(
                        "reliability_rating"
                    )
                )

                item.submitted_classification = (
                    submitted.get(
                        "classification"
                    )
                )

                item.submitted_technique = (
                    submitted.get(
                        "selected_technique",
                        "",
                    )
                )

            context["error"] = (
                "Please complete the reliability rating "
                "and classification for every post. "
                "When a post is classified as "
                "misinformation, also select a technique."
            )

            return render(
                request,
                "game/assessment.html",
                context,
            )

        with transaction.atomic():
            for item in items:
                submitted = submitted_answers[
                    item.id
                ]

                selected_as_misinformation = (
                    submitted["classification"]
                    == "misinformation"
                )

                selected_technique = submitted[
                    "selected_technique"
                ]

                if not selected_as_misinformation:
                    selected_technique = ""

                classification_correct = (
                    selected_as_misinformation
                    == item.is_misinformation
                )

                # Technique accuracy applies to actual
                # misinformation items. Missing the item or
                # choosing the wrong technique is incorrect.
                if item.is_misinformation:
                    technique_correct = (
                        selected_as_misinformation
                        and selected_technique
                        == item.technique
                    )
                else:
                    technique_correct = None

                AssessmentAttempt.objects.create(
                    participant_id=participant_id,
                    evaluation_session_id=(
                        evaluation_session_id
                    ),
                    phase=phase,
                    item=item,
                    reliability_rating=submitted[
                        "reliability_rating"
                    ],
                    selected_as_misinformation=(
                        selected_as_misinformation
                    ),
                    selected_technique=(
                        selected_technique
                    ),
                    classification_correct=(
                        classification_correct
                    ),
                    technique_correct=(
                        technique_correct
                    ),
                )

        if phase == "pre":
            request.session[
                "evaluation_pre_completed"
            ] = True

            assigned_mode = request.session.get(
                "evaluation_training_mode"
            )

            if assigned_mode not in VALID_MODES:
                return redirect("home")

            initialise_stage1_session(
                request,
                assigned_mode,
            )

            return redirect(
                "task",
                mode=assigned_mode,
            )

        request.session[
            "evaluation_post_completed"
        ] = True

        return redirect("evaluation_results")

    return render(
        request,
        "game/assessment.html",
        context,
    )


def summarise_assessment_attempts(attempts):
    """Calculate summary measures for one assessment phase."""

    misinformation_attempts = [
        attempt
        for attempt in attempts
        if attempt.item.is_misinformation
    ]

    control_attempts = [
        attempt
        for attempt in attempts
        if not attempt.item.is_misinformation
    ]

    total_items = len(attempts)

    classification_correct_count = sum(
        attempt.classification_correct
        for attempt in attempts
    )

    technique_correct_count = sum(
        attempt.technique_correct is True
        for attempt in misinformation_attempts
    )

    misinformation_reliability = [
        attempt.reliability_rating
        for attempt in misinformation_attempts
    ]

    control_reliability = [
        attempt.reliability_rating
        for attempt in control_attempts
    ]

    classification_accuracy = (
        round(
            (
                classification_correct_count
                / total_items
            )
            * 100,
            1,
        )
        if total_items
        else 0
    )

    technique_total = len(
        misinformation_attempts
    )

    technique_accuracy = (
        round(
            (
                technique_correct_count
                / technique_total
            )
            * 100,
            1,
        )
        if technique_total
        else 0
    )

    return {
        "total_items": total_items,
        "classification_correct_count": (
            classification_correct_count
        ),
        "classification_accuracy": (
            classification_accuracy
        ),
        "technique_correct_count": (
            technique_correct_count
        ),
        "technique_total": technique_total,
        "technique_accuracy": technique_accuracy,
        "misinformation_reliability_mean": (
            calculate_average(
                misinformation_reliability
            )
        ),
        "control_reliability_mean": (
            calculate_average(
                control_reliability
            )
        ),
    }


def evaluation_results(request):
    """Compare the current participant's pre- and post-test."""

    participant_id = request.session.get(
        "participant_id"
    )

    evaluation_session_id = request.session.get(
        "evaluation_session_id"
    )

    if (
        not participant_id
        or not evaluation_session_id
    ):
        return redirect("home")

    pre_attempts = list(
        AssessmentAttempt.objects.filter(
            participant_id=participant_id,
            evaluation_session_id=(
                evaluation_session_id
            ),
            phase="pre",
        )
        .select_related("item")
        .order_by(
            "item__display_order",
            "item__id",
        )
    )

    post_attempts = list(
        AssessmentAttempt.objects.filter(
            participant_id=participant_id,
            evaluation_session_id=(
                evaluation_session_id
            ),
            phase="post",
        )
        .select_related("item")
        .order_by(
            "item__display_order",
            "item__id",
        )
    )

    if not pre_attempts:
        return redirect(
            "assessment",
            phase="pre",
        )

    if not post_attempts:
        return redirect(
            "assessment",
            phase="post",
        )

    # Keep the session completion flag consistent with
    # the post-test attempts already stored in the database.
    request.session[
        "evaluation_post_completed"
    ] = True

    pre_summary = summarise_assessment_attempts(
        pre_attempts
    )

    post_summary = summarise_assessment_attempts(
        post_attempts
    )

    classification_accuracy_change = round(
        (
            post_summary[
                "classification_accuracy"
            ]
            - pre_summary[
                "classification_accuracy"
            ]
        ),
        1,
    )

    technique_accuracy_change = round(
        (
            post_summary[
                "technique_accuracy"
            ]
            - pre_summary[
                "technique_accuracy"
            ]
        ),
        1,
    )

    misinformation_reliability_change = round(
        (
            post_summary[
                "misinformation_reliability_mean"
            ]
            - pre_summary[
                "misinformation_reliability_mean"
            ]
        ),
        2,
    )

    control_reliability_change = round(
        (
            post_summary[
                "control_reliability_mean"
            ]
            - pre_summary[
                "control_reliability_mean"
            ]
        ),
        2,
    )

    return render(
        request,
        "game/evaluation_results.html",
        {
            "participant_id": participant_id,
            "pre_form": request.session.get(
                "evaluation_pre_form"
            ),
            "post_form": request.session.get(
                "evaluation_post_form"
            ),
            "pre_summary": pre_summary,
            "post_summary": post_summary,
            "classification_accuracy_change": (
                classification_accuracy_change
            ),
            "technique_accuracy_change": (
                technique_accuracy_change
            ),
            "misinformation_reliability_change": (
                misinformation_reliability_change
            ),
            "control_reliability_change": (
                control_reliability_change
            ),
        },
    )