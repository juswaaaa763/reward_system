from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import (
    AchievementViewSet,
    LeaderboardAPIView,
    UserStreakAPIView,
    CitizenLeaderboardView
)

router = DefaultRouter()
router.register(r'achievements', AchievementViewSet, basename='achievement')

urlpatterns = [
    # API endpoints
    path('', include(router.urls)),
    path('leaderboard/', LeaderboardAPIView.as_view(), name='leaderboard'),
    path('streak/', UserStreakAPIView.as_view(), name='user-streak'),
]
