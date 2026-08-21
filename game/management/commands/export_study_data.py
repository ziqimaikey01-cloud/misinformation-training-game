import csv
from pathlib import Path

from django.core.management.base import BaseCommand

from game.models import (
    AssessmentAttempt,
    TrainingAttempt,
    FeedAttempt,
    ContentCreationAttempt,
)


class Command(BaseCommand):
    help = "Export study evaluation data to CSV files."

    def add_arguments(self, parser):
        parser.add_argument(
            "--output",
            default="study_export",
            help="Directory in which the CSV files will be created.",
        )

    def handle(self, *args, **options):
        output_dir = Path(options["output"])
        output_dir.mkdir(parents=True, exist_ok=True)

        assessment_count = self.export_assessment(output_dir)
        training_count = self.export_training(output_dir)
        feed_count = self.export_feed(output_dir)
        content_count = self.export_content_creation(output_dir)

        self.stdout.write(
            self.style.SUCCESS(
                "\nStudy data export completed successfully."
            )
        )
        self.stdout.write(
            f"Assessment attempts: {assessment_count}"
        )
        self.stdout.write(
            f"Training attempts: {training_count}"
        )
        self.stdout.write(
            f"Stage 2 feed attempts: {feed_count}"
        )
        self.stdout.write(
            f"Stage 3 content-creation attempts: {content_count}"
        )
        self.stdout.write(
            f"Output directory: {output_dir.resolve()}"
        )

    def export_assessment(self, output_dir):
        path = output_dir / "assessment_attempts.csv"

        attempts = (
            AssessmentAttempt.objects
            .select_related("item")
            .order_by(
                "participant_id",
                "evaluation_session_id",
                "phase",
                "submitted_at",
            )
        )

        with path.open(
            "w",
            newline="",
            encoding="utf-8-sig",
        ) as file:
            writer = csv.writer(file)

            writer.writerow(
                [
                    "record_id",
                    "participant_id",
                    "evaluation_session_id",
                    "phase",
                    "form_version",
                    "item_id",
                    "is_misinformation",
                    "intended_technique",
                    "reliability_rating",
                    "selected_as_misinformation",
                    "selected_technique",
                    "classification_correct",
                    "technique_correct",
                    "submitted_at",
                ]
            )

            for attempt in attempts:
                writer.writerow(
                    [
                        attempt.id,
                        attempt.participant_id,
                        attempt.evaluation_session_id,
                        attempt.phase,
                        attempt.item.form_version,
                        attempt.item_id,
                        attempt.item.is_misinformation,
                        attempt.item.technique,
                        attempt.reliability_rating,
                        attempt.selected_as_misinformation,
                        attempt.selected_technique,
                        attempt.classification_correct,
                        attempt.technique_correct,
                        attempt.submitted_at.isoformat(),
                    ]
                )

        return attempts.count()

    def export_training(self, output_dir):
        path = output_dir / "training_attempts.csv"

        attempts = TrainingAttempt.objects.order_by(
            "participant_id",
            "session_id",
            "submitted_at",
        )

        with path.open(
            "w",
            newline="",
            encoding="utf-8-sig",
        ) as file:
            writer = csv.writer(file)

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

        return attempts.count()

    def export_feed(self, output_dir):
        path = output_dir / "feed_attempts.csv"

        attempts = (
            FeedAttempt.objects
            .select_related("scenario", "post")
            .order_by(
                "participant_id",
                "session_id",
                "submitted_at",
            )
        )

        with path.open(
            "w",
            newline="",
            encoding="utf-8-sig",
        ) as file:
            writer = csv.writer(file)

            writer.writerow(
                [
                    "record_id",
                    "participant_id",
                    "session_id",
                    "scenario_id",
                    "post_id",
                    "post_code",
                    "is_misinformation",
                    "intended_technique",
                    "selected_as_misinformation",
                    "is_correct",
                    "confidence",
                    "submitted_at",
                ]
            )

            for attempt in attempts:
                writer.writerow(
                    [
                        attempt.id,
                        attempt.participant_id,
                        attempt.session_id,
                        attempt.scenario_id,
                        attempt.post_id,
                        attempt.post.code,
                        attempt.post.is_misinformation,
                        attempt.post.technique,
                        attempt.selected_as_misinformation,
                        attempt.is_correct,
                        attempt.confidence,
                        attempt.submitted_at.isoformat(),
                    ]
                )

        return attempts.count()

    def export_content_creation(self, output_dir):
        path = output_dir / "content_creation_attempts.csv"

        attempts = ContentCreationAttempt.objects.order_by(
            "participant_id",
            "submitted_at",
        )

        with path.open(
            "w",
            newline="",
            encoding="utf-8-sig",
        ) as file:
            writer = csv.writer(file)

            writer.writerow(
                [
                    "record_id",
                    "participant_id",
                    "session_id",
                    "prompt_text",
                    "selected_technique",
                    "post_content",
                    "technique_explanation",
                    "confidence",
                    "submitted_at",
                ]
            )

            for attempt in attempts:
                writer.writerow(
                    [
                        attempt.id,
                        attempt.participant_id,
                        attempt.session_id,
                        attempt.prompt_text,
                        attempt.selected_technique,
                        attempt.post_content,
                        attempt.technique_explanation,
                        attempt.confidence,
                        attempt.submitted_at.isoformat(),
                    ]
                )

        return attempts.count()