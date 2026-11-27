from rest_framework import serializers

from apps.executions.catalog import CHECK_CHOICES

from .models import TestCase


class TestCaseSerializer(serializers.ModelSerializer):
    __test__ = False

    code = serializers.CharField(read_only=True)
    requirement_id = serializers.IntegerField(read_only=True, allow_null=True)
    evidence_quote = serializers.SerializerMethodField()
    execution_check = serializers.ChoiceField(choices=CHECK_CHOICES, allow_blank=True, required=False)
    steps = serializers.ListField(
        child=serializers.CharField(max_length=1000, allow_blank=False, trim_whitespace=True),
        min_length=1,
        max_length=50,
    )

    class Meta:
        model = TestCase
        fields = [
            "id",
            "project",
            "number",
            "code",
            "title",
            "description",
            "requirement_ref",
            "requirement_id",
            "evidence_quote",
            "preconditions",
            "steps",
            "expected_result",
            "execution_check",
            "test_type",
            "priority",
            "severity",
            "status",
            "source",
            "reviewed_by",
            "reviewed_at",
            "review_note",
            "created_at",
            "updated_at",
        ]

        # status/source/review fields are controlled by the server, never by a plain edit.
        read_only_fields = [
            "id",
            "project",
            "number",
            "code",
            "status",
            "source",
            "reviewed_by",
            "reviewed_at",
            "review_note",
            "created_at",
            "updated_at",
        ]

    def get_evidence_quote(self, instance):
        if instance.requirement_id is None or instance.evidence_start is None or instance.evidence_end is None:
            return ""
        return instance.requirement.source_quote[instance.evidence_start : instance.evidence_end]

    def validate_requirement_ref(self, value):
        if self.instance and self.instance.requirement_id and value != self.instance.requirement_ref:
            raise serializers.ValidationError("This reference is set by the linked requirement.")
        return value


class ReviewSerializer(serializers.Serializer):
    note = serializers.CharField(max_length=1000, required=False, allow_blank=True, default="")
