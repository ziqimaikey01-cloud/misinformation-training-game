from django.db import models
import uuid
# Create your models here.

class TrainingItem(models.Model):
    class Phase(models.TextChoices):
        PRE_TEST = "pre_test", "Pre-test"
        TRAINING = "training", "Training"
        POST_TEST = "post_test", "Post-test"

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

    display_order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["display_order", "id"]

    def __str__(self):
        return f"{self.code} - {self.correct_answer}"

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
    post_author = models.CharField(max_length=200)
    post_content = models.TextField()

    selected_answer = models.CharField(max_length=100)
    correct_answer = models.CharField(max_length=100)
    is_correct = models.BooleanField()

    confidence = models.IntegerField()
    training_mode = models.CharField(max_length=50, default="feedback")
    reflection_text = models.TextField(blank=True, default="")

    submitted_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        result = "Correct" if self.is_correct else "Incorrect"
        return f"Task {self.task_id} - {self.selected_answer} - {result}"