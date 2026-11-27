from django.urls import path
from rest_framework.routers import SimpleRouter

from .views import CheckCatalogView, ExecutionViewSet

router = SimpleRouter()
router.register(r"projects/(?P<project_pk>\d+)/executions", ExecutionViewSet, basename="execution")
urlpatterns = [path("execution-checks/", CheckCatalogView.as_view(), name="execution-checks"), *router.urls]
