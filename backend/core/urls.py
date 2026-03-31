from django.urls import path
from .views import analytics_view, public_statistics_view

urlpatterns = [
    path('analytics/', analytics_view, name='analytics'),
    path('public/statistics/', public_statistics_view, name='public-statistics'),
]
