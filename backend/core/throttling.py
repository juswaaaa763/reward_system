"""
Custom throttling classes for rate limiting different user types and endpoints.
Provides fine-grained control over API rate limits for security and performance.
"""

from rest_framework.throttling import UserRateThrottle, AnonRateThrottle
from rest_framework.exceptions import Throttled


class UserThrottle(UserRateThrottle):
    """
    Rate limit for authenticated regular users (Citizens).
    Default: 100 requests per hour
    Admins/Staff are exempt from this limit (they use AdminThrottle).
    """
    scope = 'user'

    def allow_request(self, request, view):
        # Exempt admins and staff from regular user throttling
        if request.user and request.user.is_authenticated:
            if hasattr(request.user, 'role') and request.user.role in ['ADMIN', 'STAFF']:
                return True
        return super().allow_request(request, view)


class AdminThrottle(UserRateThrottle):
    """
    Rate limit for admin/staff users with higher allowance.
    Default: 1000 requests per hour
    Admins can bulk import, generate reports, etc.
    """
    scope = 'admin'
    
    def allow_request(self, request, view):
        """Override to check user role and apply different throttle based on role"""
        # Check if user is admin or staff
        if request.user and request.user.is_authenticated:
            if hasattr(request.user, 'role') and request.user.role in ['ADMIN', 'STAFF']:
                # Admins get admin rate limit (1000/hour)
                # The scope 'admin' is configured in settings
                return super().allow_request(request, view)
        
        # Non-admin users won't be throttled here (they use UserThrottle instead)
        return True


class AnonThrottle(AnonRateThrottle):
    """
    Rate limit for anonymous/unauthenticated users.
    Default: 20 requests per hour
    Prevents scraping and abuse from unknown sources.
    """
    scope = 'anon'


class ScanThrottle(UserRateThrottle):
    """
    Strict rate limit for QR scan endpoint to prevent brute force attacks.
    Default: 30 scans per hour per user
    A citizen shouldn't scan more than 1 event per minute during peak times.
    """
    scope = 'scan'
    
    def throttle_success(self):
        # Log successful scans for fraud detection if needed
        return super().throttle_success()


class RedemptionThrottle(UserRateThrottle):
    """
    Rate limit for redemption requests to prevent spam.
    Default: 10 redemption requests per hour per user
    Users shouldn't request more than 1-2 items per minute.
    Admins/Staff are exempt from this strict limit.
    """
    scope = 'redemption'

    def allow_request(self, request, view):
        # Exempt admins and staff from strict redemption throttling
        if request.user and request.user.is_authenticated:
            if hasattr(request.user, 'role') and request.user.role in ['ADMIN', 'STAFF']:
                return True
        return super().allow_request(request, view)


class NotificationThrottle(UserRateThrottle):
    """
    Rate limit for notification registration/management endpoints.
    Default: 50 requests per hour
    Users registering multiple FCM tokens is normal but shouldn't happen excessively.
    Admins/Staff are exempt.
    """
    scope = 'notification'

    def allow_request(self, request, view):
        if request.user and request.user.is_authenticated:
            if hasattr(request.user, 'role') and request.user.role in ['ADMIN', 'STAFF']:
                return True
        return super().allow_request(request, view)


class BulkOperationThrottle(UserRateThrottle):
    """
    Very strict rate limit for bulk admin operations.
    Default: 5 requests per hour
    Bulk operations are resource-intensive; prevent abuse.
    Admins/Staff are exempt from this strict limit (relying on AdminThrottle instead).
    """
    scope = 'bulk_operation'

    def allow_request(self, request, view):
        if request.user and request.user.is_authenticated:
            if hasattr(request.user, 'role') and request.user.role in ['ADMIN', 'STAFF']:
                return True
        return super().allow_request(request, view)


class CustomThrottled(Throttled):
    """
    Custom Throttled exception with more informative error messages.
    Shows user when they can retry.
    """
    def __init__(self, wait=None, detail=None, throttle_class=None):
        if detail is None and throttle_class:
            detail = f'Request throttled. Expected available in {wait} seconds.'
        super().__init__(wait, detail)
