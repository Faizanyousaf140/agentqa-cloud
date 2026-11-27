"""Read-only aggregations for the dashboard and project summaries."""

from django.db.models import Count, Q

from apps.documents.models import Document
from apps.executions.models import Execution
from apps.projects.models import Project
from apps.requirements.models import Requirement
from apps.testcases.models import TestCase


def _zero_filled_counts(queryset, field: str, choices) -> dict[str, int]:
    """{choice: count} including choices that have zero rows (a real zero, not a guess)."""
    found = {row[field]: row["n"] for row in queryset.values(field).annotate(n=Count("id"))}
    return {value: found.get(value, 0) for value, _label in choices}


def project_summary(project: Project) -> dict:
    cases = TestCase.objects.filter(project=project)
    docs = Document.objects.filter(project=project)
    executions = Execution.objects.filter(project=project)
    coverage = Requirement.objects.filter(document__project=project).aggregate(
        total=Count("pk", distinct=True),
        linked=Count("pk", filter=Q(test_cases__isnull=False), distinct=True),
    )
    return {
        "project": {"id": project.id, "name": project.name},
        "documents": {
            "total": docs.count(),
            "by_status": _zero_filled_counts(docs, "status", Document.Status.choices),
        },
        "test_cases": {
            "total": cases.count(),
            "by_status": _zero_filled_counts(cases, "status", TestCase.Status.choices),
            "by_type": _zero_filled_counts(cases, "test_type", TestCase.Type.choices),
            "by_priority": _zero_filled_counts(cases, "priority", TestCase.Priority.choices),
        },
        "executions": _zero_filled_counts(executions, "status", Execution.Status.choices),
        "requirement_coverage": coverage,
    }


def dashboard(user) -> dict:
    projects = Project.objects.filter(owner=user)
    cases = TestCase.objects.filter(project__owner=user)
    docs = Document.objects.filter(project__owner=user)
    executions = Execution.objects.filter(project__owner=user)

    recent = projects.annotate(
        document_count=Count("documents", distinct=True),
        test_case_count=Count("test_cases", distinct=True),
        approved_count=Count("test_cases", filter=Q(test_cases__status="approved"), distinct=True),
    ).order_by("-updated_at", "-id")[:5]

    return {
        "totals": {"projects": projects.count(), "test_cases": cases.count(), "documents": docs.count()},
        "test_cases_by_status": _zero_filled_counts(cases, "status", TestCase.Status.choices),
        "test_cases_by_type": _zero_filled_counts(cases, "test_type", TestCase.Type.choices),
        "documents_by_status": _zero_filled_counts(docs, "status", Document.Status.choices),
        "executions_by_status": _zero_filled_counts(executions, "status", Execution.Status.choices),
        "recent_failures": list(
            executions.filter(status__in=[Execution.Status.FAILED, Execution.Status.ERROR]).values(
                "id", "project_id", "case_code", "case_title", "status", "finished_at"
            )[:5]
        ),
        "recent_projects": [
            {
                "id": p.id,
                "name": p.name,
                "document_count": p.document_count,
                "test_case_count": p.test_case_count,
                "approved_count": p.approved_count,
                "updated_at": p.updated_at,
            }
            for p in recent
        ],
    }
