from rest_framework.routers import SimpleRouter

from .views import TestCaseViewSet

router = SimpleRouter()
router.register(r"projects/(?P<project_pk>\d+)/testcases", TestCaseViewSet, basename="testcase")

urlpatterns = router.urls
