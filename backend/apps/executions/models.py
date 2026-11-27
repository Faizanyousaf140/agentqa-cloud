import uuid

from django.db import models


class Execution(models.Model):
    class Status(models.TextChoices):
        QUEUED = "queued", "Queued"
        RUNNING = "running", "Running"
        PASSED = "passed", "Passed"
        FAILED = "failed", "Failed"
        SKIPPED = "skipped", "Skipped"
        ERROR = "error", "Error"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    project = models.ForeignKey("projects.Project", on_delete=models.CASCADE, related_name="executions")
    test_case = models.ForeignKey("testcases.TestCase", on_delete=models.SET_NULL, null=True, related_name="executions")
    case_code = models.CharField(max_length=24)
    case_title = models.CharField(max_length=200)
    check_id = models.CharField(max_length=60)
    check_label = models.CharField(max_length=150)
    framework = models.CharField(max_length=16)
    approved_at = models.DateTimeField()
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.QUEUED)
    created_at = models.DateTimeField(auto_now_add=True)
    started_at = models.DateTimeField(null=True)
    finished_at = models.DateTimeField(null=True)
    duration_ms = models.PositiveIntegerField(null=True)
    logs = models.TextField(blank=True)
    screenshot = models.BinaryField(default=bytes, blank=True)
    failure_analysis = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["-created_at", "id"]
        indexes = [models.Index(fields=["project", "-created_at"], name="execution_project_recent")]
        constraints = [
            models.UniqueConstraint(
                fields=["test_case"],
                condition=models.Q(status__in=["queued", "running"]),
                name="one_active_execution_per_case",
            )
        ]
