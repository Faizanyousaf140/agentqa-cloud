from django.conf import settings
from rest_framework import serializers


class SearchRequestSerializer(serializers.Serializer):
    query = serializers.CharField(max_length=500, trim_whitespace=True)
    k = serializers.IntegerField(required=False, min_value=1, max_value=settings.RETRIEVAL_MAX_K)
