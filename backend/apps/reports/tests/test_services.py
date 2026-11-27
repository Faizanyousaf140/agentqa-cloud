from botocore.stub import Stubber
from django.core.files.storage import storages

from apps.reports.management.commands.check_services import check_s3


def test_s3_probe_checks_existing_key_under_the_prefix(settings):
    settings.STORAGES = {
        **settings.STORAGES,
        "default": {
            "BACKEND": "storages.backends.s3.S3Storage",
            "OPTIONS": {
                "bucket_name": "media-fixture",
                "location": "agentqa-media",
                "region_name": "us-east-1",
                "access_key": "fixture-access-key",
                "secret_key": "fixture-secret-key",
            },
        },
    }
    client = storages["default"].connection.meta.client
    request = {"Bucket": "media-fixture", "Key": "agentqa-media/documents/probe.txt"}
    with Stubber(client) as aws:
        aws.add_response("head_object", {"ContentLength": 8}, request)
        aws.add_client_error("head_object", service_error_code="404", http_status_code=404, expected_params=request)
        assert check_s3(None)["status"] == "skipped"
        assert check_s3("../outside.txt")["status"] == "error"
        assert check_s3("documents/probe.txt") == {"status": "ok"}
        assert check_s3("documents/probe.txt")["status"] == "error"
        aws.assert_no_pending_responses()
