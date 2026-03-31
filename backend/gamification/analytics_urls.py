"""
Analytics URL routing
"""
from django.urls import path, include
from rest_framework.routers import DefaultRouter
from gamification.analytics_views import (
    DailyAnalyticsViewSet,
    UserEngagementMetricViewSet,
    AchievementAnalyticsViewSet,
    RewardAnalyticsViewSet,
    EventAnalyticsViewSet,
    SystemReportViewSet
)

router = DefaultRouter()
router.register(r'daily', DailyAnalyticsViewSet, basename='daily-analytics')
router.register(r'user-engagement', UserEngagementMetricViewSet, basename='user-engagement')
router.register(r'achievement', AchievementAnalyticsViewSet, basename='achievement-analytics')
router.register(r'reward', RewardAnalyticsViewSet, basename='reward-analytics')
router.register(r'event', EventAnalyticsViewSet, basename='event-analytics')
router.register(r'reports', SystemReportViewSet, basename='system-report')

urlpatterns = [
    path('', include(router.urls)),
]
