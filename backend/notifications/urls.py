from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import FCMTokenViewSet, NotificationViewSet, NotificationPreferenceViewSet

app_name = 'notifications'

router = DefaultRouter()
router.register(r'tokens', FCMTokenViewSet, basename='fcm-token')
router.register(r'notifications', NotificationViewSet, basename='notification')
router.register(r'preferences', NotificationPreferenceViewSet, basename='notification-preference')

urlpatterns = [
    path('', include(router.urls)),
]
