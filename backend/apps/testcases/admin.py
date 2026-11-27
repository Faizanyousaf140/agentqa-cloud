from django.contrib import admin

from .models import TestCase


@admin.register(TestCase)
class TestCaseAdmin(admin.ModelAdmin):
    list_display = ["code", "title", "project", "test_type", "priority", "status"]
    list_filter = ["status", "test_type", "priority"]
    search_fields = ["title"]
