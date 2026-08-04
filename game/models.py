import uuid

from django.db import models


class TrainingItem(models.Model):
    class Phase(models.TextChoices):
        PRE_TEST = "pre_test", "Pre-test"
        TRAINING = "training", "Training"
        POST_TEST = "post_test", "Post-test"

    class Difficulty(models.IntegerChoices):
        LEVEL_1 = 1, "Level 1"
        LEVEL_2 = 2, "Level 2"
        LEVEL_3 = 3, "Level 3"
        LEVEL_4 = 4, "Level 4"
        LEVEL_5 = 5, "Level 5"

    code = models.CharField(max_length=30, unique=True)
    author = models.CharField(max_length=200)
    content = models.TextField()

    correct_answer = models.CharField(max_length=100)
    explanation = models.TextField()

    phase = models.CharField(
        max_length=20,
        choices=Phase.choices,
        default=Phase.TRAINING,
    )

    difficulty = models.PositiveSmallIntegerField(
        choices=Difficulty.choices,
        default=Difficulty.LEVEL_1,
        db_index=True,
    )

    display_order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["display_order", "id"]

    def __str__(self):
        return (
            f"{self.code} - Level {self.difficulty} - "
            f"{self.correct_answer}"
        )


class TrainingAttempt(models.Model):
    participant_id = models.CharField(
        max_length=50,
        blank=True,
        default="",
    )

    session_id = models.UUIDField(
        default=uuid.uuid4,
        db_index=True,
    )

    task_id = models.IntegerField()

    item_difficulty = models.PositiveSmallIntegerField(
        choices=TrainingItem.Difficulty.choices,
        default=TrainingItem.Difficulty.LEVEL_1,
    )
    level_before = models.PositiveSmallIntegerField(
        choices=TrainingItem.Difficulty.choices,
        default=TrainingItem.Difficulty.LEVEL_1,
    )

    level_after = models.PositiveSmallIntegerField(
        choices=TrainingItem.Difficulty.choices,
        default=TrainingItem.Difficulty.LEVEL_1,
    )

    score_awarded = models.PositiveIntegerField(
        default=0,
    )

    score_after = models.PositiveIntegerField(
        default=0,
    )

    post_author = models.CharField(max_length=200)
    post_content = models.TextField()

    selected_answer = models.CharField(max_length=100)
    correct_answer = models.CharField(max_length=100)
    is_correct = models.BooleanField()

    confidence = models.IntegerField()
    training_mode = models.CharField(
        max_length=50,
        default="feedback",
    )
    reflection_text = models.TextField(
        blank=True,
        default="",
    )

    submitted_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        result = "Correct" if self.is_correct else "Incorrect"

        return (
            f"Task {self.task_id} - Level {self.item_difficulty} - "
            f"{self.selected_answer} - {result}"
        )

class FeedScenario(models.Model):
    """A complete simulated social-media feed."""

    title = models.CharField(
        max_length=150,
    )

    description = models.TextField(
        blank=True,
    )

    display_order = models.PositiveIntegerField(
        default=1,
    )

    is_active = models.BooleanField(
        default=True,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    class Meta:
        ordering = [
            "display_order",
            "id",
        ]

    def __str__(self):
        return self.title


class FeedPost(models.Model):
    """A single post within a simulated feed."""

    scenario = models.ForeignKey(
        FeedScenario,
        on_delete=models.CASCADE,
        related_name="posts",
    )

    code = models.CharField(
        max_length=20,
    )

    author = models.CharField(
        max_length=100,
    )

    handle = models.CharField(
        max_length=100,
        blank=True,
    )

    content = models.TextField()

    is_misinformation = models.BooleanField(
        default=False,
    )

    technique = models.CharField(
        max_length=100,
        blank=True,
    )

    explanation = models.TextField()

    display_order = models.PositiveIntegerField(
        default=1,
    )

    is_active = models.BooleanField(
        default=True,
    )

    class Meta:
        ordering = [
            "display_order",
            "id",
        ]

        constraints = [
            models.UniqueConstraint(
                fields=[
                    "scenario",
                    "code",
                ],
                name=(
                    "unique_feed_post_code_"
                    "per_scenario"
                ),
            ),
        ]

    def __str__(self):
        return (
            f"{self.code} - "
            f"{self.author}"
        )

# stage 2: judgement attempts for feed posts
class FeedAttempt(models.Model):
    """A participant judgement for one feed post."""

    CONFIDENCE_CHOICES = [
        (1, "1 - Very uncertain"),
        (2, "2 - Uncertain"),
        (3, "3 - Moderately certain"),
        (4, "4 - Certain"),
        (5, "5 - Very certain"),
    ]

    participant_id = models.CharField(
        max_length=100,
        db_index=True,
    )

    session_id = models.UUIDField(
        db_index=True,
    )

    scenario = models.ForeignKey(
        FeedScenario,
        on_delete=models.PROTECT,
        related_name="attempts",
    )

    post = models.ForeignKey(
        FeedPost,
        on_delete=models.PROTECT,
        related_name="attempts",
    )

    selected_as_misinformation = (
        models.BooleanField()
    )

    is_correct = models.BooleanField()

    confidence = models.PositiveSmallIntegerField(
        choices=CONFIDENCE_CHOICES,
        null=True,
        blank=True,
    )

    submitted_at = models.DateTimeField(
        auto_now_add=True,
    )

    class Meta:
        ordering = [
            "submitted_at",
            "post__display_order",
        ]

        constraints = [
            models.UniqueConstraint(
                fields=[
                    "session_id",
                    "post",
                ],
                name=(
                    "unique_feed_attempt_"
                    "per_session_post"
                ),
            ),
        ]

    def __str__(self):
        return (
            f"{self.participant_id} - "
            f"{self.post.code}"
        )

class AssessmentItem(models.Model):
    """
    A post used in either Form A or Form B of the
    pre-test and post-test assessment.
    """

    class FormVersion(models.TextChoices):
        FORM_A = "A", "Form A"
        FORM_B = "B", "Form B"

    code = models.CharField(
        max_length=20,
        unique=True,
    )

    form_version = models.CharField(
        max_length=1,
        choices=FormVersion.choices,
        db_index=True,
    )

    author = models.CharField(
        max_length=100,
    )

    handle = models.CharField(
        max_length=100,
        blank=True,
    )

    content = models.TextField()

    is_misinformation = models.BooleanField(
        default=False,
    )

    technique = models.CharField(
        max_length=100,
        blank=True,
    )

    explanation = models.TextField()

    display_order = models.PositiveIntegerField(
        default=1,
    )

    is_active = models.BooleanField(
        default=True,
    )

    class Meta:
        ordering = [
            "form_version",
            "display_order",
            "id",
        ]

        constraints = [
            models.UniqueConstraint(
                fields=[
                    "form_version",
                    "display_order",
                ],
                name=(
                    "unique_assessment_item_order_"
                    "per_form"
                ),
            ),
        ]

    def __str__(self):
        return (
            f"{self.code} - Form "
            f"{self.form_version}"
        )


class AssessmentAttempt(models.Model):
    """
    One participant response to a pre-test or
    post-test assessment item.
    """

    class Phase(models.TextChoices):
        PRE_TEST = "pre", "Pre-test"
        POST_TEST = "post", "Post-test"

    RELIABILITY_CHOICES = [
        (1, "1 - Completely unreliable"),
        (2, "2 - Mostly unreliable"),
        (3, "3 - Somewhat unreliable"),
        (4, "4 - Neither reliable nor unreliable"),
        (5, "5 - Somewhat reliable"),
        (6, "6 - Mostly reliable"),
        (7, "7 - Completely reliable"),
    ]

    participant_id = models.CharField(
        max_length=100,
        db_index=True,
    )

    evaluation_session_id = models.UUIDField(
        db_index=True,
    )

    phase = models.CharField(
        max_length=10,
        choices=Phase.choices,
        db_index=True,
    )

    item = models.ForeignKey(
        AssessmentItem,
        on_delete=models.PROTECT,
        related_name="attempts",
    )

    reliability_rating = (
        models.PositiveSmallIntegerField(
            choices=RELIABILITY_CHOICES,
        )
    )

    selected_as_misinformation = (
        models.BooleanField()
    )

    selected_technique = models.CharField(
        max_length=100,
        blank=True,
    )

    classification_correct = models.BooleanField()

    technique_correct = models.BooleanField(
        null=True,
        blank=True,
    )

    submitted_at = models.DateTimeField(
        auto_now_add=True,
    )

    class Meta:
        ordering = [
            "submitted_at",
            "item__display_order",
        ]

        constraints = [
            models.UniqueConstraint(
                fields=[
                    "evaluation_session_id",
                    "phase",
                    "item",
                ],
                name=(
                    "unique_assessment_attempt_"
                    "per_session_phase_item"
                ),
            ),
        ]

    def __str__(self):
        return (
            f"{self.participant_id} - "
            f"{self.phase} - "
            f"{self.item.code}"
        )

# stage 3: content creation attempts
class ContentCreationAttempt(models.Model):
    """
    One participant submission for Stage 3 content creation.
    """

    TECHNIQUE_CHOICES = [
        (
            "Impersonation",
            "Impersonation",
        ),
        (
            "Emotional language",
            "Emotional language",
        ),
        (
            "Conspiracy framing",
            "Conspiracy framing",
        ),
        (
            "Polarisation",
            "Polarisation",
        ),
        (
            "Clickbait language",
            "Clickbait language",
        ),
        (
            "Unverifiable source cue",
            "Unverifiable source cue",
        ),
    ]

    CONFIDENCE_CHOICES = [
        (1, "1 - Very uncertain"),
        (2, "2 - Uncertain"),
        (3, "3 - Moderately certain"),
        (4, "4 - Certain"),
        (5, "5 - Very certain"),
    ]

    participant_id = models.CharField(
        max_length=100,
        db_index=True,
    )

    session_id = models.UUIDField(
        default=uuid.uuid4,
        db_index=True,
        editable=False,
    )

    prompt_text = models.TextField()

    selected_technique = models.CharField(
        max_length=50,
        choices=TECHNIQUE_CHOICES,
    )

    post_content = models.TextField()

    technique_explanation = models.TextField()

    confidence = models.PositiveSmallIntegerField(
        choices=CONFIDENCE_CHOICES,
    )

    submitted_at = models.DateTimeField(
        auto_now_add=True,
    )

    class Meta:
        ordering = [
            "-submitted_at",
            "-id",
        ]

    def __str__(self):
        return (
            f"{self.participant_id} - "
            f"{self.selected_technique}"
        )