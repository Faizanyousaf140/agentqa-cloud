from rest_framework import serializers

from .models import Document


class DocumentSerializer(serializers.ModelSerializer):
    """List view: metadata plus a short preview, not the full text."""

    text_preview = serializers.SerializerMethodField()

    class Meta:
        model = Document
        fields = [
            "id",
            "project",
            "original_filename",
            "file_type",
            "size_bytes",
            "status",
            "error_message",
            "index_status",
            "index_error",
            "chunk_count",
            "text_preview",
            "created_at",
            "processed_at",
        ]
        read_only_fields = fields

    def get_text_preview(self, obj: Document) -> str:
        return obj.extracted_text[:300]


class DocumentDetailSerializer(DocumentSerializer):
    class Meta(DocumentSerializer.Meta):
        fields = [*DocumentSerializer.Meta.fields, "extracted_text"]
        read_only_fields = fields


class DocumentUploadSerializer(serializers.Serializer):
    file = serializers.FileField(allow_empty_file=True)  # emptiness is reported by our own validator
