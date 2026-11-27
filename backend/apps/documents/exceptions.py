from rest_framework.exceptions import APIException


class ProcessingUnavailable(APIException):
    status_code = 503
    default_code = "processing_unavailable"
    default_detail = "Document processing is temporarily unavailable. Please try again in a moment."
