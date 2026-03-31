from django.urls import path
from .views import EventListCreateView, EventTotalPointsView, EventDetailView, GenerateQRCodeView, ScanQRCodeView, MyAttendanceView, EventAttendanceListView, EventStatsView, AnalyticsView

urlpatterns = [
    path('events/', EventListCreateView.as_view(), name='event-list-create'),
    path('events/total-points/', EventTotalPointsView.as_view(), name='total-points-distribution'),
    path('events/<int:pk>/', EventDetailView.as_view(), name='event-detail'),
    path('events/<int:pk>/generate-qr/', GenerateQRCodeView.as_view(), name='generate-qr'),
    path('events/<int:pk>/stats/', EventStatsView.as_view(), name='event-stats'),
    path('events/scan/', ScanQRCodeView.as_view(), name='scan-qr'),
    path('events/my-attendance/', MyAttendanceView.as_view(), name='my-attendance'),
    path('events/<int:pk>/attendance/', EventAttendanceListView.as_view(), name='event-attendance'),

    path('analytics/', AnalyticsView.as_view(), name='analytics'),
]