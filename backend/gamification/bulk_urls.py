"""
URL routing for bulk operations
"""
from django.urls import path, include
from rest_framework.routers import DefaultRouter
from gamification.bulk_views import BulkOperationViewSet, BulkOperationLogViewSet

router = DefaultRouter()
router.register(r'operations', BulkOperationViewSet, basename='bulk-operation')
router.register(r'logs', BulkOperationLogViewSet, basename='bulk-operation-log')

urlpatterns = [
    path('', include(router.urls)),
]
