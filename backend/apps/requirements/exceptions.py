from rest_framework.exceptions import APIException


class WorkflowUnavailable(APIException):
    status_code = 503
    default_code = "workflow_unavailable"
    default_detail = "The workflow is temporarily unavailable. Please try again later."
