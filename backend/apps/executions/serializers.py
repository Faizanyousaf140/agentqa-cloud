import base64

from rest_framework import serializers

from .models import Execution


class ExecutionRequest(serializers.Serializer):
    test_case_id = serializers.IntegerField(min_value=1)


class ExecutionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Execution
        fields = (
            "id",
            "test_case",
            "case_code",
            "case_title",
            "check_id",
            "check_label",
            "framework",
            "status",
            "created_at",
            "started_at",
            "finished_at",
            "duration_ms",
        )
        read_only_fields = fields


class ExecutionDetailSerializer(ExecutionSerializer):
    screenshot = serializers.SerializerMethodField()

    class Meta(ExecutionSerializer.Meta):
        fields = (*ExecutionSerializer.Meta.fields, "logs", "screenshot", "failure_analysis")
        read_only_fields = fields

    def get_screenshot(self, instance):
        return base64.b64encode(instance.screenshot).decode("ascii") if instance.screenshot else ""
