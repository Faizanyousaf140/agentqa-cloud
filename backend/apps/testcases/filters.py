import django_filters

from .models import TestCase


class TestCaseFilter(django_filters.FilterSet):
    __test__ = False
    requirement_id = django_filters.NumberFilter(field_name="requirement_id")

    class Meta:
        model = TestCase
        fields = ["status", "test_type", "priority", "severity", "source"]
