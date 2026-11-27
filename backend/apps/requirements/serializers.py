from rest_framework import serializers

from .models import Requirement, WorkflowRun


class RequirementSerializer(serializers.ModelSerializer):
    code = serializers.CharField(read_only=True)
    document_name = serializers.CharField(source="document.original_filename", read_only=True)
    test_case_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Requirement
        fields = (
            "id",
            "code",
            "document",
            "document_name",
            "title",
            "kind",
            "source_quote",
            "char_start",
            "char_end",
            "acceptance_criteria",
            "ambiguities",
            "provider",
            "test_case_count",
            "created_at",
        )
        read_only_fields = fields


class WorkflowRunSerializer(serializers.ModelSerializer):
    document_name = serializers.CharField(source="document.original_filename", read_only=True)
    requirement_code = serializers.CharField(source="requirement.code", read_only=True, default=None)

    class Meta:
        model = WorkflowRun
        fields = (
            "id",
            "kind",
            "status",
            "document",
            "document_name",
            "requirement",
            "requirement_code",
            "provider",
            "model",
            "output_count",
            "discarded_count",
            "error_message",
            "created_at",
            "finished_at",
        )
        read_only_fields = fields


class AnalyzeDocumentSerializer(serializers.Serializer):
    document_id = serializers.IntegerField(min_value=1)
