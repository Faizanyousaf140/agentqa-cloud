import re


def test_liveness_and_request_id(api_client):
    endpoint = "/api/v1/live/"
    response = api_client.get(endpoint, HTTP_X_REQUEST_ID="local-check-1")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert response["X-Request-ID"] == "local-check-1"
    response = api_client.get(endpoint, HTTP_X_REQUEST_ID="spaces not accepted")
    assert re.fullmatch(r"[0-9a-f]{32}", response["X-Request-ID"])
