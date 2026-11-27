from rest_framework.permissions import BasePermission

from .models import Project


class IsProjectOwner(BasePermission):
    """Object-level check used on top of owner-scoped querysets (defence in depth).

    Works for a Project itself and for any object that has a `project` attribute.
    """

    def has_object_permission(self, request, view, obj):
        project = obj if isinstance(obj, Project) else obj.project
        return project.owner_id == request.user.id
