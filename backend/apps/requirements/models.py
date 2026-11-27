import uuid

from django.db import models


class Requirement(models.Model):
    class Kind(models.TextChoices):
        FUNCTIONAL = "functional", "Functional"
        NON_FUNCTIONAL = "non_functional", "Non-functional"

    document = models.ForeignKey("documents.Document", on_delete=models.CASCADE, related_name="requirements")
    title = models.CharField(max_length=200)
    kind = models.CharField(max_length=16, choices=Kind.choices)
    source_quote = models.TextField()
    char_start = models.PositiveIntegerField()
    char_end = models.PositiveIntegerField()
    acceptance_criteria = models.JSONField(default=list, blank=True)
    ambiguities = models.JSONField(default=list, blank=True)
    provider = models.CharField(max_length=20)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["document_id", "char_start", "id"]
        constraints = [
            models.UniqueConstraint(fields=["document", "char_start", "char_end"], name="unique_requirement_span"),
            models.CheckConstraint(
                condition=models.Q(char_end__gt=models.F("char_start")), name="requirement_span_order"
            ),
        ]

    @property
    def code(self) -> str:
        return f"REQ-{self.pk:04d}"

    def __str__(self) -> str:
        return f"{self.code} · {self.title}"


class WorkflowRun(models.Model):
    class Kind(models.TextChoices):
        ANALYSIS = "analysis", "Requirements analysis"
        GENERATION = "generation", "Test case generation"

    class Status(models.TextChoices):
        QUEUED = "queued", "Queued"
        RUNNING = "running", "Running"
        SUCCEEDED = "succeeded", "Completed"
        FAILED = "failed", "Failed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    document = models.ForeignKey("documents.Document", on_delete=models.CASCADE, related_name="workflow_runs")
    requirement = models.ForeignKey(Requirement, on_delete=models.CASCADE, null=True, blank=True, related_name="runs")
    kind = models.CharField(max_length=16, choices=Kind.choices)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.QUEUED)
    provider = models.CharField(max_length=20)
    model = models.CharField(max_length=100, blank=True)
    output_count = models.PositiveIntegerField(default=0)
    discarded_count = models.PositiveIntegerField(default=0)
    error_message = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["document"],
                condition=models.Q(status__in=["queued", "running"]),
                name="one_active_workflow_per_document",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(kind="analysis", requirement__isnull=True)
                    | models.Q(kind="generation", requirement__isnull=False)
                ),
                name="workflow_has_correct_target",
            ),
        ]
