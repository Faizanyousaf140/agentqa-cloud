import os
from unittest import mock

import pytest
from django.urls import reverse
from rest_framework.throttling import SimpleRateThrottle

from apps.documents.models import Document

from .helpers import make_blank_pdf, make_encrypted_pdf, make_text_pdf, upload_file

pytestmark = pytest.mark.django_db


def list_url(project):
    return reverse("document-list", args=[project.id])


def detail_url(project, doc):
    return reverse("document-detail", args=[project.id, doc.id])


def post(client, project, name, content):
    return client.post(list_url(project), {"file": upload_file(name, content)}, format="multipart")


# --- successful uploads ------------------------------------------------------------


def test_text_file_is_processed(auth_client, project):
    r = post(auth_client, project, "reqs.txt", b"The system shall lock accounts after 5 failed logins.")
    assert r.status_code == 201
    assert r.data["status"] == "processed"
    assert r.data["file_type"] == "txt"
    assert "lock accounts" in r.data["text_preview"]
    assert "extracted_text" not in r.data  # full text is only on the detail endpoint


def test_markdown_file_is_processed(auth_client, project):
    r = post(auth_client, project, "spec.md", b"# Login\n\n- Users can log in with email.\n")
    assert r.status_code == 201 and r.data["file_type"] == "md" and r.data["status"] == "processed"


def test_utf8_bom_is_stripped(auth_client, project):
    r = post(auth_client, project, "bom.txt", "\ufeffHello requirements".encode())
    assert r.data["text_preview"] == "Hello requirements"


def test_pdf_text_is_extracted(auth_client, project):
    r = post(auth_client, project, "reqs.pdf", make_text_pdf("Password must contain 12 characters"))
    assert r.status_code == 201
    assert r.data["status"] == "processed"
    doc = Document.objects.get(pk=r.data["id"])
    assert "Password must contain 12 characters" in doc.extracted_text


def test_detail_returns_full_text(auth_client, project):
    doc_id = post(auth_client, project, "a.txt", b"x" * 1000).data["id"]
    r = auth_client.get(reverse("document-detail", args=[project.id, doc_id]))
    assert r.status_code == 200 and len(r.data["extracted_text"]) == 1000


# --- rejected uploads (HTTP 400, nothing stored) -----------------------------------


@pytest.mark.parametrize("name", ["malware.exe", "page.html", "archive.zip", "noextension", "evil.pdf.exe", "x.PDF.sh"])
def test_unsupported_types_are_rejected(auth_client, project, name):
    r = post(auth_client, project, name, b"some content")
    assert r.status_code == 400
    # The reason must be readable in `message` itself, not hidden behind a generic text.
    assert "Unsupported file type" in r.data["error"]["message"]
    assert Document.objects.count() == 0


def test_text_renamed_to_pdf_is_rejected(auth_client, project):
    r = post(auth_client, project, "fake.pdf", b"I am not a pdf")
    assert r.status_code == 400
    assert Document.objects.count() == 0


def test_empty_file_is_rejected(auth_client, project):
    assert post(auth_client, project, "empty.txt", b"").status_code == 400


def test_binary_data_in_a_txt_file_is_rejected(auth_client, project):
    assert post(auth_client, project, "bin.txt", b"abc\x00\x01\x02def").status_code == 400


def test_oversized_file_is_rejected(auth_client, project, settings):
    settings.MAX_UPLOAD_SIZE_MB = 1
    r = post(auth_client, project, "big.txt", b"a" * (1024 * 1024 + 1))
    assert r.status_code == 400
    assert "too large" in str(r.data["error"]["details"]).lower()
    assert Document.objects.count() == 0


def test_missing_file_field_is_rejected(auth_client, project):
    r = auth_client.post(list_url(project), {}, format="multipart")
    assert r.status_code == 400 and "file" in r.data["error"]["details"]


def test_json_body_is_not_accepted(auth_client, project):
    r = auth_client.post(list_url(project), {"file": "x"}, format="json")
    assert r.status_code == 415 and r.data["error"]["code"] == "unsupported_media_type"


def test_duplicate_content_in_same_project_is_rejected(auth_client, project):
    assert post(auth_client, project, "a.txt", b"same bytes").status_code == 201
    assert post(auth_client, project, "renamed.txt", b"same bytes").status_code == 400
    assert Document.objects.count() == 1


def test_same_content_in_a_different_project_is_allowed(auth_client, user, project):
    from apps.projects.models import Project

    second = Project.objects.create(owner=user, name="Second")
    assert post(auth_client, project, "a.txt", b"same bytes").status_code == 201
    assert post(auth_client, second, "a.txt", b"same bytes").status_code == 201


# --- accepted but unreadable: status="failed" with a reason ------------------------


def test_corrupted_pdf_is_recorded_as_failed(auth_client, project):
    r = post(auth_client, project, "broken.pdf", b"%PDF-1.4\nthis is garbage, not a real pdf")
    assert r.status_code == 201
    assert r.data["status"] == "failed"
    assert "corrupt" in r.data["error_message"].lower() or "could not be read" in r.data["error_message"].lower()


def test_pdf_without_text_is_failed_with_clear_reason(auth_client, project):
    r = post(auth_client, project, "scan.pdf", make_blank_pdf())
    assert r.data["status"] == "failed" and "No text" in r.data["error_message"]


def test_password_protected_pdf_is_failed(auth_client, project):
    r = post(auth_client, project, "locked.pdf", make_encrypted_pdf())
    assert r.status_code == 201 and r.data["status"] == "failed"


def test_non_utf8_text_is_failed(auth_client, project):
    r = post(auth_client, project, "latin.txt", b"caf\xe9 \xff\xfe requirements")
    assert r.data["status"] == "failed" and "UTF-8" in r.data["error_message"]


def test_pdf_page_limit(auth_client, project, settings):
    settings.MAX_PDF_PAGES = 0
    r = post(auth_client, project, "reqs.pdf", make_text_pdf("hello"))
    assert r.data["status"] == "failed" and "pages" in r.data["error_message"]


# --- storage safety ----------------------------------------------------------------


def test_user_supplied_filename_never_reaches_the_filesystem(auth_client, project):
    r = post(auth_client, project, "../../etc/passwd.txt", b"harmless")
    doc = Document.objects.get(pk=r.data["id"])
    assert doc.original_filename == "passwd.txt"
    assert "passwd" not in doc.file.name
    assert doc.file.name.startswith(f"documents/{project.id}/")
    assert ".." not in doc.file.name


def test_deleting_a_document_removes_the_stored_file(auth_client, project):
    doc_id = post(auth_client, project, "a.txt", b"to be deleted").data["id"]
    doc = Document.objects.get(pk=doc_id)
    path = doc.file.path
    assert os.path.exists(path)
    assert auth_client.delete(detail_url(project, doc)).status_code == 204
    assert not os.path.exists(path)


def test_deleting_a_project_removes_its_files(auth_client, project):
    doc = Document.objects.get(pk=post(auth_client, project, "a.txt", b"cascade me").data["id"])
    path = doc.file.path
    assert auth_client.delete(reverse("project-detail", args=[project.id])).status_code == 204
    assert not os.path.exists(path)


# --- listing -----------------------------------------------------------------------


def test_filter_by_status_and_search(auth_client, project):
    post(auth_client, project, "good.txt", b"fine")
    post(auth_client, project, "bad.pdf", b"%PDF-1.4\ngarbage")
    failed = auth_client.get(list_url(project), {"status": "failed"}).data["results"]
    assert [d["original_filename"] for d in failed] == ["bad.pdf"]
    found = auth_client.get(list_url(project), {"search": "good"}).data["results"]
    assert [d["original_filename"] for d in found] == ["good.txt"]


def test_uploads_are_rate_limited(auth_client, project):
    with mock.patch.dict(SimpleRateThrottle.THROTTLE_RATES, {"uploads": "2/min"}):
        codes = [post(auth_client, project, f"f{i}.txt", f"content {i}".encode()).status_code for i in range(3)]
        listing = auth_client.get(list_url(project)).status_code
    assert codes == [201, 201, 429]
    assert listing == 200  # listing is not subject to the upload limit
