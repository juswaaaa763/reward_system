from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from accounts.views import (
    IndexView, RegisterPageView,
    AdminDashboardView, AdminEventsView, AdminCreateEventView, AdminVerifyCitizensView,
    AdminManageItemsView, AdminManageRedemptionsView, AdminScanQRView, AdminAnalyticsView, AdminManageUsersView,
    AdminManageLocationsView, AdminManageSuspensionsView,
    StaffDashboardView, StaffManageRedemptionsView, StaffManageCitizensView, StaffVerifyCitizensView, StaffAccountsView, StaffEventsView, StaffCreateEventView, StaffEditEventView, StaffAnalyticsView, StaffBulkOperationsView, StaffScanQRView,
    CitizenDashboardView, CitizenEventsView, CitizenAttendanceView,
    CitizenRewardsView, CitizenRedemptionsView, CitizenProfileView, CitizenNotificationsView,
    MayorDashboardView,
)
from gamification.views import CitizenLeaderboardView

@api_view(['GET'])
@permission_classes([AllowAny])
def api_root(request):
    return Response({
        'message': 'Community Reward System API',
        'version': '1.0',
        'phase': 'Phase 4 - Bulk Operations & Testing',
        'endpoints': {
            'admin': '/admin/',
            'accounts': {
                'register': '/api/auth/register/',
                'login': '/api/auth/login/',
                'profile': '/api/auth/profile/',
            },
            'events': {
                'list': '/api/events/',
                'create': '/api/events/',
                'detail': '/api/events/{id}/',
                'generate_qr': '/api/events/{id}/generate-qr/',
                'scan': '/api/events/scan/',
                'my_attendance': '/api/events/my-attendance/',
            },
            'rewards': {
                'items_list': '/api/items/',
                'items_create': '/api/items/',
                'redemptions_list': '/api/redemptions/',
                'redeem_item': '/api/redemptions/',
                'my_redemptions': '/api/redemptions/my_redemptions/',
                'pending_redemptions': '/api/redemptions/pending/',
            },
            'bulk_operations': {
                'list': '/api/bulk/operations/',
                'create': '/api/bulk/operations/',
                'detail': '/api/bulk/operations/{id}/',
                'execute': '/api/bulk/operations/{id}/execute/',
                'cancel': '/api/bulk/operations/{id}/cancel/',
                'report': '/api/bulk/operations/{id}/report/',
                'active': '/api/bulk/operations/active_operations/',
                'completed': '/api/bulk/operations/completed_operations/',
                'statistics': '/api/bulk/operations/statistics/',
                'logs': '/api/bulk/logs/',
                'logs_by_operation': '/api/bulk/logs/by_operation/?bulk_operation_id={id}',
                'failed_items': '/api/bulk/logs/failed_items/',
            },
            'web': {
                'home': '/',
                'login': '/login/',
                'register': '/register/',
                'admin_dashboard': '/admin-dashboard/',
                'citizen_dashboard': '/citizen-dashboard/',
            }
        }
    })

urlpatterns = [
    # Django Admin
    path('admin/', admin.site.urls),
    # API endpoints
    path('api/', api_root, name='api-root'),
    path('api/', include('accounts.urls')),
    path('api/', include('events.urls')),
    path('api/', include('rewards.urls')),
    path('api/', include('notifications.urls')),
    path('api/', include('gamification.urls')),
    path('api/analytics/', include('gamification.analytics_urls')),
    path('api/bulk/', include('gamification.bulk_urls')),
    path('api/', include('core.urls')),
    
    # Web pages
    path('', IndexView.as_view(), name='index'),
    path('register/', RegisterPageView.as_view(), name='register-page'),
    
    # Admin web pages
    path('admin-dashboard/', AdminDashboardView.as_view(), name='admin-dashboard'),
    path('admin-events/', AdminEventsView.as_view(), name='admin-events'),
    path('admin-create-event/', AdminCreateEventView.as_view(), name='admin-create-event'),
    path('admin-verify-citizens/', AdminVerifyCitizensView.as_view(), name='admin-verify-citizens'),
    path('admin-manage-items/', AdminManageItemsView.as_view(), name='admin-manage-items'),
    path('admin-manage-redemptions/', AdminManageRedemptionsView.as_view(), name='admin-manage-redemptions'),
    path('admin-scan-qr/', AdminScanQRView.as_view(), name='admin-scan-qr'),
    path('admin-manage-users/', AdminManageUsersView.as_view(), name='admin-manage-users'),
    path('admin-manage-suspensions/', AdminManageSuspensionsView.as_view(), name='admin-manage-suspensions'),
    path('admin-manage-locations/', AdminManageLocationsView.as_view(), name='admin-manage-locations'),
    path('admin-analytics/', AdminAnalyticsView.as_view(), name='admin-analytics'),

    # Staff web pages
    path('staff-dashboard/', StaffDashboardView.as_view(), name='staff-dashboard'),
    path('staff-manage-redemptions/', StaffManageRedemptionsView.as_view(), name='staff-manage-redemptions'),
    path('staff-citizens/', StaffManageCitizensView.as_view(), name='staff-citizens'),
    path('staff-accounts/', StaffAccountsView.as_view(), name='staff-accounts'),
    path('staff-events/', StaffEventsView.as_view(), name='staff-events'),
    path('staff-create-event/', StaffCreateEventView.as_view(), name='staff-create-event'),
    path('staff-edit-event/<int:event_id>/', StaffEditEventView.as_view(), name='staff-edit-event'),
    path('staff-analytics/', StaffAnalyticsView.as_view(), name='staff-analytics'),
    path('staff-bulk-operations/', StaffBulkOperationsView.as_view(), name='staff-bulk-operations'),
    path('staff-scan-qr/', StaffScanQRView.as_view(), name='staff-scan-qr'),
    # Legacy aliases for backward compatibility
    path('staff-manage-citizens/', StaffManageCitizensView.as_view(), name='staff-manage-citizens'),
    path('staff-verify-citizens/', StaffVerifyCitizensView.as_view(), name='staff-verify-citizens'),

    # Citizen web pages
    path('citizen-dashboard/', CitizenDashboardView.as_view(), name='citizen-dashboard'),
    path('citizen-events/', CitizenEventsView.as_view(), name='citizen-events'),
    path('citizen-attendance/', CitizenAttendanceView.as_view(), name='citizen-attendance'),
    path('citizen-rewards/', CitizenRewardsView.as_view(), name='citizen-rewards'),
    path('citizen-redemptions/', CitizenRedemptionsView.as_view(), name='citizen-redemptions'),
    path('citizen-profile/', CitizenProfileView.as_view(), name='citizen-profile'),
    path('citizen-notifications/', CitizenNotificationsView.as_view(), name='citizen-notifications'),
    path('citizen-leaderboard/', CitizenLeaderboardView.as_view(), name='citizen-leaderboard'),

    # Mayor web pages
    path('mayor-dashboard/', MayorDashboardView.as_view(), name='mayor-dashboard'),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)