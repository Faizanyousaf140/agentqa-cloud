from rest_framework.routers import SimpleRouter

from .views import RequirementViewSet, WorkflowRunViewSet

router = SimpleRouter()
router.register(r"projects/(?P<project_pk>\d+)/requirements", RequirementViewSet, basename="requirement")
router.register(r"projects/(?P<project_pk>\d+)/workflow-runs", WorkflowRunViewSet, basename="workflow-run")

urlpatterns = router.urls
