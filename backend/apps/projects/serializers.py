from django.core.validators import URLValidator
from rest_framework import serializers

from .models import Project

_http_only = URLValidator(schemes=["http", "https"])


class ProjectSerializer(serializers.ModelSerializer):
    document_count = serializers.IntegerField(read_only=True)
    test_case_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Project
        fields = [
            "id",
            "name",
            "description",
            "base_url",
            "document_count",
            "test_case_count",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "document_count", "test_case_count", "created_at", "updated_at"]

    def validate_name(self, value: str) -> str:
        value = value.strip()
        clash = Project.objects.filter(owner=self.context["request"].user, name__iexact=value)
        if self.instance:
            clash = clash.exclude(pk=self.instance.pk)
        if clash.exists():
            raise serializers.ValidationError("You already have a project with this name.")
        return value

    def validate_base_url(self, value: str) -> str:
        if value:
            _http_only(value)  # blocks file://, ftp://, javascript: and similar schemes
        return value
