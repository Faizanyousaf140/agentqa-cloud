from django.conf import settings
from django.db import models


class TestCase(models.Model):
    __test__ = False  # tells pytest this is a model, not a test class

    class Type(models.TextChoices):
        POSITIVE = "positive", "Positive"
        NEGATIVE = "negative", "Negative"
        BOUNDARY = "boundary", "Boundary"
        EDGE = "edge", "Edge case"

    class Priority(models.TextChoices):
        LOW = "low", "Low"
        MEDIUM = "medium", "Medium"
        HIGH = "high", "High"
        CRITICAL = "critical", "Critical"

    class Severity(models.TextChoices):
        TRIVIAL = "trivial", "Trivial"
        MINOR = "minor", "Minor"
        MAJOR = "major", "Major"
        CRITICAL = "critical", "Critical"

    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"

    class Source(models.TextChoices):
        MANUAL = "manual", "Manual"
        AI = "ai", "AI generated"
        RULES = "rules", "Rule-based"

    project = models.ForeignKey("projects.Project", on_delete=models.CASCADE, related_name="test_cases")
    number = models.PositiveIntegerField(editable=False)  # per-project counter, shown as TC-0001
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    # Manual cases can still use a free-text reference. Generated cases also carry a link.
    requirement_ref = models.CharField(max_length=200, blank=True)
    requirement = models.ForeignKey(
        "requirements.Requirement", on_delete=models.SET_NULL, null=True, blank=True, related_name="test_cases"
    )
    evidence_start = models.PositiveIntegerField(null=True, blank=True)
    evidence_end = models.PositiveIntegerField(null=True, blank=True)
    draft_key = models.CharField(max_length=64, null=True, blank=True, editable=False)
    preconditions = models.TextField(blank=True)
    steps = models.JSONField(default=list)
    expected_result = models.TextField()
    execution_check = models.CharField(max_length=60, blank=True)
    test_type = models.CharField(max_length=16, choices=Type.choices, default=Type.POSITIVE)
    priority = models.CharField(max_length=16, choices=Priority.choices, default=Priority.MEDIUM)
    severity = models.CharField(max_length=16, choices=Severity.choices, default=Severity.MAJOR)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.DRAFT)
    source = models.CharField(max_length=16, choices=Source.choices, default=Source.MANUAL)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    review_note = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["number"]
        constraints = [
            models.UniqueConstraint(fields=["project", "number"], name="unique_test_case_number_per_project"),
            models.UniqueConstraint(fields=["requirement", "draft_key"], name="unique_generated_case_per_requirement"),
        ]

    @property
    def code(self) -> str:
        return f"TC-{self.number:04d}"

    def __str__(self):
        return f"{self.code} {self.title}"
