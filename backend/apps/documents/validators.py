"""Upload validation. The client's filename, extension and content-type are all untrusted."""

import os

from django.conf import settings
from rest_framework import serializers

from .models import Document

ALLOWED_EXTENSIONS = {
    ".pdf": Document.FileType.PDF,
    ".txt": Document.FileType.TXT,
    ".md": Document.FileType.MD,
    ".markdown": Document.FileType.MD,
}


def safe_filename(raw_name: str | None) -> str:
    """Display-only name: no directories, no control characters, bounded length."""
    name = os.path.basename((raw_name or "").replace("\\", "/"))
    name = "".join(ch for ch in name if ch.isprintable()).strip()
    return name[:255] or "upload"


def validate_upload(uploaded) -> str:
    """Return the detected file type, or raise a validation error (HTTP 400)."""
    ext = os.path.splitext(safe_filename(uploaded.name))[1].lower()
    file_type = ALLOWED_EXTENSIONS.get(ext)
    if file_type is None:
        allowed = ", ".join(sorted(ALLOWED_EXTENSIONS))
        raise serializers.ValidationError(f"Unsupported file type. Allowed: {allowed}.")

    if uploaded.size == 0:
        raise serializers.ValidationError("The file is empty.")
    max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    if uploaded.size > max_bytes:
        raise serializers.ValidationError(f"File too large. Maximum size is {settings.MAX_UPLOAD_SIZE_MB} MB.")

    head = uploaded.read(8192)
    uploaded.seek(0)
    if file_type == Document.FileType.PDF:
        if not head.startswith(b"%PDF-"):
            raise serializers.ValidationError("The file is not a valid PDF.")
    elif b"\x00" in head:
        raise serializers.ValidationError("The file looks like binary data, not text.")
    return file_type
