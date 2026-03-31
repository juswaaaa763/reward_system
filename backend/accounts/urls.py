from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView
from .views import (
    RegisterView,
    LoginView,
    LogoutView,
    ProfileView,
    ChangePasswordView,
    UserListView,
    UserDetailView,
    UserSuspendView,
    UserUnsuspendView,
    PendingUsersView,
    VerifyUserView,
    CreateStaffView,
    BulkAwardPointsView,
    UserManagementView,
    UserStatsView,
    MayorOverviewAPIView,
    CheckDuplicateView,
    VerificationDataCheckView,
    BarangayListCreateView,
    BarangayDetailView,
    AddressListCreateView,
    AddressDetailView,
    # New staff management views
    StaffProfileView,
    ShiftListCreateView,
    ShiftDetailView,
    StaffPerformanceDashboardView,
    StaffListView,
    StaffDetailView,
    StaffDeactivateView,
    BulkVerifyUsersView,
    BulkOperationHistoryView,
    # Activity logging views
    ActivityLogListView,
    ActivityLogDetailView,
    ActivityLogStatsView,
    UserActivityLogView,
    ResourceActivityLogView,
)

urlpatterns = [
    # Authentication endpoints
    path('auth/register/', RegisterView.as_view(), name='register'),
    path('auth/login/', LoginView.as_view(), name='login'),
    path('auth/logout/', LogoutView.as_view(), name='logout'),
    path('auth/token/refresh/', TokenRefreshView.as_view(), name='token_refresh'),
    path('auth/profile/', ProfileView.as_view(), name='profile'),
    path('auth/change-password/', ChangePasswordView.as_view(), name='change-password'),

    # User management endpoints
    path('users/', UserListView.as_view(), name='user-list'),
    path('users/<int:pk>/', UserDetailView.as_view(), name='user-detail'),
    path('users/<int:pk>/suspend/', UserSuspendView.as_view(), name='suspend-user'),
    path('users/<int:pk>/unsuspend/', UserUnsuspendView.as_view(), name='unsuspend-user'),
    path('users/stats/', UserStatsView.as_view(), name='user-stats'),
    path('users/pending/', PendingUsersView.as_view(), name='pending-users'),
    path('users/<int:pk>/verify/', VerifyUserView.as_view(), name='verify-user'),
    path('users/staff/create/', CreateStaffView.as_view(), name='create-staff'),

    # Bulk operations endpoints
    path('users/bulk-award-points/', BulkAwardPointsView.as_view(), name='bulk-award-points'),
    path('users/bulk-manage/', UserManagementView.as_view(), name='bulk-manage-users'),
    
    # Verification and duplicate detection endpoints
    path('users/check-duplicate/', CheckDuplicateView.as_view(), name='check-duplicate'),
    path('users/verify-location/', VerificationDataCheckView.as_view(), name='verify-location'),
    
    # Barangay management endpoints
    path('barangays/', BarangayListCreateView.as_view(), name='barangay-list-create'),
    path('barangays/<int:pk>/', BarangayDetailView.as_view(), name='barangay-detail'),
    
    # Address/Purok management endpoints
    path('addresses/', AddressListCreateView.as_view(), name='address-list-create'),
    path('addresses/<int:pk>/', AddressDetailView.as_view(), name='address-detail'),
    
    # Staff management endpoints
    path('staff/<int:staff_id>/profile/', StaffProfileView.as_view(), name='staff-profile'),
    path('staff/list/', StaffListView.as_view(), name='staff-list'),
    path('staff/<int:pk>/', StaffDetailView.as_view(), name='staff-detail'),
    path('staff/<int:pk>/deactivate/', StaffDeactivateView.as_view(), name='staff-deactivate'),
    path('staff/shifts/', ShiftListCreateView.as_view(), name='shift-list-create'),
    path('staff/shifts/<int:pk>/', ShiftDetailView.as_view(), name='shift-detail'),
    path('staff/<int:staff_id>/performance/', StaffPerformanceDashboardView.as_view(), name='staff-performance'),
    
    # Bulk operations endpoints
    path('bulk/award-points/', BulkAwardPointsView.as_view(), name='bulk-award-points-v2'),
    path('bulk/verify-users/', BulkVerifyUsersView.as_view(), name='bulk-verify-users'),
    path('bulk/history/', BulkOperationHistoryView.as_view(), name='bulk-history'),
    
    # Activity logging endpoints
    path('activity-logs/', ActivityLogListView.as_view(), name='activity-log-list'),
    path('activity-logs/<int:pk>/', ActivityLogDetailView.as_view(), name='activity-log-detail'),
    path('activity-logs/stats/', ActivityLogStatsView.as_view(), name='activity-log-stats'),
    path('activity-logs/user/<int:user_id>/', UserActivityLogView.as_view(), name='user-activity-logs'),
    path('activity-logs/resource/<str:resource_type>/<int:resource_id>/', ResourceActivityLogView.as_view(), name='resource-activity-logs'),

    # Mayor executive overview endpoints (read-only)
    path('mayor/overview/', MayorOverviewAPIView.as_view(), name='mayor-overview'),
]