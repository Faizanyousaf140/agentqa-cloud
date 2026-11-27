from django.contrib import admin

from .models import Document


@admin.register(Document)
class DocumentAdmin(admin.ModelAdmin):
    list_display = ["original_filename", "project", "file_type", "status", "created_at"]
    list_filter = ["status", "file_type"]
    readonly_fields = ["sha256", "extracted_text"]
