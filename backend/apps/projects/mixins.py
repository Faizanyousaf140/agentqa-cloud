from django.shortcuts import get_object_or_404
from django.utils.functional import cached_property

from .models import Project


class ProjectScopedMixin:
    """For views nested under /projects/<project_pk>/...

    The parent project is looked up ONLY among the current user's projects.
    Someone else's project id therefore produces 404, not 403, so ids cannot be probed.
    """

    @cached_property
    def project(self) -> Project:
        return get_object_or_404(Project.objects.filter(owner=self.request.user), pk=self.kwargs["project_pk"])
