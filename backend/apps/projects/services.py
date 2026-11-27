from .models import Project


def create_project(*, owner, **fields) -> Project:
    return Project.objects.create(owner=owner, **fields)
