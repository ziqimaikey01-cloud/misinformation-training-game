from django.db import models

# Create your models here.
class TrainingAttempt(models.Model):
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