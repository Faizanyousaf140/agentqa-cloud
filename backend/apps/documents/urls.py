from rest_framework.routers import SimpleRouter

from .views import DocumentViewSet

router = SimpleRouter()
router.register(r"projects/(?P<project_pk>\d+)/documents", DocumentViewSet, basename="document")

urlpatterns = router.urls
