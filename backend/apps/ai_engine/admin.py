from django.contrib import admin

from .models import DocumentChunk


@admin.register(DocumentChunk)
class DocumentChunkAdmin(admin.ModelAdmin):
    list_display = ["document", "index", "embedding_model", "char_start", "char_end"]
    exclude = ["embedding"]  # a 1536-number vector is not useful to read
    readonly_fields = ["project", "document", "index", "content", "char_start", "char_end", "embedding_model"]
